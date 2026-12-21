"""The socket instrument is opt-in: silent by default, one refusal when asked.

`pytest-socket` is installed for one honest use — a run that must prove *nothing*
reached the network (a scrape, a live fetch, a plugin that dials out behind a
stub). Loading it is not the same as arming it: the plugin does nothing unless
`--disable-socket` or a marker asks for it. Both halves are facts a reader will
otherwise assume wrongly in opposite directions — "installed means blocked" or
"installed is a no-op" — so this probe pins each one, in a scratch directory
below the repository root so the ini and conftest under test are the real ones.

Both probes are deliberately local: a loopback listener for "the plugin changes
nothing", and a documentation-reserved address (TEST-NET-3, RFC 5737) for "the
opt-in refuses a non-local host". No probe needs the network to prove anything
about the network.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / ".cache" / "pytest-socket-probe"

#: The opt-in a nightly netless run passes. Local hosts are allowed because the
#: suite talks to Postgres on 127.0.0.1 and to nothing else.
OPT_IN = ("--disable-socket", "--allow-hosts=127.0.0.1,::1,localhost")

#: A loopback listener the probe dials: the connection is the test's whole point.
LOOPBACK = """\
import socket

def test_loopback_connects():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    client = socket.create_connection(server.getsockname())
    client.close()
    server.close()
"""

#: A non-local address the opt-in must refuse before any packet leaves the host.
#: `SocketConnectBlockedError` is the allow-list's own refusal (it names the host and
#: the allowed set); plain `SocketBlockedError` is the no-hosts case, where even
#: `socket.socket()` raises. Asserting the specific class is what distinguishes
#: "the allow-list refused this host" from "every socket was blocked".
NON_LOCAL = """\
import socket

import pytest
from pytest_socket import SocketConnectBlockedError

def test_a_non_local_host_is_refused():
    with pytest.raises(SocketConnectBlockedError) as refused:
        sock = socket.socket()
        sock.settimeout(0.5)
        sock.connect(("203.0.113.10", 80))
    assert "203.0.113.10" in str(refused.value)
"""


def _run(source: str, *args: str) -> subprocess.CompletedProcess[str]:
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "test_probe.py").write_text(source)

    # `args` come from the test bodies below, never from a reader or the network.
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pytest", "-q", *args, "test_probe.py"],
        cwd=PROBE,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_the_plugin_changes_nothing_without_the_opt_in() -> None:
    """A default run is the run it was before the plugin: loopback still connects.

    This is what lets the dependency ship at all — the suite reaches Postgres over
    TCP, so a plugin that armed itself on import would block every DB test.
    """
    result = _run(LOOPBACK)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_opt_in_refuses_a_socket_to_a_non_local_host() -> None:
    """Armed, it refuses: the refused address is never dialed, and the run is red.

    The probe's own `settimeout` is the control — a guard that silently stopped
    working fails here fast (a timeout or a connection error) instead of hanging
    the suite it was supposed to protect.
    """
    result = _run(NON_LOCAL, *OPT_IN)
    assert result.returncode == 0, result.stdout + result.stderr
    # And the arm is what does it: without the flags the same probe is unreachable,
    # so it fails on the network, not on the guard.
    unarmed = _run(NON_LOCAL)
    assert unarmed.returncode != 0, unarmed.stdout + unarmed.stderr
    # The guard's own wording, not the class name (the traceback echoes the probe's
    # source, so the name appears either way): unarmed, the same probe fails on the
    # network's timeout, which is what says the refusal came from the opt-in.
    assert "A test tried to use socket.socket.connect()" not in unarmed.stdout + unarmed.stderr
    # ... and it really ran the probe's body: a collection error would also be rc != 0.
    assert "test_a_non_local_host_is_refused" in unarmed.stdout + unarmed.stderr
