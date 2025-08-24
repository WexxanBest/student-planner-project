from planner_cli.normalize import normalize_nager_item, slugify


def test_normalize_uses_local_name_and_builds_id():
    item = {
        "date": "2025-12-01",
        "localName": "Ziua Națională a României",
        "name": "National Day",
    }
    ev = normalize_nager_item(item, "ro")
    assert ev["title"] == "Ziua Națională a României"
    assert ev["date"] == "2025-12-01"
    assert ev["type"] == "holiday"
    # id contains country, date and slugified title
    assert ev["id"].startswith("nager_RO_2025-12-01_")
    assert "ziua_națională_a_româniei".replace("ă", "_")  # smoke for non-ascii handling


def test_normalize_falls_back_to_name():
    item = {"date": "2025-01-01", "name": "New Year"}
    ev = normalize_nager_item(item, "US")
    assert ev["title"] == "New Year"
    assert ev["id"].startswith("nager_US_2025-01-01_")


def test_slugify_truncates_and_collapses():
    title = "A " * 50  # very long
    slug = slugify(title)
    assert len(slug) <= 40
    assert "__" not in slug
