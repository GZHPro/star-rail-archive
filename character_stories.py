"""角色故事数据模块

从 characters_clean.json 加载角色详细信息（故事、阵营、命途等）。
提供查询接口供 UI 和 AI 工具使用。
"""
from __future__ import annotations

import json
import os
import sys
from typing import Optional


def _get_data_path() -> str:
    """获取角色数据文件路径"""
    # 与 parser.py 相同的路径查找逻辑
    if hasattr(sys, "_MEIPASS") or getattr(sys, "frozen", False):
        # 打包后：用户家目录或 _MEIPASS
        home = os.path.expanduser("~")
        candidates = [
            os.path.join(home, ".star_rail_viewer", "characters_clean.json"),
            os.path.join(getattr(sys, "_MEIPASS", ""), "characters_clean.json"),
        ]
    else:
        file_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.join(file_dir, "data", "characters_clean.json"),
            os.path.join(file_dir, "characters_clean.json"),
        ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0] if candidates else ""


DATA_FILE = _get_data_path()

# 全局缓存
_characters_cache: dict[str, dict] = None
_characters_list: list[dict] = None


def _load_data():
    """加载数据文件"""
    global _characters_cache, _characters_list
    if _characters_cache is not None:
        return
    _characters_cache = {}
    _characters_list = []
    if not os.path.exists(DATA_FILE):
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for char in data:
            name = char.get("name", "")
            if name:
                _characters_cache[name] = char
                _characters_list.append(char)
    except Exception as e:
        print(f"[character_stories] 加载失败: {e}")


def get_character_story(name: str) -> Optional[dict]:
    """获取角色完整信息（含故事）

    支持模糊匹配：
    - 精确匹配：name == 角色名
    - 前缀匹配：name 是角色名的前缀（如 "三月七" 匹配 "三月七•存护"）
    - 包含匹配：name 在角色名中
    """
    _load_data()
    if not _characters_cache:
        return None

    # 精确匹配
    if name in _characters_cache:
        return _characters_cache[name]

    # 去掉可能的命途后缀（如 "三月七•存护" → "三月七"）
    base_name = name.split("•")[0].split("·")[0]

    # 前缀匹配：name 是角色名的开头
    for char_name, char_data in _characters_cache.items():
        if char_name.startswith(base_name) or base_name.startswith(char_name.split("•")[0]):
            # 优先返回故事最长的
            return char_data

    # 包含匹配
    for char_name, char_data in _characters_cache.items():
        if base_name in char_name or char_name in base_name:
            return char_data

    return None


def get_all_characters() -> list[dict]:
    """获取所有角色列表"""
    _load_data()
    return _characters_list


def get_character_names() -> list[str]:
    """获取所有角色名"""
    _load_data()
    return list(_characters_cache.keys())


def search_characters(query: str, limit: int = 10) -> list[dict]:
    """搜索角色（按名称、阵营、命途）"""
    _load_data()
    if not _characters_list:
        return []
    q = query.lower()
    results = []
    for char in _characters_list:
        name = char.get("name", "").lower()
        faction = char.get("阵营", "").lower()
        path = char.get("命途", "").lower()
        full_name = char.get("全名", "").lower()
        if q in name or q in faction or q in path or q in full_name:
            results.append(char)
            if len(results) >= limit:
                break
    return results


def format_character_story(name: str) -> str:
    """格式化角色故事为可读文本（供 AI 工具使用）"""
    char = get_character_story(name)
    if not char:
        return f"未找到角色：{name}"

    output = f"# 角色档案：{char.get('name', name)}\n\n"
    if char.get("全名"):
        output += f"- 全名：{char['全名']}\n"
    if char.get("称号"):
        output += f"- 称号：{char['称号']}\n"
    if char.get("阵营"):
        output += f"- 阵营：{char['阵营']}\n"
    if char.get("命途"):
        output += f"- 命途：{char['命途']}\n"
    if char.get("战斗属性"):
        output += f"- 战斗属性：{char['战斗属性']}\n"
    if char.get("稀有度"):
        output += f"- 稀有度：{char['稀有度']}\n"
    if char.get("实装日期"):
        output += f"- 实装日期：{char['实装日期']}\n"
    if char.get("角色定位"):
        output += f"- 角色定位：{char['角色定位']}\n"

    story = char.get("故事", "")
    if story:
        output += f"\n## 角色故事\n\n{story}\n"
    else:
        output += "\n*暂无角色故事*\n"

    return output


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"数据文件: {DATA_FILE}")
    print(f"文件存在: {os.path.exists(DATA_FILE)}")
    _load_data()
    print(f"角色数: {len(_characters_cache)}")
    print(f"\n所有角色: {list(_characters_cache.keys())[:10]}...")

    # 测试查询
    print("\n=== 测试查询 ===")
    result = get_character_story("白厄")
    if result:
        print(f"找到: {result['name']}")
        print(f"故事长度: {len(result.get('故事', ''))}")

    result = get_character_story("三月七")
    if result:
        print(f"\n三月七匹配: {result['name']}")

    result = get_character_story("卡芙卡")
    if result:
        print(f"卡芙卡故事前 200 字: {result.get('故事', '')[:200]}")

    # 测试格式化
    print("\n=== 格式化输出 ===")
    formatted = format_character_story("流萤")
    print(formatted[:500])
