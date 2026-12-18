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

# `get_edition_by_number` / `_kinds_are_known` / `has_more` — FastAPI registers the route handler
# from its decorator, pydantic calls the field validator, and FastAPI serializes the response
# model's fields; nothing in the module body names them. Framework-callback false positive (same
# mechanism as `signum`).
get_edition_by_number = None
_ = get_edition_by_number  # unused function (backend/app/api/v1/edition_lookup.py:57)
_kinds_are_known = None
_ = _kinds_are_known  # unused method (backend/app/config_telemetry.py:57)
has_more = None
_ = has_more  # unused variable (backend/app/schemas/edition_lookup.py:17)

# `next_page_url` / `paper_summary` / `probe_debt` / `probe_scorecard` / `result_record` —
# vulture scans `backend/app` only; the RSS plugin and the `grab-probe` script import these, so a
# plugin/probe-facing API has no caller in its scan set. Import-boundary false positive (same
# mechanism as `law_share`).
next_page_url = None
_ = next_page_url  # unused function (backend/app/plugins/feedpages.py:14)
paper_summary = None
_ = paper_summary  # unused function (backend/app/services/completeness.py:278)
probe_debt = None
_ = probe_debt  # unused function (backend/app/services/completeness.py:240)
probe_scorecard = None
_ = probe_scorecard  # unused function (backend/app/services/completeness.py:182)
result_record = None
_ = result_record  # unused function (backend/app/services/completeness.py:51)

# `use` / `READ_FIELDS` / `IGNORED_FIELDS` — test-facing API: `test_curated_budget.py` drives
# `budget.use` and `test_curated_walk_axis_repro.py` reads paper_shape's field lists; vulture
# scans `backend/app` only, so these have no caller in its scan set.
use = None
_ = use  # unused function (backend/app/curated/flow/budget.py:77)
READ_FIELDS = None
_ = READ_FIELDS  # unused variable (backend/app/curated/flow/paper_shape.py:25)
IGNORED_FIELDS = None
_ = IGNORED_FIELDS  # unused variable (backend/app/curated/flow/paper_shape.py:27)
