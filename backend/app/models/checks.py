from __future__ import annotations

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

JOB_ERROR_SHAPE_CHECK = (
    "error IS NULL OR (jsonb_typeof(error) = 'object' AND error ? 'code' "
    "AND error ? 'category' AND error ? 'retryable')"
)
