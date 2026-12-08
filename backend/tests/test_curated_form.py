"""Form before importance: the demotion rules and the private labelled set.

A wrong demotion buries a real article, so the corpus test holds the 147 judged
articles to zero non-article predictions. The ten hard ids are qualitative
probes, not a scoring set; their answers are recorded in the private handoff.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest

from app.curated.contracts.facts import BodyBlock, Length
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.form import FormJudgement, judge_form

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "real"
RETOUCHED = ROOT / "harness-local" / "corpus" / "refetched"
LABELS = ROOT / "harness-local" / "corpus" / "labels" / "forms.jsonl"
DEALS_LEAD = "42388265-4003-4d95-a270-82e4724ebaec"
HARD_IDS = (
    "fe6938b6-82d7-4f37-a018-9b784f0be74c",
    "a3ed87c1-8ccf-4415-8a44-5b2346a8094c",
    "28e5d302-d07f-4e1f-b965-d50223ecf4c6",
    "d4b4005a-5163-4fbd-9e7d-a32bee704dde",
    DEALS_LEAD,
    "ccdd5a26-6296-406f-b3da-17991a7dcda4",
    "88c5b6b0-7699-4550-a8ea-a961ed203c0d",
    "e7c67699-1653-4de0-ba38-7b80cdcf073b",
    "a97d9674-11ef-4c17-a4d3-4d0cda9eaaab",
    "4ea19bdc-5ccd-42d5-b672-e1eb93c9c4ff",
)


def paragraph(text: str) -> BodyBlock:
    return BodyBlock(kind="paragraph", text=text, words=len(text.split()))


def blocks(*items: BodyBlock) -> list[BodyBlock]:
    return list(items)


def judgement(
    title: str,
    body: list[BodyBlock],
    *,
    deck: str | None = None,
    kind: str | None = None,
    platform: str | None = None,
    length: Length | None = None,
    url: str | None = None,
) -> FormJudgement:
    return judge_form(
        title=title,
        deck=deck,
        body=body,
        kind=kind,
        platform=platform,
        length=length,
        url=url,
    )


def deals_body() -> list[BodyBlock]:
    body = [BodyBlock(kind="heading", text="Deals", level=2)]
    for price in (19, 39, 59, 79):
        body.append(paragraph(f"Buy it now from Amazon for ${price}. Shop now."))
    return blocks(*body)


def test_a_deals_list_is_commerce_with_stated_evidence() -> None:
    result = judgement("Holiday deals under $80", deals_body(), deck="Shop the best gifts.")
    assert result.form == "commerce"
    assert result.basis == "body"
    codes = {signal.code for signal in result.evidence}
    assert {"price_density", "purchase_language", "deals_title"} <= codes
    assert all(isinstance(signal.params, dict) for signal in result.evidence)


def test_a_review_with_one_price_stays_an_article() -> None:
    text = "The phone is well made. " * 40 + "It costs $799 and the camera is good."
    result = judgement("The phone reviewed", blocks(paragraph(text)))
    assert result.form == "article"
    assert result.basis == "default"
    assert result.evidence == ()


def test_a_podcast_transcript_with_speaker_turns_is_a_transcript() -> None:
    body = blocks(
        paragraph("Listen on Apple Podcasts or wherever you get podcasts."),
        paragraph("Alex: What changed in the studio this year?"),
        paragraph("Sam: We replaced every microphone with a smaller one, and the sound improved."),
        paragraph("Alex: Did the audience notice?"),
        paragraph("Sam: Yes, they wrote to us the same week."),
    )
    result = judgement("Inside the studio", body, deck="A full episode of the show.")
    assert result.form == "transcript"
    assert result.basis == "body"
    assert {signal.code for signal in result.evidence} >= {"speaker_turns", "listen_cue"}


def test_a_written_news_interview_without_program_evidence_is_an_article() -> None:
    body = blocks(
        paragraph("Minister: The budget protects the scheme."),
        paragraph("Interviewer: Why did costs rise?"),
        paragraph("Minister: Wages and materials rose faster than we planned."),
        paragraph("Interviewer: Will the scheme continue?"),
        paragraph("Minister: Yes, after the next review."),
    )
    result = judgement(
        "The minister on the budget",
        body,
        deck="A written interview about spending.",
        url="https://news.example.test/interview",
    )
    assert result.form == "article"


def test_a_tutorial_with_a_small_code_example_stays_an_article() -> None:
    text = "This tutorial explains how the parser reads a line and stores its tokens. " * 12
    result = judgement(
        "How the parser works",
        blocks(
            paragraph(text),
            paragraph(text),
            BodyBlock(kind="code", text="tokens = line.split()"),
        ),
    )
    assert result.form == "article"


def test_a_code_dump_is_code_with_a_share_signal() -> None:
    body = blocks(
        paragraph("Run this script with Python."),
        *(BodyBlock(kind="code", text="def one(): return 1\n" * 8) for _ in range(4)),
    )
    result = judgement("A collection of scripts", body)
    assert result.form == "code"
    assert result.basis == "body"
    share = next(signal for signal in result.evidence if signal.code == "code_share")
    assert int(share.params["pct"]) >= 60


def test_media_kinds_are_source_facts() -> None:
    video = judgement("A clip", blocks(paragraph("A report.")), kind="video")
    audio = judgement("An episode", blocks(paragraph("A report.")), kind="podcast")
    assert (video.form, video.basis) == ("video", "source")
    assert (audio.form, audio.basis) == ("audio", "source")


def test_a_stated_listening_length_supports_a_transcript() -> None:
    body = blocks(
        paragraph("Host: What happened next?"),
        paragraph("Guest: The train arrived late, and the platform was full."),
        paragraph("Host: Then what?"),
        paragraph("Guest: We waited for the next one."),
    )
    result = judgement(
        "The railway episode",
        body,
        deck="A conversation about the railway.",
        length=Length(value=48, unit="listen", source="stated"),
    )
    assert result.form == "transcript"


def wilson(successes: int, total: int) -> tuple[float, float]:
    """The 95% Wilson interval, for reporting recall with small support."""
    if not total:
        return (float("nan"), float("nan"))
    z = 1.959963984540054
    p = successes / total
    den = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / den
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / den
    return (centre - half, centre + half)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_judged_corpus_keeps_every_article_and_beats_the_strawman() -> None:
    labels = [json.loads(line) for line in LABELS.read_text().splitlines() if line.strip()]
    judged = {
        str(row["item_id"]): str(row["form"]) for row in labels if not row.get("fixed_by_source")
    }
    assert len(judged) == 168
    assert Counter(judged.values())["article"] == 147

    versions: dict[str, tuple[int, StoredVersion]] = {}
    for folder in (CORPUS, RETOUCHED):
        for path in sorted(folder.glob("*.json")):
            for item in json.loads(path.read_text())["items"]:
                ident = str(item["item_id"])
                source = str(item.get("source") or "")
                published = item.get("published_at")
                version = StoredVersion(
                    item_id=ident,
                    version_id=str(item["version_id"]),
                    source_id=f"src-{source}",
                    plugin_id=str(item["plugin"]),
                    type=str(item.get("kind") or "article"),
                    payload=item.get("payload") or {},
                    title=item.get("title"),
                    url=item.get("url"),
                    published_at=datetime.fromisoformat(published) if published else None,
                    outlet=source or None,
                )
                size = len(json.dumps(item.get("payload") or {}))
                if ident not in versions or size > versions[ident][0]:
                    versions[ident] = (size, version)

    predicted: dict[str, str] = {}
    for ident in judged:
        assert ident in versions, f"the label names no stored item ({ident})"
        facts = build_facts(versions[ident][1])
        predicted[ident] = judge_form(
            title=facts.title,
            deck=facts.deck,
            body=facts.body,
            kind=facts.kind,
            platform=versions[ident][1].plugin_id,
            length=facts.length,
            url=facts.url,
        ).form

    demoted = [i for i, gold in judged.items() if gold == "article" and predicted[i] != "article"]
    assert not demoted, f"articles demoted: {demoted}"

    for form, strawman_p, strawman_r in (
        ("article", 0.884, 0.932),
        ("commerce", 0.0, 0.0),
        ("transcript", 0.2, 0.111),
    ):
        support = sum(gold == form for gold in judged.values())
        found = sum(predicted[i] == form for i, gold in judged.items() if gold == form)
        called = sum(p == form for p in predicted.values())
        precision = found / called if called else float("nan")
        recall = found / support if support else float("nan")
        interval = wilson(found, support)
        print(
            f"{form}: support={support} called={called} P={precision:.3f} "
            f"R={recall:.3f} Wilson95={interval[0]:.3f}..{interval[1]:.3f}"
        )
        assert precision >= strawman_p
        assert recall >= strawman_r

    assert predicted[DEALS_LEAD] == "commerce"
    assert all(ident in predicted for ident in HARD_IDS)
