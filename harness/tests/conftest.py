"""Fixtures shared by the `harness scrub` tests.

The fixture is re-exported rather than imported into each test module: pytest
finds a conftest fixture without an import, and ruff flags an imported fixture
used as a test parameter as a redefinition (F811).
"""

from harness.tests.scrub_support import git_repo  # noqa: F401
