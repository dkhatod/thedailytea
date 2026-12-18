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
_ = law_share  # unused function (backend/app/curated/flow/pages/page_air.py:64)
unstated_air = None
_ = unstated_air  # unused function (backend/app/curated/flow/pages/page_air.py:112)

# Framework callbacks: pydantic's `@model_validator(mode="after")` and `@field_validator`
# register these methods and call them on model construction/validation; nothing in the module
# body names them. Same mechanism as `_every_quote_stands_once`.
_reject_typoed_env_vars = None
_ = _reject_typoed_env_vars  # unused method (backend/app/config_env.py:55)
_kinds_are_known = None
_ = _kinds_are_known  # unused method (backend/app/config_telemetry.py:58)
_measure_opens_upward = None
_ = _measure_opens_upward  # unused method (backend/app/curated/contracts/tokens_space.py:46)
_the_hierarchy_is_a_hierarchy = None
_ = _the_hierarchy_is_a_hierarchy  # unused method (contracts/tokens_space.py:22)

# `get_edition_by_number` — FastAPI's `@router.get` registers the handler on the edition
# lookup router (included from `editions.py`); CPython never names the function again.
# Framework-route false positive (same mechanism as `signum`).
get_edition_by_number = None
_ = get_edition_by_number  # unused function (backend/app/api/v1/edition_lookup.py:57)

# `has_more` — a pydantic response field serialized by FastAPI; the field is set by the route
# keyword and read by the response encoder, never by Python in this module. Serializer false
# positive.
has_more = None
_ = has_more  # unused variable (backend/app/schemas/edition_lookup.py:17)

# `next_page_url` — shared by the feed plugins (loaded by the plugin host) and called by
# `test_plugin_rss_paging.py`; vulture cannot see plugin loading. Plugin/test-facing API false
# positive.
next_page_url = None
_ = next_page_url  # unused function (backend/app/plugins/feedpages.py:14)

# `blind_pairs` — the pairwise harness's public design function; `test_curated_pairwise.py`
# calls it and the calibration lane runs it, while vulture scans `backend/app` only.
# Test/consumer-facing API false positive (same mechanism as `law_share`).
blind_pairs = None
_ = blind_pairs  # unused function (backend/app/curated/probes/pairwise.py:102)

# `paper_summary` / `probe_debt` / `probe_scorecard` / `result_record` — the completeness
# service's public readings; `scripts/probes/grab_probe.py` and the DB tests call them from
# outside vulture's `backend/app` scan set. Script/test-facing API false positive.
paper_summary = None
_ = paper_summary  # unused function (backend/app/services/completeness.py:278)
probe_debt = None
_ = probe_debt  # unused function (backend/app/services/completeness.py:240)
probe_scorecard = None
_ = probe_scorecard  # unused function (backend/app/services/completeness.py:182)
result_record = None
_ = result_record  # unused function (backend/app/services/completeness.py:51)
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

# `use` / `READ_FIELDS` / `IGNORED_FIELDS` — test-facing API: `test_curated_budget.py` drives
# `budget.use` and `test_curated_walk_axis_repro.py` reads paper_shape's field lists; vulture
# scans `backend/app` only, so these have no caller in its scan set.
use = None
_ = use  # unused function (backend/app/curated/flow/budget.py:77)
READ_FIELDS = None
_ = READ_FIELDS  # unused variable (backend/app/curated/flow/paper_shape.py:25)
IGNORED_FIELDS = None
_ = IGNORED_FIELDS  # unused variable (backend/app/curated/flow/paper_shape.py:27)

# `unverified` — a PaywallCounts field serialised by the API, read by clients not this scan.
unverified = None
_ = unverified  # unused variable (backend/app/core/paywall.py:88)

# `content_height_px` — a beat frame field read by offer/book and the render tests.
content_height_px = None
_ = content_height_px  # unused variable (backend/app/curated/flow/beat/forms.py)

# `block_end` — a response-model field serialised dynamically, never read in code.
block_end = None
_ = block_end  # unused variable (backend/app/schemas/editions.py:97)

# `block_start` — a response-model field serialised dynamically, never read in code.
block_start = None
_ = block_start  # unused variable (backend/app/schemas/editions.py:96)

# `block_key` — a response-model field serialised dynamically, never read in code.
block_key = None
_ = block_key  # unused variable (backend/app/schemas/editions.py:89)

# `col_span` — a response-model field serialised dynamically, never read in code.
col_span = None
_ = col_span  # unused variable (backend/app/schemas/editions.py:87)

# `continued_from_page` — a response-model field serialised dynamically, never read in code.
continued_from_page = None
_ = continued_from_page  # unused variable (backend/app/schemas/editions.py:94)

# `continues_on_page` — a response-model field serialised dynamically, never read in code.
continues_on_page = None
_ = continues_on_page  # unused variable (backend/app/schemas/editions.py:93)

# `held_back` — a response-model field serialised dynamically, never read in code.
held_back = None
_ = held_back  # unused variable (backend/app/schemas/editions.py:152)

# `paid` — a response-model field serialised dynamically, never read in code.
paid = None
_ = paid  # unused variable (backend/app/schemas/editions.py:120)

# `needed_mb` — an Admission field read by tests and the worker log, outside this scan set.
needed_mb = None
_ = needed_mb  # unused variable (backend/app/services/picture_admission.py:30)

# `record_quality` — called by picture tests and owed loop via another module import; test API.
record_quality = None
_ = record_quality  # unused function (backend/app/services/picture_sizes.py:126)

# `count_owed` — called by test_picture_owed_states.py (test-facing API).
count_owed = None
_ = count_owed  # unused function (backend/app/services/picture_slice.py:206)

# body_text - a response-model field serialised dynamically.
body_text = None
_ = body_text  # unused variable (backend/app/api/v1/recipes.py:73)

# FREE - enum member carried in the @60 baseline at its pre-cutover path.
FREE = None
_ = FREE  # unused variable (backend/app/core/paywall.py:54)

# PREVIEW - enum member carried in the @60 baseline at its pre-cutover path.
PREVIEW = None
_ = PREVIEW  # unused variable (backend/app/core/paywall.py:63)

# lazy flow subpackages resolve their modules through module `__getattr__` (PEP 562); vulture
# does not follow dynamic attribute names.
__getattr__ = None
_ = __getattr__  # why: flow subpackages resolve modules lazily · backend/app/curated/flow
