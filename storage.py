"""简单的 JSON 文件存储，适合入门学习。"""

import json
import os
import shutil
from datetime import datetime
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


class DataCorrupted(Exception):
    """数据文件无法解析时抛出，避免把坏文件当成空数据。"""


def _backup(path: Path) -> Path:
    """把损坏的文件复制一份，保留现场。"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.bad-{stamp}")
    shutil.copy2(path, backup)
    return backup


def initialize():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK:
        for path in FILES.values():
            if not path.exists():
                path.write_text("[]", encoding="utf-8")
        # 启动时先检查一遍，坏文件备份后重建，保证服务能起来
        for name, path in FILES.items():
            try:
                load(name)
            except DataCorrupted as exc:
                print(f"[警告] {exc}，已重建空文件")
                path.write_text("[]", encoding="utf-8")
        users = load("users")
        if not any(user.get("username") == "admin" for user in users):
            users.append({"id": "admin", "username": "admin", "password": "admin123", "role": "admin", "active": True})
            save("users", users)


def load(name):
    with LOCK:
        try:
            text = FILES[name].read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            backup = _backup(FILES[name])
            raise DataCorrupted(f"{FILES[name].name} 不是合法 JSON，已备份为 {backup.name}") from None
        if not isinstance(data, list):
            backup = _backup(FILES[name])
            raise DataCorrupted(f"{FILES[name].name} 的内容不是数组，已备份为 {backup.name}")
        return data


def save(name, data):
    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = FILES[name].with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(FILES[name])
