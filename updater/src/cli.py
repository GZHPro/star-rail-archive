#!/usr/bin/env python
"""
崩铁 WIKI 数据更新器 — CLI 入口

用法:
    python cli.py --all                          # 全量更新
    python cli.py --missions                     # 只更新任务
    python cli.py --books                        # 只更新书架
    python cli.py --encyclopedia                 # 只更新百科
    python cli.py --test --all                   # 测试模式（写入 data_test）
    python cli.py --output D:\\data --all         # 指定输出目录
    python cli.py --delay 2.0 --all              # 自定义请求间隔
    python cli.py --overwrite --missions         # 覆盖已有任务
    python cli.py --full --missions              # 全量刷新（不走增量）
"""
import argparse
import logging
import os
import signal
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.config import Config
from updater import WikiUpdater


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )


def main():
    parser = argparse.ArgumentParser(
        description="崩铁 WIKI 数据更新器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python cli.py --all                    全量更新
  python cli.py --missions               只更新任务
  python cli.py --test --all             测试模式
  python cli.py -o D:\\data --all         指定输出目录
  python cli.py --delay 2 --all          设置请求间隔
  python cli.py --overwrite --missions   覆盖已有任务
  python cli.py --full --missions        全量爬取任务
        """,
    )

    # 动作
    parser.add_argument("--all", action="store_true", help="更新全部数据")
    parser.add_argument("--missions", action="store_true", help="更新任务剧情")
    parser.add_argument("--books", action="store_true", help="更新书架读物")
    parser.add_argument("--encyclopedia", action="store_true", help="更新百科词条")

    # 模式
    parser.add_argument("--test", action="store_true", help="测试模式（写入 data_test）")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已有任务")
    parser.add_argument("--full", action="store_true", help="全量刷新（不走增量）")
    parser.add_argument("--no-resume", action="store_true", help="禁用断点续传，重新开始")

    # 配置
    parser.add_argument("-o", "--output", help="输出目录")
    parser.add_argument("--delay", type=float, help="请求间隔（秒）")
    parser.add_argument("--category", nargs="+", help="指定任务分类，如 开拓续闻 同行任务")
    parser.add_argument("--config", default="", help="配置文件路径")
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志")

    args = parser.parse_args()

    # 没指定任何动作
    if not any([args.all, args.missions, args.books, args.encyclopedia]):
        parser.print_help()
        print("\n请指定要更新的内容：--all / --missions / --books / --encyclopedia")
        sys.exit(1)

    setup_logging(args.verbose)

    # 配置
    config_path = args.config or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config.json"
    )
    config = Config(config_path)

    if args.output:
        config.output_dir = args.output
    if args.delay:
        config.set("delay", args.delay)
    if args.overwrite:
        config.overwrite = True
    if args.full:
        config.mode = "full"
    if args.test:
        config.test_mode = True
    if args.no_resume:
        config.resume = False
        from core.output import OutputManager
        OutputManager(config.output_dir, test_mode=config.test_mode,
                      test_output_dir=config.test_output_dir).clear_resume()

    # Ctrl+C 支持
    signal.signal(signal.SIGINT, WikiUpdater._signal_handler)

    # 执行
    updater = WikiUpdater(config)

    if args.all:
        updater.update_all(categories=args.category)
    else:
        updater.warmup()
        if args.missions:
            updater.update_missions(categories=args.category,
                                    force_full=args.full)
        if args.books:
            updater.update_books()
        if args.encyclopedia:
            updater.update_encyclopedia()
        updater._print_summary()


if __name__ == "__main__":
    main()
