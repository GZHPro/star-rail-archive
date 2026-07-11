"""星穹铁道剧情查看器 - FastAPI + Jinja2 + HTMX 服务端

启动:
    cd /home/z/my-project/scripts/mission_viewer
    python3 -m uvicorn web.server:app --host 0.0.0.0 --port 8501
    # 或: python3 web/server.py

替代原 Streamlit app.py，使用 FastAPI + HTMX 实现无刷新交互。
"""
from __future__ import annotations

import os
import re
import sys
import html as _html
import random
import urllib.parse
from pathlib import Path
from typing import Any
from collections import defaultdict, Counter

# ---- 把 mission_viewer 根目录加入 sys.path，以便 import parser / styles / state ----
_BASE_DIR = Path(__file__).resolve().parent.parent  # /home/z/my-project/scripts/mission_viewer
if str(_BASE_DIR) not in sys.path:
    sys.path.insert(0, str(_BASE_DIR))

from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# 复用现有模块
import parser as P
import styles as S
from state import get_state, reload_state

# 可选模块（即使缺失也不致命）
try:
    import character_stories as CS  # noqa: F401
    _HAS_CS = True
except Exception:
    _HAS_CS = False

try:
    import books as BK  # noqa: F401
    _HAS_BK = True
except Exception:
    _HAS_BK = False

try:
    import lore as LO  # noqa: F401
    _HAS_LO = True
except Exception:
    _HAS_LO = False

try:
    import ai_assistant as AI  # noqa: F401
    _HAS_AI = True
except Exception:
    _HAS_AI = False


# ---------------------------------------------------------------------------
# 路径与常量
# ---------------------------------------------------------------------------
WEB_DIR = Path(__file__).resolve().parent            # .../web
TEMPLATE_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"

PORT = int(os.environ.get("STAR_RAIL_PORT", "8501"))
HOST = os.environ.get("STAR_RAIL_HOST", "0.0.0.0")


# ---------------------------------------------------------------------------
# 全局数据 & 派生索引
# ---------------------------------------------------------------------------
_MISSIONS: list[P.Mission] = []
_MISSION_INDEX: dict[str, P.Mission] = {}
_CHAR_INDEX: dict[str, list[dict]] = {}              # 角色名 -> [{mission_id, title, text, ...}]
_CHAR_STATS: list[tuple[str, int]] = []              # [(name, count)] 按台词数排序
_REGION_INDEX: dict[str, list[dict]] = {}            # 地区 -> [{mission_id, title, ...}]
_VERSION_TIMELINE: list[dict] = []                   # [{version, missions: [...]}]


def _load_missions() -> None:
    """启动时加载所有任务并构建派生索引"""
    global _MISSIONS, _MISSION_INDEX, _CHAR_INDEX, _CHAR_STATS, _REGION_INDEX, _VERSION_TIMELINE
    print("[server] 正在加载任务数据 ...")
    _MISSIONS = P.get_missions(force_refresh=False)
    _MISSION_INDEX = {m.mission_id: m for m in _MISSIONS}
    _CHAR_INDEX = P.build_character_index(_MISSIONS)
    _CHAR_STATS = P.character_stats(_MISSIONS, top_n=200)
    _REGION_INDEX = P.build_region_index(_MISSIONS)
    _VERSION_TIMELINE = P.build_version_timeline(_MISSIONS)
    print(f"[server] 已加载 {len(_MISSIONS)} 个任务 · "
          f"{len(_CHAR_INDEX)} 位角色 · {len(_REGION_INDEX)} 个地区 · "
          f"{len(_VERSION_TIMELINE)} 个版本")


def _get_mission(mid: str) -> P.Mission | None:
    return _MISSION_INDEX.get(mid)


def _all_regions() -> list[str]:
    seen: list[str] = []
    for m in _MISSIONS:
        if m.region and m.region not in seen:
            seen.append(m.region)
    return seen


def _all_versions() -> list[str]:
    seen: list[str] = []
    for m in _MISSIONS:
        if m.version and m.version not in seen:
            seen.append(m.version)
    return seen


def _all_categories() -> list[str]:
    seen: list[str] = []
    for m in _MISSIONS:
        if m.category and m.category not in seen:
            seen.append(m.category)
    return seen


def _total_dialogues() -> int:
    return sum(1 for m in _MISSIONS for l in m.content_lines if l.kind == "dialogue")


# ---------------------------------------------------------------------------
# 阵营 / 命途 元数据（与 Streamlit 版本一致）
# ---------------------------------------------------------------------------
FACTIONS_DATA: dict[str, dict] = {
    "星穹列车": {
        "color": "#D4AF37", "icon": "🚂",
        "desc": "无名客的列车，穿梭于星海之间，承袭开拓星神阿基维利的意志。",
        "members": ["开拓者", "三月七", "丹恒", "姬子", "瓦尔特", "帕姆"],
        "path": "开拓",
        "aeon": "阿基维利",
    },
    "星核猎手": {
        "color": "#C77EFF", "icon": "🌟",
        "desc": "艾利欧领导的组织，沿着剧本收割星核，与命运博弈。",
        "members": ["卡芙卡", "银狼", "刃", "流萤", "艾利欧"],
        "path": "—",
        "aeon": "艾利欧（剧本家）",
    },
    "仙舟联盟": {
        "color": "#67C7FF", "icon": "🚢",
        "desc": "巡猎帝皇司命的文明联盟，六艘仙舟巡弋星海，追猎丰饶孽物。",
        "members": ["景元", "符玄", "罗刹", "停云", "素裳", "青雀", "雪衣", "镜流", "白露", "彦卿", "藿藿"],
        "path": "巡猎",
        "aeon": "岚",
    },
    "星际和平公司": {
        "color": "#FFD56B", "icon": "💼",
        "desc": "宇宙最大的商业集团，存护星神克里珀的代行者之一。",
        "members": ["砂金", "托帕", "翡翠", "真理医生"],
        "path": "存护",
        "aeon": "克里珀",
    },
    "匹诺康尼": {
        "color": "#FF8AAE", "icon": "🎭",
        "desc": "盛会之星，原为监狱星球，后成为度假胜地与谐乐堂的领地。",
        "members": ["知更鸟", "星期日", "米沙", "加拉赫"],
        "path": "同谐",
        "aeon": "希佩",
    },
    "流光忆庭": {
        "color": "#B8A8FF", "icon": "🦋",
        "desc": "记忆星神浮黎的追随者，游走宇宙收集珍贵记忆。",
        "members": ["黑天鹅"],
        "path": "记忆",
        "aeon": "浮黎",
    },
    "假面愚者": {
        "color": "#FF8AAE", "icon": "🎲",
        "desc": "欢愉星神阿哈的追随者，以戏剧与恶作剧为道。",
        "members": ["花火"],
        "path": "欢愉",
        "aeon": "阿哈",
    },
    "巡海游侠": {
        "color": "#9FE0FF", "icon": "🏹",
        "desc": "巡猎星神岚的信徒，自发的星际游侠组织。",
        "members": ["波提欧", "黄泉"],
        "path": "巡猎",
        "aeon": "岚",
    },
    "空间站「黑塔」": {
        "color": "#B8DCFF", "icon": "🛰️",
        "desc": "黑塔女士的私人空间站，存放各种奇物的研究场所。",
        "members": ["艾丝妲", "黑塔", "阿兰"],
        "path": "智识",
        "aeon": "博识尊",
    },
    "雅利洛-Ⅵ": {
        "color": "#8AD8FF", "icon": "❄️",
        "desc": "冰封星球，曾被星核灾厄笼罩。贝洛伯格是其地表最后的堡垒。",
        "members": ["布洛妮娅", "希儿", "杰帕德", "希露瓦", "虎克", "桑博", "娜塔莎", "卢卡", "克拉拉", "史瓦罗"],
        "path": "—",
        "aeon": "—",
    },
    "翁法罗斯": {
        "color": "#FFC56E", "icon": "🏛️",
        "desc": "希腊神话风格的世界，神话与英雄的国度，命运三女神的舞台。",
        "members": ["白厄", "遐蝶", "阿格莱雅", "万敌", "那刻夏", "风堇", "缇宝", "赛飞儿"],
        "path": "—",
        "aeon": "—",
    },
}

PATHS_DATA: dict[str, dict] = {
    "存护": {"color": "#FFD56B", "icon": "🛡️", "aeon": "克里珀", "desc": "守护万物的存护星神，以筑墙抵御外来威胁。"},
    "巡猎": {"color": "#FF6B7A", "icon": "🏹", "aeon": "岚", "desc": "追逐毁灭之神的巡猎星神，矢志消灭孽物。"},
    "智识": {"color": "#67C7FF", "icon": "💡", "aeon": "博识尊", "desc": "追求全知全能的智识星神，一切答案的求解者。"},
    "毁灭": {"color": "#FF5470", "icon": "💥", "aeon": "纳努克", "desc": "执念于毁灭的星神，反物质之主的化身。"},
    "同谐": {"color": "#9F7AFF", "icon": "🎵", "aeon": "希佩", "desc": "联结万灵的同谐星神，以共鸣统御诸族。"},
    "虚无": {"color": "#B8A8FF", "icon": "🌑", "aeon": "IX", "desc": "凝视虚无的星神，存在本身的悖论。"},
    "丰饶": {"color": "#7FE08A", "icon": "🌿", "aeon": "药师", "desc": "赐予生命的丰饶星神，亦是一切孽物之源。"},
    "欢愉": {"color": "#FF8AAE", "icon": "🎭", "aeon": "阿哈", "desc": "以欢愉为道的星神，戏剧与恶作剧的信徒。"},
    "记忆": {"color": "#B0C0FF", "icon": "🔮", "aeon": "浮黎", "desc": "保存记忆的星神，纯白马车的驭者。"},
}


# ---------------------------------------------------------------------------
# 文本格式化工具
# ---------------------------------------------------------------------------
_HIGHLIGHT_RE = re.compile(r'&&#35;42;(.+?)&&#35;42;', re.DOTALL)


def format_text(text: str) -> str:
    """转义 HTML，然后把 *文字* 渲染为金色高亮 span"""
    if not text:
        return ""
    escaped = S.escape_html_and_md(text)
    return _HIGHLIGHT_RE.sub(r'<span class="dialogue-highlight">\1</span>', escaped)


def format_text_with_highlight(text: str, query: str = "") -> str:
    """额外把查询词用 <mark> 高亮"""
    out = format_text(text)
    if query:
        q_esc = S.escape_html_and_md(query)
        if q_esc:
            try:
                pattern = "(" + re.escape(q_esc) + ")"
                out = re.sub(pattern, r"<mark>\1</mark>", out, flags=re.IGNORECASE)
            except re.error:
                pass
    return out


def _char_style(name: str) -> dict:
    return S.get_character_style(name)


def _esc(s: Any) -> str:
    """安全 HTML 转义"""
    if s is None:
        return ""
    return _html.escape(str(s), quote=False)


def _urlencode(s: str) -> str:
    return urllib.parse.quote(str(s), safe="")


# ---------------------------------------------------------------------------
# 选项识别：把连续的短 narration 行 + 后续 dialogue 合并为 choices 块
# ---------------------------------------------------------------------------
def build_blocks(content_lines: list[P.DialogueLine]) -> list[dict]:
    """遍历 content_lines，生成可直接渲染的 block 列表

    选项识别规则（与 BWIKI 对标）：
    1. 连续 >=2 个 narration 行，每行 3-50 字符
    2. 紧跟的必须是 dialogue 行（不能是 scene/section_header）
    3. 每个选项对应 EXACTLY 1 个 dialogue 回答（1:1 映射）
    4. 多余的 dialogue 行是后续剧情（continuation），不分配给选项
    5. 如果紧跟的 dialogue 数量 < 选项数，说明可能不是选项
    """
    blocks: list[dict] = []
    i = 0
    n = len(content_lines)
    while i < n:
        line = content_lines[i]

        # 选项模式检测
        if line.kind == "narration" and line.text and 3 <= len(line.text) < 50:
            j = i
            choices: list[str] = []
            while (
                j < n
                and content_lines[j].kind == "narration"
                and content_lines[j].text
                and 3 <= len(content_lines[j].text) < 50
            ):
                choices.append(content_lines[j].text)
                j += 1

            # 必须紧跟 dialogue（不能是 scene/section_header）
            if len(choices) >= 2 and j < n and content_lines[j].kind == "dialogue":
                # 只取与选项数相等的 dialogue 行作为回答（1:1 映射）
                resp_count = 0
                total: list[dict] = []
                resp_idx = j
                while resp_idx < n and content_lines[resp_idx].kind == "dialogue" and resp_count < len(choices):
                    total.append({
                        "speaker": content_lines[resp_idx].speaker,
                        "text": content_lines[resp_idx].text,
                    })
                    resp_idx += 1
                    resp_count += 1

                # 必须有足够的回答（至少每个选项1个）
                if total and len(total) >= len(choices):
                    # 1:1 映射：每个选项对应1个回答
                    groups: list[list[dict]] = []
                    for k in range(len(choices)):
                        groups.append([total[k]])
                    
                    blocks.append({
                        "kind": "choices",
                        "choices": choices,
                        "responses": groups,
                        "id": f"ch_{i}_{random.randint(1000, 9999)}",
                    })
                    # 只跳过选项行 + 回答行，后续 dialogue 留给正常渲染
                    i = j + len(choices)
                    continue

            # 不是选项：当作普通旁白
            blocks.append({"kind": "narration", "text": line.text})
            i += 1
            continue

        if line.kind == "dialogue":
            blocks.append({
                "kind": "dialogue",
                "speaker": line.speaker,
                "text": line.text,
                "section": getattr(line, 'section', ''),
            })
            i += 1
        elif line.kind == "scene":
            blocks.append({"kind": "scene", "text": line.text})
            i += 1
        elif line.kind == "section_header":
            blocks.append({"kind": "section_header", "text": line.text})
            i += 1
        else:
            blocks.append({"kind": "narration", "text": line.text or ""})
            i += 1
    return blocks


def filter_blocks_by_speaker(blocks: list[dict], speaker: str) -> list[dict]:
    """按角色过滤对话块（保留 scene/section_header/narration）"""
    if not speaker:
        return blocks
    out: list[dict] = []
    for b in blocks:
        if b["kind"] == "dialogue":
            if b.get("speaker") == speaker:
                out.append(b)
        elif b["kind"] == "choices":
            # 选项块：仅当任一回应来自该角色时保留
            kept_responses = []
            for grp in b.get("responses", []):
                if any(r.get("speaker") == speaker for r in grp):
                    kept_responses.append(grp)
            if kept_responses:
                nb = dict(b)
                nb["responses"] = kept_responses
                out.append(nb)
        else:
            out.append(b)
    return out


def highlight_blocks(blocks: list[dict], query: str) -> list[dict]:
    """对 blocks 的 text 字段做高亮预处理（返回新列表）"""
    if not query:
        return blocks
    out = []
    for b in blocks:
        nb = dict(b)
        if "text" in b:
            nb["text_hl"] = format_text_with_highlight(b["text"], query)
        if b["kind"] == "choices":
            nb["choices_hl"] = [format_text_with_highlight(c, query) for c in b.get("choices", [])]
            nb["responses_hl"] = [
                [{"speaker": r.get("speaker", ""), "text_hl": format_text_with_highlight(r.get("text", ""), query)} for r in grp]
                for grp in b.get("responses", [])
            ]
        elif b["kind"] == "dialogue":
            nb["text_hl"] = format_text_with_highlight(b.get("text", ""), query)
        out.append(nb)
    return out


# ---------------------------------------------------------------------------
# 搜索
# ---------------------------------------------------------------------------
def _search_fulltext(q: str, limit: int = 80) -> list[dict]:
    """全文搜索（标题+描述+梗概+对白）"""
    if not q or not q.strip():
        return []
    return P.search_full_text(_MISSIONS, q)[:limit]


def _search_dialogues(q: str, limit: int = 80) -> list[dict]:
    """仅对白搜索"""
    if not q or not q.strip():
        return []
    return P.search_dialogues(_MISSIONS, q)[:limit]


def _search_mission_name(q: str, limit: int = 80) -> list[dict]:
    """仅任务名搜索"""
    if not q or not q.strip():
        return []
    ql = q.lower()
    results = []
    for m in _MISSIONS:
        if ql in m.title.lower():
            results.append({
                "mission_id": m.mission_id,
                "title": m.title,
                "chapter": m.chapter,
                "category": m.category,
                "sub_chapter": m.sub_chapter,
                "line_kind": "meta",
                "speaker": "",
                "text": m.description or m.title,
                "section": "",
                "snippet": (m.description or m.title)[:120],
            })
            if len(results) >= limit:
                break
    return results


def _search_character(q: str, limit: int = 80) -> list[dict]:
    """按角色搜索台词"""
    if not q or not q.strip():
        return []
    # 先尝试精确角色匹配
    if q in _CHAR_INDEX:
        lines = _CHAR_INDEX[q]
        results = []
        for d in lines[:limit]:
            results.append({
                "mission_id": d["mission_id"],
                "title": d["title"],
                "chapter": d["chapter"],
                "category": d["category"],
                "sub_chapter": d["sub_chapter"],
                "line_kind": "dialogue",
                "speaker": q,
                "text": d["text"],
                "section": d.get("section", ""),
                "snippet": P._snippet(d["text"], q.lower()),
            })
        return results
    # 模糊角色匹配
    results = []
    for name, lines in _CHAR_INDEX.items():
        if q in name:
            for d in lines[:3]:
                results.append({
                    "mission_id": d["mission_id"],
                    "title": d["title"],
                    "chapter": d["chapter"],
                    "category": d["category"],
                    "sub_chapter": d["sub_chapter"],
                    "line_kind": "dialogue",
                    "speaker": name,
                    "text": d["text"],
                    "section": d.get("section", ""),
                    "snippet": P._snippet(d["text"], q.lower()),
                })
                if len(results) >= limit:
                    return results
    return results


def _search(q: str, limit: int = 80) -> list[dict]:
    """侧栏综合搜索（标题/描述/对白）"""
    if not q or not q.strip():
        return []
    q_lower = q.strip().lower()
    results: list[dict] = []
    seen_mids: set[str] = set()

    for m in _MISSIONS:
        # 1. 标题匹配
        if q_lower in m.title.lower():
            results.append({
                "mission_id": m.mission_id, "title": m.title, "chapter": m.chapter,
                "category": m.category, "sub_chapter": m.sub_chapter,
                "speaker": "", "snippet": m.description[:120] if m.description else "",
                "line_kind": "meta", "score": 100,
            })
            seen_mids.add(m.mission_id)
            if len(results) >= limit:
                break
            continue
        # 2. 描述/梗概匹配
        for src_text, src_kind, src_score in [(m.description, "meta", 80), (m.summary, "meta", 70)]:
            if src_text and q_lower in src_text.lower():
                idx = src_text.lower().find(q_lower)
                start = max(0, idx - 30)
                end = min(len(src_text), idx + len(q) + 80)
                snippet = ("..." if start > 0 else "") + src_text[start:end] + ("..." if end < len(src_text) else "")
                results.append({
                    "mission_id": m.mission_id, "title": m.title, "chapter": m.chapter,
                    "category": m.category, "sub_chapter": m.sub_chapter,
                    "speaker": "", "snippet": snippet, "line_kind": src_kind, "score": src_score,
                })
                break
        else:
            # 3. 对白匹配
            for cl in m.content_lines:
                if cl.text and q_lower in cl.text.lower():
                    idx = cl.text.lower().find(q_lower)
                    start = max(0, idx - 30)
                    end = min(len(cl.text), idx + len(q) + 80)
                    snippet = ("..." if start > 0 else "") + cl.text[start:end] + ("..." if end < len(cl.text) else "")
                    results.append({
                        "mission_id": m.mission_id, "title": m.title, "chapter": m.chapter,
                        "category": m.category, "sub_chapter": m.sub_chapter,
                        "speaker": cl.speaker, "snippet": snippet, "line_kind": cl.kind, "score": 50,
                    })
                    break
        if len(results) >= limit:
            break

    results.sort(key=lambda r: -r["score"])
    return results[:limit]


# ---------------------------------------------------------------------------
# FastAPI 应用
# ---------------------------------------------------------------------------
app = FastAPI(title="星穹铁道剧情档案室", docs_url=None, redoc_url=None)


# Custom StaticFiles with strong no-cache headers — prevents browser from caching
# old JS/CSS even when URL query (?v=N) is the same. ETag alone is not enough
# because browsers may use heuristic caching without explicit Cache-Control.
class NoCacheStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        # Force revalidation on every request
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response


app.mount("/static", NoCacheStaticFiles(directory=str(STATIC_DIR)), name="static")

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
templates.env.autoescape = False  # 我们手动转义，因为要插入大量自定义 HTML


# 注册 Jinja2 过滤器
def _jinja_format_text(text: str) -> str:
    return format_text(text or "")


def _jinja_format_text_hl(text: str, query: str = "") -> str:
    return format_text_with_highlight(text or "", query)


def _jinja_char_style(name: str) -> dict:
    return _char_style(name or "")


def _jinja_split_rewards(reward_str: str) -> list[dict]:
    return P._split_rewards(reward_str or "")


def _jinja_esc(s: Any) -> str:
    return _esc(s)


def _jinja_urlencode(s: str) -> str:
    return _urlencode(str(s or ""))


templates.env.filters["fmt"] = _jinja_format_text
templates.env.filters["fmt_hl"] = _jinja_format_text_hl
templates.env.filters["char_style"] = _jinja_char_style
templates.env.filters["split_rewards"] = _jinja_split_rewards
templates.env.filters["esc"] = _jinja_esc
templates.env.filters["urlencode"] = _jinja_urlencode


def _xport(request: Request) -> str:
    """从请求查询参数中获取 XTransformPort（用于在 Caddy 网关场景下拼接静态资源 URL）"""
    return request.query_params.get("XTransformPort", "")


def _base_ctx(request: Request, **extra) -> dict:
    """构造所有页面共享的上下文"""
    state = get_state()
    ctx = {
        "request": request,
        
        "missions_count": len(_MISSIONS),
        "total_dialogues": _total_dialogues(),
        "regions": _all_regions(),
        "versions": _all_versions(),
        "categories": _all_categories(),
        "visited_count": state.get_visited_count(),
        "bookmark_count": len(state.get_bookmarks()),
        "xport": _xport(request),
    }
    ctx.update(extra)
    return ctx


@app.on_event("startup")
def _on_startup() -> None:
    _load_missions()


# ---------------------------------------------------------------------------
# 路由：主页
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """主页"""
    state = get_state()
    last_mid = state.get_last_mission()
    last_mission = _get_mission(last_mid) if last_mid else None
    recent_ids = list(state.data.get("visited", []))[-8:]
    recent_missions = [_MISSION_INDEX[mid] for mid in reversed(recent_ids) if mid in _MISSION_INDEX][:6]
    bookmarks = state.get_bookmarks()[:6]
    bookmark_missions = [(_MISSION_INDEX.get(b["mission_id"]), b) for b in bookmarks if b["mission_id"] in _MISSION_INDEX]

    # Top 10 角色
    top_chars = _CHAR_STATS[:10]
    max_count = top_chars[0][1] if top_chars else 1

    # 地区概览（取前 6 个）
    region_overview = sorted(_REGION_INDEX.items(), key=lambda x: -len(x[1]))[:6]

    # 分类统计
    cat_counter = Counter(m.category for m in _MISSIONS if m.category)

    # 版本统计
    version_counter = Counter(m.version for m in _MISSIONS if m.version)
    sorted_versions = sorted(version_counter.items(), key=lambda x: x[0])

    is_htmx = request.headers.get("HX-Request") == "true"
    ctx = _base_ctx(
        request,
        page="home",
        last_mission=last_mission,
        recent_missions=recent_missions,
        bookmark_missions=bookmark_missions,
        top_chars=top_chars,
        max_char_count=max_count,
        region_overview=region_overview,
        cat_counter=cat_counter,
        version_counter=sorted_versions,
        char_count=len(_CHAR_INDEX),
    )
    if is_htmx:
        return templates.TemplateResponse("index.html", ctx)
    return templates.TemplateResponse("base.html", ctx)


# ---------------------------------------------------------------------------
# 路由：侧边栏（HTMX 整体替换）
# ---------------------------------------------------------------------------
@app.get("/sidebar", response_class=HTMLResponse)
async def sidebar(
    request: Request,
    region: str = Query(""),
    version: str = Query(""),
    category: str = Query(""),
    q: str = Query(""),
):
    state = get_state()
    last_mid = state.get_last_mission()
    ctx = _base_ctx(
        request,
        cur_region=region,
        cur_version=version,
        cur_category=category,
        cur_q=q,
        last_mission_id=last_mid,
        filtered_count=_count_filtered(category, region, version),
    )
    return templates.TemplateResponse("sidebar.html", ctx)


def _filter_missions(category: str = "", region: str = "", version: str = "") -> list[P.Mission]:
    out = []
    for m in _MISSIONS:
        if category and m.category != category:
            continue
        if region and m.region != region:
            continue
        if version and m.version != version:
            continue
        out.append(m)
    return out


def _count_filtered(category: str = "", region: str = "", version: str = "") -> int:
    return len(_filter_missions(category, region, version))


# ---------------------------------------------------------------------------
# API：任务列表（HTMX 替换 selectbox 内部）
# ---------------------------------------------------------------------------
@app.get("/api/missions", response_class=HTMLResponse)
async def api_missions(
    request: Request,
    category: str = Query(""),
    region: str = Query(""),
    version: str = Query(""),
    selected: str = Query(""),
    q: str = Query(""),
):
    missions = _filter_missions(category, region, version)
    if q:
        ql = q.lower()
        missions = [m for m in missions if ql in m.title.lower()]
    ctx = _base_ctx(request, missions=missions, selected=selected)
    return templates.TemplateResponse("_mission_options.html", ctx)


@app.get("/api/missions_html")
async def api_missions_html(
    category: str = Query(""),
    region: str = Query(""),
    version: str = Query(""),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """分页加载任务列表（卡片式 HTML）"""
    missions = _filter_missions(category, region, version)
    total = len(missions)
    page_missions = missions[offset:offset + limit]
    has_more = (offset + limit) < total
    return HTMLResponse(_render_mission_cards(page_missions, offset, total, has_more))


def _render_mission_cards(missions, offset=0, total=0, has_more=False) -> str:
    """渲染任务卡片 HTML"""
    import html as _html
    if not missions and offset == 0:
        return '<div class="sb-mission-empty">无匹配任务</div>'
    parts = []
    for m in missions:
        parts.append(
            f'<a class="sb-mission-item" href="#" data-mid="{_html.escape(m.mission_id)}" data-title="{_html.escape(m.title)}">'
            f'<div class="sb-mission-title">{_html.escape(m.title)}</div>'
            f'<div class="sb-mission-meta">'
            f'<span class="sb-mission-cat">{_html.escape(m.category or "")}</span>'
            f'<span class="sb-mission-sep">·</span>'
            f'<span class="sb-mission-ver">v{_html.escape(m.version or "")}</span>'
            f'</div></a>'
        )
    if has_more:
        parts.append(f'<div class="sb-mission-load-more" data-offset="{offset + len(missions)}" onclick="loadMoreMissions(this)">加载更多（剩余 {total - offset - len(missions)} 个）</div>')
    return "".join(parts)


# ---------------------------------------------------------------------------
# API：侧栏搜索（HTMX 替换 #search-results）
# ---------------------------------------------------------------------------
@app.get("/api/search", response_class=HTMLResponse)
async def api_search(request: Request, q: str = Query("")):
    results = _search(q, limit=80)
    ctx = _base_ctx(request, query=q, results=results)
    return templates.TemplateResponse("_search_results.html", ctx)


# ---------------------------------------------------------------------------
# API：首页命令面板搜索 + 随机推荐 + AI 建议
# ---------------------------------------------------------------------------
_WIKI_PAGES = [
    ("/wiki/timeline", "📅", "版本时间线"), ("/wiki/characters", "👥", "角色索引"),
    ("/wiki/character-stats", "📊", "角色统计"), ("/wiki/regions", "🗺️", "地区图鉴"),
    ("/wiki/factions", "⚔️", "阵营图鉴"), ("/wiki/paths", "🎯", "命途图鉴"),
    ("/wiki/books", "📚", "书架"), ("/wiki/lore", "📖", "星海纪闻"),
    ("/wiki/rewards", "🎁", "奖励统计"), ("/wiki/relationship", "🔗", "角色关系图"),
    ("/wiki/bookmarks", "🔖", "书签收藏"), ("/wiki/search", "🔍", "全文搜索"),
    ("/wiki/ai", "🤖", "AI 问答"),
]


@app.get("/api/home_search")
async def api_home_search(q: str = Query("")):
    q = (q or "").strip()
    if not q:
        state = get_state()
        recent_ids = list(state.data.get("visited", []))[-8:]
        recent = [{"type":"mission","icon":"🕐","title":_MISSION_INDEX[mid].title,
                    "subtitle":f"{_MISSION_INDEX[mid].category} · v{_MISSION_INDEX[mid].version}",
                    "url":f"/mission/{mid}"} for mid in reversed(recent_ids) if mid in _MISSION_INDEX]
        return {"results": [], "recent": recent, "wiki_pages": _WIKI_PAGES[:6]}
    ql = q.lower()
    results = []
    for url, icon, title in _WIKI_PAGES:
        if ql in title.lower():
            results.append({"type":"wiki","icon":icon,"title":title,"subtitle":"Wiki 页面","url":url,"score":100})
    for m in _MISSIONS:
        if ql in m.title.lower():
            results.append({"type":"mission","icon":"📜","title":m.title,
                "subtitle":f"{m.category} · v{m.version} · {m.region or ''}","url":f"/mission/{m.mission_id}","score":95})
            if len([r for r in results if r["type"]=="mission"]) >= 8: break
    for name, count in _CHAR_STATS[:200]:
        if ql in name.lower():
            results.append({"type":"character","icon":"👤","title":name,
                "subtitle":f"{count} 句台词","url":f"/wiki/character/{urllib.parse.quote(name)}","score":90})
    results.sort(key=lambda x: -x.get("score", 0))
    return {"results": results[:24], "recent": [], "wiki_pages": []}


@app.get("/api/random_mission")
async def api_random_mission():
    import random as _r
    if not _MISSIONS:
        return {"ok": False}
    m = _r.choice(_MISSIONS)
    return {"ok": True, "mission_id": m.mission_id, "title": m.title,
            "category": m.category, "version": m.version, "url": f"/mission/{m.mission_id}"}


@app.get("/api/ai/suggestions")
async def api_ai_suggestions():
    import random as _r
    pool = [
        {"icon":"🔗","category":"角色关系","color":"#9F7AFF","q":"卡芙卡和开拓者是什么关系？"},
        {"icon":"🗺️","category":"世界设定","color":"#67C7FF","q":"匹诺康尼的梦境世界是怎样的？"},
        {"icon":"📖","category":"剧情解析","color":"#FFD56B","q":"开拓任务中星核猎手的目标是什么？"},
        {"icon":"👤","category":"角色故事","color":"#FF8AAE","q":"三月七的身世有什么谜团？"},
        {"icon":"🛡️","category":"阵营势力","color":"#7FE08A","q":"仙舟联盟和星际和平公司的关系如何？"},
        {"icon":"🌌","category":"星神设定","color":"#D4AF37","q":"「毁灭」星神纳努克为什么想要毁灭一切？"},
        {"icon":"🎬","category":"版本剧情","color":"#67C7FF","q":"2.0 版本的主线讲了什么？"},
        {"icon":"📚","category":"书籍阅读","color":"#FF6B7A","q":"游戏中有哪些关于星神的书籍？"},
    ]
    _r.shuffle(pool)
    return {"suggestions": pool[:6]}


# ---------------------------------------------------------------------------
# API：书签切换（HTMX 替换按钮）
# ---------------------------------------------------------------------------
@app.get("/api/bookmark/{mid}", response_class=HTMLResponse)
async def api_bookmark(mid: str, request: Request):
    m = _get_mission(mid)
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    state = get_state()
    is_bm = state.toggle_bookmark(mid, m.title)
    ctx = _base_ctx(request, mission=m, is_bookmarked=is_bm)
    return templates.TemplateResponse("_bookmark_button.html", ctx)


# ---------------------------------------------------------------------------
# API：书签移除（HTMX，从书签列表移除一行）
# ---------------------------------------------------------------------------
@app.get("/api/bookmark/remove/{mid}", response_class=HTMLResponse)
async def api_bookmark_remove(mid: str, request: Request):
    state = get_state()
    if state.is_bookmarked(mid):
        state.remove_bookmark(mid)
    # 返回空内容（HTMX 会用 outerHTML 替换，从而移除该行）
    return HTMLResponse(content="")


# ---------------------------------------------------------------------------
# 路由：任务详情（HTMX 局部 / 直接访问完整页面）
# ---------------------------------------------------------------------------
@app.get("/mission/{mid}", response_class=HTMLResponse)
async def mission_detail(
    mid: str,
    request: Request,
    view: str = Query("bubble"),
    speaker: str = Query(""),
    q: str = Query(""),
):
    m = _get_mission(mid)
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")

    state = get_state()
    state.set_last_mission(mid, view)
    is_bookmarked = state.is_bookmarked(mid)
    is_visited = state.is_visited(mid)

    blocks = build_blocks(m.content_lines)
    if speaker:
        blocks = filter_blocks_by_speaker(blocks, speaker)
    if q:
        blocks = highlight_blocks(blocks, q)
    rewards = P._split_rewards(m.rewards) if m.rewards else []

    # 上一/下一任务（仅在同 category 内）
    same_cat = [x for x in _MISSIONS if x.category == m.category]
    try:
        idx_in_cat = same_cat.index(m)
    except ValueError:
        idx_in_cat = -1
    prev_m = same_cat[idx_in_cat - 1] if idx_in_cat > 0 else None
    next_m = same_cat[idx_in_cat + 1] if 0 <= idx_in_cat < len(same_cat) - 1 else None

    is_htmx = request.headers.get("HX-Request") == "true"

    ctx = _base_ctx(
        request,
        mission=m,
        blocks=blocks,
        rewards=rewards,
        is_bookmarked=is_bookmarked,
        is_visited=is_visited,
        prev_mission=prev_m,
        next_mission=next_m,
        view_mode=view,
        filter_speaker=speaker,
        search_query=q,
        speakers=m.speakers or [],
    )

    if is_htmx:
        return templates.TemplateResponse("mission.html", ctx)
    else:
        return templates.TemplateResponse("mission_full.html", ctx)


# ---------------------------------------------------------------------------
# 导出任务为 Markdown / 纯文本
# ---------------------------------------------------------------------------
@app.get("/api/export/{mid}")
async def api_export(mid: str, fmt: str = Query("md")):
    m = _get_mission(mid)
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    if fmt == "txt":
        content = P.export_mission_text(m)
        media_type = "text/plain; charset=utf-8"
        filename = f"{m.title}.txt"
    else:
        content = P.export_mission_markdown(m)
        media_type = "text/markdown; charset=utf-8"
        filename = f"{m.title}.md"
    # RFC 5987: 使用 filename* 处理非 ASCII 文件名
    encoded_filename = urllib.parse.quote(filename)
    headers = {
        "Content-Disposition": f"attachment; filename=\"export.{fmt}\"; filename*=UTF-8''{encoded_filename}"
    }
    return Response(content=content, media_type=media_type, headers=headers)


# ---------------------------------------------------------------------------
# Wiki: 全文搜索页
# ---------------------------------------------------------------------------
@app.get("/wiki/search", response_class=HTMLResponse)
async def wiki_search(
    request: Request,
    q: str = Query(""),
    mode: str = Query("fulltext"),
    limit: int = Query(100),
):
    results: list[dict] = []
    if q:
        if mode == "dialogue":
            results = _search_dialogues(q, limit=limit)
        elif mode == "mission_name":
            results = _search_mission_name(q, limit=limit)
        elif mode == "character":
            results = _search_character(q, limit=limit)
        else:
            results = _search_fulltext(q, limit=limit)

    # 聚合：按 mission_id 分组统计
    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        grouped[r["mission_id"]].append(r)
    grouped_sorted = sorted(grouped.items(), key=lambda kv: -len(kv[1]))

    ctx = _base_ctx(
        request,
        page="search",
        query=q,
        mode=mode,
        limit=limit,
        results=results,
        grouped=grouped_sorted,
        total_results=len(results),
    )
    return templates.TemplateResponse("wiki/search.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 角色统计（Top 50 条形图）
# ---------------------------------------------------------------------------
@app.get("/wiki/character-stats", response_class=HTMLResponse)
async def wiki_character_stats(request: Request):
    top_n = 50
    stats = _CHAR_STATS[:top_n]
    max_count = stats[0][1] if stats else 1
    total_chars = len(_CHAR_INDEX)
    total_dialogues = _total_dialogues()

    # 按区间统计
    brackets = [(1, 9), (10, 49), (50, 199), (200, 499), (500, 999999)]
    bracket_labels = ["1-9", "10-49", "50-199", "200-499", "500+"]
    bracket_counts = []
    for lo, hi in brackets:
        c = sum(1 for _, n in _CHAR_STATS if lo <= n <= hi)
        bracket_counts.append(c)
    bracket_pairs = list(zip(bracket_labels, bracket_counts))

    ctx = _base_ctx(
        request,
        page="character_stats",
        stats=stats,
        max_count=max_count,
        total_chars=total_chars,
        total_dialogues=total_dialogues,
        bracket_pairs=bracket_pairs,
        bracket_max=max(bracket_counts) if bracket_counts else 1,
    )
    return templates.TemplateResponse("wiki/character_stats.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 书签列表
# ---------------------------------------------------------------------------
@app.get("/wiki/bookmarks", response_class=HTMLResponse)
async def wiki_bookmarks(request: Request):
    state = get_state()
    bookmarks = state.get_bookmarks()
    items = []
    for b in bookmarks:
        m = _MISSION_INDEX.get(b["mission_id"])
        if m:
            items.append({
                "mission_id": b["mission_id"],
                "title": m.title,
                "category": m.category,
                "chapter": m.chapter,
                "sub_chapter": m.sub_chapter,
                "version": m.version,
                "region": m.region,
                "note": b.get("note", ""),
                "ts": b.get("ts", 0),
            })

    ctx = _base_ctx(
        request,
        page="bookmarks",
        bookmarks=items,
    )
    return templates.TemplateResponse("wiki/bookmarks.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 版本时间线
# ---------------------------------------------------------------------------
@app.get("/wiki/timeline", response_class=HTMLResponse)
async def wiki_timeline(request: Request):
    timeline = _VERSION_TIMELINE
    total = sum(len(t["missions"]) for t in timeline)
    max_count = max((len(t["missions"]) for t in timeline), default=1)

    cat_icons = {
        "开拓任务": "⚔️", "开拓续闻": "📚", "活动任务": "🎉",
        "冒险任务": "🗺️", "同行任务": "🤝", "日常任务": "📅",
        "交互事件": "💬", "终末任务": "🌑",
    }

    ctx = _base_ctx(
        request,
        page="timeline",
        timeline=timeline,
        total=total,
        max_count=max_count,
        cat_icons=cat_icons,
    )
    return templates.TemplateResponse("wiki/timeline.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 地区列表
# ---------------------------------------------------------------------------
@app.get("/wiki/regions", response_class=HTMLResponse)
async def wiki_regions(request: Request):
    raw = sorted(_REGION_INDEX.items(), key=lambda x: -len(x[1]))
    _mission_map = {m.mission_id: m for m in _MISSIONS}
    regions_enhanced = []
    for name, ms in raw:
        ids = {m["mission_id"] for m in ms}
        speakers: set[str] = set()
        versions: set[str] = set()
        categories: set[str] = set()
        for m in _MISSIONS:
            if m.mission_id in ids:
                if m.speakers:
                    speakers.update(m.speakers)
                if m.version:
                    versions.add(m.version)
                if m.category:
                    categories.add(m.category)
        regions_enhanced.append({
            "name": name,
            "missions": ms,
            "count": len(ms),
            "speaker_count": len(speakers),
            "versions": sorted(versions, key=lambda v: [int(x) for x in v.split(".")]) if versions else [],
            "categories": sorted(categories),
        })
    ctx = _base_ctx(
        request,
        page="regions",
        regions=regions_enhanced,
    )
    return templates.TemplateResponse("wiki/regions.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 地区详情
# ---------------------------------------------------------------------------
@app.get("/wiki/region/{name}", response_class=HTMLResponse)
async def wiki_region_detail(name: str, request: Request):
    decoded = urllib.parse.unquote(name)
    missions = _REGION_INDEX.get(decoded, [])
    info = P.get_region_info(decoded)

    # 同地区角色（去重 Top 30）
    speakers: list[str] = []
    for m_id in (d["mission_id"] for d in missions):
        m = _MISSION_INDEX.get(m_id)
        if m:
            for s in m.speakers:
                if s not in speakers:
                    speakers.append(s)
                if len(speakers) >= 30:
                    break
        if len(speakers) >= 30:
            break

    # 按版本分组
    by_version: dict[str, list[dict]] = defaultdict(list)
    for d in missions:
        m = _MISSION_INDEX.get(d["mission_id"])
        if m:
            by_version[m.version or "未知"].append(m)
    sorted_versions = sorted(by_version.items())

    ctx = _base_ctx(
        request,
        page="region_detail",
        region_name=decoded,
        region_info=info,
        missions=missions,
        speakers=speakers,
        by_version=sorted_versions,
    )
    return templates.TemplateResponse("wiki/region_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 角色索引（分页 + 搜索）
# ---------------------------------------------------------------------------
@app.get("/wiki/characters", response_class=HTMLResponse)
async def wiki_characters(
    request: Request,
    q: str = Query(""),
    page: int = Query(1),
    page_size: int = Query(60),
):
    # 构建角色数据
    all_chars = []
    for name, lines in _CHAR_INDEX.items():
        dialogue_count = len(lines)
        mission_count = len(set(d["mission_id"] for d in lines))
        all_chars.append({"name": name, "dialogue_count": dialogue_count, "mission_count": mission_count})
    all_chars.sort(key=lambda x: -x["dialogue_count"])

    # 搜索过滤
    if q:
        ql = q.lower()
        all_chars = [c for c in all_chars if ql in c["name"].lower()]

    total = len(all_chars)
    page = max(1, page)
    page_size = max(12, min(200, page_size))
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    page_no = min(page, total_pages)
    start = (page_no - 1) * page_size
    page_chars = all_chars[start:start + page_size]

    ctx = _base_ctx(
        request,
        page="characters",
        all_chars=all_chars,
        page_chars=page_chars,
        total=total,
        page_no=page_no,
        page_size=page_size,
        total_pages=total_pages,
        query=q,
    )
    return templates.TemplateResponse("wiki/characters.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 角色详情
# ---------------------------------------------------------------------------
@app.get("/wiki/character/{name}", response_class=HTMLResponse)
async def wiki_character_detail(name: str, request: Request):
    decoded = urllib.parse.unquote(name)
    char_lines = _CHAR_INDEX.get(decoded, [])
    char_missions_data = P.get_character_missions(_MISSIONS, decoded)
    co_occurrences = P.get_character_co_occurrences(_MISSIONS, decoded, top_n=15)
    info = P.get_character_info(decoded)
    sty = _char_style(decoded)

    # 角色故事
    story = None
    if _HAS_CS:
        try:
            story = CS.get_character_story(decoded)
        except Exception:
            story = None

    # 经典台词（取最长的 5 条）
    sorted_lines = sorted(char_lines, key=lambda d: -len(d.get("text", "")))[:5]

    ctx = _base_ctx(
        request,
        page="character_detail",
        char_name=decoded,
        char_lines=char_lines,
        char_missions=char_missions_data,
        co_occurrences=co_occurrences,
        info=info,
        story=story,
        sty=sty,
        top_lines=sorted_lines,
        dialogue_count=len(char_lines),
        mission_count=len(char_missions_data),
    )
    return templates.TemplateResponse("wiki/character_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 角色故事
# ---------------------------------------------------------------------------
@app.get("/wiki/character-story/{name}", response_class=HTMLResponse)
async def wiki_character_story(name: str, request: Request):
    decoded = urllib.parse.unquote(name)
    story = None
    if _HAS_CS:
        try:
            story = CS.get_character_story(decoded)
        except Exception:
            story = None
    sty = _char_style(decoded)
    info = P.get_character_info(decoded)

    ctx = _base_ctx(
        request,
        page="character_story",
        char_name=decoded,
        story=story,
        sty=sty,
        info=info,
    )
    return templates.TemplateResponse("wiki/character_story.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 奖励统计
# ---------------------------------------------------------------------------
@app.get("/wiki/rewards", response_class=HTMLResponse)
async def wiki_rewards(request: Request):
    all_items = []
    for m in _MISSIONS:
        if not m.rewards:
            continue
        items = P._split_rewards(m.rewards)
        for item in items:
            if item["count"] > 0:
                all_items.append({
                    "name": item["name"], "count": item["count"],
                    "category": m.category, "version": m.version,
                    "mission_id": m.mission_id, "mission_title": m.title,
                })

    # 按名称统计
    name_stats: dict[str, dict] = defaultdict(lambda: {"count": 0, "missions": set(), "categories": set()})
    for item in all_items:
        name_stats[item["name"]]["count"] += item["count"]
        name_stats[item["name"]]["missions"].add(item["mission_id"])
        name_stats[item["name"]]["categories"].add(item["category"])
    sorted_names = sorted(name_stats.items(), key=lambda x: -x[1]["count"])
    total_count = sum(s["count"] for _, s in sorted_names)

    # 按版本统计
    version_stats: dict[str, dict] = defaultdict(lambda: {"count": 0, "missions": set(), "types": set()})
    for item in all_items:
        version_stats[item["version"]]["count"] += item["count"]
        version_stats[item["version"]]["missions"].add(item["mission_id"])
        version_stats[item["version"]]["types"].add(item["name"])
    sorted_versions = sorted(version_stats.items())

    # 按分类统计
    cat_stats: dict[str, dict] = defaultdict(lambda: {"count": 0, "missions": set(), "types": set()})
    for item in all_items:
        cat_stats[item["category"]]["count"] += item["count"]
        cat_stats[item["category"]]["missions"].add(item["mission_id"])
        cat_stats[item["category"]]["types"].add(item["name"])
    sorted_cats = sorted(cat_stats.items(), key=lambda x: -x[1]["count"])

    # 详细列表（按名称分组，列出每个任务的奖励）
    detail_by_name: dict[str, list[dict]] = defaultdict(list)
    for item in all_items:
        detail_by_name[item["name"]].append(item)

    max_name = sorted_names[0][1]["count"] if sorted_names else 1
    max_ver = max((v["count"] for _, v in sorted_versions), default=1)
    max_cat = max((v["count"] for _, v in sorted_cats), default=1)

    ctx = _base_ctx(
        request,
        page="rewards",
        all_items_count=len(all_items),
        distinct_names=len(name_stats),
        total_count=total_count,
        sorted_names=sorted_names[:30],
        sorted_versions=sorted_versions,
        sorted_cats=sorted_cats,
        detail_by_name=detail_by_name,
        max_name=max_name,
        max_ver=max_ver,
        max_cat=max_cat,
    )
    return templates.TemplateResponse("wiki/rewards.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 阵营列表
# ---------------------------------------------------------------------------
@app.get("/wiki/factions", response_class=HTMLResponse)
async def wiki_factions(request: Request):
    # 为每个阵营补全任务统计
    factions = []
    for name, info in FACTIONS_DATA.items():
        # 找出该阵营成员参与的所有任务
        member_missions: list[str] = []
        for member in info["members"]:
            for m in _MISSIONS:
                if member in (m.speakers or []):
                    if m.mission_id not in member_missions:
                        member_missions.append(m.mission_id)
        factions.append({
            "name": name,
            "color": info["color"],
            "icon": info["icon"],
            "desc": info["desc"],
            "members": info["members"],
            "path": info.get("path", "—"),
            "aeon": info.get("aeon", "—"),
            "member_count": len(info["members"]),
            "mission_count": len(member_missions),
        })

    ctx = _base_ctx(
        request,
        page="factions",
        factions=factions,
    )
    return templates.TemplateResponse("wiki/factions.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 阵营详情
# ---------------------------------------------------------------------------
@app.get("/wiki/faction/{name}", response_class=HTMLResponse)
async def wiki_faction_detail(name: str, request: Request):
    decoded = urllib.parse.unquote(name)
    info = FACTIONS_DATA.get(decoded)
    if not info:
        raise HTTPException(status_code=404, detail="阵营不存在")

    # 成员的任务
    member_missions: dict[str, list[P.Mission]] = {}
    all_mission_ids: set[str] = set()
    for member in info["members"]:
        ms = []
        for m in _MISSIONS:
            if member in (m.speakers or []):
                ms.append(m)
                all_mission_ids.add(m.mission_id)
        member_missions[member] = ms

    # 阵营相关任务（去重，按版本排序）
    related_missions = [_MISSION_INDEX[mid] for mid in all_mission_ids if mid in _MISSION_INDEX]
    related_missions.sort(key=lambda m: (m.version or "0", m.title))

    ctx = _base_ctx(
        request,
        page="faction_detail",
        faction_name=decoded,
        faction_info=info,
        member_missions=member_missions,
        related_missions=related_missions,
    )
    return templates.TemplateResponse("wiki/faction_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 命途列表
# ---------------------------------------------------------------------------
@app.get("/wiki/paths", response_class=HTMLResponse)
async def wiki_paths(request: Request):
    paths = []
    for name, info in PATHS_DATA.items():
        # 统计该命途下的角色（基于 CHARACTER_INFO）
        chars_on_path = []
        for cname, cinfo in P.CHARACTER_INFO.items():
            if name in cinfo.get("path", ""):
                chars_on_path.append(cname)
        paths.append({
            "name": name,
            "color": info["color"],
            "icon": info["icon"],
            "aeon": info["aeon"],
            "desc": info["desc"],
            "chars": chars_on_path,
            "char_count": len(chars_on_path),
        })

    ctx = _base_ctx(
        request,
        page="paths",
        paths=paths,
    )
    return templates.TemplateResponse("wiki/paths.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 命途详情
# ---------------------------------------------------------------------------
@app.get("/wiki/path/{name}", response_class=HTMLResponse)
async def wiki_path_detail(name: str, request: Request):
    decoded = urllib.parse.unquote(name)
    info = PATHS_DATA.get(decoded)
    if not info:
        raise HTTPException(status_code=404, detail="命途不存在")

    # 命途下的角色（基于 CHARACTER_INFO）
    chars_on_path = []
    for cname, cinfo in P.CHARACTER_INFO.items():
        if decoded in cinfo.get("path", ""):
            dialogue_count = len(_CHAR_INDEX.get(cname, []))
            chars_on_path.append({
                "name": cname,
                "info": cinfo,
                "dialogue_count": dialogue_count,
            })
    chars_on_path.sort(key=lambda x: -x["dialogue_count"])

    # 命途下角色的任务（去重）
    mission_ids: set[str] = set()
    for c in chars_on_path:
        for m in _MISSIONS:
            if c["name"] in (m.speakers or []):
                mission_ids.add(m.mission_id)
    related_missions = [_MISSION_INDEX[mid] for mid in mission_ids if mid in _MISSION_INDEX]
    related_missions.sort(key=lambda m: (m.version or "0", m.title))

    ctx = _base_ctx(
        request,
        page="path_detail",
        path_name=decoded,
        path_info=info,
        chars=chars_on_path,
        related_missions=related_missions[:60],
        related_missions_total=len(related_missions),
    )
    return templates.TemplateResponse("wiki/path_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 书架
# ---------------------------------------------------------------------------
@app.get("/wiki/books", response_class=HTMLResponse)
async def wiki_books(request: Request):
    books = []
    categories_dict = {}
    if _HAS_BK:
        try:
            books = BK.get_all_books()
            categories_dict = BK.get_categories()
        except Exception as e:
            print(f"[books] 加载失败: {e}")

    # 把书按分类组织（如果有分类信息）；否则按地区
    grouped_books: dict[str, list] = defaultdict(list)
    for b in books:
        cat = b.region or "未分类"
        grouped_books[cat].append(b)

    # 优先用 categories_dict
    if categories_dict:
        grouped_books = {}
        for cat, names in categories_dict.items():
            grouped_books[cat] = []
            for name in names:
                # 找到对应的书
                for b in books:
                    if b.title == name:
                        grouped_books[cat].append(b)
                        break

    ctx = _base_ctx(
        request,
        page="books",
        books=books,
        grouped_books=grouped_books,
        total_books=len(books),
        has_books_module=_HAS_BK,
    )
    return templates.TemplateResponse("wiki/books.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 书籍详情
# ---------------------------------------------------------------------------
@app.get("/wiki/book/{title}", response_class=HTMLResponse)
async def wiki_book_detail(title: str, request: Request):
    decoded = urllib.parse.unquote(title)
    book = None
    if _HAS_BK:
        try:
            book = BK.get_book(decoded)
        except Exception:
            book = None

    ctx = _base_ctx(
        request,
        page="book_detail",
        book_title=decoded,
        book=book,
        has_books_module=_HAS_BK,
    )
    return templates.TemplateResponse("wiki/book_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 星海纪闻
# ---------------------------------------------------------------------------
@app.get("/wiki/lore", response_class=HTMLResponse)
async def wiki_lore(request: Request, category: str = Query("")):
    all_lore = []
    categories_list = []
    if _HAS_LO:
        try:
            all_lore = LO.get_all_lore()
            categories_list = LO.get_categories()
        except Exception as e:
            print(f"[lore] 加载失败: {e}")

    # 按分类分组
    by_category: dict[str, list] = defaultdict(list)
    for entry in all_lore:
        by_category[entry.category].append(entry)

    if category and category in by_category:
        shown_entries = by_category[category]
    else:
        shown_entries = all_lore

    # 子分类
    sections: dict[str, list] = defaultdict(list)
    for entry in shown_entries:
        sect = entry.section or "（未分类）"
        sections[sect].append(entry)

    ctx = _base_ctx(
        request,
        page="lore",
        all_lore=all_lore,
        categories_list=categories_list,
        current_category=category,
        sections=sections,
        total_count=len(all_lore),
        shown_count=len(shown_entries),
        has_lore_module=_HAS_LO,
    )
    return templates.TemplateResponse("wiki/lore.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 纪闻详情
# ---------------------------------------------------------------------------
@app.get("/wiki/lore/{title}", response_class=HTMLResponse)
async def wiki_lore_detail(title: str, request: Request, category: str = Query("")):
    decoded = urllib.parse.unquote(title)
    entry = None
    if _HAS_LO:
        try:
            entry = LO.get_lore(decoded, category)
        except Exception:
            entry = None

    # 相关条目（同 section）
    related = []
    if entry and _HAS_LO:
        try:
            for e in LO.get_all_lore():
                if e.category == entry.category and e.section == entry.section and e.title != entry.title:
                    related.append(e)
        except Exception:
            pass
    related = related[:10]

    ctx = _base_ctx(
        request,
        page="lore_detail",
        lore_title=decoded,
        entry=entry,
        related=related,
        has_lore_module=_HAS_LO,
    )
    return templates.TemplateResponse("wiki/lore_detail.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: 角色关系图
# ---------------------------------------------------------------------------
@app.get("/wiki/relationship", response_class=HTMLResponse)
async def wiki_relationship(request: Request, top_n: int = Query(60)):
    co_occurrence = P.build_co_occurrence(_MISSIONS, top_n=top_n)

    # 构造 ECharts 数据
    nodes_set: set[str] = set()
    for c in co_occurrence:
        nodes_set.add(c["source"])
        nodes_set.add(c["target"])

    # 节点大小 = 该节点的度数
    degree: dict[str, int] = defaultdict(int)
    for c in co_occurrence:
        degree[c["source"]] += c["weight"]
        degree[c["target"]] += c["weight"]

    nodes = []
    for name in nodes_set:
        sty = _char_style(name)
        nodes.append({
            "name": name,
            "value": degree[name],
            "symbolSize": min(60, 10 + degree[name] * 0.8),
            "itemStyle": {"color": sty["color"]},
        })
    nodes.sort(key=lambda n: -n["value"])

    links = [{"source": c["source"], "target": c["target"], "value": c["weight"]} for c in co_occurrence]

    # Top 关系列表（前 30 条）
    top_links = sorted(links, key=lambda x: -x["value"])[:30]

    ctx = _base_ctx(
        request,
        page="relationship",
        nodes=nodes,
        links=links,
        top_links=top_links,
        top_n=top_n,
        total_nodes=len(nodes),
        total_links=len(links),
    )
    return templates.TemplateResponse("wiki/relationship.html", ctx)


# ---------------------------------------------------------------------------
# Wiki: AI 问答
# ---------------------------------------------------------------------------
@app.get("/wiki/ai", response_class=HTMLResponse)
async def wiki_ai(request: Request):
    config = AI.load_config() if _HAS_AI else None
    ctx = _base_ctx(
        request,
        page="ai",
        has_ai=_HAS_AI,
        config=config,
    )
    return templates.TemplateResponse("wiki/ai.html", ctx)


@app.post("/api/ai/config")
async def api_ai_config(request: Request):
    if not _HAS_AI:
        return JSONResponse({"ok": False, "error": "AI 模块未加载"})
    data = await request.json()
    config = AI.load_config()
    config.provider = data.get("provider", config.provider)
    config.api_key = data.get("api_key", config.api_key)
    config.model = data.get("model", config.model)
    config.base_url = data.get("base_url", config.base_url)
    AI.save_config(config)
    return JSONResponse({"ok": True})


@app.get("/api/ai/test")
async def api_ai_test():
    if not _HAS_AI:
        return JSONResponse({"ok": False, "error": "AI 模块未加载"})
    config = AI.load_config()
    if not config.api_key:
        return JSONResponse({"ok": False, "error": "未配置 API Key"})
    ok, msg = AI.test_connection(config)
    return JSONResponse({"ok": ok, "error": msg if not ok else ""})


@app.post("/api/ai/ask")
async def api_ai_ask(request: Request):
    if not _HAS_AI:
        return JSONResponse({"error": "AI 模块未加载"})
    data = await request.json()
    question = data.get("question", "")
    history = data.get("history", [])

    if not question.strip():
        return JSONResponse({"error": "问题不能为空"})

    config = AI.load_config()
    if not config.api_key:
        return JSONResponse({"error": "未配置 API Key，请先在配置面板设置"})

    try:
        answer, context_chunks, error = AI.ask_question(question, _MISSIONS, config, history)
        if error:
            return JSONResponse({"error": error})
        return JSONResponse({
            "answer": answer,
            "context_count": len(context_chunks) if context_chunks else 0,
        })
    except Exception as e:
        return JSONResponse({"error": str(e)})


@app.post("/api/ai/ask_stream")
async def api_ai_ask_stream(request: Request):
    """SSE 流式 AI 问答端点"""
    if not _HAS_AI:
        return JSONResponse({"error": "AI module not loaded"})
    data = await request.json()
    question = data.get("question", "")
    history = data.get("history", [])
    if not question.strip():
        return JSONResponse({"error": "Question cannot be empty"})
    config = AI.load_config()
    if not config.api_key:
        return JSONResponse({"error": "API Key not configured"})

    async def event_stream():
        try:
            # 检索上下文
            context_chunks = AI.retrieve_context(_MISSIONS, question, top_k=5)
            # 构建消息
            messages = AI.build_context_messages(question, context_chunks, config, history)
            # 流式调用（含工具调用）
            for event_type, payload in AI.call_llm_with_tools_stream(config, messages, _MISSIONS, max_rounds=5, stream_final=True):
                import json as _json
                if isinstance(payload, dict):
                    data_str = _json.dumps(payload, ensure_ascii=False)
                elif isinstance(payload, str):
                    data_str = _json.dumps({"content": payload}, ensure_ascii=False)
                else:
                    data_str = _json.dumps({"value": payload}, ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data_str}\n\n"
        except Exception as e:
            import json as _json
            yield f"event: error\ndata: {_json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@app.get("/api/ai/panel", response_class=HTMLResponse)
async def api_ai_panel(request: Request):
    """返回 AI 侧边栏面板 HTML"""
    from urllib.parse import unquote
    mission_id = request.query_params.get("mission_id", "")
    character = unquote(request.query_params.get("character", ""))
    region = unquote(request.query_params.get("region", ""))

    config = AI.load_config() if _HAS_AI else None
    ctx = {
        "request": request,
        "has_ai": _HAS_AI,
        "config": config,
        "mission_id": mission_id,
        "character": character,
        "region": region,
    }
    return templates.TemplateResponse("_ai_panel.html", ctx)


# ---------------------------------------------------------------------------
# 工具路由
# ---------------------------------------------------------------------------
@app.get("/api/visited_count")
async def api_visited_count():
    state = get_state()
    return {"visited": state.get_visited_count(), "bookmarks": len(state.get_bookmarks())}


@app.get("/api/reload")
async def api_reload():
    """强制重新加载数据与状态"""
    _load_missions()
    reload_state()
    return {"ok": True, "count": len(_MISSIONS)}


# ---------------------------------------------------------------------------
# API：功能自检
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Route：使用帮助
# ---------------------------------------------------------------------------
@app.get("/wiki/help", response_class=HTMLResponse)
async def wiki_help(request: Request):
    return templates.TemplateResponse("wiki/help.html", {"request": request})


# ---------------------------------------------------------------------------
# API：功能自检
# ---------------------------------------------------------------------------
@app.get("/api/selfcheck")
async def api_selfcheck():
    """启动时自检：数据完整性 + API 可用性 + 模块加载 + AI 配置"""
    import time as _time
    t0 = _time.time()
    checks = []
    all_ok = True

    def add(name, ok, detail=""):
        nonlocal all_ok
        checks.append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            all_ok = False

    # 1. 数据加载
    add("剧情数据", len(_MISSIONS) > 0, f"{len(_MISSIONS)} 个任务")
    add("角色索引", len(_CHAR_INDEX) > 0, f"{len(_CHAR_INDEX)} 位角色")
    add("地区索引", len(_REGION_INDEX) > 0, f"{len(_REGION_INDEX)} 个地区")
    add("版本时间线", len(_VERSION_TIMELINE) > 0, f"{len(_VERSION_TIMELINE)} 个版本")
    add("角色统计", len(_CHAR_STATS) > 0, f"{len(_CHAR_STATS)} 条统计")

    # 2. 数据文件
    import os as _os
    data_dir = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "data")
    data_dir = _os.path.normpath(data_dir)
    add("分类文件", _os.path.isdir(_os.path.join(data_dir, "categories")), 
        f"data/categories/ {'存在' if _os.path.isdir(_os.path.join(data_dir, 'categories')) else '缺失'}")
    add("缓存文件", _os.path.exists(_os.path.join(data_dir, "missions.json")),
        f"missions.json {'存在' if _os.path.exists(_os.path.join(data_dir, 'missions.json')) else '缺失'}")
    add("星海纪闻", _os.path.exists(_os.path.join(data_dir, "星海纪闻.txt")),
        f"星海纪闻.txt {'存在' if _os.path.exists(_os.path.join(data_dir, '星海纪闻.txt')) else '缺失'}")

    # 3. 可选模块
    add("角色故事", _HAS_CS, "character_stories.py" + ("已加载" if _HAS_CS else "未加载"))
    add("书籍数据", _HAS_BK, "books.py" + ("已加载" if _HAS_BK else "未加载"))
    add("纪闻数据", _HAS_LO, "lore.py" + ("已加载" if _HAS_LO else "未加载"))
    add("AI 助手", _HAS_AI, "ai_assistant.py" + ("已加载" if _HAS_AI else "未加载"))

    # 4. AI 配置
    if _HAS_AI:
        try:
            cfg = AI.load_config()
            add("AI API Key", bool(cfg.api_key), 
                f"{'已配置' if cfg.api_key else '未配置'} · {cfg.provider}/{cfg.model}" if cfg.api_key else "请配置 API Key")
        except Exception as e:
            add("AI API Key", False, f"读取失败: {e}")
    else:
        add("AI API Key", False, "AI 模块未加载")

    # 5. 用户状态
    try:
        state = get_state()
        add("阅读进度", True, f"已读 {state.get_visited_count()}/{len(_MISSIONS)} · 收藏 {len(state.get_bookmarks())}")
    except Exception as e:
        add("阅读进度", False, f"状态读取失败: {e}")

    # 6. 统计
    total_dialogues = _total_dialogues() if _MISSIONS else 0
    add("对话数据", total_dialogues > 0, f"{total_dialogues} 句对话")

    elapsed = round((_time.time() - t0) * 1000, 1)
    return {
        "ok": all_ok,
        "elapsed_ms": elapsed,
        "checks": checks,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
        }
    }


# ---------------------------------------------------------------------------
# 启动入口
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    print(f"[server] 启动于 http://{HOST}:{PORT}")
    uvicorn.run(
        "web.server:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info",
        access_log=False,
    )
