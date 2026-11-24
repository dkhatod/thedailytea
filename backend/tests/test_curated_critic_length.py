"""The critic measures emitted text, not the editor's estimate of its contents."""

from tests.test_curated_critic_fixture import LEFT, TOP, editorial_of, page, text, world_of


def test_length_checks_printed_words_against_sitting() -> None:
    """A' (24 Nov): only item-owned words can spend the sitting; furniture cannot."""
    small = text(LEFT, TOP, words='word ' * 100, item_id='i1')
    huge = text(LEFT, TOP, words='word ' * 100000, item_id='i1')
    assert world_of([page(1, [small])]).codes('length') == []
    assert world_of([page(1, [huge])]).codes('length') == ['length.over_sitting']
    assert world_of([page(1, [huge.model_copy(update={'item_id': None})])]).codes('length') == []


def test_furniture_words_do_not_make_a_rundown_over_the_sitting() -> None:
    """A' (24 Nov): the critic counts the ledger's item words, not every printed glyph.

    The nopictures desk states a quarter minute and prints 58 words of its one real
    row. A cover teaser and a contents line add 64 words of furniture/index text;
    in the old rule those 122 words tripped `length.over_sitting` even though the
    reader's sitting bought only the 58. This is the red test for that cause.
    """
    from app.curated.contracts.editorial import Extent

    editorial = editorial_of().model_copy(
        update={"extent": Extent(read=0.25, watch=0, listen=0)}
    )
    row = text(LEFT, TOP, words='word ' * 58, item_id='i1', group_id='notice:i1')
    teaser = text(LEFT, TOP + 100, words='word ' * 16, item_id='i1', group_id='cover:rundown')
    furniture = text(LEFT, TOP + 200, words='word ' * 48, group_id='contents:list')
    world = world_of([page(1, [row, teaser, furniture])], editorial=editorial)
    assert world.codes('length') == []


def test_the_back_and_the_colophon_are_not_priced_into_the_sitting() -> None:
    """Decision 43 and ADR-0088 am.10 §2: the sitting buys the front, not the back.

    More's rows and the paper's own record are not the reader's minutes, so their words
    cannot make an edition over the sitting it states.
    """
    huge = text(LEFT, TOP, words='word ' * 100000)
    front = page(1, [text(LEFT, TOP, words='word ' * 100)])
    for role, section in (("body", "more"), ("colophon", "colophon")):
        behind = page(2, [huge], role=role, section=section)
        assert world_of([front, behind]).codes('length') == [], section


def test_picture_must_not_sit_left_of_its_title() -> None:
    from tests.test_curated_critic_fixture import picture

    title = text(LEFT + 150, TOP, w=100, role='title', item_id='a1', group_id='notice:a1')
    image = picture(LEFT, TOP, 100, 100).model_copy(
        update={'item_id': 'a1', 'group_id': 'notice:a1'}
    )
    assert world_of([page(1, [image, title])]).codes('title') == ['title.picture_left']
    right = image.model_copy(update={'x_px': LEFT + 300})
    assert world_of([page(1, [title, right])]).codes('title') == []
    above = image.model_copy(update={'y_px': TOP - 101})
    assert world_of([page(1, [above, title])]).codes('title') == []
