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

# Framework-callback and schema-field false positives. FastAPI registers route handlers with
# `@router.get`; pydantic registers `@model_validator`/`@field_validator` methods and sets
# model fields through constructor keywords. Nothing in the module body spells a call or load.
get_edition_by_number = None
_ = get_edition_by_number  # unused function (backend/app/api/v1/edition_lookup.py:57)
_reject_typoed_env_vars = None
_ = _reject_typoed_env_vars  # unused method (backend/app/config_env.py:55)
_kinds_are_known = None
_ = _kinds_are_known  # unused method (backend/app/config_telemetry.py:58)
has_more = None
_ = has_more  # unused variable (backend/app/schemas/edition_lookup.py:17)

# Test- and probe-facing API. Vulture scans `backend/app` only; these are called by
# `backend/tests/test_plugin_rss_paging.py`, `backend/tests/test_grab_completeness_db.py`
# and `scripts/probes/grab_probe.py`. Import-boundary false positive, same mechanism as
# `law_share` above.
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
