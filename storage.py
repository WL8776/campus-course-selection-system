"""简单的 JSON 文件存储，适合入门学习。"""

import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from threading import RLock

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
FILES = {
    "users": DATA_DIR / "users.json",
    "courses": DATA_DIR / "courses.json",
    "enrollments": DATA_DIR / "enrollments.json",
    "tokens": DATA_DIR / "tokens.json",
}

# 每个文件里每条记录至少要有这些字段，缺了就当数据损坏
REQUIRED_FIELDS = {
    "users": ("id", "username", "role"),
    "courses": ("course_id", "name", "capacity", "status"),
    "enrollments": ("student_id", "course_id"),
    "tokens": ("token", "user_id"),
}

LOCK = RLock()


class DataCorruptedError(Exception):
    """数据文件无法解析时抛出，避免把坏文件当成空数据。"""


def _backup(path: Path) -> Path:
    """把损坏的文件复制一份，保留现场；用微秒避免同一秒内重名。"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = path.with_name(f"{path.name}.bad-{stamp}")
    shutil.copy2(path, backup)
    return backup


def _fail_with_backup(name: str, reason: str):
    """备份坏文件并抛出统一的异常信息。"""
    path = FILES[name]
    backup = _backup(path)
    raise DataCorruptedError(f"{path.name} {reason}，已备份为 {backup.name}")


def initialize() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK:
        for name, path in FILES.items():
            if not path.exists():
                save(name, [])
        # 启动时先检查一遍，坏文件备份后重建，保证服务能起来
        for name in FILES:
            try:
                load(name)
            except DataCorruptedError as exc:
                logger.warning("%s，已重建空文件", exc)
                save(name, [])
        users = load("users")
        if not any(user.get("username") == "admin" for user in users):
            users.append({"id": "admin", "username": "admin", "password": "admin123", "role": "admin", "active": True})
            save("users", users)


def load(name: str) -> list[dict]:
    """读取一个数据文件；不存在返回空列表，内容损坏则备份后报错。"""
    path = FILES[name]
    with LOCK:
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except UnicodeDecodeError:
            _fail_with_backup(name, "不是 UTF-8 编码")

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            _fail_with_backup(name, "不是合法 JSON")

        if not isinstance(data, list):
            _fail_with_backup(name, "的内容不是数组")

        required = REQUIRED_FIELDS[name]
        for item in data:
            if not isinstance(item, dict) or any(key not in item for key in required):
                _fail_with_backup(name, "里有字段缺失的记录")

        return data


def save(name: str, data: list) -> None:
    """先写临时文件再替换，避免写到一半留下半个 JSON。"""
    path = FILES[name]
    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(path)
