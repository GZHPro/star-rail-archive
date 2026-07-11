"""书籍/阅读物数据模块

从 !!全部书架.txt 和 !!按分类归总.txt 加载书籍数据。
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from paths import get_data_dir


DATA_DIR = str(get_data_dir())
BOOKS_FILE = os.path.join(DATA_DIR, "books.json")


@dataclass
class Book:
    title: str
    volumes: int = 1
    region: str = ""
    version: str = ""
    characters: str = ""
    mission: str = ""
    content: str = ""
    # 解析后的卷列表
    volume_list: list[dict] = field(default_factory=list)


_books_cache: list[Book] = None
_books_index: dict[str, Book] = None
_categories_cache: dict[str, list[str]] = None


def parse_books(raw_text: str) -> list[Book]:
    """解析全部书架文件

    文件结构：交替的元信息块和内容块
    - 奇数 chunk：元信息（【书名】+ 卷数/地区/版本/角色/任务）
    - 偶数 chunk：书籍内容
    """
    books = []
    chunks = raw_text.split("============================================================")
    chunks = [c.strip() for c in chunks if c.strip()]

    i = 0
    while i < len(chunks):
        # 元信息块（含【书名】）
        meta_chunk = chunks[i]
        title_match = re.match(r'【(.+?)】', meta_chunk)
        if not title_match:
            i += 1
            continue
        title = title_match.group(1)

        # 提取元信息
        vol_match = re.search(r'卷数:\s*(\d+)', meta_chunk)
        volumes = int(vol_match.group(1)) if vol_match else 1

        region_match = re.search(r'所属:\s*(.+?)(?:\s{2}|$)', meta_chunk)
        region = region_match.group(1).strip() if region_match else ""

        version_match = re.search(r'实装版本:\s*(.+?)(?:\s{2}|$)', meta_chunk)
        version = version_match.group(1).strip() if version_match else ""

        char_match = re.search(r'相关角色:\s*(.+?)(?:\s{2}|$)', meta_chunk)
        characters = char_match.group(1).strip() if char_match else ""

        mission_match = re.search(r'(?:相关任务|获取方式):\s*(.+?)(?:\n|$)', meta_chunk)
        mission = mission_match.group(1).strip() if mission_match else ""

        # 下一个 chunk 是内容（如果不是元信息块）
        content = ""
        i += 1
        if i < len(chunks):
            content_chunk = chunks[i]
            # 检查是否是内容块（不以【开头）
            if not content_chunk.startswith("【"):
                # 清理内容：去掉重复的标题行和元信息行
                lines = content_chunk.split("\n")
                content_lines = []
                seen_first_content = False
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    # 跳过元信息行
                    if line in ["卷数", "所属", "实装版本", "相关角色", "相关任务", "获取方式"]:
                        continue
                    # 跳过与标题完全相同的行
                    if line == title:
                        continue
                    # 跳过地区/版本/角色等值行（在元信息块后重复出现）
                    if line in [region, version, characters, mission]:
                        continue
                    content_lines.append(line)
                content = "\n".join(content_lines)
                i += 1  # 消费了内容块

        # 解析多卷
        volume_list = []
        if volumes > 1:
            vol_pattern = re.compile(rf'{re.escape(title)}[（(]([^）)]+)[）)]')
            vol_matches = vol_pattern.findall(meta_chunk)
            for vm in vol_matches:
                volume_list.append({"name": vm})

        books.append(Book(
            title=title,
            volumes=volumes,
            region=region,
            version=version,
            characters=characters,
            mission=mission,
            content=content,
            volume_list=volume_list,
        ))

    return books


def parse_categories(raw_text: str) -> dict[str, list[str]]:
    """解析按分类归总文件"""
    categories = {}
    current_cat = ""
    for line in raw_text.split("\n"):
        line = line.strip()
        if line.startswith("# ") and "本）" in line:
            # 分类标题: # 二相乐园（121本）
            match = re.match(r'# (.+?)（\d+本）', line)
            if match:
                current_cat = match.group(1)
                categories[current_cat] = []
        elif line.startswith("◆ ") and current_cat:
            book_name = line[2:].strip()
            categories[current_cat].append(book_name)
    return categories


def load_books():
    """加载书籍数据"""
    global _books_cache, _books_index, _categories_cache
    if _books_cache is not None:
        return

    # 查找源文件
    source_file = None
    cat_file = None
    candidates = [
        os.path.join(DATA_DIR, "!!全部书架.txt"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "!!全部书架.txt"),
    ]
    for c in candidates:
        if os.path.exists(c):
            source_file = c
            break

    cat_candidates = [
        os.path.join(DATA_DIR, "!!按分类归总.txt"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "!!按分类归总.txt"),
    ]
    for c in cat_candidates:
        if os.path.exists(c):
            cat_file = c
            break

    if not source_file:
        _books_cache = []
        _books_index = {}
        _categories_cache = {}
        return

    with open(source_file, "r", encoding="utf-8") as f:
        raw = f.read()
    _books_cache = parse_books(raw)

    _books_index = {}
    for b in _books_cache:
        _books_index[b.title] = b

    if cat_file:
        with open(cat_file, "r", encoding="utf-8") as f:
            cat_raw = f.read()
        _categories_cache = parse_categories(cat_raw)
    else:
        _categories_cache = {}


def get_all_books() -> list[Book]:
    """获取所有书籍"""
    load_books()
    return _books_cache


def get_book(title: str) -> Optional[Book]:
    """获取指定书籍"""
    load_books()
    # 精确匹配
    if title in _books_index:
        return _books_index[title]
    # 模糊匹配
    for b in _books_cache:
        if title in b.title or b.title in title:
            return b
    return None


def get_categories() -> dict[str, list[str]]:
    """获取分类"""
    load_books()
    return _categories_cache


def search_books(query: str, limit: int = 20) -> list[Book]:
    """搜索书籍"""
    load_books()
    if not query:
        return []
    q = query.lower()
    results = []
    for b in _books_cache:
        if q in b.title.lower() or q in b.content.lower() or q in b.characters.lower():
            results.append(b)
            if len(results) >= limit:
                break
    return results


def get_books_by_region(region: str) -> list[Book]:
    """按地区获取书籍"""
    load_books()
    return [b for b in _books_cache if region in b.region]


def get_books_by_category(category: str) -> list[Book]:
    """按分类获取书籍"""
    load_books()
    book_names = _categories_cache.get(category, [])
    return [_books_index[name] for name in book_names if name in _books_index]


def format_book_info(title: str) -> str:
    """格式化书籍信息（供 AI 工具使用）"""
    book = get_book(title)
    if not book:
        return f"未找到书籍：{title}"

    output = f"# 书籍：{book.title}\n\n"
    output += f"- 卷数：{book.volumes}\n"
    if book.region:
        output += f"- 所属：{book.region}\n"
    if book.version:
        output += f"- 实装版本：v{book.version}\n"
    if book.characters:
        output += f"- 相关角色：{book.characters}\n"
    if book.mission:
        output += f"- 获取方式：{book.mission}\n"
    if book.content:
        output += f"\n## 内容\n\n{book.content[:2000]}\n"
        if len(book.content) > 2000:
            output += f"\n...（共 {len(book.content)} 字）\n"
    return output


if __name__ == "__main__":
    load_books()
    print(f"书籍数: {len(_books_cache)}")
    print(f"分类数: {len(_categories_cache)}")
    for cat, names in _categories_cache.items():
        print(f"  {cat}: {len(names)} 本")
    print(f"\n第一本书: {_books_cache[0].title if _books_cache else '无'}")
    if _books_cache:
        b = _books_cache[0]
        print(f"  卷数: {b.volumes}, 地区: {b.region}, 版本: {b.version}")
        print(f"  角色: {b.characters}")
        print(f"  内容前 200 字: {b.content[:200]}")
