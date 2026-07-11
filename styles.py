"""星穹铁道 BWIKI 风格 CSS 主题 v3
基于 wiki.biligame.com/sr 配色方案
"""
from __future__ import annotations

import html as _html_module
import textwrap


# Markdown 特殊字符 → HTML 实体映射
_MD_SPECIAL_CHARS = {
    "*": "&#42;", "_": "&#95;", "`": "&#96;", "#": "&#35;",
    "~": "&#126;", "[": "&#91;", "]": "&#93;",
    "(": "&#40;", ")": "&#41;", "!": "&#33;", "\\": "&#92;",
}


def escape_html_and_md(text: str) -> str:
    if not text:
        return ""
    result = _html_module.escape(text, quote=False)
    for char, entity in _MD_SPECIAL_CHARS.items():
        if char in ("<", ">", "&"):
            continue
        result = result.replace(char, entity)
    return result


def dedent_html(html_str: str) -> str:
    if not html_str:
        return ""
    lines = html_str.split("\n")
    result_lines = [line.lstrip() for line in lines]
    result = "\n".join(result_lines)
    return result.strip()


# 角色配色表（保持不变）
CHARACTER_PALETTE: dict[str, dict] = {
    "三月七":        {"color": "#67C7FF", "bg": "linear-gradient(135deg,#1E3A5F,#2E5C8A)", "initial": "三"},
    "丹恒":          {"color": "#4FE0B0", "bg": "linear-gradient(135deg,#1E4A3F,#2E6E5C)", "initial": "丹"},
    "姬子":          {"color": "#FF8C5A", "bg": "linear-gradient(135deg,#4A2418,#8A4030)", "initial": "姬"},
    "瓦尔特":        {"color": "#B8A8FF", "bg": "linear-gradient(135deg,#2E2454,#4E3E84)", "initial": "瓦"},
    "帕姆":          {"color": "#FFD66E", "bg": "linear-gradient(135deg,#4A3A0E,#8A6E1E)", "initial": "帕"},
    "开拓者":        {"color": "#C0C8D0", "bg": "linear-gradient(135deg,#2A2E36,#4A4E56)", "initial": "开"},
    "卡芙卡":        {"color": "#C77EFF", "bg": "linear-gradient(135deg,#2E1840,#5E3070)", "initial": "卡"},
    "银狼":          {"color": "#7FDBFF", "bg": "linear-gradient(135deg,#102840,#205470)", "initial": "银"},
    "刃":            {"color": "#FF5470", "bg": "linear-gradient(135deg,#3A1020,#702040)", "initial": "刃"},
    "景元":          {"color": "#FFC56E", "bg": "linear-gradient(135deg,#3A2A0E,#6E5020)", "initial": "景"},
    "符玄":          {"color": "#7FE0FF", "bg": "linear-gradient(135deg,#0E3A4A,#206E7E)", "initial": "符"},
    "罗刹":          {"color": "#FFE082", "bg": "linear-gradient(135deg,#3A2E0E,#6E5820)", "initial": "罗"},
    "停云":          {"color": "#FF8AAE", "bg": "linear-gradient(135deg,#3A1828,#6E3050)", "initial": "停"},
    "素裳":          {"color": "#FF6E6E", "bg": "linear-gradient(135deg,#3A1818,#6E3030)", "initial": "素"},
    "青雀":          {"color": "#7FE0A0", "bg": "linear-gradient(135deg,#0E3A24,#206E48)", "initial": "青"},
    "雪衣":          {"color": "#B0C0FF", "bg": "linear-gradient(135deg,#1E2858,#3E5088)", "initial": "雪"},
    "镜流":          {"color": "#9FE8FF", "bg": "linear-gradient(135deg,#0E3848,#207088)", "initial": "镜"},
    "白露":          {"color": "#A0FFD0", "bg": "linear-gradient(135deg,#0E4030,#207060)", "initial": "白"},
    "艾丝妲":        {"color": "#FF8AAE", "bg": "linear-gradient(135deg,#3A1828,#6E3050)", "initial": "艾"},
    "黑塔":          {"color": "#B8DCFF", "bg": "linear-gradient(135deg,#1E3858,#3E6088)", "initial": "黑"},
    "杰帕德":        {"color": "#8AD8FF", "bg": "linear-gradient(135deg,#1E3848,#3E6078)", "initial": "杰"},
    "布洛妮娅":      {"color": "#9FB0C8", "bg": "linear-gradient(135deg,#1E2E40,#3E5070)", "initial": "布"},
    "希露瓦":        {"color": "#C77EFF", "bg": "linear-gradient(135deg,#2E1840,#5E3070)", "initial": "希"},
    "虎克":          {"color": "#FFB050", "bg": "linear-gradient(135deg,#3A2A0E,#6E5020)", "initial": "虎"},
    "史瓦罗":        {"color": "#C0C8D0", "bg": "linear-gradient(135deg,#2A2E36,#4A4E56)", "initial": "史"},
    "克拉拉":        {"color": "#FF8C5A", "bg": "linear-gradient(135deg,#4A2418,#8A4030)", "initial": "克"},
    "桑博":          {"color": "#7FE08A", "bg": "linear-gradient(135deg,#0E3A1E,#206E3E)", "initial": "桑"},
    "希儿":          {"color": "#9FE0FF", "bg": "linear-gradient(135deg,#0E3848,#207088)", "initial": "希"},
    "娜塔莎":        {"color": "#FF8AAE", "bg": "linear-gradient(135deg,#3A1828,#6E3050)", "initial": "娜"},
    "卢卡":          {"color": "#FFB050", "bg": "linear-gradient(135deg,#3A2A0E,#6E5020)", "initial": "卢"},
    "流萤":          {"color": "#7FE08A", "bg": "linear-gradient(135deg,#0E3A1E,#206E3E)", "initial": "流"},
    "星期日":        {"color": "#FFE082", "bg": "linear-gradient(135deg,#3A2E0E,#6E5820)", "initial": "星"},
    "知更鸟":        {"color": "#FF8AAE", "bg": "linear-gradient(135deg,#3A1828,#6E3050)", "initial": "知"},
    "砂金":          {"color": "#FFE082", "bg": "linear-gradient(135deg,#3A2E0E,#6E5820)", "initial": "砂"},
    "黄泉":          {"color": "#C77EFF", "bg": "linear-gradient(135deg,#2E1840,#5E3070)", "initial": "黄"},
    "加拉赫":        {"color": "#C0C8D0", "bg": "linear-gradient(135deg,#2A2E36,#4A4E56)", "initial": "加"},
    "波提欧":        {"color": "#7FDBFF", "bg": "linear-gradient(135deg,#102840,#205470)", "initial": "波"},
    "米沙":          {"color": "#7FDBFF", "bg": "linear-gradient(135deg,#102840,#205470)", "initial": "米"},
    "花火":          {"color": "#FF8AAE", "bg": "linear-gradient(135deg,#3A1828,#6E3050)", "initial": "花"},
    "黑天鹅":        {"color": "#B8A8FF", "bg": "linear-gradient(135deg,#2E2454,#4E3E84)", "initial": "黑"},
    "白厄":          {"color": "#FFE082", "bg": "linear-gradient(135deg,#3A2E0E,#6E5820)", "initial": "白"},
    "遐蝶":          {"color": "#C77EFF", "bg": "linear-gradient(135deg,#2E1840,#5E3070)", "initial": "遐"},
    "阿格莱雅":      {"color": "#FFC56E", "bg": "linear-gradient(135deg,#3A2A0E,#6E5020)", "initial": "阿"},
    "缇宝":          {"color": "#7FE0FF", "bg": "linear-gradient(135deg,#0E3A4A,#206E7E)", "initial": "缇"},
    "万敌":          {"color": "#FF5470", "bg": "linear-gradient(135deg,#3A1020,#702040)", "initial": "万"},
    "那刻夏":        {"color": "#9FE0FF", "bg": "linear-gradient(135deg,#0E3848,#207088)", "initial": "那"},
    "风堇":          {"color": "#7FE08A", "bg": "linear-gradient(135deg,#0E3A1E,#206E3E)", "initial": "风"},
    "？？？":        {"color": "#C77EFF", "bg": "linear-gradient(135deg,#2E1840,#5E3070)", "initial": "?"},
    "彦卿":          {"color": "#8AD8FF", "bg": "linear-gradient(135deg,#1E3848,#3E6078)", "initial": "彦"},
}


def get_character_style(name: str) -> dict:
    if name in CHARACTER_PALETTE:
        return CHARACTER_PALETTE[name]
    import colorsys
    h = hash(name) & 0xFFFFFF
    hue = h % 360
    r, g, b = colorsys.hls_to_rgb(hue / 360.0, 0.65, 0.55)
    color = f"#{int(r*255):02X}{int(g*255):02X}{int(b*255):02X}"
    r2, g2, b2 = colorsys.hls_to_rgb(hue / 360.0, 0.22, 0.45)
    bg_a = f"#{int(r2*255):02X}{int(g2*255):02X}{int(b2*255):02X}"
    r3, g3, b3 = colorsys.hls_to_rgb(hue / 360.0, 0.32, 0.55)
    bg_b = f"#{int(r3*255):02X}{int(g3*255):02X}{int(b3*255):02X}"
    initial = name[0] if name else "?"
    return {"color": color, "bg": f"linear-gradient(135deg,{bg_a},{bg_b})", "initial": initial}


# ===== 星穹铁道游戏内风格 CSS =====

def highlight_in_html(text: str, query: str) -> str:
    import re as _re
    text_esc = escape_html_and_md(text)
    if query:
        hl_esc = escape_html_and_md(query)
        text_esc = _re.sub(f"({_re.escape(hl_esc)})", r"<mark>\1</mark>", text_esc, flags=_re.IGNORECASE)
    return text_esc


