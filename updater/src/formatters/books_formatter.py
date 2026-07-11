"""
书架数据格式化器 — 合并新旧书架数据
"""
import logging
import re

logger = logging.getLogger("updater.formatter.books")


class BooksFormatter:
    """格式化书架数据"""

    @staticmethod
    def merge_all_books(existing: str, new_content: str) -> str:
        """合并新旧全部书架内容（新内容附加到末尾，去重标题）"""
        if not existing:
            return new_content

        # 提取已有标题
        existing_titles = set(
            re.findall(r'【(.+?)】', existing)
        )

        # 过滤新内容中已存在的条目
        new_entries = []
        current_entry = []
        current_title = ""
        for line in new_content.split("\n"):
            if line.startswith("=" * 10):
                if current_entry and current_title not in existing_titles:
                    new_entries.append("\n".join(current_entry))
                current_entry = []
                current_title = ""
            elif line.startswith("【") and line.endswith("】"):
                current_title = line.strip("【】").strip()
                current_entry.append(line)
            else:
                if current_entry:
                    current_entry.append(line)

        if current_entry and current_title not in existing_titles:
            new_entries.append("\n".join(current_entry))

        if new_entries:
            result = existing.rstrip("\n") + "\n\n" + "\n".join(new_entries)
            logger.info("书架新增 %d 个条目", len(new_entries))
            return result

        logger.info("书架无新增条目")
        return existing

    @staticmethod
    def merge_categories(existing: str, new_content: str) -> str:
        """合并新旧分类归总数据"""
        if not existing:
            return new_content

        # 简单合并：新内容附加到末尾（避免重复）
        existing_lower = existing.lower()
        new_parts = []
        for line in new_content.split("\n"):
            stripped = line.strip()
            if stripped and stripped not in existing:
                new_parts.append(line)

        if new_parts:
            return existing.rstrip("\n") + "\n" + "\n".join(new_parts)
        return existing
