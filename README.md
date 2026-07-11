# 星穹铁道剧情档案室

> 崩坏：星穹铁道 剧情查看 + Wiki 图鉴 + AI 问答 一体化工具
>
> **当前版本：v3.0**（2026-07-10）— 代码重构 + 移动端体验优化
>
> 基于 FastAPI + HTMX + Jinja2 构建，数据来自 [biligame WIKI](https://wiki.biligame.com/sr/)

---

## 功能一览

### 📖 剧情浏览

- **三级导航**：分类 ▶ 子章节 ▶ 任务，7 大分类 / 585+ 任务
- **气泡视图**：仿游戏对话框风格，角色配色、选项、过场动画专用样式
- **剧本视图**：紧凑文本排版，适合快速扫读
- **任务元信息**：地区、类型、开放等级、版本、奖励、出场角色
- **前后任务跳转**：同分类内快速翻页

### 🔍 多维搜索

- **全文搜索**：标题 + 描述 + 梗概 + 对话 + 旁白，命中高亮
- **台词搜索**：仅限角色对话
- **角色搜索**：按角色名列出全部出场
- **筛选**：按分类 / 地区 / 版本
- **任务标题过滤**：侧栏实时过滤

### 👤 角色图鉴

- **角色索引**：按对话数排序，卡片墙 + 印象色
- **角色详情**：阵营、命途、元素、全部台词（按任务分组）
- **角色统计 Top 50**：柱状图 + 分段统计
- **角色故事**：完整角色档案
- **关系网络**：力导向关系图

### 🗺️ Wiki 图鉴

| 页面 | 说明 |
|------|------|
| 时间线 | 全版本更新时间线 |
| 角色 | 角色卡片索引（分页 / 搜索） |
| 统计 | 角色台词数排行 Top 50 |
| 地区 | 按地区浏览任务 |
| 阵营 | 11 大阵营详情与成员 |
| 命途 | 9 大命途详情与角色 |
| 奖励 | 按物品 / 版本 / 分类统计 |
| 关系图 | 角色关系力导向图 |
| 书架 | 游戏内书籍（按分类 / 地区） |
| 纪闻 | 世界设定（星海纪闻 / 专有名词等） |
| 书签 | 用户收藏的任务 |
| 全文 | 高级全文搜索页 |

### 🤖 AI 问答

- 自然语言查询剧情、角色、地区、版本等信息
- 混合检索（TF-IDF 关键词 + 向量）自动获取上下文
- 13 个内置工具函数：查询任务 / 角色 / 台词 / 关系 / 书籍 / 纪闻等
- 流式输出（SSE）
- 支持 OpenAI、智谱、DeepSeek、Kimi 及自定义 API
- API Key 加密存储（PBKDF2 + XOR）

### 🔖 持久化

- 阅读进度自动记忆（下次打开回到原位）
- 已读标记（侧栏 ✓）
- 书签 + 备注
- 角色收藏

### 📥 导出

- 单任务导出 Markdown / TXT
- 搜索结果导出 Markdown / TXT
- 角色台词导出

---

## 快速开始

### 环境要求

- Python 3.10+
- Windows / Linux / macOS

### 启动剧情查看器

```bash
cd E:\final_complete
python -m uvicorn web.server:app --host 127.0.0.1 --port 8615
```

浏览器打开 `http://127.0.0.1:8615`

Windows 下可直接双击 **启动剧情查看器.bat**。

### 启动数据更新器

```bash
cd E:\final_complete\updater\src
python cli.py --all          # 正式更新全部数据
python cli.py --test --all   # 测试模式（写入 data_test）
python gui.py                # 图形界面
```

Windows 下可使用对应 `.bat` 脚本。

---

## 项目结构

```
final_complete/
├── web/                          # Web 应用
│   ├── server.py                 # FastAPI 入口（~1940 行，41 个路由）
│   ├── start.sh                  # Linux 启动脚本
│   ├── static/
│   │   ├── css/
│   │   │   ├── design-system.css # 设计令牌（色彩/字体/间距/动效）v3.0
│   │   │   ├── layout.css        # 布局 + 移动端响应式（768/480 断点）
│   │   │   └── components.css    # 组件库（v3.0 重构，1113 行，1 个 !important）
│   │   ├── icons/sprite.svg      # Lucide 图标 sprite（75 个图标，24KB）
│   │   └── js/
│   │       ├── app.js            # HTMX + 前端交互 + 星空 + 页面切换动画
│   │       └── ai-chat.js        # AI 问答前端
│   └── templates/
│       ├── base.html             # 主外壳（侧栏 + 内容区 + AI 面板）
│       ├── icons.html            # Jinja2 图标宏（icon / icon_text）
│       ├── icons/sprite.svg      # Jinja2 include 用的 sprite 副本
│       ├── index.html            # 首页仪表盘
│       ├── sidebar.html          # 侧栏导航
│       ├── mission.html          # 任务详情
│       └── wiki/                 # 20+ Wiki 页面模板
│
├── updater/                      # 数据更新器
│   ├── src/
│   │   ├── cli.py                # 命令行入口
│   │   ├── gui.py                # tkinter 图形界面
│   │   ├── updater.py            # 主协调器
│   │   ├── core/                 # 公共组件（会话/解析/配置/输出）
│   │   ├── crawlers/             # 爬虫（任务/书架/百科）
│   │   └── formatters/           # 输出格式化
│   └── config.json               # 默认配置
│
├── data/                         # 生产数据
│   ├── missions.json             # 结构化任务缓存（~24MB）
│   ├── categories/               # 分类原始文本
│   ├── backup/                   # 自动备份
│   └── ...                       # 书籍/百科等
│
├── paths.py                      # 统一路径解析（v3.0 新增）
├── parser.py                     # 任务文本解析器
├── styles.py                     # 角色配色 + Markdown 转义（v3.0 清理，118 行）
├── state.py                      # 状态持久化
├── ai_assistant.py               # AI 问答模块（TF-IDF + 工具调用 + 流式）
├── books.py / lore.py            # 书籍/纪闻数据模块
├── character_stories.py          # 角色故事数据模块
│
├── 启动剧情查看器.bat             # Windows 启动脚本
├── 启动更新器(测试模式).bat
├── 启动更新器(正式更新).bat
├── 启动更新器(GUI).bat
│
├── README.md                     # 本文件
└── CHANGELOG.md                  # 更新日志
```

---

## 数据来源

- **源站**: [biligame 崩坏星穹铁道 WIKI](https://wiki.biligame.com/sr/)
- **更新方式**: 增量爬虫（索引对比 + 版本过滤 + 断点续爬）
- **数据规模**: 585 任务 / 1639 角色 / 70000+ 句对话 / 4 部百科 / 8 地区 / 28 版本

---

## 技术栈

| 组件 | 技术 |
|------|------|
| Web 框架 | FastAPI |
| 前端交互 | HTMX + Vanilla JS |
| 模板 | Jinja2（autoescape=False，手动转义） |
| CSS | 原生 CSS（设计令牌 + 玻璃态 + Warp 动画 + 响应式） |
| 图标 | Lucide Icons（SVG sprite，75 个图标） |
| 服务器 | Uvicorn |
| 数据解析 | 正则表达式 + BeautifulSoup |
| 爬虫 | requests + BeautifulSoup + lxml |
| 向量搜索 | TF-IDF（纯 Python，无外部依赖） |
| AI 接口 | OpenAI 兼容 API（支持智谱/DeepSeek/Kimi/自定义） |
| GUI | tkinter |
| 加密 | PBKDF2-HMAC-SHA256 + XOR |
| 路径解析 | paths.py（统一，兼容 PyInstaller 打包） |

---

## 使用技巧

1. **快速跳转**：侧栏搜索框输入角色/任务名
2. **沉浸阅读**：气泡视图 + 全屏
3. **扫读**：切换剧本视图
4. **考据**：角色搜索 → 台词列表 → 导出
5. **浏览百科**：纪闻页面查看星神、命途等设定
6. **AI 提问**：例如「开拓任务中丹恒出场了多少次？」
7. **恢复阅读**：首页「继续阅读」按钮或侧栏底部

---

## 常见问题

**Q: 端口被占用？**
A: 设置环境变量 `STAR_RAIL_HOST` / `STAR_RAIL_PORT`，或修改 `server.py` 底部。

**Q: 数据需要手动刷新吗？**
A: 运行更新器即可增量更新。流程图：`启动更新器(正式更新).bat`

**Q: 浏览器打开空白？**
A: 检查终端输出。首次启动需等待数据加载（约 1-2 秒）。

**Q: AI 问答不可用？**
A: 进入 AI 页面 → 配置 API Key → 测试连接。

---

## 版本历史

| 版本 | 日期 | 主要更新 |
|------|------|----------|
| **v3.0** | 2026-07-10 | 代码重构（components.css 重写 + styles.py 清理 + paths.py 统一）+ 移动端体验优化 |
| v2.6.1 | 2026-07-10 | 全站审查修复 4 个 bug + 版本号统一 |
| v2.6 | 2026-07-10 | Lucide 图标系统全面替换 emoji（75 个 SVG sprite） |
| v2.5.1 | 2026-07-10 | 版本柱高度修复（服务端渲染 px + no-cache 头） |
| v2.5 | 2026-07-10 | AI 输出 + 流式 + 版本分布图三处 bug 修复 |
| v2.4 | 2026-07-10 | Timeline 重构（Stellar Spine）+ 精细页面切换动画（Warp） |
| v2.3 | 2026-07-10 | Stellar Radiance 视觉升级（设计系统 v3.0 + 星空 + 轨道环） |
| v2.2 | 2026-07-09 | API Key 加密 + 断点续爬 + 自适应加速 + GUI 开始/停止 |
| v2.1 | 2026-07-08 | AI 问答模块 + 关系图 + 角色故事 + 统计 + 导出 |
| v2.0 | 2026-07-07 | Streamlit → FastAPI + HTMX + Jinja2 迁移 |
| v1.0 | 2026-07-06 | 初始版本（Streamlit 单页应用） |

详细更新日志见 [CHANGELOG.md](CHANGELOG.md)。
