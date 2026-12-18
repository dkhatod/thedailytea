# Vulture whitelist for the verify-static @100 gate.
#
# Vulture matches names, not scopes: a *load* of a name anywhere in this
# file marks every same-named definition used, and a bare assignment does
# not (measured: `signum = None` alone still flags). So each entry is a
# dummy binding plus a reference to it — the binding keeps ruff/pyrefly
# happy (a bare `signum` line is B018/F821), the reference is what
# suppresses. Keep entries to names whose use vulture structurally
# cannot see, one per false-positive mechanism; never import real
# modules here, which would hide genuinely unused code in them
# (vulture's own whitelist docs warn against exactly that).
#
# `signum` — worker_cli._handle_signal is registered with
# signal.signal(signal.SIGTERM, _handle_signal) and
# signal.signal(signal.SIGINT, _handle_signal); CPython invokes signal
# handlers as handler(signum, frame), so the parameter must exist even
# though the body only flips a stop flag. OS-callback false positive.
signum = None
_ = signum  # unused variable (backend/app/worker_cli.py:58)

# `_every_quote_stands_once` — pydantic's `@model_validator(mode="after")` registers the method
# and calls it on construction; nothing in the module body names it. Framework-callback false
# positive (same mechanism as `signum`).
_every_quote_stands_once = None
_ = _every_quote_stands_once  # unused method (backend/app/curated/contracts/quote_display.py:41)

# `law_share` / `unstated_air` — the air law's owner exposes them to the air tests
# (`backend/tests/page_air.py` re-exports both); vulture scans `backend/app` only, so a
# test-facing API has no caller in its scan set. Import-boundary false positive.
law_share = None
_ = law_share  # unused function (backend/app/curated/flow/page_air.py:64)
unstated_air = None
_ = unstated_air  # unused function (backend/app/curated/flow/page_air.py:112)

# `get_edition_plan` / `get_edition_plan_wire` — FastAPI registers route handlers through
# `@router.get`; nothing in the module body names them. Framework-callback false positive (same
# mechanism as `signum`).
get_edition_plan = None
_ = get_edition_plan  # unused function (backend/app/api/v1/edition_plan.py:97)
get_edition_plan_wire = None
_ = get_edition_plan_wire  # unused function (backend/app/api/v1/edition_plan.py:144)

# `wire_body` and the three `DROPPED_*_FIELDS` tuples are the reader-plan's test-facing API:
# `backend/tests/test_reader_plan.py` and `backend/tests/test_edition_plan_wire.py` read them
# through the module (`reader_plan.wire_body`, `reader_plan.DROPPED_PAGE_FIELDS`, and the other two
# DROPPED tuples); vulture scans `backend/app` only, so the tests are outside its scan set.
# Import-boundary false positive, same mechanism as `law_share`.
wire_body = None
_ = wire_body  # unused function (backend/app/services/reader_plan.py:241)
DROPPED_PAGE_FIELDS = None
_ = DROPPED_PAGE_FIELDS  # unused variable (backend/app/services/reader_plan.py:71)
DROPPED_PLAN_FIELDS = None
_ = DROPPED_PLAN_FIELDS  # unused variable (backend/app/services/reader_plan.py:48)
DROPPED_PRIMITIVE_FIELDS = None
_ = DROPPED_PRIMITIVE_FIELDS  # unused variable (backend/app/services/reader_plan.py:139)
