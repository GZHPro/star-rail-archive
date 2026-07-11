# 崩铁 WIKI 数据更新器 — 设计文档

## 概述

工具用于增量更新本地缓存的崩坏：星穹铁道 Wiki 数据（biligame）。支持 CLI / GUI 双模式，测试模式不覆盖原文件。

数据来源：https://wiki.biligame.com/sr/ 及其子页面。

## 项目结构

```
E:\final_complete\updater\
├── core/
│   ├── __init__.py
│   ├── session.py         # 网络请求 + 重试 + 自适应限速
│   ├── parser.py          # HTML 解析工具类
│   ├── config.py          # 配置管理
│   └── output.py          # 输出路径管理（正式/测试/备份）
├── crawlers/
│   ├── __init__.py
│   ├── mission_index.py   # 任务索引页爬虫
│   ├── mission_detail.py  # 任务详情页爬虫
│   ├── books.py           # 书架爬虫
│   └── encyclopedia.py    # 百科类爬虫
├── formatters/
│   ├── __init__.py
│   ├── mission_formatter.py
│   ├── books_formatter.py
│   └── encyclopedia_formatter.py
├── cli.py                 # CLI 入口
├── gui.py                 # GUI 入口（tkinter）
├── config.json            # 默认配置
└── requirements.txt
```

## 核心流程

### 1. 索引先行
爬取任务分类页面（开拓任务、开拓续闻等 7 个入口），抽取所有任务链接 → 生成最新的链接索引。

### 2. 对比
将新索引与本地已有索引对比，找出新增/变更的页面。

### 3. 增量爬取
- 任务：按版本号过滤，只爬本地没有的新任务（默认跳过已存在的）
- 书架：全量重爬，补充新增书架条目
- 百科：检查页面更新日期，有变动则重爬

### 4. 格式化输出
将原始 HTML 解析为匹配现有格式的文本/JSON，写入目标目录。

## 数据源 URL 映射

### 任务分类入口
| 分类 | URL |
|------|-----|
| 开拓任务 | /sr/%E5%BC%80%E6%8B%93%E4%BB%BB%E5%8A%A1 |
| 开拓续闻 | /sr/%E5%BC%80%E6%8B%93%E7%BB%AD%E9%97%BB |
| 同行任务 | /sr/%E5%90%8C%E8%A1%8C%E4%BB%BB%E5%8A%A1 |
| 冒险任务 | /sr/%E5%86%92%E9%99%A9%E4%BB%BB%E5%8A%A1 |
| 活动任务 | /sr/%E6%B4%BB%E5%8A%A8%E4%BB%BB%E5%8A%A1 |
| 日常任务 | /sr/%E6%97%A5%E5%B8%B8%E4%BB%BB%E5%8A%A1 |
| 交互事件 | /sr/%E4%BA%A4%E4%BA%92%E4%BA%8B%E4%BB%B6 |

### 其他数据源
| 数据 | URL |
|------|-----|
| 书架 | /sr/%E4%B9%A6%E6%9E%B6 |
| 星海纪闻 | /sr/%E6%98%9F%E6%B5%B7%E7%BA%AA%E9%97%BB |
| 专有名词 | /sr/%E4%B8%93%E6%9C%89%E5%90%8D%E8%AF%8D |
| 互动文本 | /sr/%E4%BA%92%E5%8A%A8%E6%96%87%E6%9C%AC |
| 过场提示 | /sr/%E8%BF%87%E5%9C%BA%E6%8F%90%E7%A4%BA |

## 输出格式匹配

### missions.json
现有格式：`{version, source, count, missions: [{mission_id, title, chapter, sub_chapter, category, region, mission_type, level, version, description, rewards, cast, summary, content_lines: [{kind, speaker, text, section}], speakers, start_line, end_line}]}`

### categories/*.txt
现有格式：章节标题 + 分隔线 + 任务条目（含地区、类型、等级、版本、描述、奖励、剧情内容）

### 书架文件
`!!全部书架.txt`：逐条书架内容原文
`!!按分类归总.txt`：分类归总的书名列表

### 百科类 .txt
各自保持现有文本格式

## 配置 (config.json)

```json
{
  "base_url": "https://wiki.biligame.com/sr",
  "output_dir": "E:\\final_complete\\data",
  "test_output_dir": "E:\\final_complete\\data_test",
  "delay": 1.0,
  "adaptive_delay": true,
  "min_delay": 0.5,
  "max_delay": 5.0,
  "max_retries": 3,
  "overwrite": false,
  "user_agent": "Mozilla/5.0 ..."
}
```

## GUI 设计

tkinter 窗口：
- 左侧：数据分类勾选列表（带全选/取消）
- 右侧操作区：输出路径选择、间隔设置、测试模式、开始按钮
- 底部：进度条 + 日志面板

## 安全机制

- 测试模式 → 输出到 data_test/，不影响原文件
- 正式更新前自动备份旧数据
- 断点续爬（记录已完成的 URL）
