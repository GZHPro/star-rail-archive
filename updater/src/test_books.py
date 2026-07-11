"""Test books crawler"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.session import AdaptiveSession
from crawlers.books import BooksCrawler

s = AdaptiveSession(delay=0.5)
s.warmup()
c = BooksCrawler(s)
books, cats = c.crawl()
print(f"books text lines: {len(books.splitlines()) if books else 0}")
print(f"cats text lines: {len(cats.splitlines()) if cats else 0}")
if books:
    for line in books.splitlines()[:15]:
        print(f"  {line.strip()}")
s.session.close()
