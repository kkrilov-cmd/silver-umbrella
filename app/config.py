from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_chat_id: int
    database_path: str


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "PASTE_TOKEN_FROM_BOTFATHER":
        raise RuntimeError("Укажите BOT_TOKEN в файле .env")

    admin_raw = os.getenv("ADMIN_CHAT_ID", "0").strip()
    try:
        admin_chat_id = int(admin_raw)
    except ValueError as exc:
        raise RuntimeError("ADMIN_CHAT_ID должен быть целым числом") from exc

    volume_mount = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip()
    default_database_path = (
        f"{volume_mount.rstrip('/')}/tutor_bot.sqlite3"
        if volume_mount
        else "tutor_bot.sqlite3"
    )

    return Config(
        bot_token=token,
        admin_chat_id=admin_chat_id,
        database_path=os.getenv("DATABASE_PATH", "").strip() or default_database_path,
    )

