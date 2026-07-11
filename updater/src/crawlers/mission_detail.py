"""
任务详情爬虫 — 解析单个任务页面或系列任务页
"""
import logging
import re
import hashlib
from typing import Optional
from bs4 import Tag, BeautifulSoup

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.crawler.mission_detail")


class MissionDetailCrawler:
    """爬取任务详情页，解析为结构化数据"""

    def __init__(self, session: AdaptiveSession):
        self.session = session

    def parse_mission(self, url: str, category: str = "",
                      section: str = "") -> Optional[dict]:
        """解析单个任务页面（支持系列页递归）"""
        logger.info("解析任务: %s", url)
        resp = self.session.get(url)
        if not resp:
            return None

        soup = WikiParser.parse(resp.text)
        if not soup:
            return None

        content = WikiParser.get_main_content(soup)
        if not content:
            return None

        info = self._parse_info_table(content)

        # 系列页 -> 取子任务
        if "系列任务名" in info:
            logger.info("  系列页，找子任务...")
            return self._resolve_series(content, info, category, section)

        # 正常任务页
        plot_section = self._extract_plot_html(content)
        content_lines = self._parse_plot_lines(plot_section)
        speakers = self._collect_speakers(content_lines)

        return {
            "mission_id": self._url_to_id(url),
            "title": info.get("任务名称", ""),
            "chapter": category,
            "sub_chapter": section or info.get("任务地区", ""),
            "category": category or info.get("任务类型", ""),
            "region": info.get("任务地区", ""),
            "mission_type": info.get("任务类型", ""),
            "level": self._parse_level(info.get("开放等级", "0")),
            "version": info.get("所属版本", ""),
            "description": info.get("任务描述", ""),
            "rewards": info.get("奖励", ""),
            "cast": info.get("出场人物", ""),
            "summary": "",
            "content_lines": content_lines,
            "speakers": speakers,
            "url": url,
        }

    # ---- 表格解析 ----

    def _parse_info_table(self, content: Tag) -> dict[str, str]:
        """解析任务信息表格"""
        info = {}
        table = content.find("table")
        if not table:
            return info
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            if len(cells) >= 2:
                key = cells[0].get_text(strip=True)
                val = cells[1].get_text(" ", strip=True)
                if key:
                    info[key] = val
        return info

    # ---- 系列页处理 ----

    def _resolve_series(self, content: Tag, info: dict,
                        category: str, section: str) -> Optional[dict]:
        """系列页：找到第一个子任务并递归解析"""
        for h2 in content.find_all("h2"):
            title = h2.get_text(strip=True)
            if title.endswith("编辑"):
                title = title[:-2].strip()
            if not title or title in ("目录",):
                continue
            a_tag = h2.find_next("a", href=True)
            if a_tag:
                href = a_tag["href"]
                sub_url = "https://wiki.biligame.com" + href
                logger.info("  递归: %s -> %s", title, sub_url)
                return self.parse_mission(sub_url, category, section)
        return None

    # ---- 剧情内容解析 ----

    def _extract_plot_html(self, content: Tag) -> str:
        """提取 '剧情内容' 章节的 HTML 字符串"""
        for h2 in content.find_all("h2"):
            if "剧情内容" in h2.get_text(strip=True):
                parts = []
                sib = h2.next_sibling
                while sib:
                    if isinstance(sib, Tag) and sib.name == "h2":
                        break
                    if isinstance(sib, Tag):
                        parts.append(str(sib))
                    sib = sib.next_sibling
                return "\n".join(parts)
        return ""

    def _parse_plot_lines(self, html: str) -> list[dict]:
        """从剧情 HTML 解析对话行"""
        if not html.strip():
            return []

        soup = BeautifulSoup(html, "lxml")
        container = soup.find("body") or soup
        lines = []

        for child in container.children:
            if not isinstance(child, Tag):
                continue

            if child.name == "h3":
                t = child.get_text(strip=True)
                lines.append({"kind": "section", "speaker": "",
                              "text": t, "section": t})

            elif child.name in ("p", "div"):
                has_bold = child.find("b") is not None
                text = child.get_text("\n", strip=True)
                for line in text.split("\n"):
                    line = line.strip()
                    if line:
                        speaker = self._extract_speaker(line)
                        kind = "dialogue" if speaker or has_bold else "narration"
                        lines.append({
                            "kind": kind,
                            "speaker": speaker,
                            "text": line,
                            "section": "",
                        })

            elif child.name == "dl":
                for dd in child.find_all("dd"):
                    t = dd.get_text(strip=True)
                    if t:
                        speaker = self._extract_speaker(t)
                        kind = "dialogue" if speaker else "narration"
                        lines.append({
                            "kind": kind,
                            "speaker": speaker,
                            "text": t,
                            "section": "",
                        })

            elif child.name == "ul":
                for li in child.find_all("li"):
                    t = li.get_text(strip=True)
                    if t:
                        speaker = self._extract_speaker(t)
                        kind = "dialogue" if speaker else "narration"
                        lines.append({
                            "kind": kind,
                            "speaker": speaker,
                            "text": t,
                            "section": "",
                        })

        return lines

    # ---- 工具方法 ----

    @staticmethod
    def _extract_speaker(text: str) -> str:
        match = re.match(r'^(.+?)[：:]\s*', text)
        if match:
            speaker = match.group(1).strip()
            if len(speaker) <= 12 and not re.search(
                    r'[，。、；？！「」【】《》]', speaker):
                return speaker
        return ""

    @staticmethod
    def _collect_speakers(lines: list[dict]) -> list[str]:
        speakers = set()
        for line in lines:
            if line.get("speaker"):
                speakers.add(line["speaker"])
        return sorted(speakers)

    @staticmethod
    def _parse_level(s: str) -> int:
        m = re.search(r'\d+', s)
        return int(m.group()) if m else 0

    @staticmethod
    def _url_to_id(url: str) -> str:
        return "m" + hashlib.md5(url.encode()).hexdigest()[:8]
