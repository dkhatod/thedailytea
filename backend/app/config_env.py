"""The `TDT_` environment-namespace guard for `Settings`.

Only the `TDT_` prefix is policed, because the bare names (DATABASE_URL,
SECRETS_KEY, ...) collide with unrelated tooling in a developer's shell. A
declared alias (for example `TDT_TELEMETRY_DIR`) is configuration too, so the
guard reads every alias choice the fields declare.

Split out of `app/config.py` (same mixin shape as `config_connections.py`) so
the settings model stays under its size budget.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, ClassVar, Self

from dotenv import dotenv_values
from pydantic import BaseModel, model_validator


class EnvNamespaceConfig(BaseModel):
    """Reject unknown `TDT_`-prefixed variables from the environment or `.env`."""

    # Environment variables starting with these prefixes belong to us. Anything
    # else in the environment is not our business (PATH, HOME, ...), so only
    # these are checked for typos.
    ENV_PREFIXES: ClassVar[tuple[str, ...]] = ("TDT_",)

    # why: shared .env carries frontend/compose/test TDT_ names with no backend field · config-env
    EXTERNAL_TDT_NAMES: ClassVar[frozenset[str]] = frozenset(
        {"TDT_VAULT_PATH", "TDT_VAULT_HOST_PATH", "TDT_TEST_VISIBILITY"}
    )

    @classmethod
    def tdt_env_names(cls) -> frozenset[str]:
        """Every `TDT_` name this model accepts: its fields plus declared aliases."""
        known: set[str] = set()
        for name, field in cls.model_fields.items():
            choices = [
                str(choice).upper()
                for choice in (getattr(field.validation_alias, "choices", ()) or ())
                if str(choice).upper().startswith("TDT_")
            ]
            if choices:
                known.update(choices)
            else:
                known.add(f"TDT_{name.upper()}")
        return frozenset(known)

    def _env_file_paths(self) -> list[Path]:
        """Existing `.env` files from `model_config`, normalized to paths.

        `env_file` accepts a name or a sequence of names, so callers must not
        assume a string.
        """
        raw: Any = self.model_config.get("env_file")
        if raw is None:
            return []
        names = [raw] if isinstance(raw, (str, Path)) else list(raw)
        return [Path(name) for name in names if Path(name).is_file()]

    @model_validator(mode="after")
    def _reject_typoed_env_vars(self) -> Self:
        """Reject unknown `TDT_`-prefixed variables from the environment or `.env`.

        `extra="forbid"` only covers constructor arguments: pydantic-settings
        filters the environment down to known field names *before* validation,
        so a mistyped variable name is silently ignored and the real value falls
        back to its default. §10 requires failing fast on invalid config, so the
        check is done explicitly here.

        The same rule applies to `.env`, which also carries variables for other
        tools (`API_PORT` is read by compose.yaml). Both spellings are accepted
        for a field; only the namespaced form is checked for typos.
        """
        known = self.tdt_env_names()
        candidates = set(os.environ)
        # `.env` is filtered to known fields before validation, so its contents
        # are read separately: a TDT_ typo there must be reported the same way.
        for env_file in self._env_file_paths():
            candidates.update(dotenv_values(env_file))
        external = self.EXTERNAL_TDT_NAMES
        unknown = sorted(
            key
            for key in candidates
            if key.upper().startswith(self.ENV_PREFIXES)
            and key.upper() not in known
            and key.upper() not in external
        )
        if unknown:
            raise ValueError(
                f"unknown environment variable(s): {', '.join(unknown)}. "
                f"Known TDT_-prefixed names: {', '.join(sorted(known))}."
            )
        return self
