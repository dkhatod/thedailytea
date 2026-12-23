"""The backend error kernel."""

from __future__ import annotations

from .fields import (
    MAX_FIELD_ERRORS,
    encode_pointer,
    normalize_app_errors,
    normalize_validation_errors,
)
from .handlers import install_error_handlers
from .registry import REGISTRY
from .request_ids import ensure_request_id, request_id_var
from .spec import Category, ErrorRegistry, ErrorSpec, status_title
from .wire import PROBLEM_JSON, problem

__all__ = [
    "MAX_FIELD_ERRORS",
    "PROBLEM_JSON",
    "REGISTRY",
    "Category",
    "ErrorRegistry",
    "ErrorSpec",
    "encode_pointer",
    "ensure_request_id",
    "install_error_handlers",
    "normalize_app_errors",
    "normalize_validation_errors",
    "problem",
    "request_id_var",
    "status_title",
]
