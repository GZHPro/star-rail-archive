"""
书架爬虫 — 从书架页面提取书籍分类归总
（不逐本爬详情，避免 600+ 请求耗时太长）
"""
import logging
from typing import Optional
from bs4 import Tag

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.crawler.books")


class BooksCrawler:
    """爬取书架页面"""

    BOOKS_URL = "/%E4%B9%A6%E6%9E%B6"

    NAV_TITLES = {
        "首页", "编辑", "刷新", "查看历史", "取消", "编", "刷",
        "跳到导航", "跳到搜索", "页面贡献者 :",
    }

    def __init__(self, session: AdaptiveSession):
        self.session = session

    def crawl(self) -> tuple[str, str]:
        """返回 (全部书架文本, 按分类归总文本)

        注意：书架页面 600+ 本书，不逐本爬详情。
        全部书架文本暂时只记录书名列表。
        """
        url = self.session.SR_URL + self.BOOKS_URL
        logger.info("爬取书架: %s", url)

        resp = self.session.get(url)
        if not resp:
            return "", ""

        soup = WikiParser.parse(resp.text)
        if not soup:
            return "", ""

        content = WikiParser.get_main_content(soup)
        if not content:
            return "", ""

        books = self._extract_book_links(content)
        if not books:
            logger.warning("未找到书籍链接")
            return "", ""

        logger.info("  找到 %d 本书", len(books))

        # 生成分类归总
        cat_lines = [f"◆ {title}\n" for title, url in books]

        return "".join(cat_lines), "".join(cat_lines)

    def _extract_book_links(self, content: Tag) -> list[tuple[str, str]]:
        """从页面中抽取所有书籍链接"""
        books = []
        seen_urls = set()

        for a_tag in content.find_all("a", href=True):
            href = a_tag["href"]
            title = a_tag.get_text(strip=True)

            if not title or len(title) < 2:
                continue
            if title in self.NAV_TITLES:
                continue
            if not href.startswith("/sr/"):
                continue

            excluded = ["/%E5%88%86%E7%B1%BB", "/%E5%B8%AE%E5%8A%A9",
                        "/%E7%89%B9%E6%AE%8A", "/%E6%A8%A1%E6%9D%BF",
                        "/%E6%96%87%E4%BB%B6", "/%E9%A6%96%E9%A1%B5",
                        "index.php", "action=edit",
                        "/%E5%9B%BE%E7%89%87", "/%E6%96%87%E4%BB%B6:"]
            if any(f in href for f in excluded):
                continue

            full_url = "https://wiki.biligame.com" + href
            if full_url not in seen_urls:
                seen_urls.add(full_url)
                books.append((title, full_url))

        return books
