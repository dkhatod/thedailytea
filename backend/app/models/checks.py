from __future__ import annotations

from app.core.errors import JOB_ERROR_CATEGORIES

REASONS_SHAPE_CHECK = (
    "jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0 "
    "AND NOT jsonb_path_exists(reasons, "
    "'$[*] ? ( !exists(@.kind) || !exists(@.code) || !exists(@.params) "
    '|| @.kind.type() != "string" || @.code.type() != "string" )\')'
)

REASON_SHAPE_CHECK = (
    "jsonb_typeof(reason) = 'object' AND reason ? 'kind' AND reason ? 'code' "
    "AND reason ? 'params' AND jsonb_typeof(reason->'kind') = 'string' "
    "AND jsonb_typeof(reason->'code') = 'string'"
)

_CATEGORIES = ", ".join(f"'{category}'" for category in JOB_ERROR_CATEGORIES)

JOB_ERROR_SHAPE_CHECK = (
    "error IS NULL OR ("
    "jsonb_typeof(error) = 'object' AND error ? 'code' AND error ? 'category' "
    "AND error ? 'retryable' AND jsonb_typeof(error->'code') = 'string' "
    "AND btrim(error->>'code') <> '' AND jsonb_typeof(error->'category') = 'string' "
    f"AND error->>'category' IN ({_CATEGORIES}) "
    "AND jsonb_typeof(error->'retryable') = 'boolean' AND ("
    "NOT error ? 'reason' OR (jsonb_typeof(error->'reason') = 'object' "
    "AND error->'reason' ? 'kind' AND error->'reason' ? 'code' "
    "AND error->'reason' ? 'params' "
    "AND jsonb_typeof(error->'reason'->'kind') = 'string' "
    "AND jsonb_typeof(error->'reason'->'code') = 'string')))"
)
