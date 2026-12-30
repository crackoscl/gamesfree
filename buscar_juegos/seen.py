
import tempfile
import json
import os
from typing import Any, cast

SEEN_FILE = "seen.json"

def load_seen() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
        if not content:
            return set()
        data: Any = json.loads(content)
        if not isinstance(data, list):
            return set()
        return {str(x) for x in cast(list[object], data)}


def save_seen(seen: set[str]) -> None:
    target_dir = os.path.dirname(os.path.abspath(SEEN_FILE)) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".seen_", suffix=".json", dir=target_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(sorted(seen), f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, SEEN_FILE)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise