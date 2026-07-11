"""all_missions.txt 剧情文本解析器

文件结构:
    ============================================================
    ▼ 章节名                                       <- 大章节标题
    ============================================================

    ## 任务名                                       <- 任务标题
      任务地区：X | 任务类型：Y | 开放等级：Z | 所属版本：W
      任务描述：...
      奖励：...
      出场：角色名角色名...                          <- 可选

    ▎剧情梗概                                       <- 可选
    自由文本...

    ▎剧情内容
      【场景标记】
      角色名：「台词」
      · 旁白/选项
      ◆ 过场动画 ◆
      ◆ 额外对话（X） ◆
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterator


def _get_app_root() -> str:
    """获取应用根目录，兼容 PyInstaller 打包后的环境。
    - 开发环境：返回脚本所在目录
    - 打包环境（onefile）：返回 sys._MEIPASS（临时解压目录）
    - 打包环境（onedir）：返回可执行文件所在目录
    """
    if hasattr(sys, "_MEIPASS"):
        # PyInstaller onefile 模式：临时解压目录
        return sys._MEIPASS
    # 开发环境或 onedir 模式
    # 优先用 __file__（parser.py 所在目录）
    file_dir = os.path.dirname(os.path.abspath(__file__))
    if os.path.isdir(file_dir):
        return file_dir
    # 回退：当前工作目录
    return os.getcwd()


def _get_data_dir() -> str:
    """获取数据目录（用于缓存和状态文件）
    - 打包后：放在用户可写目录（用户家目录下 ~/.star_rail_viewer/）
    - 开发环境：放在脚本目录下的 data/
    """
    if hasattr(sys, "_MEIPASS") or getattr(sys, "frozen", False):
        # 打包后：用户家目录
        home = os.path.expanduser("~")
        data_dir = os.path.join(home, ".star_rail_viewer")
        os.makedirs(data_dir, exist_ok=True)
        return data_dir
    # 开发环境
    return os.path.join(_get_app_root(), "data")


APP_ROOT = _get_app_root()
DATA_DIR = _get_data_dir()


def _find_source_file() -> str:
    """智能查找剧情源文件 all_missions.txt（向后兼容旧版本）"""
    env_path = os.environ.get("STAR_RAIL_DATA")
    if env_path and os.path.exists(env_path):
        return env_path
    candidates = [
        os.path.join(APP_ROOT, "all_missions.txt"),
        os.path.join(os.path.dirname(APP_ROOT), "upload", "all_missions.txt"),
        os.path.join(os.path.dirname(APP_ROOT), "all_missions.txt"),
        os.path.join(os.getcwd(), "all_missions.txt"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


def _find_categories_dir() -> str:
    """查找分类文件目录（多文件模式）
    增强版：检查更多候选路径，输出调试信息
    """
    # 候选路径（按优先级）
    cwd = os.getcwd()
    file_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else cwd
    candidates = [
        os.path.join(file_dir, "data", "categories"),       # parser.py 同级的 data/categories
        os.path.join(file_dir, "categories"),                # parser.py 同级的 categories
        os.path.join(cwd, "data", "categories"),             # 当前工作目录的 data/categories
        os.path.join(cwd, "categories"),                     # 当前工作目录的 categories
        os.path.join(APP_ROOT, "data", "categories"),        # APP_ROOT 的 data/categories
        os.path.join(APP_ROOT, "categories"),                # APP_ROOT 的 categories
        os.path.join(os.path.dirname(APP_ROOT), "categories"),
    ]
    # 去重
    seen = set()
    unique_candidates = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique_candidates.append(c)

    for c in unique_candidates:
        if os.path.isdir(c):
            txts = [f for f in os.listdir(c) if f.endswith(".txt")]
            if txts:
                return c
    return ""


SOURCE_FILE = _find_source_file()
CATEGORIES_DIR = _find_categories_dir()
CACHE_FILE = os.path.join(DATA_DIR, "missions.json")

# 角色名提取正则：`角色名：「...」` (允许嵌套引号)
# 形如 `卡芙卡：「...」`
DIALOGUE_RE = re.compile(r"^(?:·\s*)?(?P<speaker>[^\s·「」:：]{1,12})\s*[：:]\s*[「『](?P<text>.*?)[」』]\s*$")
# 旁白式对话（无引号）：`· 角色名：文本` — 角色名短、有冒号、冒号后是非空文本
NARRATION_DIALOGUE_RE = re.compile(r"^(?:·\s*)(?P<speaker>[^\s·「」:：]{1,12})\s*[：:]\s*(?P<text>.+?)\s*$")
# 纯旁白/选项：`· 文本` (没有引号，没有"角色名：" 前缀)
NARRATION_RE = re.compile(r"^(?:·\s*)(?P<text>.+?)\s*$")
# 场景标记 【XXX】
SCENE_RE = re.compile(r"^\s*【(?P<text>[^】]+)】\s*$")
# 过场动画/额外对话段标头
SECTION_RE = re.compile(r"^\s*◆\s*(?P<type>过场动画|额外对话(?:（[^】]+）?)?)\s*◆\s*$")
# 大章节
CHAPTER_RE = re.compile(r"^▼\s+(?P<name>.+?)\s*$")
# 子章节（● XXX）
SUB_CHAPTER_RE = re.compile(r"^●\s+(?P<name>.+?)\s*$")
# 任务标题
MISSION_RE = re.compile(r"^##\s+(?P<name>.+?)\s*$")
# 元信息行（完整版）
META_RE = re.compile(r"^\s*任务地区：(?P<region>[^|]+?)\s*\|\s*任务类型：(?P<type>[^|]+?)\s*\|\s*开放等级：(?P<level>\d+)\s*\|\s*所属版本：(?P<version>.+?)\s*$")
# 元信息行（精简版：只有所属版本，用于交互事件等）
META_VERSION_ONLY_RE = re.compile(r"^\s*所属版本：(?P<version>.+?)\s*$")
DESC_RE = re.compile(r"^\s*任务描述：(?P<desc>.+?)\s*$")
REWARD_RE = re.compile(r"^\s*奖励：(?P<reward>.+?)\s*$")
CAST_RE = re.compile(r"^\s*出场：(?P<cast>.+?)\s*$")
# 段落标头
SUMMARY_HEADER_RE = re.compile(r"^▎\s*剧情梗概\s*$")
CONTENT_HEADER_RE = re.compile(r"^▎\s*剧情内容\s*$")


@dataclass
class DialogueLine:
    """单行对话/旁白/场景标记"""
    kind: str  # 'dialogue' | 'narration' | 'scene' | 'section_header'
    speaker: str = ""  # 仅 dialogue 有
    text: str = ""
    section: str = ""  # 当前所属段落（过场动画/额外对话X/主流程）


@dataclass
class Mission:
    mission_id: str  # 全局唯一 ID (chapter_idx_mission_idx)
    title: str
    chapter: str  # 所属大章节名（▼）
    sub_chapter: str = ""  # 所属子章节名（●），如 "序幕•空间站「黑塔」" / "1.0-1.6" / "帕姆任务"
    category: str = ""  # 任务分类（来自文件名，如 "开拓任务" "活动任务"）
    region: str = ""
    mission_type: str = ""
    level: int = 0
    version: str = ""
    description: str = ""
    rewards: str = ""
    cast: str = ""  # 原始出场字段
    summary: str = ""  # 剧情梗概原文
    content_lines: list[DialogueLine] = field(default_factory=list)
    # 派生：该任务出现的所有角色名（去重，保持出现顺序）
    speakers: list[str] = field(default_factory=list)
    # 行号范围（用于跳转/调试）
    start_line: int = 0
    end_line: int = 0


def _extract_metadata(line: str) -> dict | None:
    """解析 `任务地区：X | 任务类型：Y | 开放等级：Z | 所属版本：W`"""
    m = META_RE.match(line)
    if not m:
        return None
    return {
        "region": m.group("region").strip(),
        "mission_type": m.group("type").strip(),
        "level": int(m.group("level")),
        "version": m.group("version").strip(),
    }


def _split_rewards(reward_str: str) -> list[dict]:
    """把奖励字符串拆成 [{name:'星琼', count:330}, ...]

    支持格式：
    - `星琼× 330` (× + 空格)
    - `星琼×\xa0330` (× + non-breaking space)
    - `星琼×330` (× 无空格)
    - `金色遗器*4` (* 号)
    - `信用点× 346200`
    - 用 `、` 或 `,` 分隔
    - 相邻项无分隔符：`里程× 600信用点× 5000`
    """
    if not reward_str:
        return []

    # 标准化：把 \xa0 替换为普通空格
    s = reward_str.replace('\xa0', ' ')

    # 第一步：按 `、` 或 `,` 或 `，` 分隔
    # 但要注意：只有当分隔符后面跟的是"名称"时才切分
    # 用正则：在 `、,，` 后面切分
    parts = re.split(r'[、,，]\s*', s)

    # 第二步：对每个 part，如果其中包含多个 `×数字`，再按边界切分
    items = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # 用 lookahead 切分：每个 `× 数字` 或 `*数字` 后面紧跟中文字符或字母
        # 注意：lookbehind 需要固定宽度，所以先匹配再切分
        # 方案：用 findall 找出所有 `名称×数字` 或 `名称*数字` 模式
        matches = re.findall(r'([A-Za-z\u4e00-\u9fff][A-Za-z\u4e00-\u9fff\w·]*?)\s*[*×]\s*(\d+)', part)
        if matches:
            for name, count in matches:
                name = re.sub(r'^[、,，\s]+|[、,，\s]+$', '', name)
                if name:
                    items.append({"name": name, "count": int(count)})
        else:
            # 没有匹配到 ×数字 格式，作为无数量奖励
            name = re.sub(r'^[、,，\s]+|[、,，\s]+$', '', part)
            if name:
                items.append({"name": name, "count": 0})
    return items


def parse_file(path: str = None, category: str = "") -> list[Mission]:
    """主解析函数：解析单个文件，返回任务列表

    Args:
        path: 文件路径，None 则使用 SOURCE_FILE
        category: 任务分类名（如 "开拓任务" "活动任务"），来自文件名
    """
    if path is None:
        path = SOURCE_FILE
    if not os.path.exists(path):
        # 友好的错误提示
        raise FileNotFoundError(
            f"\n{'='*60}\n"
            f"未找到剧情数据文件: {path}\n\n"
            f"解决方法（任选其一）：\n"
            f"  1. 把 .txt 文件放到应用同目录的 data/categories/ 子目录:\n"
            f"     {os.path.join(APP_ROOT, 'data', 'categories')}\n\n"
            f"  2. 设置环境变量 STAR_RAIL_DATA 指向文件位置:\n"
            f"     Linux/WSL:  export STAR_RAIL_DATA=/path/to/file.txt\n"
            f"     Windows:    set STAR_RAIL_DATA=C:\\path\\to\\file.txt\n"
            f"{'='*60}"
        )
    print(f"[parser] 加载: {path} (分类: {category or '默认'})")
    with open(path, "r", encoding="utf-8") as f:
        raw_lines = f.readlines()
    # 保留行号（1-indexed）
    lines = [(i + 1, line.rstrip("\n")) for i, line in enumerate(raw_lines)]

    missions: list[Mission] = []
    current_chapter = ""
    current_sub_chapter = ""
    current_mission: Mission | None = None
    # 解析状态：'header' | 'summary' | 'content'
    state = "header"
    current_section = ""  # 当前所属段落标头（过场动画/额外对话X/主流程）

    for line_no, line in lines:
        # 1. 大章节
        m = CHAPTER_RE.match(line)
        if m:
            current_chapter = m.group("name").strip()
            current_sub_chapter = ""  # 章节切换时重置子章节
            continue

        # 1.5 子章节
        m = SUB_CHAPTER_RE.match(line)
        if m:
            current_sub_chapter = m.group("name").strip()
            continue

        # 跳过分隔线
        if line.startswith("====") or line.strip() == "":
            continue

        # 2. 任务标题
        m = MISSION_RE.match(line)
        if m:
            # 收尾上一个任务
            if current_mission is not None:
                _finalize_mission(current_mission)
                missions.append(current_mission)
            current_mission = Mission(
                mission_id=f"m{len(missions):04d}",
                title=m.group("name").strip(),
                chapter=current_chapter,
                sub_chapter=current_sub_chapter,
                category=category or current_chapter,
                start_line=line_no,
            )
            state = "header"
            current_section = ""
            continue

        if current_mission is None:
            continue

        # 3. 元信息（完整版）
        meta = _extract_metadata(line)
        if meta and state == "header":
            current_mission.region = meta["region"]
            current_mission.mission_type = meta["mission_type"]
            current_mission.level = meta["level"]
            current_mission.version = meta["version"]
            continue

        # 3.5 元信息（精简版：只有版本）
        if state == "header":
            m = META_VERSION_ONLY_RE.match(line)
            if m:
                current_mission.version = m.group("version").strip()
                continue

        m = DESC_RE.match(line)
        if m and state == "header":
            current_mission.description = m.group("desc").strip()
            continue

        m = REWARD_RE.match(line)
        if m and state == "header":
            current_mission.rewards = m.group("reward").strip()
            continue

        m = CAST_RE.match(line)
        if m and state == "header":
            current_mission.cast = m.group("cast").strip()
            continue

        # 4. 段落标头
        if SUMMARY_HEADER_RE.match(line):
            state = "summary"
            continue
        if CONTENT_HEADER_RE.match(line):
            state = "content"
            current_section = ""  # 进入正文，重置 section
            continue

        # 5. 根据状态收集内容
        if state == "summary":
            # 梗概是多行自由文本，直接拼接
            text = line.strip()
            if text:
                if current_mission.summary:
                    current_mission.summary += "\n" + text
                else:
                    current_mission.summary = text
            continue

        if state == "content":
            # 5a. 段落标头 ◆ 过场动画 ◆ / ◆ 额外对话（X） ◆
            m = SECTION_RE.match(line)
            if m:
                current_section = m.group("type").strip()
                current_mission.content_lines.append(DialogueLine(
                    kind="section_header",
                    text=current_section,
                    section=current_section,
                ))
                continue

            # 5b. 场景标记 【XXX】
            m = SCENE_RE.match(line)
            if m:
                current_mission.content_lines.append(DialogueLine(
                    kind="scene",
                    text=m.group("text").strip(),
                    section=current_section,
                ))
                continue

            # 5c. 角色对话：`角色名：「...」`
            stripped = line.strip()
            if not stripped:
                continue

            # 先尝试整行匹配单条对话
            m = DIALOGUE_RE.match(stripped)
            if m:
                speaker = m.group("speaker").strip()
                text = m.group("text").strip()
                if speaker and text:  # 跳过空台词 `卡芙卡：「」`
                    current_mission.content_lines.append(DialogueLine(
                        kind="dialogue",
                        speaker=speaker,
                        text=text,
                        section=current_section,
                    ))
                    if speaker not in current_mission.speakers:
                        current_mission.speakers.append(speaker)
                continue

            # 多句对话挤在一行的情况
            if "「" in stripped and "」" in stripped:
                matches = list(re.finditer(r"([^\s·「」:：]{1,12})\s*[：:]\s*[「『]([^」』]*?)[」』]", stripped))
                if matches and len(matches) > 1:
                    for mm in matches:
                        speaker = mm.group(1).strip()
                        text = mm.group(2).strip()
                        if speaker and text:
                            current_mission.content_lines.append(DialogueLine(
                                kind="dialogue",
                                speaker=speaker,
                                text=text,
                                section=current_section,
                            ))
                            if speaker not in current_mission.speakers:
                                current_mission.speakers.append(speaker)
                    # 行首如果有非对话文本，作为旁白
                    prefix = stripped[:matches[0].start()].strip()
                    if prefix:
                        current_mission.content_lines.append(DialogueLine(
                            kind="narration",
                            text=prefix,
                            section=current_section,
                        ))
                    continue

            # 5d. 纯旁白/选项：`· 文本` 或 `  · 文本`
            #     但要先检查是否为"· 角色名：文本" 形式（无引号对话）
            m = NARRATION_DIALOGUE_RE.match(stripped)
            if m:
                speaker = m.group("speaker").strip()
                text = m.group("text").strip()
                if speaker and text:
                    current_mission.content_lines.append(DialogueLine(
                        kind="dialogue",
                        speaker=speaker,
                        text=text,
                        section=current_section,
                    ))
                    if speaker not in current_mission.speakers:
                        current_mission.speakers.append(speaker)
                    continue

            m = NARRATION_RE.match(stripped)
            if m:
                text = m.group("text").strip()
                if text:
                    current_mission.content_lines.append(DialogueLine(
                        kind="narration",
                        text=text,
                        section=current_section,
                    ))
                continue

            # 5e. 其他文本（很少见）：当作旁白
            current_mission.content_lines.append(DialogueLine(
                kind="narration",
                text=stripped,
                section=current_section,
            ))

    # 收尾最后一个任务
    if current_mission is not None:
        _finalize_mission(current_mission)
        missions.append(current_mission)

    return missions


def parse_all_categories() -> list[Mission]:
    """解析所有分类文件，返回合并后的任务列表"""
    all_missions: list[Mission] = []

    if CATEGORIES_DIR:
        # 多文件模式
        files = sorted([f for f in os.listdir(CATEGORIES_DIR) if f.endswith(".txt")])
        print(f"[parser] 发现 {len(files)} 个分类文件: {files}")
        for fname in files:
            fpath = os.path.join(CATEGORIES_DIR, fname)
            # 文件名（去掉 .txt）作为 category
            category = os.path.splitext(fname)[0]
            missions = parse_file(fpath, category=category)
            # 重新分配 mission_id（全局唯一）
            for m in missions:
                m.mission_id = f"m{len(all_missions):04d}"
                all_missions.append(m)
        return all_missions
    elif os.path.exists(SOURCE_FILE):
        # 单文件模式（向后兼容）
        return parse_file(SOURCE_FILE, category="开拓任务")
    else:
        raise FileNotFoundError(
            f"未找到剧情数据文件。请把分类 .txt 文件放到 data/categories/ 目录，"
            f"或设置环境变量 STAR_RAIL_DATA。"
        )


def _finalize_mission(m: Mission) -> None:
    """任务解析完后做的一些清理工作"""
    m.end_line = m.start_line
    if m.content_lines:
        # 重新计算 end_line 比较麻烦，先不存
        pass


# ---------------------------------------------------------------------------
# 缓存 & 加载
# ---------------------------------------------------------------------------

def _to_serializable(missions: list[Mission]) -> list[dict]:
    out = []
    for m in missions:
        d = asdict(m)
        out.append(d)
    return out


def save_cache(missions: list[Mission], path: str = CACHE_FILE) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {
        "version": 1,
        "source": SOURCE_FILE,
        "count": len(missions),
        "missions": _to_serializable(missions),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_cache(path: str = CACHE_FILE) -> list[Mission] | None:
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        missions = []
        for d in data["missions"]:
            lines = [DialogueLine(**l) for l in d.pop("content_lines", [])]
            m = Mission(**d, content_lines=lines)
            missions.append(m)
        return missions
    except Exception as e:
        print(f"[parser] cache load failed: {e}")
        return None


def get_missions(force_refresh: bool = False) -> list[Mission]:
    """获取所有任务（优先使用缓存）
    
    自动检测：
    - 如果 data/categories/ 目录存在且包含 .txt 文件，使用多文件模式
    - 否则使用单文件模式（all_missions.txt）
    """
    if not force_refresh:
        cached = load_cache()
        if cached is not None:
            # 校验缓存版本（如果源文件变了，需要重新解析）
            cache_info_path = CACHE_FILE + ".info"
            current_signature = _get_data_signature()
            if os.path.exists(cache_info_path):
                try:
                    with open(cache_info_path, "r", encoding="utf-8") as f:
                        cached_signature = f.read().strip()
                    if cached_signature == current_signature:
                        return cached
                    # 签名不匹配，缓存过期，重新解析
                    print(f"[parser] 数据文件已变更，重新解析...")
                except Exception:
                    pass
            else:
                # 没有签名文件 - 可能是旧版本缓存
                # 检查缓存内容是否与当前数据源匹配
                # 如果缓存的任务数明显不对（比如只有 1 个分类），强制重新解析
                cached_categories = set(m.category for m in cached if m.category)
                if CATEGORIES_DIR and len(cached_categories) <= 1:
                    print(f"[parser] 缓存可能过期（仅 {len(cached_categories)} 个分类），重新解析...")
                else:
                    return cached
    # 重新解析
    missions = parse_all_categories()
    save_cache(missions)
    # 保存签名
    try:
        with open(CACHE_FILE + ".info", "w", encoding="utf-8") as f:
            f.write(_get_data_signature())
    except Exception:
        pass
    return missions


def _get_data_signature() -> str:
    """获取数据文件的签名（用于缓存校验）
    包含文件路径 + 修改时间 + 文件大小
    """
    import hashlib
    parts = []
    if CATEGORIES_DIR and os.path.isdir(CATEGORIES_DIR):
        files = sorted([f for f in os.listdir(CATEGORIES_DIR) if f.endswith(".txt")])
        for fname in files:
            fpath = os.path.join(CATEGORIES_DIR, fname)
            stat = os.stat(fpath)
            parts.append(f"{fname}:{stat.st_mtime}:{stat.st_size}")
    elif os.path.exists(SOURCE_FILE):
        stat = os.stat(SOURCE_FILE)
        parts.append(f"all_missions.txt:{stat.st_mtime}:{stat.st_size}")
    return hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# 派生索引
# ---------------------------------------------------------------------------

def build_character_index(missions: list[Mission]) -> dict[str, list[dict]]:
    """构建角色→台词索引: {角色名: [{mission_id, title, chapter, category, sub_chapter, text, section}, ...]}"""
    idx: dict[str, list[dict]] = {}
    for m in missions:
        for line in m.content_lines:
            if line.kind == "dialogue" and line.speaker:
                idx.setdefault(line.speaker, []).append({
                    "mission_id": m.mission_id,
                    "title": m.title,
                    "chapter": m.chapter,
                    "category": m.category,
                    "sub_chapter": m.sub_chapter,
                    "text": line.text,
                    "section": line.section,
                })
    return idx


def build_chapter_tree(missions: list[Mission]) -> list[dict]:
    """构建章节树
    返回结构:
    - 单文件模式: [{chapter, missions: [{mission_id, title}]}]
    - 多文件模式: [{category, sub_chapters: [{sub_chapter, missions: [...]}]}]
    """
    # 检查是否多文件模式（有 category 字段且不全部相同）
    categories = set(m.category for m in missions if m.category)
    if len(categories) <= 1:
        # 单文件模式：原来的两层层级（chapter > mission）
        tree: list[dict] = []
        seen_chapters: dict[str, dict] = {}
        for m in missions:
            if m.chapter not in seen_chapters:
                node = {"chapter": m.chapter, "missions": [], "category": m.category}
                seen_chapters[m.chapter] = node
                tree.append(node)
            seen_chapters[m.chapter]["missions"].append({
                "mission_id": m.mission_id,
                "title": m.title,
            })
        return tree

    # 多文件模式：三层层级（category > sub_chapter > mission）
    tree = []
    seen_categories: dict[str, dict] = {}
    for m in missions:
        cat = m.category or "(未分类)"
        if cat not in seen_categories:
            cat_node = {"category": cat, "sub_chapters": [], "_sub_seen": {}}
            seen_categories[cat] = cat_node
            tree.append(cat_node)
        cat_node = seen_categories[cat]
        sub = m.sub_chapter or "(默认)"
        if sub not in cat_node["_sub_seen"]:
            sub_node = {"sub_chapter": sub, "missions": []}
            cat_node["_sub_seen"][sub] = sub_node
            cat_node["sub_chapters"].append(sub_node)
        cat_node["_sub_seen"][sub]["missions"].append({
            "mission_id": m.mission_id,
            "title": m.title,
        })
    # 清理临时字段
    for cat_node in tree:
        del cat_node["_sub_seen"]
    return tree


def get_categories(missions: list[Mission]) -> list[str]:
    """所有任务分类列表（按出现顺序）"""
    seen = []
    for m in missions:
        if m.category and m.category not in seen:
            seen.append(m.category)
    return seen


def get_sub_chapters(missions: list[Mission], category: str = "") -> list[str]:
    """指定分类下的所有子章节"""
    seen = []
    for m in missions:
        if category and m.category != category:
            continue
        if m.sub_chapter and m.sub_chapter not in seen:
            seen.append(m.sub_chapter)
    return seen


# ---------------------------------------------------------------------------
# Wiki 派生数据
# ---------------------------------------------------------------------------

# 角色别名/身份信息（重要角色）
CHARACTER_INFO: dict[str, dict] = {
    "三月七": {"full_name": "March 7th", "faction": "星穹列车", "path": "存护", "element": "冰", "intro": "失去过往记忆的少女，星穹列车的乘员。"},
    "开拓者": {"full_name": "Trailblazer", "faction": "星穹列车", "path": "毁灭/存护/记忆", "element": "物理/火/冰", "intro": "玩家扮演的主角，星核猎手埋下的种子。"},
    "丹恒": {"full_name": "Dan Heng", "faction": "星穹列车", "path": "巡猎", "element": "风", "intro": "保留前代丹枫记忆的少年，列车档案管理员。"},
    "姬子": {"full_name": "Himeko", "faction": "星穹列车", "path": "智识", "element": "火", "intro": "星穹列车的领航员，与艾丝妲是旧识。"},
    "瓦尔特": {"full_name": "Welt Yang", "faction": "星穹列车", "path": "虚无", "element": "虚数", "intro": "前逆熵抗崩坏主教，跨越世界的旅人。"},
    "帕姆": {"full_name": "Pom-Pom", "faction": "星穹列车", "path": "—", "element": "—", "intro": "星穹列车的列车长，可爱的毛茸生物。"},
    "卡芙卡": {"full_name": "Kafka", "faction": "星核猎手", "path": "虚无", "element": "雷", "intro": "言灵术使用者，艾利欧的星核猎手之一。"},
    "银狼": {"full_name": "Silver Wolf", "faction": "星核猎手", "path": "虚无", "element": "量子", "intro": "天才黑客，能修改现实的以太编辑。"},
    "刃": {"full_name": "Blade", "faction": "星核猎手", "path": "毁灭", "element": "风", "intro": "不死的剑客，曾被镜流所杀又复活。"},
    "艾丝妲": {"full_name": "Asta", "faction": "空间站「黑塔」", "path": "—", "element": "—", "intro": "空间站代理站长，富家千金。"},
    "黑塔": {"full_name": "Herta", "faction": "天才俱乐部", "path": "智识", "element": "冰", "intro": "天才俱乐部#83，返老还童的女士。"},
    "杰帕德": {"full_name": "Gepard", "faction": "雅利洛-Ⅵ/银鬃铁卫", "path": "存护", "element": "冰", "intro": "银鬃铁卫戢卫队长，布洛妮娅的副官。"},
    "布洛妮娅": {"full_name": "Bronya", "faction": "雅利洛-Ⅵ/贝洛伯格", "path": "—", "element": "风", "intro": "贝洛伯格大守护者，前任养女。"},
    "希儿": {"full_name": "Seele", "faction": "雅利洛-Ⅵ/地火", "path": "毁灭", "element": "量子", "intro": "地火成员，与布洛妮娅有深厚羁绊。"},
    "景元": {"full_name": "Jing Yuan", "faction": "仙舟「罗浮」/云骑军", "path": "智识", "element": "雷", "intro": "仙舟罗浮云骑军神策将军。"},
    "符玄": {"full_name": "Fu Xuan", "faction": "仙舟「罗浮」/太卜司", "path": "存护", "element": "量子", "intro": "仙舟罗浮太卜司太卜君。"},
    "罗刹": {"full_name": "Luocha", "faction": "仙舟「罗浮」", "path": "虚数", "element": "虚数", "intro": "神秘商人，星核猎手相关。"},
    "停云": {"full_name": "Tingyun", "faction": "仙舟「罗浮」", "path": "同谐", "element": "雷", "intro": "狐人商人，实际身份是绝灭大君幻胧。"},
    "镜流": {"full_name": "Jingliu", "faction": "仙舟「罗浮」/云上五骁", "path": "毁灭", "element": "冰", "intro": "前云骑军剑首，陷入魔阴身。"},
    "白露": {"full_name": "Bailu", "faction": "仙舟「罗浮」/持明", "path": "丰饶", "element": "雷", "intro": "持明族龙女，前任龙尊转世。"},
    "流萤": {"full_name": "Firefly", "faction": "星核猎手", "path": "毁灭", "element": "火", "intro": "星核猎手成员，与开拓者有特殊羁绊。"},
    "黄泉": {"full_name": "Acheron", "faction": "虚无/巡海游侠", "path": "虚无", "element": "雷", "intro": "虚无令使，自称巡海游侠。"},
    "星期日": {"full_name": "Sunday", "faction": "匹诺康尼/谐乐堂", "path": "同谐", "element": "虚数", "intro": "匹诺康尼谐乐堂首领，知更鸟的哥哥。"},
    "知更鸟": {"full_name": "Robin", "faction": "匹诺康尼", "path": "同谐", "element": "物理", "intro": "星际知名歌手，星期日的妹妹。"},
    "砂金": {"full_name": "Aventurine", "faction": "星际和平公司/石心十人", "path": "存护", "element": "虚数", "intro": "石心十人之一，赌博天才。"},
    "花火": {"full_name": "Sparkle", "faction": "假面愚者", "path": "同谐", "element": "量子", "intro": "假面愚者成员，戏剧爱好者。"},
    "黑天鹅": {"full_name": "Black Swan", "faction": "流光忆庭", "path": "虚无", "element": "风", "intro": "流光忆庭忆者，记忆专家。"},
    "波提欧": {"full_name": "Boothill", "faction": "巡海游侠", "path": "巡猎", "element": "物理", "intro": "改造人巡海游侠，复仇者。"},
    "白厄": {"full_name": "Phainon", "faction": "翁法罗斯/纷争", "path": "毁灭", "element": "—", "intro": "翁法罗斯世界的关键人物。"},
    "遐蝶": {"full_name": "Castorice", "faction": "翁法罗斯", "path": "—", "element": "—", "intro": "翁法罗斯角色，与死亡相关。"},
    "阿格莱雅": {"full_name": "Aglaea", "faction": "翁法罗斯", "path": "记忆", "element": "—", "intro": "翁法罗斯角色。"},
    "万敌": {"full_name": "Mydei", "faction": "翁法罗斯", "path": "毁灭", "element": "—", "intro": "翁法罗斯角色。"},
    "那刻夏": {"full_name": "Anaxa", "faction": "翁法罗斯", "path": "智识", "element": "—", "intro": "翁法罗斯角色。"},
    "风堇": {"full_name": "Hyacine", "faction": "翁法罗斯", "path": "丰饶", "element": "—", "intro": "翁法罗斯角色。"},
    # 补充 Top 30 中缺失的角色
    "？？？": {"full_name": "???", "faction": "未知", "path": "—", "element": "—", "intro": "身份未明的角色，多指开拓者失忆前的状态或某神秘人物。"},
    "希露瓦": {"full_name": "Serval", "faction": "雅利洛-Ⅵ/贝洛伯格", "path": "智识", "element": "雷", "intro": "机械部落乐队主唱，布洛妮娅的姐姐。"},
    "虎克": {"full_name": "Hook", "faction": "雅利洛-Ⅵ/鼹鼠党", "path": "毁灭", "element": "火", "intro": "下层区鼹鼠党老大，活泼的小女孩。"},
    "彦卿": {"full_name": "Yanqing", "faction": "仙舟「罗浮」/云骑军", "path": "巡猎", "element": "冰", "intro": "云骑军剑首，景元的徒弟，天才少年剑客。"},
    "素裳": {"full_name": "Sushang", "faction": "仙舟「罗浮」/云骑军", "path": "巡猎", "element": "物理", "intro": "来自朱明仙舟的云骑军新人，使剑高手。"},
    "雪衣": {"full_name": "Xueyi", "faction": "仙舟「罗浮」/十王司", "path": "毁灭", "element": "量子", "intro": "十王司判官，与寒鸦是姐妹。"},
    "青雀": {"full_name": "Qingque", "faction": "仙舟「罗浮」/太卜司", "path": "智识", "element": "量子", "intro": "太卜司闲职棋士，符玄的下属。"},
    "停云": {"full_name": "Tingyun", "faction": "仙舟「罗浮」", "path": "同谐", "element": "雷", "intro": "狐人商人，实际身份是绝灭大君幻胧。"},
    # 更多配角
    "桑博": {"full_name": "Sampo", "faction": "雅利洛-Ⅵ", "path": "虚无", "element": "风", "intro": "神秘商人，多次帮助开拓者。"},
    "娜塔莎": {"full_name": "Natasha", "faction": "雅利洛-Ⅵ/地火", "path": "丰饶", "element": "物理", "intro": "下层区地火组织首领，医生。"},
    "卢卡": {"full_name": "Luka", "faction": "雅利洛-Ⅵ/地火", "path": "虚无", "element": "物理", "intro": "地火成员，下层区格斗家。"},
    "克拉拉": {"full_name": "Clara", "faction": "雅利洛-Ⅵ", "path": "毁灭", "element": "物理", "intro": "与史瓦罗生活的少女。"},
    "史瓦罗": {"full_name": "Svarog", "faction": "雅利洛-Ⅵ", "path": "存护", "element": "物理", "intro": "旧世界遗留的巨型机器人，克拉拉的守护者。"},
    "艾丝妲": {"full_name": "Asta", "faction": "空间站「黑塔」", "path": "同谐", "element": "火", "intro": "空间站代理站长，富家千金。"},
    "阿兰": {"full_name": "Arlan", "faction": "空间站「黑塔」", "path": "毁灭", "element": "雷", "intro": "空间站防卫科负责人，艾丝妲的下属。"},
    # 匹诺康尼配角
    "米沙": {"full_name": "Misha", "faction": "匹诺康尼", "path": "存护", "element": "量子", "intro": "匹诺康尼酒店服务生，真实身份是钟表匠的传承者。"},
    "加拉赫": {"full_name": "Gallagher", "faction": "匹诺康尼/猎犬家系", "path": "毁灭", "element": "火", "intro": "猎犬家系安保官，真实身份是忆者。"},
    # 仙舟配角
    "罗刹": {"full_name": "Luocha", "faction": "仙舟「罗浮」", "path": "虚数", "element": "虚数", "intro": "神秘商人，与星核猎手有关。"},
    "白露": {"full_name": "Bailu", "faction": "仙舟「罗浮」/持明", "path": "丰饶", "element": "雷", "intro": "持明族龙女，前任龙尊转世。"},
    "藿藿": {"full_name": "Huo Huo", "faction": "仙舟「罗浮」/十王司", "path": "丰饶", "element": "风", "intro": "十王司判官，性格胆小但能力强。"},
    "桂乃芬": {"full_name": "Guinaifen", "faction": "仙舟「罗浮」", "path": "虚无", "element": "火", "intro": "在仙舟生活的外国人，素裳的好友。"},
    # 翁法罗斯配角
    "赛飞儿": {"full_name": "Sephie", "faction": "翁法罗斯", "path": "—", "element": "—", "intro": "翁法罗斯角色。"},
    "缇宝": {"full_name": "Tribbie", "faction": "翁法罗斯", "path": "存护", "element": "量子", "intro": "翁法罗斯角色，三位一体。"},
    "提西奥": {"full_name": "Agrippa", "faction": "翁法罗斯", "path": "—", "element": "—", "intro": "翁法罗斯角色。"},
}


# 地区信息
REGION_INFO: dict[str, dict] = {
    "空间站「黑塔」": {"intro": "黑塔女士的私人空间站，存放各种奇物的研究场所。", "version_first": "1.0"},
    "雅利洛-Ⅵ": {"intro": "冰封星球，曾被星核灾厄笼罩。贝洛伯格是其地表最后的堡垒。", "version_first": "1.0"},
    "仙舟「罗浮」": {"intro": "仙舟联盟六舟之一，长 ships 之船，丰饶之民居所。", "version_first": "1.0"},
    "匹诺康尼": {"intro": "梦境之星，原为监狱星球，后成为度假胜地。", "version_first": "2.0"},
    "翁法罗斯": {"intro": "希腊神话风格的世界，神话与英雄的国度。", "version_first": "3.0"},
    "星穹列车": {"intro": "开拓者的家，帕姆管理的星穹列车号。", "version_first": "1.0"},
    "二相乐园": {"intro": "第五幕发生的世界，二相性乐园。", "version_first": "5.0"},
}


def get_character_info(name: str) -> dict:
    """获取角色详细信息"""
    return CHARACTER_INFO.get(name, {})


def is_main_character(name: str, dialogue_count: int = 0) -> bool:
    """判断是否为主要角色（有角色故事或台词≥50条）
    
    Args:
        name: 角色名
        dialogue_count: 该角色的台词数
    """
    # 有角色故事数据
    try:
        import character_stories as CS
        if CS.get_character_story(name):
            return True
    except Exception:
        pass
    # 台词≥50
    if dialogue_count >= 50:
        return True
    return False


def build_region_index(missions: list[Mission]) -> dict[str, list[dict]]:
    """构建地区→任务索引"""
    idx: dict[str, list[dict]] = {}
    for m in missions:
        if not m.region:
            continue
        # 取主地区（去掉 - 后的子区域）
        main_region = m.region.split("-")[0].split("、")[0]
        idx.setdefault(main_region, []).append({
            "mission_id": m.mission_id,
            "title": m.title,
            "category": m.category,
            "sub_chapter": m.sub_chapter,
            "version": m.version,
            "level": m.level,
        })
    return idx


def build_version_timeline(missions: list[Mission]) -> list[dict]:
    """构建版本时间线"""
    by_version: dict[str, list[dict]] = {}
    for m in missions:
        if not m.version:
            continue
        by_version.setdefault(m.version, []).append({
            "mission_id": m.mission_id,
            "title": m.title,
            "category": m.category,
            "sub_chapter": m.sub_chapter,
            "region": m.region,
        })
    # 按版本排序
    import re as _re
    def version_key(v):
        parts = _re.split(r"(\d+)", v)
        return [int(p) if p.isdigit() else p for p in parts if p]
    timeline = []
    for v in sorted(by_version.keys(), key=version_key):
        timeline.append({
            "version": v,
            "missions": by_version[v],
        })
    return timeline


def build_co_occurrence(missions: list[Mission], top_n: int = 100) -> list[dict]:
    """构建角色共现关系"""
    from collections import defaultdict
    co: dict[tuple[str, str], int] = defaultdict(int)
    for m in missions:
        speakers = list(set(m.speakers))  # 去重
        for i, s1 in enumerate(speakers):
            for s2 in speakers[i+1:]:
                if s1 != s2:
                    pair = tuple(sorted([s1, s2]))
                    co[pair] += 1
    sorted_co = sorted(co.items(), key=lambda x: -x[1])[:top_n]
    return [{"source": p[0], "target": p[1], "weight": c} for p, c in sorted_co]


def get_character_co_occurrences(missions: list[Mission], character: str, top_n: int = 20) -> list[dict]:
    """获取指定角色的共现角色 top N"""
    from collections import defaultdict
    co: dict[str, int] = defaultdict(int)
    for m in missions:
        if character not in m.speakers:
            continue
        for s in m.speakers:
            if s != character:
                co[s] += 1
    sorted_co = sorted(co.items(), key=lambda x: -x[1])[:top_n]
    return [{"name": n, "count": c} for n, c in sorted_co]


def get_character_missions(missions: list[Mission], character: str) -> list[dict]:
    """获取角色出场的所有任务"""
    result = []
    for m in missions:
        if character in m.speakers:
            dialogue_count = sum(1 for l in m.content_lines if l.kind == "dialogue" and l.speaker == character)
            result.append({
                "mission_id": m.mission_id,
                "title": m.title,
                "category": m.category,
                "sub_chapter": m.sub_chapter,
                "chapter": m.chapter,
                "version": m.version,
                "dialogue_count": dialogue_count,
            })
    # 按台词数排序
    result.sort(key=lambda x: -x["dialogue_count"])
    return result


def get_region_info(region: str) -> dict:
    """获取地区信息"""
    return REGION_INFO.get(region, {})


def search_full_text(missions: list[Mission], query: str) -> list[dict]:
    """全文搜索：返回命中的 {mission_id, title, chapter, category, sub_chapter, line_kind, speaker, text, section, snippet}"""
    if not query:
        return []
    q = query.lower()
    results = []
    for m in missions:
        # 任务元信息也要搜索
        if q in m.title.lower() or q in m.description.lower() or q in m.summary.lower():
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
                "snippet": _snippet(m.description or m.title, q),
            })
        for line in m.content_lines:
            text = line.text or ""
            if q in text.lower():
                results.append({
                    "mission_id": m.mission_id,
                    "title": m.title,
                    "chapter": m.chapter,
                    "category": m.category,
                    "sub_chapter": m.sub_chapter,
                    "line_kind": line.kind,
                    "speaker": line.speaker,
                    "text": text,
                    "section": line.section,
                    "snippet": _snippet(text, q),
                })
    return results


def _snippet(text: str, q: str, width: int = 60) -> str:
    """截取命中关键词周围的文本片段"""
    idx = text.lower().find(q)
    if idx < 0:
        return text[:width]
    start = max(0, idx - width // 2)
    end = min(len(text), idx + len(q) + width // 2)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return prefix + text[start:end] + suffix


def search_dialogues(missions: list[Mission], query: str) -> list[dict]:
    """按台词搜索：仅在 dialogue 行中匹配"""
    if not query:
        return []
    q = query.lower()
    results = []
    for m in missions:
        for line in m.content_lines:
            if line.kind == "dialogue" and q in line.text.lower():
                results.append({
                    "mission_id": m.mission_id,
                    "title": m.title,
                    "chapter": m.chapter,
                    "category": m.category,
                    "sub_chapter": m.sub_chapter,
                    "speaker": line.speaker,
                    "text": line.text,
                    "section": line.section,
                    "snippet": _snippet(line.text, q),
                })
    return results


def filter_by_region_version(missions: list[Mission], region: str = "", version: str = "") -> list[Mission]:
    """按地区/版本过滤"""
    out = []
    for m in missions:
        if region and region not in m.region:
            continue
        if version and m.version != version:
            continue
        out.append(m)
    return out


def get_regions(missions: list[Mission]) -> list[str]:
    """所有地区列表（去重）"""
    seen = []
    for m in missions:
        if m.region and m.region not in seen:
            seen.append(m.region)
    return seen


def get_versions(missions: list[Mission]) -> list[str]:
    """所有版本列表（去重，排序）"""
    seen = set()
    for m in missions:
        if m.version:
            seen.add(m.version)
    return sorted(seen, key=lambda v: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", v)])


def character_stats(missions: list[Mission], top_n: int = 30) -> list[tuple[str, int]]:
    """角色台词数量统计 Top N"""
    counter: dict[str, int] = {}
    for m in missions:
        for line in m.content_lines:
            if line.kind == "dialogue" and line.speaker:
                counter[line.speaker] = counter.get(line.speaker, 0) + 1
    sorted_stats = sorted(counter.items(), key=lambda x: -x[1])
    return sorted_stats[:top_n]


def export_mission_markdown(m: Mission) -> str:
    """导出单个任务为 Markdown"""
    lines = []
    lines.append(f"# {m.title}")
    lines.append("")
    lines.append(f"> 大章节：{m.chapter}  ")
    lines.append(f"> 任务地区：{m.region} | 任务类型：{m.mission_type} | 开放等级：{m.level} | 所属版本：{m.version}")
    lines.append("")
    if m.description:
        lines.append("## 任务描述")
        lines.append("")
        lines.append(m.description)
        lines.append("")
    if m.rewards:
        lines.append("## 奖励")
        lines.append("")
        items = _split_rewards(m.rewards)
        if items:
            for it in items:
                if it["count"]:
                    lines.append(f"- {it['name']} × {it['count']}")
                else:
                    lines.append(f"- {it['name']}")
        else:
            lines.append(m.rewards)
        lines.append("")
    if m.cast:
        lines.append("## 出场角色")
        lines.append("")
        lines.append(m.cast)
        lines.append("")
    if m.summary:
        lines.append("## 剧情梗概")
        lines.append("")
        lines.append(m.summary)
        lines.append("")
    if m.content_lines:
        lines.append("## 剧情内容")
        lines.append("")
        for line in m.content_lines:
            if line.kind == "section_header":
                lines.append("")
                lines.append(f"### ◆ {line.text} ◆")
                lines.append("")
            elif line.kind == "scene":
                lines.append(f"**【{line.text}】**")
                lines.append("")
            elif line.kind == "dialogue":
                lines.append(f"**{line.speaker}**：「{line.text}」")
            elif line.kind == "narration":
                lines.append(f"> · {line.text}")
        lines.append("")
    return "\n".join(lines)


def export_mission_text(m: Mission) -> str:
    """导出单个任务为纯文本"""
    lines = []
    lines.append(f"=== {m.title} ===")
    lines.append(f"大章节：{m.chapter}")
    lines.append(f"任务地区：{m.region} | 任务类型：{m.mission_type} | 开放等级：{m.level} | 所属版本：{m.version}")
    lines.append("")
    if m.description:
        lines.append(f"任务描述：{m.description}")
    if m.rewards:
        lines.append(f"奖励：{m.rewards}")
    if m.cast:
        lines.append(f"出场：{m.cast}")
    lines.append("")
    if m.summary:
        lines.append("--- 剧情梗概 ---")
        lines.append(m.summary)
        lines.append("")
    if m.content_lines:
        lines.append("--- 剧情内容 ---")
        for line in m.content_lines:
            if line.kind == "section_header":
                lines.append(f"\n◆ {line.text} ◆\n")
            elif line.kind == "scene":
                lines.append(f"【{line.text}】")
            elif line.kind == "dialogue":
                lines.append(f"{line.speaker}：「{line.text}」")
            elif line.kind == "narration":
                lines.append(f"  · {line.text}")
    return "\n".join(lines)


def export_search_results(results: list[dict], fmt: str = "md") -> str:
    """导出搜索结果为 Markdown/文本"""
    if fmt == "md":
        lines = ["# 搜索结果", ""]
        for i, r in enumerate(results, 1):
            lines.append(f"## {i}. {r['title']}  *({r['chapter']})*")
            if r.get("speaker"):
                lines.append(f"**{r['speaker']}**：「{r['text']}」")
            else:
                lines.append(r["text"])
            lines.append("")
        return "\n".join(lines)
    else:
        lines = ["=== 搜索结果 ===", ""]
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. [{r['title']}] {r['chapter']}")
            if r.get("speaker"):
                lines.append(f"   {r['speaker']}：「{r['text']}」")
            else:
                lines.append(f"   {r['text']}")
            lines.append("")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Parsing all categories...")
    missions = parse_all_categories()
    print(f"Total missions: {len(missions)}")
    print(f"Total categories: {len(set(m.category for m in missions if m.category))}")

    # 按分类统计
    from collections import Counter
    cat_counter = Counter(m.category for m in missions)
    print("\nMissions per category:")
    for cat, cnt in cat_counter.most_common():
        print(f"  {cat}: {cnt}")

    # 第一个有剧情内容的任务
    sample = None
    for m in missions:
        if any(l.kind == "dialogue" for l in m.content_lines):
            sample = m
            break
    if sample:
        print(f"\nSample mission: {sample.title}")
        print(f"  Category: {sample.category}, Chapter: {sample.chapter}, Sub: {sample.sub_chapter}")
        print(f"  Region: {sample.region}, Version: {sample.version}, Level: {sample.level}")
        print(f"  Speakers: {sample.speakers[:10]}")
        print(f"  Content lines: {len(sample.content_lines)}")

    # 角色统计 Top 10
    print("\nTop 10 speakers:")
    for name, count in character_stats(missions, top_n=10):
        print(f"  {name}: {count}")

    # 缓存
    save_cache(missions)
    print(f"\nCache saved to {CACHE_FILE}")
