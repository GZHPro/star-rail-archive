"""运行站点地图爬虫并保存结果"""
import sys, os, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 清缓存
shutil.rmtree("__pycache__", True)
shutil.rmtree("core/__pycache__", True)
shutil.rmtree("crawlers/__pycache__", True)

from crawlers.sitemap import SiteMapper
from core.session import AdaptiveSession

s = AdaptiveSession(delay=0.5)
s.warmup()
m = SiteMapper(s)
r = m.crawl_all()

with open("sitemap_urls.json", "w", encoding="utf-8") as f:
    json.dump(r, f, ensure_ascii=False, indent=2)

total = r.get("total_urls", 0)
print(f"\nSaved to sitemap_urls.json ({total} URLs)")
s.session.close()
