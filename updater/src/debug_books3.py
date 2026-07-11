"""Debug books page structure"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core.session import AdaptiveSession
from bs4 import BeautifulSoup, Tag

s = AdaptiveSession(delay=0.5)
s.warmup()
r = s.get("https://wiki.biligame.com/sr/%E4%B9%A6%E6%9E%B6")
soup = BeautifulSoup(r.text, "lxml")
mw = soup.select_one(".mw-parser-output")
print(f"mw found: {mw is not None}")

if mw:
    for c in mw.children:
        if not isinstance(c, Tag):
            continue
        if c.name in ("h2", "h3"):
            print(f"{c.name}: {c.get_text(strip=True)[:50]}")
        elif c.name in ("ul", "ol"):
            items = c.find_all("li")
            print(f"{c.name}: {len(items)} items")
            for li in items[:2]:
                a = li.find("a")
                if a:
                    print(f"  -> {a.get_text(strip=True)}")
        elif c.name == "p":
            txt = c.get_text(strip=True)
            if len(txt) > 3:
                print(f"p: {txt[:80]}")
        elif c.name == "div":
            # check for tabs
            cls = c.get("class", [])
            print(f"div class={cls}")
s.session.close()
