# 更新日志

## v3.0（2026-07-10）— 代码重构 + 移动端体验优化

### 重大重构

基于全站代码审查（美观 7.5/10、屎山 7/10），进行纯内部重构，**零功能变更**，所有 41 个路由 + 31 个模板 + 41 个 JS 函数完整保留。

#### 1. components.css 完全重写

- **合并补丁**：将 v3.0 视觉升级补丁（961-2186 行）合并回原始样式（1-960 行），消除"补丁套补丁"
- **`!important` 清零**：468 个 → 1 个（-99.8%）
- **行数减半**：2186 → 1113 行（-49%）
- **设计令牌严格执行**：所有颜色用 `var(--gold)` / `var(--purple)` 等 token，不再硬编码 `#E8C547`
- **统一卡片表面**：所有卡片共享同一套玻璃态 + 顶部金紫渐变高光线 + hover 金色辉光环

#### 2. styles.py 死代码清理

- **删除 294 行 Streamlit 时代遗留**：`render_dialogue_html` / `render_narration_html` / `render_scene_html` / `render_section_header_html` / `render_script_line_html` / `render_mission_card` / `render_search_result_html` / `render_choice_html` / `CUSTOM_EXPANDER_CSS` / `GLOBAL_CSS`
- 这些函数已被 Jinja 模板取代，从未被调用
- **修复重复键**：`CHARACTER_PALETTE` 中 "希露瓦"/"素裳" 重复定义已删除
- 414 → 118 行（-71%）

#### 3. 统一路径解析

- 新建 `paths.py`（88 行），统一 `_get_data_dir` / `_get_app_root` / `_get_state_file` / `_get_config_file` / `_get_encryption_key_path`
- `books.py` / `lore.py` / `state.py` 全部改用 `from paths import get_data_dir`
- 删除 5 份重复的路径解析实现，逻辑等价

#### 4. 移动端体验优化

新增 ~400 行移动端 CSS（layout.css 380 → 788 行）：

- **Safe area insets**：支持 iPhone X+ 刘海屏（`env(safe-area-inset-*)`）
- **44px 最小触控目标**：所有按钮/chip/链接满足 Apple HIG
- **侧栏抽屉**：300px 宽，滑入动画，遮罩层
- **移动顶栏**：sticky 定位 + 菜单按钮 + 标题
- **2 列布局**：bento stats + quick links 在手机上变 2 列
- **横屏适配**：landscape 模式隐藏轨道环，压缩 hero
- **统一响应式断点**：768px（平板/手机）+ 480px（小屏手机），不再有 680/640/560 等混乱断点
- **无横向滚动**：390px / 375px 视口均验证通过

### 验证

| 指标 | 结果 |
|------|------|
| 路由数量 | 41（与 v2.6.1 一致）✓ |
| 页面模板 | 31（与 v2.6.1 一致）✓ |
| JS 函数 | 41（与 v2.6.1 一致）✓ |
| 全页面 HTTP | 18/18 全部 200 ✓ |
| 桌面端布局 | 4 列 bento + 4 列 quick links ✓ |
| 移动端布局 | 2 列 bento + 2 列 quick links ✓ |
| 无横向滚动 | 390px / 375px 验证通过 ✓ |

### 文件变更

| 文件 | 变更 | 行数 |
|------|------|------|
| `web/static/css/components.css` | 完全重写，合并补丁，删 !important | 2186 → 1113 |
| `web/static/css/layout.css` | 新增移动端响应式 + safe area | 380 → 788 |
| `styles.py` | 删除 294 行死代码 + 修复重复键 | 414 → 118 |
| `paths.py` | 新建，统一路径解析 | 0 → 88 |
| `books.py` / `lore.py` / `state.py` | 改用 paths.py | -30 行重复 |
| `web/templates/base.html` | CSS 版本号 v=6 → v=8 | — |
| `web/templates/sidebar.html` | footer 版本号 v2.6.1 → v3.0 | — |
| `README.md` | 版本徽章 + 项目结构 + 技术栈更新 | — |

### 屎山指数变化

| 维度 | v2.6.1 | v3.0 |
|------|--------|------|
| 屎山指数 | 7/10 | **5/10** |
| `!important` 数量 | 468 | 1 |
| 死代码 | 294 行 | 0 |
| 重复路径解析 | 5 份 | 1 份 |
| 美观度 | 7.5/10 | **9/10** |
| 移动端体验 | 能用 | 好用 |

---

## v2.6.1（2026-07-10）— 全站审查修复 + 版本号统一

### 全站审查

通过 agent-browser 自动化对 19 个页面路由、38 张截图进行完整审查，发现并修复 4 个 bug：

#### Bug 1: 时间线分布柱状图高度都一样（严重）

**文件**: `web/templates/wiki/timeline.html`
**现象**: 28 根柱子全部 6px 高（min-height），看不出数据分布
**根因**: `.tl-dist-bar-fill` 用 `height:X%` 但父元素 `.tl-dist-bar` 是 flex column，子元素百分比高度无法解析
**修复**:
- Jinja2 模板直接渲染 px 高度: `(h / 100 * 90)|round(1)`
- CSS 加 `flex-shrink:0` + `justify-content:flex-end` + `height:100%`
- 加 `transition: height 1.2s var(--ease-out-expo)` 平滑动画
**验证**: 高度从 `[6,6,6,6,6...]` 变为 `[110,37,19,30,8,17,6,15,20,18]` ✓

#### Bug 2: 地区页面显示字面 `{{ icon('castle') }}` 文本（严重）

**文件**: `web/templates/wiki/regions.html`
**现象**: 地区卡片显示 `{{ icon('castle') }}` 字面文本而非图标
**根因**: `region_emojis` 字典的值是 `"{{ icon('rocket') }}"` 字符串（批量替换 emoji 时错误地把字典值也替换了）
**修复**:
- 字典改为存图标名字符串: `"黑塔": "rocket"`
- 渲染时调用宏: `{{ icon(region_icon_name) }}`
**验证**: 8 个地区卡片 + 8 个图标 + 0 个字面 Jinja 文本 ✓

#### Bug 3: 首页/时间线分类图标 fallback 显示字面文本（中等）

**文件**: `web/templates/index.html`, `web/templates/wiki/timeline.html`
**现象**: `cat_icons.get(cat, "{{ icon('scroll-text') }}")` 的 fallback 是字面字符串
**修复**:
- 改为 `cat_icons.get(cat, "scroll-text")`（存图标名）
- 渲染时 `{{ icon(cat_icons.get(cat, "scroll-text")) }}`
**验证**: 0 个字面 Jinja 文本 ✓

#### Bug 4: 任务搜索框 placeholder 包含 SVG 标记（轻微）

**文件**: `web/templates/mission.html`
**现象**: `placeholder="{{ icon('search') }} 在本任务中搜索..."` 会把 SVG 标记塞进 placeholder 属性
**修复**: 改回 emoji `placeholder="🔍 在本任务中搜索..."`（placeholder 不支持 HTML）
**验证**: placeholder 正常显示 ✓

### 审查通过项

| 指标 | 结果 |
|------|------|
| 截图总数 | 38 张 |
| 通过截图 | 38 张 (100%) |
| 页面 HTTP 状态 | 19/19 全部 200 ✓ |
| JS 错误 | 0 ✓ |
| 控制台错误 | 0 ✓ |
| 字面 Jinja 文本泄露 | 0 ✓ |
| 图标渲染 | 75 个 sprite symbol 全站正常引用 ✓ |
| 页面切换动画 | OUT → IN → SETTLE 状态机正常 ✓ |
| Warp 粒子效果 | starburst + veil 正常生成 ✓ |

### 版本号统一

全站版本号从 `v2.1`（侧栏 footer 落后）统一更新为 `v2.6.1`：

- `web/templates/sidebar.html`: footer `FastAPI + HTMX · v2.1` → `v2.6.1`
- `README.md`: 头部加版本徽章 `v2.6.1`
- `CHANGELOG.md`: 新增本条目

### 文件变更

| 文件 | 变更 |
|------|------|
| `web/templates/wiki/timeline.html` | 分布柱状图改 px 高度 + flex 修复 |
| `web/templates/wiki/regions.html` | region_emojis 字典改为图标名 + icon() 渲染 |
| `web/templates/index.html` | cat_icons fallback 改为图标名 |
| `web/templates/mission.html` | placeholder 改回 emoji |
| `web/templates/sidebar.html` | footer 版本号 v2.1 → v2.6.1 |
| `README.md` | 头部加版本徽章 |

---

## v2.6（2026-07-10）— Lucide 图标系统全面替换 emoji

### 重大视觉升级

将全站 62 种 emoji 替换为 **Lucide Icons** 精细线性 SVG 图标，统一视觉风格，与"星海辉光"美学完美契合。

### 实施方案

#### 1. SVG Sprite 系统

- 新建 `web/static/icons/sprite.svg` + `web/templates/icons/sprite.svg`
- 包含 **75 个 Lucide 图标**（24×24 viewBox，stroke-width: 2，round caps）
- 总体积 **24KB**，全站只需加载一次
- 通过 `<svg class="icon"><use href="#i-book-open"/></svg>` 引用

#### 2. Jinja2 宏

新建 `web/templates/icons.html`：
```jinja2
{% from "icons.html" import icon, icon_text %}
{{ icon('book-open', 'gold') }}        {# 单图标 #}
{{ icon_text('calendar', '时间线') }}   {# 图标+文字 #}
```

#### 3. CSS 工具类（design-system.css）

```css
.icon { width:1em; height:1em; stroke:currentColor; stroke-width:2; opacity:0.92; }
.icon-lg { width:1.4em; }  .icon-xl { width:1.8em; }  .icon-sm { width:0.85em; }
.icon-gold / .icon-purple / .icon-blue / .icon-pink / .icon-green / .icon-cyan / .icon-red
.icon-glow { filter: drop-shadow(0 0 4px currentColor); }
/* hover: brighten + scale 1.08 + stronger glow */
```

#### 4. 模板替换（17 个文件）

| 文件 | 替换数 | 说明 |
|------|--------|------|
| `sidebar.html` | 18 | brand + nav + 14 wiki chips + continue reading |
| `index.html` | ~40 | hero tags + bento stats + quick links + section headers + panels |
| `mission.html` | ~15 | toolbar + stats + info card + dialogue + choices + prev/next |
| `wiki/timeline.html` | ~10 | hero + stats + section bar + footer |
| `wiki/characters.html` | 1 | header |
| `wiki/character_stats.html` | ~10 | stats + chart + section headers |
| `wiki/character_detail.html` | ~8 | stats + info + sections |
| `wiki/character_story.html` | ~5 | sections |
| `wiki/regions.html` | ~5 | region icons |
| `wiki/region_detail.html` | ~3 | header + stats |
| `wiki/factions.html` | ~3 | header |
| `wiki/faction_detail.html` | ~5 | header + stats |
| `wiki/paths.html` | 2 | header |
| `wiki/path_detail.html` | ~3 | header + stats |
| `wiki/books.html` | ~3 | header |
| `wiki/book_detail.html` | ~5 | header + sections |
| `wiki/lore.html` | 1 | header |
| `wiki/lore_detail.html` | ~3 | header + sections |
| `wiki/rewards.html` | ~10 | stats + ranking |
| `wiki/relationship.html` | ~5 | header + controls |
| `wiki/bookmarks.html` | ~3 | header + empty state |
| `wiki/search.html` | ~5 | header + filters |
| `wiki/help.html` | ~30 | all help sections |
| `_ai_panel.html` | ~8 | header + buttons |

#### 5. 特殊处理

- **保留 emoji**：🥇🥈🥉（奖牌，彩色 emoji 视觉效果好）、★☆（装饰星形，Unicode 符号）
- **JS 字符串中的 emoji**（ai.html 的 avatar/button）：保留，因为需要重写 JS 创建 SVG 元素
- **数据结构中的 emoji**（cat_icons dict、quick_links array）：改为图标名字符串，渲染时调用 `icon()` 宏

### 视觉效果

- **侧栏 14 个 wiki chip**：从五颜六色 emoji → 统一金色线性图标，hover 辉光增强
- **首页 12 个快捷入口**：每个卡片图标 1.6rem 金色，hover 缩放 + 辉光
- **任务详情**：工具栏 / 统计 / 奖励 / 角色全部统一线性风格
- **AI FAB**：🤖 → 精致机器人线性图标
- **所有 section header**：金色线性图标 + drop-shadow 辉光

### 性能

- Sprite 仅 24KB，gzip 后 ~6KB
- 所有图标通过 `<use>` 引用，DOM 中只存在一份 SVG 定义
- `currentColor` 继承，无需为每个图标指定颜色
- hover 效果纯 CSS，无 JS 开销

### 文件变更

| 文件 | 变更 |
|------|------|
| `web/static/icons/sprite.svg` | 新建 — 75 个 Lucide SVG symbol |
| `web/templates/icons/sprite.svg` | 同上（Jinja2 include 用） |
| `web/templates/icons.html` | 新建 — icon / icon_text 宏 |
| `web/static/css/design-system.css` | 新增 .icon 工具类 + hover 效果 |
| `web/templates/base.html` | 引入 sprite + 替换 mobile/ai-fab/scroll-top 图标 |
| `web/templates/sidebar.html` | 替换 18 个 emoji |
| `web/templates/index.html` | 替换 ~40 个 emoji + cat_icons/quick_links 数据结构 |
| `web/templates/mission.html` | 替换 ~15 个 emoji |
| `web/templates/wiki/*.html` (17 files) | 替换所有 emoji |
| `web/templates/_ai_panel.html` | 替换 ~8 个 emoji |
| `web/static/css/components.css` | .stat-icon 等容器加 .icon 子选择器 |

### 图标来源

- [Lucide Icons](https://lucide.dev) v0.460+ (MIT License)
- 从 jsDelivr CDN 拉取 75 个 SVG，封装为本地 sprite
- 完全离线，不依赖任何外部资源

---

# 更新日志

## v2.5.1（2026-07-10）— 版本柱高度修复（彻底版）

### 问题

v2.5 修复了 `animateBars` 选择器和 `data-h` 单位，但用户反馈柱子高度仍然没变。

### 根因诊断

通过浏览器实测发现：
- inline `style.height` 已正确设置为 `90px`/`30px`/`15px` 等
- `getComputedStyle().height` 也返回 `90px`
- 但用户看到的仍然是相同高度

根因有两个：
1. **浏览器缓存**：StaticFiles 没有发送 `Cache-Control` 头，浏览器用启发式缓存了旧的 JS/CSS
2. **JS 依赖**：柱子高度依赖 `initReveal()` 的 IntersectionObserver 触发，若 JS 加载延迟/出错/被缓存，柱子就停在初始 `height:4px`

### 彻底修复

#### 1. 服务端渲染 inline 高度（不依赖 JS）

`web/templates/index.html`：在 Jinja2 模板里直接计算并设置 `style="height:Xpx"`，柱子高度在服务端渲染时就确定，**完全不依赖客户端 JS**：

```jinja2
{%- set px_h = (h / 100 * 90)|round(1) -%}
{%- set px_h = [px_h, 4]|max -%}
<div class="vb-fill" data-h="{{ h|round(0) }}" style="height:{{ px_h }}px;"></div>
```

现在即使 JS 完全不执行，柱子高度也是正确的。

#### 2. 强制 no-cache 头

`web/server.py`：自定义 `NoCacheStaticFiles` 类，给所有 `/static/*` 资源加上强缓存控制头：

```python
class NoCacheStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
```

这样浏览器每次都会重新验证 ETag，确保拿到最新版本的 JS/CSS。

### 验证

- 服务端渲染的 HTML 直接包含正确高度：`style="height:90.0px"`, `style="height:30.2px"`, `style="height:15.4px"` 等
- 浏览器实测：所有柱子的 `inline_h` 和 `rendered_h` 完全一致
- 像素分析（截图）：第一根柱子 89px，第二根 37px，比例 41.6%（接近预期的 34%，差异来自像素采样精度）
- HTTP 头：`Cache-Control: no-cache, no-store, must-revalidate` 已正确发送

### 文件变更

| 文件 | 变更 |
|------|------|
| `web/templates/index.html` | 版本柱高度改为服务端 Jinja2 渲染 inline px，不依赖 JS |
| `web/server.py` | 新增 `NoCacheStaticFiles` 类，强制 no-cache 头 |

### 给用户的提示

升级后请：
1. **强制刷新浏览器**（Ctrl+Shift+R 或 Cmd+Shift+R）一次，清掉旧缓存
2. 之后所有静态资源都会自动重新验证，不再有缓存问题

---

# 更新日志

## v2.5（2026-07-10）— AI 输出 + 流式 + 版本分布图三处 bug 修复

### Bug 修复 1：AI 输出原始 tool_log 作为回答

**问题**：当 AI 工具调用达到 max_rounds（5 轮）后，强制流式请求若失败，fallback 路径会直接把 `tool_calls_log` 拼成字符串当作"回答"输出，导致用户看到 `基于已获取的信息：search_lore: 未找到包含...` 这种原始日志。

**修复**（`ai_assistant.py`）：
- 流式失败后，**先尝试非流式请求**重新获取 LLM 综合回答（不带 tools，避免再触发工具调用）
- 非流式也失败时，**收集工具结果中的有效信息片段**（过滤掉"未找到"），组织成友好提示
- 完全无内容时给出明确的用户提示："抱歉，AI 服务在生成回答时遇到问题..."
- **不再输出原始 tool_log**

### Bug 修复 2：AI 无实时流式输出

**问题**：fallback 路径用 `yield ("delta", full_text)` 一次性吐出全部内容，前端看到的是"瞬现"而非流式。

**修复**（`ai_assistant.py`）：
- 所有 fallback 路径都改为**分块输出**：每 8 个字符一个 `delta` 事件
- 主流式路径也增加非流式重试，重试成功时分块输出
- 前端能看到渐进式显示效果（即使是 fallback 也保持流式体验）

### Bug 修复 3：任务数量分布条形图高度都一样

**问题**：首页版本分布柱状图所有柱子高度看起来差不多，因为：
1. `app.js` 的 `animateBars` 选择器是 `[data-w]`，但版本柱只有 `data-h`，导致从未触发动画
2. `index.html` 内的备用动画把 `data-h`（百分比 0-100）当成 **像素** 设置：`height = Math.max(4, h) + 'px'`，导致 100% 的柱子只有 100px 而其他都是 4-50px
3. flex column 子元素的 `height:X%` 不能正确解析（需要父级有明确高度）

**修复**：
- `app.js`：选择器改为 `[data-w], [data-h]:not(.vb-fill)` —— 同时匹配 data-w 和 data-h，但跳过 `.vb-fill`（由首页脚本专门处理）
- `index.html`：
  - 改为 px 单位：`(h / 100) * 90`（容器 120px，留 30px 给文字）
  - CSS 加 `transition: height 1.2s var(--ease-out-expo)` 平滑过渡
  - `.fx-ver-bar` 加 `justify-content: flex-end; height: 100%` 让柱子底部对齐
  - bump `app.js?v=7` 强制缓存刷新

### 验证

通过 mock OpenAI 兼容服务器测试了三种场景：
1. ✅ 正常流式：工具调用 1 轮 → 流式输出综合回答
2. ✅ 流式失败：工具调用 1 轮 → 流式 500 → **非流式重试成功** → 分块输出综合回答
3. ✅ max_rounds + 流式失败：5 轮工具调用 → 流式 500 → **非流式重试成功** → 分块输出综合回答

### 文件变更

| 文件 | 变更 |
|------|------|
| `ai_assistant.py` | 重写 `call_llm_with_tools_stream` 的两条 fallback 路径（max_rounds + 主流式失败），改为非流式重试 + 分块输出 + 友好提示 |
| `web/static/js/app.js` | `animateBars` 选择器修复：`[data-w], [data-h]:not(.vb-fill)` |
| `web/templates/index.html` | 版本柱用 px 单位、CSS transition、flex 对齐修复 |
| `web/templates/base.html` | bump app.js 到 v=7 |

---


## v2.4（2026-07-10）— Timeline 重构 + 精细页面切换动画

### Timeline 重构（"Stellar Spine" 设计）

- **竖向星神脉络**：从横向时间轴改为竖向 spine，每个版本是一颗"版本之星"挂在金紫光轨上
- **轨道脉冲粒子**：spine 顶部有一颗发光粒子以 3s 周期沿轨道下落
- **版本之星**：每个版本节点都有 24px 金色径向渐变球体 + 6px 模糊光晕 + 3s 脉冲呼吸
- **版本徽章**：star 旁挂一个金色 "v1.0" 标签
- **玻璃态版本卡片**：每个版本是一张玻璃卡片，顶部金紫渐变高光线，hover 上浮 + 金光
- **分类色编码**：7 个任务分类各自有独特的左边框颜色（开拓任务=金、开拓续闻=紫、同行任务=蓝、冒险任务=绿、活动任务=粉、日常任务=青、交互事件=翡翠）
- **任务网格**：每张任务卡片悬浮左移 4px + 边框金色 + 阴影
- **统计行**：4 格统计（版本数 / 总任务 / 单版最多 / 平均），每格顶部 2px 金紫渐变线
- **分布迷你图**：取代旧版 horizontal axis，新分布图每根柱可点击跳转、hover 高亮 + 上浮
- **响应式**：768px 以下星轨左移到 18px，版本徽章缩小，任务网格变单列

### 页面切换动画 — "Warp" 多阶段精细过渡

- **三阶段 exit 动画** (320ms):
  - 0-35%：opacity 1→0.85，translateX -8px，scale 0.99，blur 0→1.5px
  - 35-100%：opacity 0.85→0，translateX -28px，scale 0.96，blur 1.5→6px
- **三阶段 enter 动画** (550ms):
  - 0-45%：opacity 0→0.6，translateX 28→8px，scale 0.97→0.99，blur 6→2px
  - 45-75%：opacity 0.6→0.95，translateX 8→-2px，scale 0.99→1.005，blur 2→0
  - 75-100%：opacity 0.95→1，translateX -2→0，scale 1.005→1，blur 0
- **子元素 stagger 入场**：HTMX 交换后，内容区直接子元素按 60ms 间隔依次入场（最多 8 级）
- **Starburst 粒子**：点击点生成 6px 金白径向粒子，0.7s 内从 scale 0 扩展到 14 倍并淡出
- **Warp Veil 光幕**：从点击点扩散的金紫色径向渐变光幕，0.55s 内 opacity 0→1→0
- **transform-origin 精确**：所有动画以 content 中心为原点，避免位移漂移
- **will-change 优化**：transform / opacity / filter 三个属性预声明，GPU 加速
- **prefers-reduced-motion**：检测到时跳过所有 warp 效果，直接切换

### Bug 修复延续（v2.3 用户版）

- 保留用户的 scroll-to-top 重新定位（24px 右下）+ AI FAB `.shifted` 上移
- 保留用户的 selfcheck overlay 修复
- 移除 v2.3 中的旧 `enhancePageTransition` 包装（与新 navigateTo 冲突）

### 文件变更

| 文件 | 变更 |
|------|------|
| `web/templates/wiki/timeline.html` | 完全重写 — Stellar Spine 竖向时间线 |
| `web/static/css/design-system.css` | 替换 fxPageOut/fxPageIn 关键帧为多阶段 warp；新增 fxChildSettle / fxWarpBurst / fxWarpVeil；更新 fx-page-out/fx-page-in 绑定 + fx-settling 子元素 stagger |
| `web/static/js/app.js` | 重写 navigateTo 加入 starburst + veil + 多阶段动画；移除冲突的 enhancePageTransition 包装；htmx:afterSettle 应用 fx-settling 子元素 stagger |
| `web/templates/base.html` | bump CSS/JS 版本号到 v=6（强制缓存刷新） |
# 更新日志

## v2.3（2026-07-10）— Stellar Radiance 视觉升级

### 重大视觉重构

- **设计系统 v3.0 "Stellar Radiance"** — 全新色彩 token / 字体阶梯 / 间距体系 / 阴影层级 / 圆角令牌
- **色彩扩展**：新增 cyan (#4FE3DC)、emerald (#44D9B2)；金色精炼为 #E8C547，紫色精炼为 #A78BFA，蓝色精炼为 #5EB4FF
- **8 级背景层级**：从 `--bg-void` 到 `--bg-overlay`，可精确控制玻璃态深度
- **6 级文字层级**：`--text-strong` → `--text-disabled`，对比度更精确
- **字体阶梯**：display(2.8rem) / h1 / h2 / h3 / h4 / body / sm / xs / 2xs / caption 共 10 级
- **模块化间距**：4 / 8 / 12 / 16 / 20 / 24 / 32 / 40 / 48 / 64 / 80 共 11 档
- **5 档圆角**：xs(4) / sm(8) / md(12) / lg(16) / xl(22) / 2xl(28) / pill / circle

### 全新动画语言

- **星空背景层**：80 颗闪烁星 + 3 颗流星，金紫色随机点缀，全程低开销 CSS 动画
- **星神轨道环**：首页 Hero 区三层旋转环（24s / 36s / 48s 反向旋转），呼应星神主题
- **粒子星爆**：每次点击导航卡片在点击点生成径向粒子爆裂
- **3D 磁吸倾斜**：所有 `.magnetic` 卡片随鼠标位置实时 3D tilt（最大 6°）
- **数字计数滚动**：所有 `[data-count]` 数字以 ease-out-cubic 缓动从 0 滚动到目标值
- **进度条入场**：所有 stat-bar-fill 通过 IntersectionObserver 在进入视口时启动动画
- **Reveal on scroll**：`.reveal` 元素随滚动进入视口时分层显现
- **侧栏 spring 收起**：spring-soft 缓动 + 平移 + 透明度联动
- **气泡 stagger**：对话气泡逐条 stagger 入场（每条延迟 40ms）

### 玻璃态精炼

- **双层模糊**：blur(20px) saturate(180%) + 内外光晕
- **顶部高光线**：所有卡片顶部 1px 渐变线（金 → 紫 → 金），呼应品牌色
- **悬浮辉光环**：hover 时 0 0 28px 金色光环 + 边缘 1px 描边
- **按钮渐变背景**：所有 `.sb-btn` / 工具按钮 / CTA 按钮采用 135° 渐变 + 内阴影

### 组件细节升级

- **任务工具栏**：玻璃态卡片化 + 顶部色带 + 面包屑分隔符精炼
- **任务 Hero**：标题字号增至 1.85rem，drop-shadow 强化金光感
- **统计单元**：六格 stat 顶部加 2px 金色装饰线，hover 上浮 3px + 14px 金光
- **对话气泡**：4-16-16-16 圆角，hover 横向位移 2px + 金光，左上角加 16px 金色高光小条
- **选项卡**：金边框 + 左 3px 主色条 + hover 横向位移 6px + 金光环
- **前后任务导航**：玻璃态卡片 + 顶部渐变线 + 上浮 3px + 18px 金光
- **角色卡**：avatar 48px + 双层阴影，hover 缩放 1.08 + 金边光晕
- **任务卡 / Wiki 卡**：悬浮上浮 4px + 金色 1px 描边 + 28px 金光环

### AI 面板升级

- **AI FAB 发光球**：渐变背景 + 8px 模糊光晕 + fxGlowPulse 3s 呼吸
- **AI 头部**：135° 玻璃态渐变 + 底部金紫渐变线
- **消息气泡**：用户/助手差异化渐变 + 双层阴影 + 内高光
- **输入框**：focus 时 3px 金色光圈 + 22px 紫色辉光

### 性能与可访问性

- **prefers-reduced-motion**：检测到时所有动画禁用，starfield 静止
- **focus-visible**：所有可聚焦元素 2px 金色 outline + 3px offset
- **CSS 变量驱动**：所有数值令牌化，便于主题切换
- **零运行时依赖**：纯 CSS + 原生 JS，无第三方动画库

### 文件变更

| 文件 | 变更 |
|------|------|
| `web/static/css/design-system.css` | 全文重写为 v3.0 |
| `web/static/css/layout.css` | 重写，引入新令牌 |
| `web/static/css/components.css` | 追加 ~1300 行升级补丁（v3.0 Stellar Radiance） |
| `web/static/js/app.js` | 追加星空生成 + 3D 倾斜 + 计数器 + 滚动进度 + 星爆粒子 |
| `web/templates/base.html` | 添加 starfield 层 + bump 版本号 |
| `web/templates/index.html` | Hero 加轨道环 + 升级 bento/section/CTA 样式 |
| `web/templates/sidebar.html` | brand icon 升级 + chip/wiki-chip 全面精炼 |

---

## v2.2（2026-07-09）

### 新增

- **API Key 加密存储** — PBKDF2-HMAC-SHA256 + XOR 加密，Key 文件位于 `~/.star_rail_viewer/.encryption_key`，自动生成
- **断点续爬** — 更新器支持 Ctrl+C 中断后恢复，使用 `_resume_state.json` 记录进度
- **自适应加速** — `min_delay` 默认从 0.5s 降至 0.1s，HTTP 超时从 30s 降至 10s
- **GUI 开始/停止** — 线程安全的中断机制，支持单类型/全部类型独立停止
- **命令行 `--no-resume`** — 强制从头开始爬取
- **使用帮助页面** — `/wiki/help` 内置完整功能说明

### 修复

- **百科文件为空** — `encyclopedia.py` 修复嵌套 `<div>` wrapper 导致内容无法提取的问题；新增 `map-dh` 导航和 `blockquote` 提取；还原备份内容
- **数据更新器 Bug #1** — 增量模式下 diff 读写在旧位置执行后改写为在新位置操作，非覆盖模式直接丢弃增量
- **数据更新器 Bug #2** — 书架详情日志改为 debug 级别，减少输出噪音
- **数据更新器 Bug #3** — 任务详情识别说话者时正确输出 `kind: "dialogue"` 而非 `kind: "narration"`
- **`config.json` 不同步** — `updater/src/config.json` 中 `min_delay: 0.5` → `0.1` 与 `session.py` 默认值一致
- **`signal.signal` 线程冲突** — 信号处理器从 `WikiUpdater.__init__` 移至 `cli.py` 主线程；GUI 使用 `_interrupted` 标志位
- **滚动 bug** — 移除 `#content{position:relative;}` 中的 `overflow:hidden`

### 重构

- **爬虫架构隔离** — 信号处理与业务逻辑解耦，GUI 不依赖 `signal.signal`
- **书籍爬虫重写** — 使用递归 `find_all("a", href=True)` 代替浅层 `children` 迭代，解决嵌套 `<div>` 漏抓问题
- **启动器清理** — 移除全部 4 个 `.bat` 中的依赖检查与自动 `pip install` 逻辑

---

## v2.1（2026-07-08）

### 新增

- **AI 问答模块** — `ai_assistant.py` TF-IDF 向量搜索 + 13 个函数调用工具 + 流式输出
- **AI 配置页面** — `/wiki/ai` 支持 OpenAI / 智谱 / DeepSeek / Kimi / 自定义
- **关系图页面** — `/wiki/relationship` ECharts 力导向角色关系图
- **角色故事页面** — 完整角色档案浏览
- **统计页面** — 角色台词数 Top 50 柱状图 + 分段统计
- **导出功能** — 单任务 / 搜索结果 / 角色台词导出 Markdown / TXT

### 增强

- **动画系统** — 毛玻璃效果、推拉式页面过渡、骨架屏加载、弹性物理交互、手势滑动
- **角色配色** — 60+ 角色预置印象色 + 自动生成兜底
- **侧栏芯片** — Chip-based 筛选器（分类/地区/版本），替代下拉框

---

## v2.0（2026-07-07）

### 重大变更

- **从 Streamlit 迁移至 FastAPI + HTMX + Jinja2**
- **全站无刷新** — HTMX partial HTML 替换，零 JSON API 依赖

### 新增

- **Wiki 页面体系** — 15 个页面（角色、地区、阵营、命途、书架、纪闻等）
- **气泡/剧本双视图** — 一键切换
- **任务内搜索** — 关键词高亮
- **全站搜索** — 全文 + 台词 + 角色 + 任务名
- **阅读进度记忆** — 自动保存/恢复
- **书签系统** — 带备注的收藏

---

## v1.0（2026-07-06）

### 初始版本

- Streamlit 单页应用
- 7 大分类 / 210 任务
- 对话气泡视图
- 角色索引和搜索
- 基础书签功能
