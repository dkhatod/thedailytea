"""Inline code stays inside prose; preformatted code is its own block."""

from thedailytea_sdk.blocks import html_to_blocks


def test_inline_code_does_not_split_paragraph_or_pre() -> None:
    assert html_to_blocks(
        "<p>The hook <code>fetch</code> runs.</p><pre><code>one\ntwo</code></pre>"
    ) == [
        {"kind": "paragraph", "text": "The hook fetch runs."},
        {"kind": "code", "text": "one\ntwo"},
    ]
