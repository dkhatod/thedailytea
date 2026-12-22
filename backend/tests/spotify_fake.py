"""A stand-in for Spotify's account service, for the connected-account tests.

Only the network is faked: the real routes, services and fetch-layer guard run.
It answers the two calls the app makes (`POST /api/token` and `GET /v1/me`) the
way Spotify documents them, checks what Spotify checks (the app's client
credentials, the PKCE verifier against the challenge, that a code is used once),
and can be told to misbehave (revoke a token, rotate the refresh token, go down).
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx2 as httpx

from app.fetch import build_client
from tests.feeds import PUBLIC

CLIENT_ID = "test-client-id"
CLIENT_SECRET = "test-client-secret"
REDIRECT_URI = "http://127.0.0.1:5173/connect/spotify/callback"


@dataclass
class _Code:
    account_id: str
    display_name: str
    challenge: str
    redirect_uri: str
    used: bool = False


@dataclass
class FakeSpotify:
    expires_in: int = 3600
    rotate_refresh: bool = False
    down: bool = False
    codes: dict[str, _Code] = field(default_factory=dict)
    # refresh token -> account id; access token -> account id
    refresh_tokens: dict[str, str] = field(default_factory=dict)
    access_tokens: dict[str, str] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)
    revoked: set[str] = field(default_factory=set)
    refresh_calls: int = 0
    token_calls: int = 0
    _n: int = 0

    # --- what a test sets up ----------------------------------------------------

    def issue_code(
        self, account_id: str, display_name: str, *, challenge: str, redirect_uri: str
    ) -> str:
        """What Spotify's page gives the browser after the user approves."""
        self._n += 1
        code = f"code-{self._n}"
        self.codes[code] = _Code(account_id, display_name, challenge, redirect_uri)
        return code

    def revoke_account(self, account_id: str) -> None:
        """The user removed the app at spotify.com: every refresh token now fails."""
        self.revoked.add(account_id)

    def tokens_of(self, account_id: str) -> tuple[list[str], list[str]]:
        refresh = [t for t, a in self.refresh_tokens.items() if a == account_id]
        access = [t for t, a in self.access_tokens.items() if a == account_id]
        return refresh, access

    def client(self) -> httpx.AsyncClient:
        """The client the app uses for provider calls: the real guard, a fake network."""
        return build_client(inner=httpx.MockTransport(self._handle), resolver=self._resolve)

    # --- the fake network ---------------------------------------------------------

    async def _resolve(self, host: str, port: int) -> list[str]:
        return [PUBLIC]

    def _mint(self, account_id: str) -> tuple[str, str]:
        self._n += 1
        access = f"access-{self._n}"
        self.access_tokens[access] = account_id
        return access, f"refresh-{self._n}"

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            return httpx.Response(503, json={"error": "server_error"})
        if request.url.host == "accounts.spotify.com" and request.url.path == "/api/token":
            return self._token(request)
        if request.url.host == "api.spotify.com" and request.url.path == "/v1/me":
            return self._me(request)
        return httpx.Response(404)

    def _token(self, request: httpx.Request) -> httpx.Response:
        self.token_calls += 1
        expected = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
        if request.headers.get("authorization") != f"Basic {expected}":
            return httpx.Response(401, json={"error": "invalid_client"})
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        grant = form.get("grant_type")

        if grant == "authorization_code":
            code = self.codes.get(form.get("code", ""))
            if code is None or code.used or form.get("redirect_uri") != code.redirect_uri:
                return httpx.Response(400, json={"error": "invalid_grant"})
            digest = hashlib.sha256(form.get("code_verifier", "").encode()).digest()
            if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != code.challenge:
                return httpx.Response(400, json={"error": "invalid_grant"})
            code.used = True
            self.names[code.account_id] = code.display_name
            access, refresh = self._mint(code.account_id)
            self.refresh_tokens[refresh] = code.account_id
            return httpx.Response(
                200,
                json={
                    "access_token": access,
                    "refresh_token": refresh,
                    "token_type": "Bearer",
                    "expires_in": self.expires_in,
                    "scope": "user-follow-read user-library-read",
                },
            )

        if grant == "refresh_token":
            self.refresh_calls += 1
            account = self.refresh_tokens.get(form.get("refresh_token", ""))
            if account is None or account in self.revoked:
                return httpx.Response(400, json={"error": "invalid_grant"})
            access, refresh = self._mint(account)
            body: dict[str, object] = {
                "access_token": access,
                "token_type": "Bearer",
                "expires_in": self.expires_in,
                "scope": "user-follow-read user-library-read",
            }
            if self.rotate_refresh:
                self.refresh_tokens[refresh] = account
                body["refresh_token"] = refresh
            return httpx.Response(200, json=body)

        return httpx.Response(400, json={"error": "unsupported_grant_type"})

    def _me(self, request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("authorization", "")
        account = self.access_tokens.get(auth.removeprefix("Bearer "))
        if account is None:
            return httpx.Response(401, json={"error": {"status": 401}})
        return httpx.Response(200, json={"id": account, "display_name": self.names.get(account)})
