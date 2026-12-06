"""简单的 JSON 文件存储，适合入门学习。"""

import json
import os
from pathlib import Path
from threading import RLock

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
FILES = {
    "users": DATA_DIR / "users.json",
    "courses": DATA_DIR / "courses.json",
    "enrollments": DATA_DIR / "enrollments.json",
    "tokens": DATA_DIR / "tokens.json",
}
LOCK = RLock()


def initialize():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK:
        for path in FILES.values():
            if not path.exists():
                path.write_text("[]", encoding="utf-8")
        users = load("users")
        if not any(user.get("username") == "admin" for user in users):
            users.append({"id": "admin", "username": "admin", "password": "admin123", "role": "admin", "active": True})
            save("users", users)


def load(name):
    with LOCK:
        try:
            return json.loads(FILES[name].read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return []


def save(name, data):
    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = FILES[name].with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(FILES[name])
