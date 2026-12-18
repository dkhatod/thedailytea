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

# `get_edition_plan` / `get_edition_plan_wire` — FastAPI registers each with
# `@router.get(...)`; the module body never names them. Framework-callback false positive
# (same mechanism as `_every_quote_stands_once`).
get_edition_plan = None
_ = get_edition_plan  # unused function (backend/app/api/v1/edition_plan.py:101)
get_edition_plan_wire = None
_ = get_edition_plan_wire  # unused function (backend/app/api/v1/edition_plan.py:157)

# `DROPPED_*` / `wire_body` — the reader projection's tests pin the dropped-field contract
# and the canonical wire bytes (`backend/tests/test_reader_plan.py`); vulture scans
# `backend/app` only, so a test-facing API has no caller in its scan set. Import-boundary
# false positive (same mechanism as `law_share` / `unstated_air`).
DROPPED_PLAN_FIELDS = None
_ = DROPPED_PLAN_FIELDS  # unused variable (backend/app/services/reader_plan.py:48)
DROPPED_PAGE_FIELDS = None
_ = DROPPED_PAGE_FIELDS  # unused variable (backend/app/services/reader_plan.py:71)
DROPPED_PRIMITIVE_FIELDS = None
_ = DROPPED_PRIMITIVE_FIELDS  # unused variable (backend/app/services/reader_plan.py:139)
wire_body = None
_ = wire_body  # unused function (backend/app/services/reader_plan.py:241)

# FastAPI route handlers in the edition lookup (framework callback, as above).
get_edition_by_number = None
_ = get_edition_by_number  # unused function (backend/app/api/v1/edition_lookup.py:57)

# Pydantic framework callbacks and schema field: pydantic invokes validators during construction,
# and `EditionLookupResponse.has_more` is constructed by keyword (`bool(found["has_more"])`);
# vulture sees neither registration nor keyword use.
_reject_typoed_env_vars = None
_ = _reject_typoed_env_vars  # unused method (backend/app/config_env.py:55)
_kinds_are_known = None
_ = _kinds_are_known  # unused method (backend/app/config_telemetry.py:58)
has_more = None
_ = has_more  # unused variable (backend/app/schemas/edition_lookup.py:17)

# `next_page_url` — the RSS plugin calls it (`plugins/rss/rss/paging.py`), outside vulture's
# backend/app scan set; the paging tests pin it. Import-boundary false positive.
next_page_url = None
_ = next_page_url  # unused function (backend/app/plugins/feedpages.py:14)

# `result_record` / `probe_scorecard` / `probe_debt` / `paper_summary` — the grab probe
# (`scripts/probes/grab_probe.py`) and its DB tests call these; scripts are outside vulture's
# backend/app scan set. Import-boundary false positive.
result_record = None
_ = result_record  # unused function (backend/app/services/completeness.py:51)
probe_scorecard = None
_ = probe_scorecard  # unused function (backend/app/services/completeness.py:182)
probe_debt = None
_ = probe_debt  # unused function (backend/app/services/completeness.py:240)
paper_summary = None
_ = paper_summary  # unused function (backend/app/services/completeness.py:278)

# `STATES` — the closed source-state list is exported for readers (tests and probes); vulture
# scans `backend/app` only, so an exported constant has no caller in its scan set.
STATES = None
_ = STATES  # unused variable (backend/app/services/source_state.py:25)
