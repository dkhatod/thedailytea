"""The naming rules behind one test database per xdist worker (TASK-DK0417).

`backend/tests/conftest.py` gives every xdist worker a database of its own, so a
worker's whole-table sweeps and job claims cannot reach another worker's rows.
The mechanism is exercised by every parallel run; these are the two rules it
cannot afford to get wrong, and they are pure functions, so they are cheap to
pin.
"""

from __future__ import annotations

import os

from sqlalchemy.engine import make_url

from tests.db_server import IDENTIFIER_LIMIT, is_local, worker_database_name


def test_a_worker_database_is_named_after_the_worker_and_this_run() -> None:
    name = worker_database_name("dailytea_test", "gw3")

    assert name.startswith("dailytea_test_")
    # The worker id makes a leftover name readable; the pid keeps two runs that
    # overlap on one machine from dropping each other's databases.
    assert "gw3" in name
    assert name.endswith(f"_{os.getpid()}")


def test_a_long_base_name_is_shortened_so_postgres_accepts_it() -> None:
    # Postgres truncates identifiers past 63 bytes, which would make the worker
    # and the run share a truncated prefix, and the drop at teardown miss.
    assert len(worker_database_name("d" * 80, "gw12")) <= IDENTIFIER_LIMIT


def test_without_a_base_name_a_worker_database_still_has_a_usable_name() -> None:
    assert worker_database_name(None, "gw0").startswith("dt_test_")


def test_only_a_database_on_this_machine_may_be_created_here() -> None:
    # An IPv6 host is bracketed in a URL; `URL.host` hands back the bare address.
    for host in ("localhost", "127.0.0.1", "[::1]"):
        assert is_local(make_url(f"postgresql+psycopg://u:p@{host}:5432/db"))

    assert not is_local(make_url("postgresql+psycopg://u:p@db.example.com:5432/db"))
    # No host at all: a unix socket, which is not a server we can create a
    # database on.
    assert not is_local(make_url("postgresql+psycopg:///db"))
