"""Shared setup for the harness test suite."""

import pytest

IDENTITY = "[user]\n\tname = Harness Test\n\temail = harness@test.invalid\n"


@pytest.fixture(autouse=True, scope="session")
def _deterministic_git_identity(tmp_path_factory: pytest.TempPathFactory):
    """Give the suite a git identity that does not depend on the machine.

    The harness attributes a promotion to `git config user.name`. A developer
    machine has one; a CI runner does not, so `added_by` came out empty and
    validation reported a missing field instead of the real cause. Point git at
    a throwaway config so promotion, amend and usage tests see the same identity
    everywhere. Autouse: any test that promotes is affected, and an opt-in would
    rot the moment someone adds one more.
    """

    base = tmp_path_factory.mktemp("gitconfig")
    config = base / "config"
    config.write_text(IDENTITY)
    system = base / "system"
    system.write_text("[core]\n\tautocrlf = false\n")

    patcher = pytest.MonkeyPatch()
    patcher.setenv("GIT_CONFIG_GLOBAL", str(config))
    patcher.setenv("GIT_CONFIG_SYSTEM", str(system))
    yield
    patcher.undo()
