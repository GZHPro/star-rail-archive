"""
HTML 解析工具 — 针对 biligame wiki 页面结构
"""
import re
from typing import Optional
from bs4 import BeautifulSoup, Tag


class WikiParser:
    """通用的 biligame wiki HTML 解析器"""

    @staticmethod
    def parse(html: str) -> Optional[BeautifulSoup]:
        if not html:
            return None
        return BeautifulSoup(html, "lxml")

    @staticmethod
    def get_main_content(soup: BeautifulSoup) -> Optional[Tag]:
        """获取页面主内容区"""
        content = soup.find(id="mw-content-text")
        if not content:
            content = soup.select_one(".mw-parser-output")
        return content

    @staticmethod
    def get_page_title(soup: BeautifulSoup) -> str:
        """获取页面标题"""
        title_tag = soup.find("h1", id="firstHeading")
        if title_tag:
            return title_tag.get_text(strip=True)
        title_tag = soup.select_one("h1.firstHeading")
        if title_tag:
            return title_tag.get_text(strip=True)
        return ""

    @staticmethod
    def extract_sections(content: Tag) -> list[dict]:
        """将内容区按标题(h2/h3)分割为章节

        返回: [{"heading": "章节名", "level": 2, "content": "HTML字符串"}, ...]
        """
        sections = []
        current_section = {"heading": "", "level": 1, "content": []}

        for child in content.children:
            if isinstance(child, Tag):
                if child.name in ("h2", "h3"):
                    if current_section["content"]:
                        sections.append({
                            "heading": current_section["heading"],
                            "level": current_section["level"],
                            "content": "\n".join(current_section["content"]),
                        })
                    current_section = {
                        "heading": child.get_text(strip=True),
                        "level": int(child.name[1]),
                        "content": [],
                    }
                elif child.name in ("p", "ul", "ol", "table", "div", "pre",
                                     "blockquote", "dl", "hr"):
                    current_section["content"].append(str(child))

        if current_section["content"]:
            sections.append({
                "heading": current_section["heading"],
                "level": current_section["level"],
                "content": "\n".join(current_section["content"]),
            })

        return sections

    @staticmethod
    def get_text_clean(html_or_tag) -> str:
        """提取纯文本，清理多余空白"""
        if isinstance(html_or_tag, str):
            soup = BeautifulSoup(html_or_tag, "lxml")
            text = soup.get_text(separator="\n", strip=True)
        else:
            text = html_or_tag.get_text(separator="\n", strip=True)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @staticmethod
    def extract_update_date(soup: BeautifulSoup) -> Optional[str]:
        """提取页面上的更新日期"""
        text = soup.get_text()
        match = re.search(r"更新日期[：:]\s*(\d{4}-\d{2}-\d{2})", text)
        if match:
            return match.group(1)
        return None
