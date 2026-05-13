import json
from pathlib import Path

from rss_to_email.seen_items_store import load_seen_ids, save_seen_ids


def test_load_seen_ids_missing_file_returns_empty_set(tmp_path: Path) -> None:
    assert load_seen_ids(tmp_path / "missing.json") == set()


def test_save_and_load_seen_ids(tmp_path: Path) -> None:
    state_path = tmp_path / "state" / "feed-cache.json"

    save_seen_ids({"b", "a"}, state_path)

    assert load_seen_ids(state_path) == {"a", "b"}
    data = json.loads(state_path.read_text())
    assert data["seen_ids"] == ["a", "b"]
