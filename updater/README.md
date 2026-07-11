# 崩坏：星穹铁道 WIKI 数据更新器

从 [biligame WIKI](https://wiki.biligame.com/sr/) 增量更新本地缓存的任务剧情、书架读物、百科词条数据。

## 目录结构

```
src/
├── core/              # 公共组件
│   ├── session.py     # 自适应限速 HTTP 请求
│   ├── parser.py      # HTML 解析工具
│   ├── config.py      # 配置管理
│   └── output.py      # 输出/备份/测试模式
├── crawlers/          # 数据源爬虫
│   ├── mission_index.py    # 任务分类索引
│   ├── mission_detail.py   # 任务详情 / 系列页递归
│   ├── books.py            # 书架读物
│   └── encyclopedia.py     # 百科词条
├── formatters/        # 输出格式化
│   ├── mission_formatter.py
│   ├── books_formatter.py
│   └── encyclopedia_formatter.py
├── updater.py         # 主协调器
├── cli.py             # 命令行
├── gui.py             # 图形界面 (tkinter)
└── config.json        # 默认配置
```

## 快速开始

```bash
cd src

# 测试模式（写入 E:\final_complete\data_test，不碰原数据）
python cli.py --test --missions

# 正式更新全部
python cli.py --all

# 只更新书架
python cli.py --books

# GUI 模式
python gui.py
```

### CLI 选项

| 参数 | 说明 |
|------|------|
| `--all` | 更新全部数据 |
| `--missions` | 只更新任务剧情 |
| `--books` | 只更新书架读物 |
| `--encyclopedia` | 只更新百科词条 |
| `--test` | 测试模式（写入 data_test） |
| `--overwrite` | 覆盖已有任务 |
| `--full` | 全量刷新（不走增量） |
| `-o DIR` | 指定输出目录 |
| `--delay N` | 请求间隔（秒） |
| `--category 开拓续闻 同行任务` | 指定任务分类 |
| `-v` | 详细日志 |

## 数据源

| 类型 | 入口页 | 输出文件 |
|------|--------|---------|
| 任务剧情 | 首页 → 任务导航（7分类） | `missions.json` + `categories/*.txt` |
| 书架读物 | `/sr/书架` | `!!全部书架.txt` + `!!按分类归总.txt` |
| 百科词条 | `/sr/星海纪闻` 等 | `星海纪闻.txt` 等 |

> 默认配置的输出目录为 `E:\final_complete\data\`，可在 `config.json` 中修改。

## 增量更新原理

1. **索引先行** — 爬取分类页，生成最新链接索引
2. **对比去重** — 与本地索引对比，只爬新增页面
3. **版本过滤** — 按任务版本号跳过已爬取的内容
4. **合并写入** — 新数据合并到本地，备份旧文件
