"""
任务索引爬虫 — 爬取分类页面（开拓任务、开拓续闻等），生成链接索引
"""
import logging
from typing import Optional
from bs4 import Tag

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.crawler.mission_index")

CATEGORY_URLS = {
    "开拓任务": "/%E5%BC%80%E6%8B%93%E4%BB%BB%E5%8A%A1",
    "开拓续闻": "/%E5%BC%80%E6%8B%93%E7%BB%AD%E9%97%BB",
    "同行任务": "/%E5%90%8C%E8%A1%8C%E4%BB%BB%E5%8A%A1",
    "冒险任务": "/%E5%86%92%E9%99%A9%E4%BB%BB%E5%8A%A1",
    "活动任务": "/%E6%B4%BB%E5%8A%A8%E4%BB%BB%E5%8A%A1",
    "日常任务": "/%E6%97%A5%E5%B8%B8%E4%BB%BB%E5%8A%A1",
    "交互事件": "/%E4%BA%A4%E4%BA%92%E4%BA%8B%E4%BB%B6",
}


class MissionIndexCrawler:
    """爬取任务分类索引页，生成 {分类: [{title, url, section}]}"""

    # 非任务链接标题黑名单
    NAV_TITLES = {
        "首页", "命路歧图", "开拓任务", "开拓续闻", "同行任务",
        "冒险任务", "日常任务", "活动任务", "交互事件",
        "编辑", "刷新", "查看历史", "取消", "搜索",
        "跳到导航", "跳到搜索", "页面贡献者 :", "编", "刷",
    }

    def __init__(self, session: AdaptiveSession):
        self.session = session

    def crawl_one_category(self, category: str, relative_url: str) -> list[dict]:
        """爬取单个分类页面，抽取任务链接"""
        url = self.session.SR_URL + relative_url
        logger.info("爬取分类页: %s (%s)", category, url)

        resp = self.session.get(url)
        if not resp:
            return []

        soup = WikiParser.parse(resp.text)
        if not soup:
            return []

        content = WikiParser.get_main_content(soup)
        if not content:
            return []

        missions = []
        current_section = ""

        for child in content.children:
            if not isinstance(child, Tag):
                continue

            # 更新当前章节
            if child.name == "h2":
                section = child.get_text(strip=True)
                if section.endswith("编辑"):
                    section = section[:-2].strip()
                if section and section != "目录":
                    current_section = section
                continue  # h2 本身不包含任务链接

            # 从各元素中抽取链接
            for a_tag in child.find_all("a", href=True):
                href = a_tag["href"]
                title = a_tag.get_text(strip=True)

                if self._is_valid_mission_link(href, title):
                    full_url = "https://wiki.biligame.com" + href
                    missions.append({
                        "title": title,
                        "url": full_url,
                        "section": current_section,
                    })

        logger.info("  -> 找到 %d 个任务链接", len(missions))
        return missions

    def _is_valid_mission_link(self, href: str, title: str) -> bool:
        """判断是否为有效的任务链接"""
        if not href.startswith("/sr/"):
            return False
        if not title or len(title) < 2:
            return False
        if title in self.NAV_TITLES:
            return False
        # 排除特殊页面
        excluded_fragments = [
            "/%E5%88%86%E7%B1%BB", "/%E5%B8%AE%E5%8A%A9", "/%E7%89%B9%E6%AE%8A",
            "/%E6%A8%A1%E6%9D%BF", "/%E6%96%87%E4%BB%B6", "/%E9%A6%96%E9%A1%B5",
            "index.php", "action=edit", "action=history",
        ]
        if any(frag in href for frag in excluded_fragments):
            return False
        return True

    def crawl_all(self, categories: Optional[list[str]] = None) -> dict[str, list[dict]]:
        """爬取指定分类（或全部）"""
        targets = {}
        for cat, url in CATEGORY_URLS.items():
            if categories is None or cat in categories:
                missions = self.crawl_one_category(cat, url)
                if missions:
                    targets[cat] = missions
        return targets

    @staticmethod
    def compare_indexes(old_index: dict, new_index: dict) -> list[dict]:
        """对比新旧索引，返回新增的任务"""
        old_urls = set()
        for missions in old_index.values():
            for m in missions:
                old_urls.add(m["url"])

        new_missions = []
        for cat, missions in new_index.items():
            for m in missions:
                if m["url"] not in old_urls:
                    new_missions.append({**m, "category": cat})
        return new_missions
