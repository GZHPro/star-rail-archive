"""
百科类爬虫 — 爬取星海纪闻、专有名词、互动文本、过场提示等页面
"""
import logging

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.crawler.encyclopedia")

ENCYCLOPEDIA_PAGES = {
    "星海纪闻": "/%E6%98%9F%E6%B5%B7%E7%BA%AA%E9%97%BB",
    "专有名词": "/%E4%B8%93%E6%9C%89%E5%90%8D%E8%AF%8D",
    "互动文本": "/%E4%BA%92%E5%8A%A8%E6%96%87%E6%9C%AC",
    "过场提示": "/%E8%BF%87%E5%9C%BA%E6%8F%90%E7%A4%BA",
}


class EncyclopediaCrawler:
    """爬取百科类页面"""

    def __init__(self, session: AdaptiveSession):
        self.session = session

    def crawl_one(self, name: str, relative_url: str) -> str:
        """爬取单个百科页面"""
        url = self.session.SR_URL + relative_url
        logger.info("爬取百科: %s (%s)", name, url)

        resp = self.session.get(url)
        if not resp:
            return f"（{name} 爬取失败）\n"

        soup = WikiParser.parse(resp.text)
        if not soup:
            return f"（{name} 解析失败）\n"

        content = WikiParser.get_main_content(soup)
        if not content:
            return f"（{name} 无内容）\n"

        return self._format_page(name, content, soup)

    def crawl_all(self) -> dict[str, str]:
        """爬取所有百科页面"""
        return {
            name: self.crawl_one(name, url)
            for name, url in ENCYCLOPEDIA_PAGES.items()
        }

    def _format_page(self, name: str, content, soup) -> str:
        """格式化页面内容"""
        lines = []
        page_title = WikiParser.get_page_title(soup)
        update_date = WikiParser.extract_update_date(soup)

        if page_title:
            lines.append(f"# {page_title}")
        if update_date:
            lines.append(f"# 更新日期：{update_date}")
        lines.append("")

        # 遍历内容（处理嵌套 wrapper div 的情况）
        # 如果 #mw-content-text 只有 1 个子 div，说明内容在深层
        children = list(content.children)
        direct = [c for c in children if hasattr(c, "name") and c.name is not None]
        if len(direct) == 1 and direct[0].name == "div":
            children = direct[0].children

        for child in children:
            if not hasattr(child, "name") or child.name is None:
                continue

            if child.name == "h2":
                text = child.get_text(strip=True)
                if text.endswith("编辑"):
                    text = text[:-2].strip()
                lines.append(f"\n## {text}\n")

            elif child.name == "h3":
                text = child.get_text(strip=True)
                if text.endswith("编辑"):
                    text = text[:-2].strip()
                lines.append(f"\n### {text}\n")

            elif child.name == "p":
                text = child.get_text(strip=True)
                if text:
                    lines.append(f"{text}\n")

            elif child.name in ("ul", "ol"):
                for li in child.find_all("li"):
                    li_text = li.get_text(strip=True)
                    if li_text:
                        lines.append(f"  • {li_text}")
                lines.append("")

            elif child.name == "dl":
                for dt in child.find_all("dt"):
                    lines.append(dt.get_text(strip=True))
                for dd in child.find_all("dd"):
                    dd_text = dd.get_text(strip=True)
                    if dd_text:
                        lines.append(f"    {dd_text}")

            elif child.name == "table":
                for row in child.find_all("tr"):
                    cells = row.find_all(["td", "th"])
                    row_text = " | ".join(
                        c.get_text(strip=True) for c in cells
                    )
                    if row_text:
                        lines.append(row_text)

            elif child.name == "blockquote":
                q = child.get_text(strip=True)
                if q:
                    lines.append(f"> {q}\n")

            elif child.name == "div" and child.get("class"):
                cls = " ".join(child.get("class"))
                if "map-dh" in cls:
                    left = child.select_one(".map-dh-left")
                    right = child.select_one(".map-dh-right")
                    if left:
                        h_text = left.get_text(strip=True)
                        if h_text and "导航" not in h_text:
                            lines.append(f"\n## {h_text}\n")
                    if right:
                        for a in right.find_all("a"):
                            a_text = a.get_text(strip=True)
                            if a_text:
                                lines.append(f"  • {a_text}")
                        lines.append("")

        return "\n".join(lines)
