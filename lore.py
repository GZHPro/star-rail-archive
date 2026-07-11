"""星海纪闻/设定资料数据模块

解析 4 类设定资料：
- 星海纪闻.txt：银河编年史、星神、派系等
- 专有名词.txt：地名、术语等
- 互动文本.txt：角色互动对话（非剧情对话）
- 过场提示.txt：过场动画提示文本
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Optional

from paths import get_data_dir


DATA_DIR = str(get_data_dir())


@dataclass
class LoreEntry:
    """设定词条"""
    category: str  # 星海纪闻/专有名词/互动文本/过场提示
    section: str   # 子分类（如 银河/星神/地名/互动文本等）
    title: str     # 条目标题
    content: str   # 条目内容


_lore_cache: list[LoreEntry] = None
_lore_index: dict[str, LoreEntry] = None


def _clean_text(text: str) -> str:
    """清理网页杂文"""
    lines = text.split("\n")
    cleaned = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 跳过网页导航文本
        if any(line.startswith(skip) for skip in ["编 刷 历", "首页 >", "按右上角", "如果是第一次", "按\"Ctrl+D\""]):
            continue
        # 跳过导航菜单
        if line in ["星海纪闻", "星穹列车", "空间站「黑塔」", "雅利洛-Ⅵ", "仙舟「罗浮」",
                     "匹诺康尼", "翁法罗斯", "二相乐园", "星神", "派系", "专有名词",
                     "互动文本", "过场提示", "考据一览", "编年史导航", "星海纪闻\t"]:
            continue
        if line.startswith("编年史导航") or line.startswith("编 刷"):
            continue
        # 跳过 "详细内容请查阅" 等
        if "请查阅词条" in line:
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def parse_lore_file(filepath: str, category: str) -> list[LoreEntry]:
    """解析设定文件"""
    if not os.path.exists(filepath):
        return []

    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    entries = []
    current_section = ""
    current_title = ""
    current_content = []

    def flush():
        nonlocal current_title, current_content
        if current_title and current_content:
            content = _clean_text("\n".join(current_content))
            if content:
                entries.append(LoreEntry(
                    category=category,
                    section=current_section,
                    title=current_title,
                    content=content,
                ))
        current_title = ""
        current_content = []

    for line in raw.split("\n"):
        line_stripped = line.strip()

        # 检测子分类标题（## 开头 或 ### 开头）
        if line_stripped.startswith("## "):
            flush()
            current_section = line_stripped[3:].strip()
            continue
        if line_stripped.startswith("### "):
            flush()
            current_section = line_stripped[4:].strip()
            continue

        # 检测条目标题（单独一行，后面跟内容）
        # 格式：标题 | 或 标题（无特殊标记）
        # 互动文本格式：角色名 | 描述
        if " | " in line_stripped and not line_stripped.startswith("编"):
            parts = line_stripped.split(" | ", 1)
            if len(parts) == 2 and len(parts[0]) < 30:
                flush()
                current_title = parts[0].strip()
                current_content.append(parts[1].strip())
                continue

        # 检测独立的术语标题（行首是词，下一行是空行或内容）
        # 专有名词和星海纪闻的格式：标题行后跟内容
        if (line_stripped and
            not line_stripped.startswith("编") and
            not line_stripped.startswith("首页") and
            not line_stripped.startswith("按") and
            not line_stripped.startswith("如果是") and
            len(line_stripped) < 20 and
            not line_stripped.startswith("##") and
            line_stripped not in ["星海纪闻", "星穹列车", "空间站「黑塔」", "雅利洛-Ⅵ",
                                   "仙舟「罗浮」", "匹诺康尼", "翁法罗斯", "二相乐园",
                                   "星神", "派系", "专有名词", "互动文本", "过场提示",
                                   "考据一览", "编年史导航", "关联条目"] and
            not line_stripped.startswith("该部分内容")):

            # 如果当前有内容且这行看起来是新标题
            if current_content and not line_stripped.startswith("关联"):
                # 判断是否是新标题：短文本，不是段落
                if len(line_stripped) <= 15 and not line_stripped.endswith("。"):
                    flush()
                    current_title = line_stripped
                    continue

            # 如果没有标题，这行可能是标题
            if not current_title and len(line_stripped) <= 15:
                current_title = line_stripped
                continue

        # 跳过网页杂文
        if any(line_stripped.startswith(skip) for skip in ["编 刷", "首页 >", "按右上角", "如果是第一次"]):
            continue
        if line_stripped in ["星海纪闻", "星穹列车", "空间站「黑塔」", "雅利洛-Ⅵ",
                              "仙舟「罗浮」", "匹诺康尼", "翁法罗斯", "二相乐园",
                              "星神", "派系", "专有名词", "互动文本", "过场提示",
                              "考据一览", "编年史导航"]:
            continue
        if "请查阅词条" in line_stripped:
            continue
        if line_stripped.startswith("编年史导航"):
            continue

        # 累积内容
        if current_title:
            current_content.append(line_stripped)

    flush()

    # 如果没解析出条目，把整个文件作为一个条目
    if not entries:
        content = _clean_text(raw)
        if content:
            entries.append(LoreEntry(
                category=category,
                section="",
                title=category,
                content=content[:5000],
            ))

    return entries


def load_lore():
    """加载所有设定资料"""
    global _lore_cache, _lore_index
    if _lore_cache is not None:
        return

    _lore_cache = []
    files = [
        ("星海纪闻.txt", "星海纪闻"),
        ("专有名词.txt", "专有名词"),
        ("互动文本.txt", "互动文本"),
        ("过场提示.txt", "过场提示"),
    ]

    for filename, category in files:
        filepath = os.path.join(DATA_DIR, filename)
        entries = parse_lore_file(filepath, category)
        _lore_cache.extend(entries)

    _lore_index = {}
    for entry in _lore_cache:
        key = f"{entry.category}/{entry.title}"
        _lore_index[key] = entry


def get_all_lore() -> list[LoreEntry]:
    """获取所有设定词条"""
    load_lore()
    return _lore_cache


def get_lore_by_category(category: str) -> list[LoreEntry]:
    """按分类获取"""
    load_lore()
    return [e for e in _lore_cache if e.category == category]


def get_lore(title: str, category: str = "") -> Optional[LoreEntry]:
    """获取指定词条"""
    load_lore()
    # 精确匹配
    if category:
        key = f"{category}/{title}"
        if key in _lore_index:
            return _lore_index[key]
    # 模糊匹配
    for entry in _lore_cache:
        if title in entry.title or entry.title in title:
            if not category or entry.category == category:
                return entry
    return None


def search_lore(query: str, limit: int = 20) -> list[LoreEntry]:
    """搜索设定词条"""
    load_lore()
    if not query:
        return []
    q = query.lower()
    results = []
    for entry in _lore_cache:
        if q in entry.title.lower() or q in entry.content.lower():
            results.append(entry)
            if len(results) >= limit:
                break
    return results


def get_categories() -> list[str]:
    """获取所有分类"""
    load_lore()
    return list(set(e.category for e in _lore_cache))


def get_sections(category: str = "") -> list[str]:
    """获取所有子分类"""
    load_lore()
    sections = set()
    for entry in _lore_cache:
        if category and entry.category != category:
            continue
        if entry.section:
            sections.add(entry.section)
    return sorted(sections)


def format_lore_info(title: str, category: str = "") -> str:
    """格式化词条信息（供 AI 工具使用）"""
    entry = get_lore(title, category)
    if not entry:
        return f"未找到词条：{title}"

    output = f"# {entry.title}\n\n"
    output += f"- 分类：{entry.category}\n"
    if entry.section:
        output += f"- 子分类：{entry.section}\n"
    output += f"\n## 内容\n\n{entry.content[:3000]}\n"
    if len(entry.content) > 3000:
        output += f"\n...（共 {len(entry.content)} 字）\n"
    return output


if __name__ == "__main__":
    load_lore()
    print(f"总词条数: {len(_lore_cache)}")
    # 按分类统计
    from collections import Counter
    cat_count = Counter(e.category for e in _lore_cache)
    for cat, cnt in cat_count.most_common():
        print(f"  {cat}: {cnt} 条")

    # 子分类统计
    print("\n子分类:")
    for cat in get_categories():
        sections = get_sections(cat)
        print(f"  {cat}: {sections[:10]}")

    # 样本
    print("\n=== 样本 ===")
    for entry in _lore_cache[:3]:
        print(f"\n[{entry.category}/{entry.section}] {entry.title}")
        print(f"  {entry.content[:150]}...")
