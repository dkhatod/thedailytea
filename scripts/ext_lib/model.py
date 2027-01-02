"""Finding codes, messages and errors for the source-plugin extension check."""

from __future__ import annotations

from dataclasses import dataclass

FIXES: dict[str, str] = {
    "missing_manifest": (
        "add plugin.toml to the folder; copy scripts/ext_recipe/source/plugin.toml.tmpl"
    ),
    "missing_recipe": "restore scripts/ext_recipe/source from version control",
    "id_dir_mismatch": (
        "rename the folder to the manifest id, or set id in plugin.toml to the folder name"
    ),
    "missing_module": (
        "create <id>/__init__.py exporting async def fetch(ctx, config); "
        "see scripts/ext_recipe/source/fetch.py.tmpl"
    ),
    "bad_module": "fix the Python syntax in the plugin module file",
    "missing_fetch": "export a top-level async def fetch(ctx, config) from <id>/__init__.py",
    "bad_fetch_signature": (
        "make fetch callable with two positional arguments, async def fetch(ctx, config), "
        "with no other required parameters"
    ),
    "missing_search": (
        "export async def search(ctx, query) in <id>/__init__.py or a relative sibling "
        "module when [capabilities.name_search] is set"
    ),
    "bad_search_signature": (
        "make search callable with two positional arguments, async def search(ctx, query), "
        "with no other required parameters"
    ),
    "forbidden_import": (
        "import only the plugin SDK (thedailytea_sdk.sdk, thedailytea_sdk.feedparse, "
        "thedailytea_sdk.feedpages, thedailytea_sdk.fullstory, thedailytea_sdk.recipe), "
        "relative sibling modules and the standard library; drop other app modules and DB drivers"
    ),
    "direct_http": (
        "use ctx.http for network requests (for example await ctx.http.get(url)), remove direct "
        "HTTP client calls or construction; exception-only references such as httpx.HTTPError "
        "are fine"
    ),
    "missing_readme": (
        "add README.md whose first # heading is the plugin name; "
        "copy scripts/ext_recipe/source/README.md.tmpl"
    ),
    "readme_name_drift": (
        "set README.md's first heading to the manifest name, or update name in plugin.toml"
    ),
    "example_drift": (
        "delete backend/tests/fixtures/plugins/recipe_demo and run "
        'make ext ARGS="new source recipe_demo --dir backend/tests/fixtures/plugins" '
        "(the render comes from scripts/ext_recipe/source); never hand-edit the example"
    ),
    "docs_drift": (
        "restore the source plugin front door section in docs/extension-seams.md "
        "(recipe path, example path, commands and finding codes)"
    ),
    "manifest_unreadable": (
        "make plugin.toml valid TOML; copy scripts/ext_recipe/source/plugin.toml.tmpl"
    ),
    "manifest_missing_field": (
        "add the missing field to plugin.toml; required fields are id, name, version, sdk, produces"
    ),
    "manifest_unknown_field": (
        "remove the unknown field; allowed fields are id, name, version, sdk, produces, "
        "data_class, timeout_s, config, auth, capabilities, consume_follows, credit, "
        "facts, behaviours"
    ),
    "manifest_facts_contract_incompatible": (
        'set [facts] contract to "facts@1" (the installed facts contract version)'
    ),
    "manifest_unknown_fact_capability": (
        "use only ordered_rows, start_times, picture, prose in [facts] capabilities"
    ),
    "manifest_bad_facts": (
        'write [facts] as a table with contract = "facts@1" and a non-empty unique '
        "capabilities list"
    ),
    "manifest_unknown_behaviour": ("use only own_channel, group_rows in [behaviours] capabilities"),
    "manifest_bad_behaviours": (
        "write [behaviours] as a table with a unique capabilities list of closed names"
    ),
    "manifest_bad_id": (
        "set id to lowercase letters, digits and underscores starting with a letter, "
        'max 32 chars (e.g. "recipe_demo")'
    ),
    "manifest_bad_produces": (
        'set produces to a non-empty list of "type@version" entries (e.g. ["article@1"])'
    ),
    "manifest_bad_data_class": 'set data_class = "public" ("personal" is reserved)',
    "manifest_bad_sdk_range": 'set sdk = ">=1.0,<2.0" and timeout_s to a positive integer',
    "manifest_sdk_incompatible": (
        'widen sdk so it includes the installed SDK_VERSION (use ">=1.0,<2.0")'
    ),
    "manifest_bad_capabilities": (
        "fix [capabilities]: url_extract/preview flags are booleans, setup_input and "
        "name_search mode/requires must use the documented values"
    ),
    "manifest_missing_identity": (
        'add a [config] schema with one top-level "readOnly": true property listed in required '
        "(or given a default); identity is read-only config fields"
    ),
    "manifest_bad_config_schema": (
        "fix config.schema.json to a valid Draft 2020-12 object schema with string secret fields; "
        'a "readOnly" identity field must not be secret and must be required or have a default'
    ),
    "manifest_bad_auth": ("set auth.provider to a supported provider, or remove the [auth] table"),
    "manifest_bad_consume_follows": ("set consume_follows to true or false, or remove it"),
    "manifest_bad_credit": (
        'set [credit] to a table with non-empty single-line "text" and an optional absolute '
        'http(s) "url", or remove the table for default-off credit metadata'
    ),
    "bad_kind": (
        'only "source" has a checked recipe; add a second real seam before extending kinds'
    ),
    "bad_id": (
        "use lowercase letters, digits and underscores starting with a letter, max 32 chars"
    ),
    "bad_name": (
        "use a printable single-line name under 80 characters without quotes or backslashes"
    ),
    "missing_destination": (
        "pass --dir <plugins-dir> (the folder PLUGINS_DIR points at, "
        "or plugins/ for a first-party plugin)"
    ),
    "target_exists": (
        "choose a new id or remove the existing target folder first; scaffolding never overwrites"
    ),
    "bad_destination": (
        "pass a plugins folder (plugins/ for a first-party plugin, or the folder PLUGINS_DIR "
        "points at outside the repository); the repository root itself is never scaffolded into"
    ),
    "not_measured": (
        "pass a plugin folder that exists, or omit the path to check the whole repository"
    ),
}


@dataclass(frozen=True)
class Finding:
    code: str
    path: str
    message: str
    fix: str

    def render(self) -> str:
        return f"{self.path}: {self.code}: {self.message}\n  fix: {self.fix}"


class ExtError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def finding(code: str, path: str, message: str, fix: str | None = None) -> Finding:
    return Finding(code, path, message, fix or FIXES[code])
