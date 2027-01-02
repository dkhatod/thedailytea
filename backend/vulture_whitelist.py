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
post_paper_source = None
_ = post_paper_source  # why: FastAPI route handler decorator · vulture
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

_origin_states_its_provenance = None
_ = _origin_states_its_provenance  # why: pydantic model validator callback · vulture

# `law_share` / `unstated_air` — the air law's owner exposes them to the air tests
# (`backend/tests/page_air.py` re-exports both); vulture scans `backend/app` only, so a
# test-facing API has no caller in its scan set. Import-boundary false positive.
style_issues = None
_ = style_issues  # why: pack front door imports this entry · vulture
preview_facts = None
_ = preview_facts  # why: compose_ext preview front door imports this entry · vulture
law_share = None
_ = law_share  # unused function (backend/app/curated/flow/page_air.py:64)
unstated_air = None
_ = unstated_air  # unused function (backend/app/curated/flow/page_air.py:112)

# Framework callbacks: pydantic's `@model_validator(mode="after")` and `@field_validator`
# register these methods and call them on model construction/validation; nothing in the module
# body names them. Same mechanism as `_every_quote_stands_once`.
_columns_fill_the_content_width = None
_ = _columns_fill_the_content_width  # why: pydantic model validator · vulture
_reject_typoed_env_vars = None
_ = _reject_typoed_env_vars  # unused method (backend/app/config_env.py:55)
_api_host_is_a_bind_address = None
_ = _api_host_is_a_bind_address  # why: pydantic field validator decorator · vulture
_validate_policy = None
_ = _validate_policy  # why: pydantic model validator decorator · vulture
msg = None
_ = msg  # why: logging.LogRecord.msg is read by logging, not by a Python attribute load · vulture
_kinds_are_known = None
_ = _kinds_are_known  # unused method (backend/app/config_telemetry.py:58)
_local_filesystem_path = None
_ = _local_filesystem_path  # why: pydantic field validator decorator · vulture
_tool_name_not_blank = None
_ = _tool_name_not_blank  # why: pydantic field validator decorator · vulture
_credit_opt_out_is_acknowledged = None
_ = _credit_opt_out_is_acknowledged  # why: pydantic model validator callback · vulture
FOOTER = None
_ = FOOTER  # why: pydantic config enum member serialised from env · vulture
credit_placement = None
_ = credit_placement  # why: pydantic env config field read by tests and frontend env · vulture
data_dir = None
_ = data_dir  # why: config parity; derived_root reads TDT_DATA_DIR from process env · vulture
derived_picture_dir = None
_ = derived_picture_dir  # why: config parity; DERIVED_PICTURE_DIR read from env · vulture
db_backup_dir = None
_ = db_backup_dir  # why: settings field read by scripts/db_backup.py · vulture
db_backup_enabled = None
_ = db_backup_enabled  # why: settings field read by scripts/db_backup.py · vulture
db_backup_pg_dump = None
_ = db_backup_pg_dump  # why: settings field read by scripts/db_backup.py · vulture
db_backup_pg_restore = None
_ = db_backup_pg_restore  # why: settings field read by scripts/db_backup.py · vulture
db_backup_retention_days = None
_ = db_backup_retention_days  # why: settings field read by scripts/db_backup.py · vulture
db_erasure_tombstone_file = None
_ = db_erasure_tombstone_file  # why: settings field read by scripts/backup/erase.py · vulture
reconcile_tombstones = None
_ = reconcile_tombstones  # why: erase API read by scripts/backup/erase.py · vulture
tombstoned_row_counts = None
_ = tombstoned_row_counts  # why: erase guard read by scripts/backup/erase.py · vulture
tombstoned_user_ids = None
_ = tombstoned_user_ids  # why: tombstone reader used by scripts/backup/erase.py · vulture
db_backup_verify_after_dump = None
_ = db_backup_verify_after_dump  # why: settings field read by scripts/db_backup.py · vulture
preflight_reset_target = None
_ = preflight_reset_target  # why: guard API read by scripts/db_backup.py · vulture
require_backup_target = None
_ = require_backup_target  # why: guard API read by scripts/db_backup.py · vulture
require_restore_scratch_target = None
_ = require_restore_scratch_target  # why: guard API read by scripts/db_backup.py · vulture
validate_reset_target = None
_ = validate_reset_target  # why: guard API read by scripts/db_backup.py · vulture
to_manifest = None
_ = to_manifest  # why: manifest writer read by scripts/db_backup.py · vulture
from_manifest = None
_ = from_manifest  # why: manifest reader read by scripts/db_backup.py · vulture
other_sessions = None
_ = other_sessions  # why: preflight field read by scripts/db_backup.py · vulture
table_count = None
_ = table_count  # why: preflight field read by scripts/db_backup.py · vulture
_measure_opens_upward = None
_ = _measure_opens_upward  # unused method (backend/app/curated/contracts/tokens_space.py:46)
_the_hierarchy_is_a_hierarchy = None
_ = _the_hierarchy_is_a_hierarchy  # unused method (contracts/tokens_space.py:22)
_placeholder_is_a_picture_plate = None
_ = _placeholder_is_a_picture_plate  # why: pydantic model validator · vulture

# `get_edition_by_number` — FastAPI's `@router.get` registers the handler on the edition
# lookup router (included from `editions.py`); CPython never names the function again.
# Framework-route false positive (same mechanism as `signum`).
get_edition_by_number = None
_ = get_edition_by_number  # unused function (backend/app/api/v1/edition_lookup.py:57)

# why: FastAPI route handlers are registered by decorator · vulture
get_home = None
_ = get_home  # why: FastAPI route handler · vulture
get_onboarding_catalog = None
_ = get_onboarding_catalog  # why: FastAPI route handler · vulture
post_paper = None
_ = post_paper  # why: FastAPI route handler · vulture
list_user_papers = None
_ = list_user_papers  # why: FastAPI route handler · vulture
get_default_paper = None
_ = get_default_paper  # why: FastAPI route handler · vulture
get_owned_paper = None
_ = get_owned_paper  # why: FastAPI route handler · vulture
put_source_tags = None
_ = put_source_tags  # why: FastAPI route handler · vulture
put_tags_bulk = None
_ = put_tags_bulk  # why: FastAPI route handler · vulture
# why: pydantic validators and serialized fields are scan-set invisible · vulture
reject_null = None
_ = reject_null  # why: pydantic model validator · vulture
name_cannot_be_blank = None
_ = name_cannot_be_blank  # why: pydantic field validator · vulture
avatar_url = None
_ = avatar_url  # why: pydantic response field · vulture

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
_ = blind_pairs  # unused function (backend/app/curated/dev/pairwise.py:102)

get_edition_why = None
_ = get_edition_why  # why: FastAPI route handler · vulture

_forms_are_not_empty = None
_ = _forms_are_not_empty  # why: pydantic model validator · vulture
read_section_pack = None
_ = read_section_pack  # why: section pack reader called by scripts/compose_ext*.py · vulture
words_basis = None
_ = words_basis  # why: pydantic response field · vulture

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

# why: `unverified` is a serialised PaywallCounts field read by clients, not this scan · vulture
# why: vulture cannot see client-side reads, so this scan-set hit is a false positive · vulture
unverified = None
_ = unverified  # unused variable (backend/app/core/paywall.py:88)

# why: `content_height_px` is a beat-frame field read by offer/book and the render tests · vulture
# why: the scan-set has no caller for a render-test read, so this flag is a false positive · vulture
content_height_px = None
_ = content_height_px  # unused variable (backend/app/curated/flow/beat/forms.py)

# why: `block_end` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
block_end = None
_ = block_end  # unused variable (backend/app/schemas/editions.py:97)

# why: `block_start` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
block_start = None
_ = block_start  # unused variable (backend/app/schemas/editions.py:96)

# why: `block_key` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
block_key = None
_ = block_key  # unused variable (backend/app/schemas/editions.py:89)

# why: `col_span` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
col_span = None
_ = col_span  # unused variable (backend/app/schemas/editions.py:87)

# why: `continued_from_page` is a pydantic response field serialised dynamically, not read · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
continued_from_page = None
_ = continued_from_page  # unused variable (backend/app/schemas/editions.py:94)

# why: `continues_on_page` is a pydantic response field serialised dynamically, not read · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
continues_on_page = None
_ = continues_on_page  # unused variable (backend/app/schemas/editions.py:93)

# why: `held_back` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
held_back = None
_ = held_back  # unused variable (backend/app/schemas/editions.py:152)

# why: `paid` is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
paid = None
_ = paid  # unused variable (backend/app/schemas/editions.py:120)

# why: `migration_head` is a pydantic response field serialised dynamically, not read · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
migration_head = None
_ = migration_head  # why: pydantic response field serialised dynamically, not read · vulture

# why: `needed_mb` is an Admission dataclass field read by tests and the worker log · vulture
# why: the scan-set has no caller outside it, so this flag is a false positive · vulture
needed_mb = None
_ = needed_mb  # unused variable (backend/app/services/picture_admission.py:30)

# why: `record_quality` is called by picture tests and the owed loop in another module · vulture
# why: the scan-set cannot see this test-facing API, so the flag is a false positive · vulture
record_quality = None
_ = record_quality  # unused function (backend/app/services/picture_sizes.py:126)

# why: `count_owed` is called by backend/tests/test_picture_owed_states.py tests · vulture
# why: the scan-set cannot see this test-facing API, so the flag is a false positive · vulture
count_owed = None
_ = count_owed  # unused function (backend/app/services/picture_slice.py:206)

# why: body_text is a pydantic response field serialised dynamically, not read in code · vulture
# why: the scan-set cannot see the serialiser, so this flag is a false positive · vulture
body_text = None
_ = body_text  # unused variable (backend/app/api/v1/recipes.py:73)

# why: FREE enum member carried in the @60 baseline at old path composition/paywall.py · vulture
# why: the scan-set cannot see the enum member use, so this flag is a false positive · vulture
FREE = None
_ = FREE  # unused variable (backend/app/core/paywall.py:54)

# why: PREVIEW enum member carried in the @60 baseline at old path composition/paywall.py · vulture
# why: the scan-set cannot see the enum member use, so this flag is a false positive · vulture
PREVIEW = None
_ = PREVIEW  # unused variable (backend/app/core/paywall.py:63)

# why: lazy flow subpackages resolve modules through __getattr__ · backend/app/curated/flow
__getattr__ = None
_ = __getattr__  # why: lazy flow subpackages resolve modules · backend/app/curated/flow

# why: plan_index_rows is a pydantic response field serialised dynamically · vulture
# why: composer_record.plan_index_rows is the compact-detail test parity helper · vulture
plan_index_rows = None
_ = plan_index_rows  # why: schema serialiser + test parity are scan-set invisible · vulture

# why: test-only contracts are outside vulture's scan set · backend/tests
APPEND_GUARD_TABLES = None
_ = APPEND_GUARD_TABLES
POINTER_UPDATE_EXCEPTIONS = None
_ = POINTER_UPDATE_EXCEPTIONS
SET_UPDATED_AT_TABLES = None
_ = SET_UPDATED_AT_TABLES
append_guard_trigger_name = None
_ = append_guard_trigger_name
set_updated_at_trigger_name = None
_ = set_updated_at_trigger_name
erase_account = None
_ = erase_account
erase_disclosure = None
_ = erase_disclosure
ERASE_ORDER = None
_ = ERASE_ORDER
BACKUP_EXPIRY_DISCLOSURE = None
_ = BACKUP_EXPIRY_DISCLOSURE
export_account = None
_ = export_account
OMITTED_SECRET_FIELDS = None
_ = OMITTED_SECRET_FIELDS
CURRENT_VERSION = None
_ = CURRENT_VERSION

# why: exception handlers and request-id middleware are registered by FastAPI · backend error kernel
# why: decorators register them, never Python code naming them · backend error kernel
_app_error = None
_ = _app_error
_validation_error = None
_ = _validation_error
_http_error = None
_ = _http_error
_unexpected = None
_ = _unexpected
request_id_middleware = None
_ = request_id_middleware

get_edition_verify = None
_ = get_edition_verify  # why: FastAPI route handler · exact-frozen-manifest
get_edition_provenance = None
_ = get_edition_provenance  # why: FastAPI route handler · exact-frozen-manifest
item_version = None
_ = item_version  # why: pydantic response field · exact-frozen-manifest
manifest_digest = None
_ = manifest_digest  # why: pydantic response field · exact-frozen-manifest
source_run = None
_ = source_run  # why: pydantic response field · exact-frozen-manifest
verified = None
_ = verified  # why: pydantic response field · exact-frozen-manifest
wasAttributedTo = None
_ = wasAttributedTo  # why: pydantic response field · exact-frozen-manifest
wasGeneratedBy = None
_ = wasGeneratedBy  # why: pydantic response field · exact-frozen-manifest


get_extensions = None
_ = get_extensions  # why: FastAPI route handler · extensions-catalog
compatibility = None
_ = compatibility  # why: pydantic response field · extensions-catalog
license = None
_ = license  # why: pydantic response field · extensions-catalog
used_by = None
_ = used_by  # why: pydantic response field · extensions-catalog
toggle_capability = None
_ = toggle_capability  # why: test-facing catalog operation · extensions-catalog
_network_backend = None
# why: httpcore pool reads the backend set on the httpx transport · ssrf-pinning
_ = _network_backend
_inside_the_pack = None
_ = _inside_the_pack
docs = None
_ = docs
licences = None
_ = licences
provides = None
_ = provides
pack_paths = None
_ = pack_paths
pack_style = None
_ = pack_style

# why: measured-store byte totals read by memo tests and the profile probe · vulture
render_bytes = None
_ = render_bytes
band_bytes = None
_ = band_bytes
compose_bytes = None
_ = compose_bytes

# why: retention policy constants are test-facing outside the scan set · vulture
# why: dataclass fields are test-facing outside the scan set · vulture
DEFAULT_RETENTION_MODE = None
_ = DEFAULT_RETENTION_MODE
RETENTION_CLASSES = None
_ = RETENTION_CLASSES
RETENTION_HORIZON_YEARS = None
_ = RETENTION_HORIZON_YEARS
RETENTION_MODES = None
_ = RETENTION_MODES
RETENTION_ROOTS = None
_ = RETENTION_ROOTS
VERSION_PINS = None
_ = VERSION_PINS
WORKING_MATERIAL = None
_ = WORKING_MATERIAL
version_eligible_for_cleanup = None
_ = version_eligible_for_cleanup
aggressive_pruning = None
_ = aggressive_pruning
compose_race_retry = None
_ = compose_race_retry
compression_and_dedupe = None
_ = compression_and_dedupe
document_column = None
_ = document_column
eligible_when = None
_ = eligible_when
latest_revision_protected = None
_ = latest_revision_protected
permanent = None
_ = permanent
prune_last_version_as_whole_item = None
_ = prune_last_version_as_whole_item
smart_clean = None
_ = smart_clean
get_edition_bundle = None
_ = get_edition_bundle  # why: FastAPI route decorator · vulture
get_edition_epub = None
_ = get_edition_epub  # why: FastAPI route decorator · vulture

# why: linear_edition_html is the pure exporter API called from tests · accessible-twin
linear_edition_html = None
_ = linear_edition_html  # why: test-facing API is unscanned · accessible-twin

get_job = None
_ = get_job  # why: FastAPI route handler · jobs
list_failed_paper_jobs = None
_ = list_failed_paper_jobs  # why: FastAPI route handler · jobs
cancel_job = None
_ = cancel_job  # why: FastAPI route handler · jobs

# why: pydantic model serializer and typed Job.error wire fields · vulture
_omit_absent_reason = None
_ = _omit_absent_reason  # why: pydantic model serializer · vulture
retryable = None
_ = retryable  # why: JobError typed/model field serialized by API · vulture

_title_is_words = None
_ = _title_is_words  # why: pydantic model validator · vulture
tail_w_px = None
_ = tail_w_px  # why: plan field reserves the stated duration column · vulture

# why: FastAPI cut-out route handler is registered by decorator · vulture
get_cutout = None
_ = get_cutout  # why: FastAPI route handler · vulture

# why: pydantic plan fields serialized in picture_scale · vulture
enlarged_model = None
_ = enlarged_model  # why: pydantic plan field serialized by the reader · vulture
enlarged_sharpness = None
_ = enlarged_sharpness  # why: pydantic plan field serialized by the reader · vulture
enlarged_transform = None
_ = enlarged_transform  # why: pydantic plan field serialized by the reader · vulture

# why: FastAPI route handlers registered by decorator · music follows
save_follows = None
_ = save_follows
resolve_follows_import = None
_ = resolve_follows_import
commit_follows_import = None
_ = commit_follows_import

# why: pydantic validators and wire fields are scan-set invisible · music follows
strict_schema = None
_ = strict_schema
unique_mbids = None
_ = unique_mbids
clean_disambiguation = None
_ = clean_disambiguation
canonical_mbids = None
_ = canonical_mbids
write_token = None
_ = write_token

# why: FastAPI route handler registered by decorator · vulture
post_source_preview = None
_ = post_source_preview  # why: FastAPI route handler · vulture

# why: pydantic field validator registered by decorator · vulture
_clean_input = None
_ = _clean_input  # why: pydantic field validator · vulture

# why: HTMLParser callbacks invoked by stdlib parser · vulture
handle_starttag = None
_ = handle_starttag  # why: HTMLParser callback · vulture
handle_endtag = None
_ = handle_endtag  # why: HTMLParser callback · vulture
handle_data = None
_ = handle_data  # why: HTMLParser callback · vulture

# why: public SDK auth contract + manifest/catalog fields read via serialized JSON · vulture
AuthRequirement = None
_ = AuthRequirement  # why: public SDK auth descriptor · vulture
auth_label = None
_ = auth_label  # why: manifest field serialized to plugin catalog · vulture
auth_benefit = None
_ = auth_benefit  # why: manifest field serialized to plugin catalog · vulture
auth_help = None
_ = auth_help  # why: manifest field serialized to plugin catalog · vulture
config_keys = None
_ = config_keys  # why: catalog auth requirement field · vulture
auth_kind = None
_ = auth_kind  # why: catalog auth summary field · vulture
auth_requirements = None
_ = auth_requirements  # why: catalog auth requirements field · vulture

# why: public SDK search candidate contract used by plugin modules · vulture
SearchCandidate = None
_ = SearchCandidate  # why: public SDK TypedDict · vulture
flavor = None
_ = flavor  # why: fontTools TTFont attribute set for woff2 save · vulture
recalcTimestamp = None
_ = recalcTimestamp  # why: fontTools TTFont dynamic attribute read on save · vulture

get_paper_sections = None
_ = get_paper_sections  # why: FastAPI route handler · paper sections
put_paper_sections = None
_ = put_paper_sections  # why: FastAPI route handler · paper sections
post_routing_preview = None
_ = post_routing_preview  # why: FastAPI route handler · paper sections
_sections_form_one_level_tree = None
_ = _sections_form_one_level_tree  # why: pydantic model validator · vulture
_group_ids_are_distinct = None
_ = _group_ids_are_distinct  # why: pydantic model validator · vulture
_members_are_distinct = None
_ = _members_are_distinct  # why: pydantic model validator · vulture
_published_is_aware = None
_ = _published_is_aware  # why: pydantic field validator · vulture
_refs_match_code = None
_ = _refs_match_code  # why: pydantic model validator · vulture
to_section_input = None
_ = to_section_input  # why: shared section contract method used by routing consumers · vulture
from_section = None
_ = from_section  # why: serialized receipt field · paper sections

get_edition_picture = None
_ = get_edition_picture  # why: FastAPI edition picture route handler · vulture
_edition_identity_matches_its_state = None
_ = _edition_identity_matches_its_state  # why: pydantic model validator · vulture

post_discover = None
_ = post_discover  # why: FastAPI route handler · vulture
get_my_fetch_policy = None
_ = get_my_fetch_policy  # why: FastAPI route handler · vulture
put_my_fetch_policy = None
_ = put_my_fetch_policy  # why: FastAPI route handler · vulture
probed = None
_ = probed  # why: pydantic response field · vulture
robots_refused = None
_ = robots_refused  # why: pydantic response field · vulture

# why: schema16 pydantic validators and fields are scan-set invisible · vulture
_checks_are_ordered = None
_ = _checks_are_ordered  # why: pydantic validator callback · vulture
_kind_matches_body = None
_ = _kind_matches_body  # why: pydantic validator callback · vulture
_known_name = None
_ = _known_name  # why: pydantic validator callback · vulture
_known_stage = None
_ = _known_stage  # why: pydantic validator callback · vulture
_one_kind = None
_ = _one_kind  # why: pydantic validator callback · vulture
_params_are_scalar = None
_ = _params_are_scalar  # why: pydantic validator callback · vulture
_params_scalar = None
_ = _params_scalar  # why: pydantic validator callback · vulture
_stages_are_ordered = None
_ = _stages_are_ordered  # why: pydantic validator callback · vulture
_backings_are_stated = None
_ = _backings_are_stated  # why: pydantic validator callback · vulture
_frames_are_closed = None
_ = _frames_are_closed  # why: pydantic validator callback · vulture
_names_are_patterned = None
_ = _names_are_patterned  # why: pydantic validator callback · vulture
_quiet_plate_rotates = None
_ = _quiet_plate_rotates  # why: pydantic validator callback · vulture
_schema_is_current = None
_ = _schema_is_current  # why: pydantic validator callback · vulture
_seed_slots_are_closed = None
_ = _seed_slots_are_closed  # why: pydantic validator callback · vulture
_sheet_names = None
_ = _sheet_names  # why: pydantic validator callback · vulture
_slots_are_closed = None
_ = _slots_are_closed  # why: pydantic validator callback · vulture
_z_order_is_closed = None
_ = _z_order_is_closed  # why: pydantic validator callback · vulture
config_digest = None
_ = config_digest  # why: pydantic identity/presentation field · vulture
history_digest = None
_ = history_digest  # why: pydantic identity/presentation field · vulture
identity_version = None
_ = identity_version  # why: pydantic identity/presentation field · vulture
layout_ran = None
_ = layout_ran  # why: pydantic identity/presentation field · vulture
pool_digest = None
_ = pool_digest  # why: pydantic identity/presentation field · vulture
ranking_ran = None
_ = ranking_ran  # why: pydantic identity/presentation field · vulture
receipt_version = None
_ = receipt_version  # why: pydantic identity/presentation field · vulture
recipe_recorded = None
_ = recipe_recorded  # why: pydantic identity/presentation field · vulture
refused_digest = None
_ = refused_digest  # why: pydantic identity/presentation field · vulture
selection_ran = None
_ = selection_ran  # why: pydantic identity/presentation field · vulture
topic_style = None
_ = topic_style  # why: pydantic identity/presentation field · vulture
list_fallback = None
_ = list_fallback  # why: pydantic identity/presentation field · vulture
tail_gap_px = None
_ = tail_gap_px  # why: pydantic identity/presentation field · vulture
tie_policy = None
_ = tie_policy  # why: pydantic identity/presentation field · vulture
timeline_body = None
_ = timeline_body  # why: pydantic identity/presentation field · vulture
timeline_credits = None
_ = timeline_credits  # why: pydantic identity/presentation field · vulture
timeline_label = None
_ = timeline_label  # why: pydantic identity/presentation field · vulture
timeline_time = None
_ = timeline_time  # why: pydantic identity/presentation field · vulture
timeline_venue = None
_ = timeline_venue  # why: pydantic identity/presentation field · vulture

get_edition_replay = None
_ = get_edition_replay  # why: FastAPI route callback registered by decorator · vulture
_editorial_fields_are_whole = None
_ = _editorial_fields_are_whole  # why: pydantic model validator callback · vulture
_rendition_bindings_match_identity = None
_ = _rendition_bindings_match_identity  # why: pydantic model validator callback · vulture
recipe_version = None
_ = recipe_version  # why: pydantic ReplayRecipe field serialised in receipts · vulture
strategy = None
_ = strategy  # why: pydantic ReplayRecipe typed placeholder field · vulture
strategy_input_digest = None
_ = strategy_input_digest  # why: pydantic ReplayRecipe typed placeholder field · vulture
proposal = None
_ = proposal  # why: pydantic ReplayRecipe typed placeholder field · vulture
post_section_publish = None
_ = post_section_publish  # why: FastAPI route callback registered by decorator · vulture
_kind_fields_are_whole = None
_ = _kind_fields_are_whole  # why: pydantic model validator callback · vulture
_offers_are_distinct = None
_ = _offers_are_distinct  # why: pydantic model validator callback · vulture
_section_matches_identity = None
_ = _section_matches_identity  # why: pydantic model validator callback · vulture
group_rows = None
_ = group_rows  # why: pydantic ItemFacts contract field written from manifest behaviours · vulture

_roles_are_named_once = None
_ = _roles_are_named_once  # why: pydantic field validator callback · vulture
_frames_are_named = None
_ = _frames_are_named  # why: pydantic field validator callback · vulture
_seed_slots_name_each_slot_once = None
_ = _seed_slots_name_each_slot_once  # why: pydantic field validator callback · vulture
_sheet_slots_are_declared = None
_ = _sheet_slots_are_declared  # why: pydantic model validator callback · vulture
_slots_are_declared_once = None
_ = _slots_are_declared_once  # why: pydantic field validator callback · vulture
_slots_are_named = None
_ = _slots_are_named  # why: pydantic field validator callback · vulture
_z_order_names_each_slot_once = None
_ = _z_order_names_each_slot_once  # why: pydantic field validator callback · vulture
_presentation_sheet_frames_exist = None
_ = _presentation_sheet_frames_exist  # why: pydantic model validator callback · vulture
frame_box = None
_ = frame_box  # why: pydantic PagePlan/reader-schema field carried on the reader wire · vulture
style_id = None
_ = style_id  # why: pydantic PagePlan/reader-schema field carried on the reader wire · vulture
_the_family_names_the_glyph_set = None
_ = _the_family_names_the_glyph_set  # why: pydantic model validator callback · vulture
woff2_b64 = None
_ = woff2_b64  # why: pydantic NativeFace field carried in the plan · vulture
