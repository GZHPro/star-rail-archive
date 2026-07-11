"""
站点地图爬虫 — 从首页出发，收集图鉴 + 扩展阅读-星海纪闻 下所有页面URL
输出：按分类整理的 {分类: [{title, url, section}]}
"""
import logging
from typing import Optional
from bs4 import Tag

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.crawler.sitemap")

# ===== 首页导航入口（从首页 snapshot 提取） =====

# 图鉴一览 (首页中部可见，路径不包含 /sr/)
TUJI_ENTRIES = {
    "角色图鉴": "/%E8%A7%92%E8%89%B2%E5%9B%BE%E9%89%B4",
    "光锥图鉴": "/%E5%85%89%E9%94%A5%E5%9B%BE%E9%89%B4",
    "遗器图鉴": "/%E9%81%97%E5%99%A8%E5%9B%BE%E9%89%B4",
    "敌人": "/%E6%95%8C%E4%BA%BA",
    "NPC": "/NPC",
    "成就": "/%E6%88%90%E5%B0%B1",
    "材料": "/%E6%9D%90%E6%96%99",
    "道具": "/%E9%81%93%E5%85%B7",
    "消耗品": "/%E6%B6%88%E8%80%97%E5%93%81",
    "装饰": "/%E8%A3%85%E9%A5%B0",
    "书架": "/%E4%B9%A6%E6%9E%B6",
    "短信": "/%E7%9F%AD%E4%BF%A1",
    "邮件": "/%E9%82%AE%E4%BB%B6",
    "角色语音": "/%E8%A7%92%E8%89%B2%E8%AF%AD%E9%9F%B3",
    "留声机": "/%E7%95%99%E5%A3%B0%E6%9C%BA",
    "商店": "/%E5%95%86%E5%BA%97",
    "NPC商店": "/NPC%E5%95%86%E5%BA%97",
    "星神": "/%E6%98%9F%E7%A5%9E",
    "派系": "/%E6%B4%BE%E7%B3%BB",
    "专有名词": "/%E4%B8%93%E6%9C%89%E5%90%8D%E8%AF%8D",
    "过场提示": "/%E8%BF%87%E5%9C%BA%E6%8F%90%E7%A4%BA",
    "互动文本": "/%E4%BA%92%E5%8A%A8%E6%96%87%E6%9C%AC",
}

# 星海纪闻入口（首页"常用内容"区域）
XINGHAI_ENTRY = "/%E6%98%9F%E6%B5%B7%E7%BA%AA%E9%97%BB"

# 扩展阅读入口
EXTENDED_ENTRY = "/%E6%98%9F%E6%B5%B7%E7%BA%AA%E9%97%BB"


class SiteMapper:
    """站点地图爬虫 — 收集并分类所有页面 URL"""

    def __init__(self, session: AdaptiveSession):
        self.session = session
        self.all_links: dict[str, list[dict]] = {}
        self.seen_urls: set[str] = set()

    def crawl_tuji(self) -> dict[str, list[dict]]:
        """爬取图鉴一览下所有分类页面的链接"""
        results: dict[str, list[dict]] = {}

        for name, path in TUJI_ENTRIES.items():
            links = self._crawl_page_links(name, path)
            if links:
                results[name] = links
                logger.info("  %s: %d 个链接", name, len(links))
            else:
                results[name] = []

        self.all_links["图鉴"] = results
        return results

    def crawl_xinghai(self) -> list[dict]:
        """爬取星海纪闻页面的所有子链接"""
        logger.info("爬取星海纪闻子页面...")
        links = self._crawl_page_links("星海纪闻", XINGHAI_ENTRY)
        self.all_links["星海纪闻"] = links
        logger.info("  星海纪闻: %d 个链接", len(links))
        return links

    def crawl_extended(self) -> dict[str, list[dict]]:
        """爬取扩展阅读下的内容"""
        # 先从星海纪闻页面入手，收集所有世界相关的链接
        return self.crawl_xinghai_by_category()

    def crawl_xinghai_by_category(self) -> dict[str, list[dict]]:
        """将星海纪闻的链接按分类整理"""
        url = self.session.SR_URL + XINGHAI_ENTRY
        resp = self.session.get(url)
        if not resp:
            return {}

        soup = WikiParser.parse(resp.text)
        if not soup:
            return {}

        content = WikiParser.get_main_content(soup)
        if not content:
            return {}

        # 按页面区域分类
        categories: dict[str, list[dict]] = {}

        # 跟踪当前所在的分类
        # 星海纪闻页面以 h2 划分区域
        current_cat = "星海纪闻"

        for child in content.children:
            if not isinstance(child, Tag):
                continue

            if child.name == "h2":
                text = child.get_text(strip=True)
                if text.endswith("编辑"):
                    text = text[:-2].strip()
                if text:
                    current_cat = text
                continue

            # 提取链接
            for a_tag in child.find_all("a", href=True):
                href = a_tag["href"]
                title = a_tag.get_text(strip=True)

                if not self._is_valid_world_link(href, title):
                    continue

                full_url = "https://wiki.biligame.com" + href
                if full_url in self.seen_urls:
                    continue
                self.seen_urls.add(full_url)

                if current_cat not in categories:
                    categories[current_cat] = []
                categories[current_cat].append({
                    "title": title,
                    "url": full_url,
                    "section": current_cat,
                })

        self.all_links["星海纪闻分类"] = categories
        total = sum(len(v) for v in categories.values())
        logger.info("  星海纪闻(分类): %d 个分类, %d 个链接", len(categories), total)
        for cat, links in categories.items():
            logger.info("    %s: %d", cat, len(links))
        return categories

    def crawl_all(self) -> dict:
        """全量爬取，返回完整站点地图"""
        logger.info("=" * 50)
        logger.info("开始爬取站点地图")
        logger.info("=" * 50)

        self.seen_urls.clear()
        self.all_links.clear()

        # 1. 图鉴一览
        logger.info("\n[图鉴一览]")
        tuji = self.crawl_tuji()

        # 2. 星海纪闻（图鉴中的入口）
        logger.info("\n[星海纪闻]")
        xinghai = self.crawl_xinghai_by_category()

        return {
            "图鉴": tuji,
            "星海纪闻": xinghai,
            "total_urls": len(self.seen_urls),
        }

    # ---- 内部方法 ----

    def _crawl_page_links(self, name: str, path: str) -> list[dict]:
        """爬取单个页面上所有有效链接"""
        url = self.session.SR_URL + path
        logger.info("爬取页面: %s (%s)", name, url)

        resp = self.session.get(url)
        if not resp:
            return []

        soup = WikiParser.parse(resp.text)
        if not soup:
            return []

        content = WikiParser.get_main_content(soup)
        if not content:
            return []

        links = []
        for a_tag in content.find_all("a", href=True):
            href = a_tag["href"]
            title = a_tag.get_text(strip=True)
            if self._is_valid_world_link(href, title):
                full_url = "https://wiki.biligame.com" + href
                if full_url not in self.seen_urls:
                    self.seen_urls.add(full_url)
                    links.append({
                        "title": title,
                        "url": full_url,
                    })
        return links

    def _is_valid_world_link(self, href: str, title: str) -> bool:
        """判断是否为需要收集的世界相关链接"""
        if not href.startswith("/sr/"):
            return False
        if not title or len(title) < 2:
            return False

        # 排除特殊页面
        excluded = [
            "/%E5%88%86%E7%B1%BB", "/%E5%B8%AE%E5%8A%A9", "/%E7%89%B9%E6%AE%8A",
            "/%E6%A8%A1%E6%9D%BF", "/%E6%96%87%E4%BB%B6",
            "index.php", "action=edit", "action=history",
            "#",
        ]
        if any(f in href for f in excluded):
            return False

        # 排除导航短标题
        nav_titles = {"首页", "编辑", "刷新", "查看历史", "取消", "编", "刷",
                      "跳到导航", "跳到搜索", "页面贡献者 :",
                      "导航", "图鉴", "地图", "玩法/攻略", "扩展阅读", "其他",
                      "BWIKI首页", "创建WIKI", "BWIKI客服", "BWIKI君",
                      }
        if title in nav_titles:
            return False

        return True


def print_sitemap(sitemap: dict):
    """打印站点地图摘要"""
    print("\n" + "=" * 60)
    print("站点地图摘要")
    print("=" * 60)

    total = 0
    if "图鉴" in sitemap:
        print("\n📋 图鉴一览:")
        for cat, links in sitemap["图鉴"].items():
            print(f"  {cat}: {len(links)} 个链接")
            total += len(links)

    if "星海纪闻" in sitemap:
        print("\n🌍 星海纪闻:")
        for cat, links in sitemap["星海纪闻"].items():
            print(f"  {cat}: {len(links)} 个链接")
            total += len(links)

    print(f"\n总计: {total} 个唯一 URL")
    print(f"去重总计: {sitemap.get('total_urls', 0)}")
