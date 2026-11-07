"""Composition failures that callers can report without exposing content."""

from app.core.errors import AppError


class EditionPageLimitError(AppError):
    """The complete edition exceeds the internal page limit."""

    code = "edition_page_limit"
    http_status = 422

    def __init__(self) -> None:
        super().__init__(
            "This paper exceeds the page limit. Reduce the number of stories and try again."
        )
