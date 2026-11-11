"""Characterize relationship evidence retained by the shared feed parser."""

from app.plugins.feedparse import parse_feed


def test_shared_feed_parser_drops_embedded_video_and_link_targets() -> None:
    feed = b"""<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
      <channel><title>Example</title><item>
        <guid>post-1</guid><link>https://example.test/post</link><title>Flooding</title>
        <content:encoded><![CDATA[
          <p>Before the river rises <a href="https://www.youtube.com/watch?v=abc123"
          >watch the report</a>.</p>
          <iframe src="https://www.youtube.com/embed/abc123"></iframe>
          <p>Afterwards we inspect the levee.</p>
        ]]></content:encoded>
      </item></channel>
    </rss>"""
    result = parse_feed(feed, full_text=True)
    assert isinstance(result, list) and len(result) == 1
    item = result[0]
    assert item["type"] == "article"
    assert item["url"] == "https://example.test/post"
    payload = item["payload"]
    assert payload["body"] == [
        {"kind": "paragraph", "text": "Before the river rises watch the report."},
        {"kind": "paragraph", "text": "Afterwards we inspect the levee."},
    ]
    assert "youtube.com" not in repr(payload)
