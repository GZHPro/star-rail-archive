"""
任务数据格式化器 — 将爬取的原始任务数据格式化为 missions.json 和 categories/*.txt
"""
import logging
import re
from typing import Optional

logger = logging.getLogger("updater.formatter.mission")


class MissionFormatter:
    """将爬取的任务详情格式化为本地数据格式"""

    # 分类文件名的映射
    CATEGORY_FILENAME = {
        "交互事件": "交互事件.txt",
        "冒险任务": "冒险任务.txt",
        "同行任务": "同行任务.txt",
        "开拓任务": "开拓任务.txt",
        "开拓续闻": "开拓续闻.txt",
        "日常任务": "日常任务.txt",
        "活动任务": "活动任务.txt",
    }

    @staticmethod
    def format_missions_json(missions: list[dict], source: str = "",
                             version: int = 1) -> dict:
        """将任务列表格式化为 missions.json 结构"""
        return {
            "version": version,
            "source": source,
            "count": len(missions),
            "missions": missions,
        }

    @staticmethod
    def format_category_txt(category: str, missions: list[dict],
                            section_order: Optional[list[str]] = None) -> str:
        """按分类格式化文本文件，匹配现有 categories/*.txt 格式"""
        lines = [
            "=" * 60,
            f"▼ {category}",
            "=" * 60,
            "",
        ]

        # 按 sub_chapter（章节）分组
        sections: dict[str, list[dict]] = {}
        for m in missions:
            sec = m.get("sub_chapter", "") or m.get("section", "")
            if sec not in sections:
                sections[sec] = []
            sections[sec].append(m)

        # 输出各章节
        for sec_title, sec_missions in sections.items():
            if sec_title:
                lines.append(f"")
                lines.append(f"● {sec_title}")
                lines.append(f"")

            for m in sec_missions:
                lines.append(f"## {m.get('title', '')}")
                region = m.get("region", "")
                mission_type = m.get("mission_type", "")
                level = m.get("level", "")
                version = m.get("version", "")

                info_parts = []
                if region:
                    info_parts.append(f"任务地区：{region}")
                if mission_type:
                    info_parts.append(f"任务类型：{mission_type}")
                if level:
                    info_parts.append(f"开放等级：{level}")
                if version:
                    info_parts.append(f"所属版本：{version}")

                if info_parts:
                    lines.append(f"  {' | '.join(info_parts)}")
                lines.append("")

                desc = m.get("description", "")
                if desc:
                    lines.append(f"  任务描述：{desc}")

                rewards = m.get("rewards", "")
                if rewards:
                    lines.append(f"  奖励：{rewards}")

                cast = m.get("cast", "")
                if cast:
                    lines.append(f"  出场：{cast}")

                lines.append("")
                lines.append("▎剧情内容")
                lines.append("")

                for cl in m.get("content_lines", []):
                    text = cl.get("text", "")
                    if cl.get("kind") == "section":
                        lines.append(f"  【{text}】")
                        lines.append("")
                    else:
                        lines.append(f"  {text}")

                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def merge_missions(existing: list[dict], new_missions: list[dict],
                       overwrite: bool = False) -> list[dict]:
        """合并新旧任务列表"""
        existing_by_url = {m.get("url", ""): m for m in existing if m.get("url")}
        existing_by_title = {m.get("title", ""): m for m in existing}

        merged = list(existing)
        existing_ids = {m["mission_id"] for m in merged}

        for nm in new_missions:
            url = nm.get("url", "")
            title = nm.get("title", "")

            if url and url in existing_by_url:
                if overwrite:
                    # 覆盖已有
                    idx = next(
                        i for i, m in enumerate(merged)
                        if m.get("url") == url
                    )
                    merged[idx] = nm
                    logger.info("覆盖任务: %s", title)
                else:
                    logger.debug("跳过已有任务: %s", title)
            elif title and title in existing_by_title and not overwrite:
                logger.debug("跳过已有任务(按标题): %s", title)
            else:
                # 生成新 ID
                if nm["mission_id"] in existing_ids:
                    # 重新分配 ID
                    max_id = max(
                        int(m["mission_id"].replace("m", ""), 16)
                        for m in merged if m["mission_id"].startswith("m")
                    )
                    nm["mission_id"] = f"m{max_id + 1:04x}"
                merged.append(nm)
                logger.info("新增任务: %s (%s)", title, nm.get("version", ""))

        return merged
