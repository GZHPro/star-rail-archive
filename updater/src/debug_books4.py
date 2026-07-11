"""Debug books - find where content lives"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core.session import AdaptiveSession
from bs4 import BeautifulSoup, Tag

s = AdaptiveSession(delay=0.5)
s.warmup()
r = s.get("https://wiki.biligame.com/sr/%E4%B9%A6%E6%9E%B6")
soup = BeautifulSoup(r.text, "lxml")

# Check what's inside .mw-parser-output
mw = soup.select_one(".mw-parser-output")
if mw:
    # Get all text content
    all_text = mw.get_text(strip=True)
    print(f"mw-parser-output text length: {len(all_text)}")
    print(f"mw-parser-output text[:200]: {all_text[:200]}")
    
    # Check all children (including nested)
    tags = {}
    for t in mw.find_all():
        tags[t.name] = tags.get(t.name, 0) + 1
    print(f"\nAll tags in mw: {tags}")
    
    # Look for h2 specifically
    h2s = mw.find_all("h2")
    print(f"\nh2 in mw: {len(h2s)}")
    for h in h2s[:3]:
        print(f"  h2: {h.get_text(strip=True)[:50]}")
    
    # Look for ul
    uls = mw.find_all("ul")
    print(f"\nul in mw: {len(uls)}")
    for u in uls[:3]:
        print(f"  ul items: {len(u.find_all('li'))}")

# Also check other content areas
for sel in ["#mw-content-text", "#bodyContent", "#content", "div#mw-content-text > *"]:
    el = soup.select_one(sel)
    if el:
        txt = el.get_text(strip=True)[:100]
        print(f"\n{sel}: {txt}")

s.session.close()
