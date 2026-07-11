"""
多线程批量爬虫 — 爬取站点地图中的所有页面
"""
import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.session import AdaptiveSession
from core.parser import WikiParser

logger = logging.getLogger("updater.batch")


class RateLimiter:
    """线程安全的请求间隔控制器"""

    def __init__(self, min_interval: float = 1.0):
        self.min_interval = min_interval
        self._last_time = 0.0
        self._lock = threading.Lock()

    def wait(self):
        with self._lock:
            elapsed = time.time() - self._last_time
            if elapsed < self.min_interval:
                time.sleep(self.min_interval - elapsed)
            self._last_time = time.time()


class BatchCrawler:
    """多线程批量爬虫"""

    def __init__(self, num_workers: int = 8, delay: float = 1.0,
                 output_dir: str = "crawl_output"):
        self.num_workers = num_workers
        self.rate_limiter = RateLimiter(min_interval=delay / max(1, num_workers // 2))
        self.output_dir = output_dir
        self.session = AdaptiveSession(delay=delay, adaptive=True)
        self.results: dict[str, list[dict]] = {}
        self.stats = {"success": 0, "failed": 0, "skipped": 0, "total": 0}
        self._lock = threading.Lock()
        self._progress_lock = threading.Lock()
        self._progress = {"done": 0, "total": 0}

    def crawl_sitemap(self, sitemap_path: str):
        """从站点地图 JSON 文件爬取所有页面"""
        with open(sitemap_path, "r", encoding="utf-8") as f:
            sitemap = json.load(f)

        # 收集所有 URL
        all_urls = []
        for category, entries in sitemap.items():
            if category == "total_urls":
                continue
            if isinstance(entries, dict):
                for subcat, links in entries.items():
                    if isinstance(links, list):
                        for link in links:
                            url = link.get("url", "") if isinstance(link, dict) else link
                            if url:
                                all_urls.append((category, subcat, url, link.get("title", "")))
            elif isinstance(entries, list):
                for link in entries:
                    url = link.get("url", "") if isinstance(link, dict) else link
                    if url:
                        all_urls.append((category, "", url, link.get("title", "")))

        self.stats["total"] = len(all_urls)
        self._progress["total"] = len(all_urls)
        logger.info("共 %d 个 URL，启动 %d 个线程", len(all_urls), self.num_workers)

        # 按分类初始化结果
        for cat, subcat, url, title in all_urls:
            if cat not in self.results:
                self.results[cat] = {}
            if subcat not in self.results[cat]:
                self.results[cat][subcat] = []

        # 确保输出目录
        os.makedirs(self.output_dir, exist_ok=True)

        # 多线程爬取
        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            futures = {
                executor.submit(self._crawl_one, cat, subcat, url, title): (cat, subcat, url)
                for cat, subcat, url, title in all_urls
            }

            for future in as_completed(futures):
                cat, subcat, url = futures[future]
                try:
                    result = future.result()
                    with self._lock:
                        if result:
                            self.results[cat][subcat].append(result)
                            self.stats["success"] += 1
                        else:
                            self.stats["failed"] += 1
                except Exception as e:
                    with self._lock:
                        self.stats["failed"] += 1
                    logger.error("异常: %s — %s", url, e)

                with self._progress_lock:
                    self._progress["done"] += 1
                    done = self._progress["done"]
                    total = self._progress["total"]
                    if done % 50 == 0 or done == total:
                        logger.info("进度: %d/%d (成功 %d, 失败 %d)",
                                    done, total, self.stats["success"], self.stats["failed"])

        # 保存结果
        self._save_results()
        self._print_summary()

    def _crawl_one(self, category: str, subcategory: str,
                   url: str, title: str) -> Optional[dict]:
        """爬取单个页面，返回提取的文本"""
        self.rate_limiter.wait()

        resp = self.session.get(url)
        if not resp:
            return None

        soup = WikiParser.parse(resp.text)
        if not soup:
            return None

        content = WikiParser.get_main_content(soup)
        if not content:
            return None

        page_title = WikiParser.get_page_title(soup)
        update_date = WikiParser.extract_update_date(soup)

        # 提取纯文本
        text = WikiParser.get_text_clean(content)

        return {
            "url": url,
            "title": title or page_title,
            "page_title": page_title,
            "update_date": update_date,
            "text": text,
            "category": category,
            "subcategory": subcategory,
        }

    def _save_results(self):
        """保存爬取结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 保存完整 JSON
        json_path = os.path.join(self.output_dir, f"crawl_result_{timestamp}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        logger.info("结果已保存: %s", json_path)

        # 按分类保存文本文件
        for cat, subcats in self.results.items():
            for subcat, entries in subcats.items():
                if not entries:
                    continue
                lines = []
                for entry in entries:
                    lines.append(f"# {entry.get('title', '')}")
                    if entry.get("update_date"):
                        lines.append(f"# 更新日期：{entry['update_date']}")
                    lines.append("")
                    lines.append(entry.get("text", ""))
                    lines.append("")
                    lines.append("---")
                    lines.append("")

                text = "\n".join(lines)
                safe_cat = cat.replace("/", "_").replace("\\", "_")
                if subcat:
                    filename = f"{safe_cat}_{subcat}.txt"
                else:
                    filename = f"{safe_cat}.txt"

                filepath = os.path.join(self.output_dir, filename)
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(text)
                logger.info("  写入: %s (%d 字符)", filename, len(text))

    def _print_summary(self):
        logger.info("=" * 50)
        logger.info("批量爬取完成")
        logger.info("=" * 50)
        logger.info("  总计:    %d", self.stats["total"])
        logger.info("  成功:    %d", self.stats["success"])
        logger.info("  失败:    %d", self.stats["failed"])
        logger.info("  跳过:    %d", self.stats["skipped"])
        logger.info("  输出目录: %s", self.output_dir)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="多线程批量爬虫")
    parser.add_argument("sitemap", help="站点地图 JSON 路径")
    parser.add_argument("--workers", type=int, default=8, help="线程数")
    parser.add_argument("--delay", type=float, default=1.0, help="请求间隔")
    parser.add_argument("--output", default="crawl_output", help="输出目录")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s [%(levelname)s] %(message)s",
                        datefmt="%H:%M:%S")

    crawler = BatchCrawler(
        num_workers=args.workers,
        delay=args.delay,
        output_dir=args.output,
    )
    crawler.crawl_sitemap(args.sitemap)


if __name__ == "__main__":
    main()
