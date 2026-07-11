"""调试书架爬虫"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.session import AdaptiveSession
from bs4 import BeautifulSoup

s = AdaptiveSession(delay=0.5)
s.warmup()
r = s.get("https://wiki.biligame.com/sr/%E4%B9%A6%E6%9E%B6")
soup = BeautifulSoup(r.text, "lxml")
content = soup.find(id="mw-content-text")

h2_count = 0
for h2 in content.find_all("h2"):
    text = h2.get_text(strip=True)
    if text.endswith("编辑"):
        text = text[:-2].strip()
    if not text or len(text) < 3:
        continue
    h2_count += 1
    if h2_count > 5:
        break
    print(f"H2: {text}")
    sib = h2.next_sibling
    depth = 0
    while sib and depth < 5:
        if hasattr(sib, "name"):
            if sib.name == "h2":
                break
            links = sib.find_all("a")
            txt = sib.get_text(strip=True)[:80]
            print(f"  <{sib.name}> links={len(links)}: {txt}")
            depth += 1
        sib = sib.next_sibling
    print()

s.session.close()
