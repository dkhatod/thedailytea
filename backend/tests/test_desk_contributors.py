"""A section's recent sources come from final marks, not editorial intentions."""

from app.services.desk_contributors import placed_items


def test_placed_items_use_actual_desk_and_shared_page_groups() -> None:
    plans = [
        {
            "pages": [
                {
                    "desk": "listening",
                    "primitives": [
                        {"item_id": "one"},
                        {"item_id": "one"},
                        {"item_id": "other", "group_id": "desk:news:card"},
                    ],
                },
                {
                    "desk": "",
                    "primitives": [
                        {"item_id": "two", "group_id": "rundown:desk:news:row"},
                        {"item_id": "three", "group_id": "desk:listening:card"},
                        {"item_id": "unattributed"},
                    ],
                },
                {"desk": "more", "primitives": [{"item_id": "moved"}]},
            ]
        },
        {"pages": [{"desk": "listening", "primitives": [{"item_id": "four"}]}]},
    ]
    assert placed_items(plans) == {
        "listening": {"one", "three", "four"},
        "news": {"two", "other"},
        "more": {"moved"},
    }
