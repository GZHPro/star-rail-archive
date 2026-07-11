"""阅读进度 & 书签收藏 持久化状态管理

存储格式 (JSON):
{
  "last_mission_id": "m008",
  "last_view_mode": "bubble",
  "bookmarks": [
    {"mission_id": "m008", "note": "卡芙卡初登场", "ts": 1719480000},
    ...
  ],
  "visited": ["m001", "m008", "m012"],   # 已读任务
  "character_favorites": ["卡芙卡", "银狼"]  # 收藏的角色
}
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from paths import get_state_file


STATE_FILE = str(get_state_file())


class State:
    def __init__(self, path: str = STATE_FILE):
        self.path = path
        self.data: dict = {
            "last_mission_id": None,
            "last_view_mode": "bubble",
            "bookmarks": [],
            "visited": [],
            "character_favorites": [],
        }
        self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            # 合并字段（防止旧版本字段缺失）
            for k, v in loaded.items():
                self.data[k] = v
        except Exception as e:
            print(f"[state] load failed: {e}")

    def _save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    # ---- 阅读进度 ----
    def get_last_mission(self) -> str | None:
        return self.data.get("last_mission_id")

    def set_last_mission(self, mission_id: str, view_mode: str = "bubble"):
        self.data["last_mission_id"] = mission_id
        self.data["last_view_mode"] = view_mode
        # 加入 visited
        if mission_id not in self.data["visited"]:
            self.data["visited"].append(mission_id)
        self._save()

    def get_last_view_mode(self) -> str:
        return self.data.get("last_view_mode", "bubble")

    def is_visited(self, mission_id: str) -> bool:
        return mission_id in self.data.get("visited", [])

    def get_visited_count(self) -> int:
        return len(self.data.get("visited", []))

    def clear_progress(self):
        self.data["last_mission_id"] = None
        self.data["visited"] = []
        self._save()

    # ---- 书签 ----
    def get_bookmarks(self) -> list[dict]:
        return self.data.get("bookmarks", [])

    def is_bookmarked(self, mission_id: str) -> bool:
        return any(b["mission_id"] == mission_id for b in self.data.get("bookmarks", []))

    def add_bookmark(self, mission_id: str, note: str = ""):
        if self.is_bookmarked(mission_id):
            return
        self.data["bookmarks"].append({
            "mission_id": mission_id,
            "note": note,
            "ts": int(time.time()),
        })
        self._save()

    def remove_bookmark(self, mission_id: str):
        self.data["bookmarks"] = [
            b for b in self.data.get("bookmarks", []) if b["mission_id"] != mission_id
        ]
        self._save()

    def toggle_bookmark(self, mission_id: str, note: str = "") -> bool:
        """切换书签状态，返回 True 表示已加入书签"""
        if self.is_bookmarked(mission_id):
            self.remove_bookmark(mission_id)
            return False
        else:
            self.add_bookmark(mission_id, note)
            return True

    def update_bookmark_note(self, mission_id: str, note: str):
        for b in self.data.get("bookmarks", []):
            if b["mission_id"] == mission_id:
                b["note"] = note
                self._save()
                return

    # ---- 角色收藏 ----
    def get_character_favorites(self) -> list[str]:
        return self.data.get("character_favorites", [])

    def is_character_favorite(self, name: str) -> bool:
        return name in self.data.get("character_favorites", [])

    def toggle_character_favorite(self, name: str) -> bool:
        favs = self.data.get("character_favorites", [])
        if name in favs:
            favs.remove(name)
            self._save()
            return False
        else:
            favs.append(name)
            self._save()
            return True


# 全局单例
_state_instance: State | None = None


def get_state() -> State:
    global _state_instance
    if _state_instance is None:
        _state_instance = State()
    return _state_instance


def reload_state() -> State:
    """强制重新加载（用于外部修改后）"""
    global _state_instance
    _state_instance = State()
    return _state_instance
