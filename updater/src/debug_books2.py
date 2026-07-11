"""调试书架爬虫 v2"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.session import AdaptiveSession
from bs4 import BeautifulSoup

s = AdaptiveSession(delay=0.5)
s.warmup()
r = s.get("https://wiki.biligame.com/sr/%E4%B9%A6%E6%9E%B6")

soup = BeautifulSoup(r.text, "lxml")
content = soup.find(id="mw-content-text") or soup.select_one(".mw-parser-output")

print(f"content exists: {content is not None}")
if content:
    # count h2
    h2s = content.find_all("h2")
    print(f"h2 count: {len(h2s)}")
    h3s = content.find_all("h3")
    print(f"h3 count: {len(h3s)}")
    
    # top level children
    children = [c for c in content.children if hasattr(c, "name")]
    print(f"direct children: {len(children)}")
    for c in children[:5]:
        print(f"  <{c.name}> class={c.get('class','')}")
    
    # Check for the page structure
    body = soup.find("body")
    first_h2 = soup.find("h2")
    if first_h2:
        print(f"\nFirst h2 in page: '{first_h2.get_text(strip=True)}'")
    
    # The issue might be that books page uses a different content container
    # Let's look for '书架' heading
    for h1 in soup.find_all("h1"):
        print(f"h1: '{h1.get_text(strip=True)}'")

s.session.close()
