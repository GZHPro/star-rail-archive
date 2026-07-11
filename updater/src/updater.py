"""
崩铁 WIKI 数据更新器 — 主逻辑
"""
import logging
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.session import AdaptiveSession
from core.config import Config
from core.output import OutputManager
from crawlers.mission_index import MissionIndexCrawler
from crawlers.mission_detail import MissionDetailCrawler
from crawlers.books import BooksCrawler
from crawlers.encyclopedia import EncyclopediaCrawler
from formatters.mission_formatter import MissionFormatter
from formatters.books_formatter import BooksFormatter
from formatters.encyclopedia_formatter import EncyclopediaFormatter, ENCYCLOPEDIA_FILENAMES

logger = logging.getLogger("updater")


class WikiUpdater:
    """主更新器 — 协调爬虫、格式化、输出"""

    _interrupted = False

    @classmethod
    def _signal_handler(cls, signum, frame):
        cls._interrupted = True
        logger.warning("\n收到中断信号，将在当前任务完成后停止（下次可断点续传）")

    def __init__(self, config: Config):
        self.config = config
        self.session = AdaptiveSession(
            delay=config.delay,
            min_delay=config.get("min_delay", 0.1),
            max_delay=config.get("max_delay", 5.0),
            max_retries=config.get("max_retries", 3),
            adaptive=config.adaptive_delay,
        )
        self.output = OutputManager(
            output_dir=config.output_dir,
            test_mode=config.test_mode,
            test_output_dir=config.test_output_dir,
            backup=not config.test_mode,
        )

        self.index_crawler = MissionIndexCrawler(self.session)
        self.detail_crawler = MissionDetailCrawler(self.session)
        self.books_crawler = BooksCrawler(self.session)
        self.encyclopedia_crawler = EncyclopediaCrawler(self.session)

        self.stats = {"missions": 0, "books": 0, "encyclopedia": 0}

    def warmup(self) -> bool:
        logger.info("正在预热...")
        return self.session.warmup()

    def update_missions(self, categories: Optional[list[str]] = None,
                        force_full: bool = False) -> int:
        """更新任务数据"""
        logger.info("=" * 40)
        logger.info("开始更新任务数据")
        logger.info("=" * 40)

        # 1. 爬取索引
        logger.info("第1步: 爬取分类索引...")
        new_index = self.index_crawler.crawl_all(categories)
        if not new_index:
            logger.warning("未获取到任何分类索引")
            return 0

        old_index = self.output.read_json("all_types_links.json") or {}
        self.output.write_json("all_types_links.json", new_index)

        # 2. 对比索引
        if force_full or self.config.mode == "full":
            new_missions_list = []
            for cat, missions in new_index.items():
                for m in missions:
                    new_missions_list.append({**m, "category": cat})
        else:
            new_missions_list = MissionIndexCrawler.compare_indexes(old_index, new_index)

        if not new_missions_list:
            logger.info("没有新任务需要更新")
            return 0

        logger.info("第2步: 爬取 %d 个任务详情...", len(new_missions_list))

        # 3. 爬取详情
        new_missions = []
        for i, m in enumerate(new_missions_list):
            logger.info("  [%d/%d] %s", i + 1, len(new_missions_list), m["title"])
            detail = self.detail_crawler.parse_mission(
                m["url"], category=m.get("category", ""),
                section=m.get("section", "")
            )
            if detail:
                new_missions.append(detail)

        # 4. 合并
        existing = self.output.read_json("missions.json")
        if existing and "missions" in existing:
            merged = MissionFormatter.merge_missions(
                existing["missions"], new_missions,
                overwrite=self.config.overwrite
            )
        else:
            merged = new_missions

        # 5. 写 missions.json
        missions_data = MissionFormatter.format_missions_json(merged, source=self.config.output_dir)
        self.output.write_json("missions.json", missions_data)

        # 6. 写 categories/*.txt
        cat_dir = "categories"
        by_category: dict[str, list] = {}
        for m in merged:
            cat = m.get("category", "") or m.get("chapter", "")
            by_category.setdefault(cat, []).append(m)

        for cat, missions in by_category.items():
            filename = MissionFormatter.CATEGORY_FILENAME.get(cat, f"{cat}.txt")
            content = MissionFormatter.format_category_txt(cat, missions)
            self.output.write_text(filename, content, subdir=cat_dir)

        count = len(new_missions)
        self.stats["missions"] = count
        logger.info("任务更新完成: %d 个新任务", count)
        return count

    def update_books(self) -> int:
        """更新书架数据"""
        logger.info("=" * 40)
        logger.info("开始更新书架数据")
        logger.info("=" * 40)

        all_books, categories = self.books_crawler.crawl()
        if not all_books and not categories:
            logger.warning("书架爬取结果为空")
            return 0

        existing_all = self.output.read_text("!!全部书架.txt")
        merged_all = BooksFormatter.merge_all_books(existing_all, all_books)
        self.output.write_text("!!全部书架.txt", merged_all)

        existing_cat = self.output.read_text("!!按分类归总.txt")
        merged_cat = BooksFormatter.merge_categories(existing_cat, categories)
        self.output.write_text("!!按分类归总.txt", merged_cat)

        count = all_books.count("【") if all_books else 0
        self.stats["books"] = count
        logger.info("书架更新完成: %d 个条目", count)
        return count

    def update_encyclopedia(self) -> int:
        """更新百科类数据"""
        logger.info("=" * 40)
        logger.info("开始更新百科数据")
        logger.info("=" * 40)

        results = self.encyclopedia_crawler.crawl_all()
        count = 0

        for name, content in results.items():
            filename = ENCYCLOPEDIA_FILENAMES.get(name, f"{name}.txt")
            existing = self.output.read_text(filename)
            if EncyclopediaFormatter.should_update(existing, content):
                self.output.write_text(filename, content)
                count += 1
                logger.info("  更新: %s", name)
            else:
                logger.info("  无需更新: %s", name)

        self.stats["encyclopedia"] = count
        return count

    def update_all(self, categories: Optional[list[str]] = None,
                   include_missions: bool = True,
                   include_books: bool = True,
                   include_encyclopedia: bool = True) -> dict:
        if not self.warmup():
            logger.error("预热失败，停止更新")
            return self.stats

        if include_missions:
            self.update_missions(categories)
        if include_books:
            self.update_books()
        if include_encyclopedia:
            self.update_encyclopedia()

        self._print_summary()
        return self.stats

    def _print_summary(self):
        logger.info("=" * 40)
        logger.info("更新完成摘要")
        logger.info("=" * 40)
        logger.info("  任务:     %d 个新", self.stats["missions"])
        logger.info("  书架:     %d 个条目", self.stats["books"])
        logger.info("  百科:     %d 个页面", self.stats["encyclopedia"])
        logger.info("  输出目录: %s", self.output.actual_output_dir)
