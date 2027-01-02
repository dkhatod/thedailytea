"""The feed's own picture elements: the copy a source states before any page fetch.

A feed entry frequently names its picture in an element the body HTML never contains — The
Guardian's `<media:content>` beside `<media:credit>`, the BBC's `<media:thumbnail>`, a podcast's
`<enclosure type="image/jpeg">`, Apple's `<itunes:image>`. Reading only the body stored 32 of the
demo paper's 175 items with no picture at all while the feed carried one (measured 2026-12-02:
25 of 45 Guardian entries, 7 of 37 BBC/NPR).

The policy is one ordered list, and the choice states its reason (`{kind, code, params}`) so a
colophon can say where a picture came from:

1. the body's own picture, which is the article (unchanged behaviour, and no reason is added);
2. `<media:content>` — the publisher's own picture, the widest of them when it states sizes;
3. `<media:thumbnail>`;
4. `<enclosure type="image/*">`;
5. `<itunes:image href>`.

`include_images: false` states no picture from either place: a reader who asked for no pictures
asked for none.
"""

from __future__ import annotations

import pytest

from thedailytea_sdk.feedparse import parse_feed

MEDIA = "http://search.yahoo.com/mrss/"
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"

GUARDIAN = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:dc="http://purl.org/dc/elements/1.1/"
     xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:media="{MEDIA}" version="2.0">
  <channel>
    <title>The Guardian</title>
    <item>
      <title>Flock lays off hundreds</title>
      <link>https://www.theguardian.com/technology/2026/dec/02/flock</link>
      <guid>flock</guid>
      <pubDate>Wed, 02 Dec 2026 12:00:00 GMT</pubDate>
      <description><![CDATA[<p>The summary.</p>]]></description>
      <media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>
      <media:credit>Photograph: Alamy</media:credit>
    </item>
  </channel>
</rss>
"""


def only_item(document: str, **kwargs: object) -> dict[str, object]:
    result = parse_feed(document.encode(), **kwargs)  # type: ignore[arg-type]
    assert isinstance(result, list), result
    assert len(result) == 1
    item = result[0]
    assert isinstance(item, dict), item
    payload = item["payload"]
    assert isinstance(payload, dict), payload
    return payload


def image_of(payload: dict[str, object]) -> dict[str, object]:
    """The card the payload states, named once so a test reads as prose."""
    image = payload["image"]
    assert isinstance(image, dict), image
    return image


def reason_of(payload: dict[str, object]) -> dict[str, object]:
    reason = image_of(payload)["reason"]
    assert isinstance(reason, dict), reason
    return reason


def test_a_media_content_picture_is_the_items_picture() -> None:
    """The Guardian's shape: the picture is in the feed and nowhere in the body."""
    payload = only_item(GUARDIAN, full_text=False, stories=True)
    image = image_of(payload)
    assert image["url"] == "https://i.guim.co.uk/img/media/flock/1000.jpg"
    assert image["reason"] == {
        "kind": "picture",
        "code": "picture.from_feed",
        "params": {"element": "media:content"},
    }


def test_the_widest_of_several_media_content_forms_is_used() -> None:
    entry = GUARDIAN.replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>',
        '<media:content url="https://img.test/small.jpg" width="300"/>'
        '<media:content url="https://img.test/large.jpg" width="2000"/>',
    )
    image = image_of(only_item(entry, full_text=False, stories=True))
    assert image["url"] == "https://img.test/large.jpg"


def test_a_media_thumbnail_is_used_when_no_content_is_stated() -> None:
    entry = GUARDIAN.replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>',
        '<media:thumbnail url="https://img.test/thumb.jpg"/>',
    )
    payload = only_item(entry, full_text=False, stories=True)
    assert image_of(payload)["url"] == "https://img.test/thumb.jpg"
    assert reason_of(payload)["params"] == {"element": "media:thumbnail"}


def test_an_image_enclosure_is_used() -> None:
    entry = GUARDIAN.replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>',
        '<enclosure url="https://img.test/episode.jpg" type="image/jpeg" length="1234"/>',
    )
    payload = only_item(entry, full_text=False, stories=True)
    assert image_of(payload)["url"] == "https://img.test/episode.jpg"
    assert reason_of(payload)["params"] == {"element": "enclosure"}


def test_a_non_image_enclosure_is_not_a_picture() -> None:
    """A podcast's audio enclosure is a file, not a picture."""
    entry = GUARDIAN.replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>',
        '<enclosure url="https://audio.test/episode.mp3" type="audio/mpeg" length="1234"/>',
    )
    payload = only_item(entry, full_text=False, stories=True)
    assert "image" not in payload


def test_an_itunes_image_is_used() -> None:
    entry = GUARDIAN.replace(
        'xmlns:media="http://search.yahoo.com/mrss/"',
        f'xmlns:media="http://search.yahoo.com/mrss/" xmlns:itunes="{ITUNES}"',
    ).replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>',
        '<itunes:image href="https://img.test/show.jpg"/>',
    )
    payload = only_item(entry, full_text=False, stories=True)
    assert image_of(payload)["url"] == "https://img.test/show.jpg"
    assert reason_of(payload)["params"] == {"element": "itunes:image"}


def test_the_bodys_own_picture_beats_the_feeds() -> None:
    """The article's picture is the article; the feed's element fills only a silence."""
    entry = GUARDIAN.replace(
        "<description><![CDATA[<p>The summary.</p>]]></description>",
        "<description><![CDATA[<p>The summary.</p>]]></description>"
        "<content:encoded><![CDATA[<p>Body.</p>"
        '<p><img src="https://img.test/in-the-article.jpg" alt="the article\'s own"/></p>]]>'
        "</content:encoded>",
    )
    payload = only_item(entry)
    assert image_of(payload)["url"] == "https://img.test/in-the-article.jpg"
    assert "reason" not in image_of(payload), "the body's picture needs no explanation"


def test_no_picture_anywhere_states_no_picture() -> None:
    entry = GUARDIAN.replace(
        '<media:content url="https://i.guim.co.uk/img/media/flock/1000.jpg" width="1000"/>', ""
    )
    assert "image" not in only_item(entry, full_text=False, stories=True)


@pytest.mark.parametrize("element", ["media:content", "media:thumbnail"])
def test_no_pictures_requested_states_no_picture_from_the_feed(element: str) -> None:
    entry = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:media="{MEDIA}" version="2.0"><channel><title>t</title>
  <item><title>t</title><link>https://example.test/a</link><guid>a</guid>
    <description><![CDATA[<p>sum</p>]]></description>
    <{element} url="https://img.test/x.jpg" width="900"/>
  </item></channel></rss>"""
    assert "image" not in only_item(entry, full_text=False, stories=True, include_images=False)
