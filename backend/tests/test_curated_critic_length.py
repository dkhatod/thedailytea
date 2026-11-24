"""The critic measures emitted text, not the editor's estimate of its contents."""

from tests.test_curated_critic_fixture import LEFT, TOP, page, text, world_of


def test_length_checks_printed_words_against_sitting() -> None:
    small = text(LEFT, TOP, words='word ' * 100)
    huge = text(LEFT, TOP, words='word ' * 100000)
    assert world_of([page(1, [small])]).codes('length') == []
    assert world_of([page(1, [huge])]).codes('length') == ['length.over_sitting']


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
