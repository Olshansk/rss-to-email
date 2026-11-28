"""Git-backed state management."""

import json
from datetime import UTC, datetime
from pathlib import Path

STATE_PATH = Path("state/feed-cache.json")


def load_seen_ids(path: Path = STATE_PATH) -> set[str]:
    """Load seen item IDs from disk.

    Args:
        path: State file path.

    Returns:
        Set of seen item IDs.
    """
    if not path.exists():
        return set()
    with path.open() as f:
        data = json.load(f)
    return set(data.get("seen_ids", []))


def save_seen_ids(seen_ids: set[str], path: Path = STATE_PATH) -> None:
    """Persist seen item IDs to disk.

    Args:
        seen_ids: IDs to persist.
        path: State file path.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "last_updated": datetime.now(UTC).isoformat(),
        "seen_ids": sorted(seen_ids),
    }
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    temporary.replace(path)
