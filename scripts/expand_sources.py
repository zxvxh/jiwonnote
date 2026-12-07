"""Expand dated public listings, with bounded requests and safe failure."""
import datetime as dt
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from scripts.notice_api import analyze, canonical, collector, public_dns, KST
from scripts.alio_open_api import collect as collect_alio

ROOT=Path(__file__).resolve().parents[1]
LISTS=[
 ("https://www.jbnu.ac.kr/web/news/notice/sub01.do","교내 프로그램"),
 ("https://www.jbnu.ac.kr/web/news/notice/sub02.do","교내 프로그램"),
 ("https://www.jbnu.ac.kr/web/news/notice/sub03.do","채용"),
 ("https://job.alio.go.kr/recruit.do","채용"),
]
SEEDS=[
 ("https://job.alio.go.kr/recruitview.do?idx=307833","채용"),
 ("https://www.jbnu.ac.kr/web/Board/216397/detailView.do?menu=2377","교내 프로그램"),
]
class Links(HTMLParser):
    def __init__(self,base):
        super().__init__(convert_charrefs=True);self.base=base;self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag!="a":return
        href=dict(attrs).get("href","")
        try:
            url=canonical(urljoin(self.base,href))
            if urlsplit(url).hostname==urlsplit(self.base).hostname and url not in self.urls:self.urls.append(url)
        except (ValueError,TypeError):pass

def listing(url):
    public_dns(urlsplit(url).hostname)
    if not collector.allowed(url):raise ValueError("robots_or_access_restricted")
    html,kind=collector.get(url)
    if kind!="text/html":raise ValueError("unsupported_content")
    parser=Links(url);parser.feed(html)
    return parser.urls[:5]

def kind_for(title,fallback):
    for keyword,kind in (("인턴","인턴"),("공모전","공모전"),("경진대회","공모전"),("해커톤","공모전"),("교육","교육"),("채용","채용")):
        if keyword in title:return kind
    return "대외활동" if fallback=="교내 프로그램" else fallback

def main():
    paths=[ROOT/"opportunities.json",ROOT/"preview/opportunities.json"]
    old=json.loads(paths[0].read_text())
    prior={r["url"]:r for r in old["items"]}
    candidates=dict(SEEDS);failures=[];fresh={}
    api_rows,api_status=collect_alio()
    fresh.update({row["url"]:row for row in api_rows})
    for url,kind in LISTS:
        try:
            links=listing(url)
            if not links:raise ValueError("no_public_detail_links")
            for link in links:candidates.setdefault(link,kind)
        except Exception as e:failures.append({"source":url,"reason":type(e).__name__})
        robot=collector.ROBOTS.get(urlsplit(url).hostname)
        time.sleep(max(3,robot.crawl_delay(collector.AGENT) or 0) if robot else 3)
    today=dt.datetime.now(KST).date().isoformat()
    for url,kind in list(candidates.items())[:20]:
        try:
            item=analyze(url)
            if not item.get("due") or item["due"]<today:continue
            row={k:item[k] for k in ("org","title","url","due","dueTime","checkedAt","deadlineEvidence") if k in item}
            deadline=dt.datetime.fromisoformat(row["due"]+"T"+(row.get("dueTime") or "23:59")+":59").replace(tzinfo=KST)
            row.update(kind=kind_for(row["title"],kind),tags=[],sourceType="official",until=int(deadline.timestamp()*1000))
            fresh[url]=row
        except Exception as e:failures.append({"source":url,"reason":str(e)[:60] if isinstance(e,ValueError) else type(e).__name__})
        robot=collector.ROBOTS.get(urlsplit(url).hostname)
        time.sleep(max(3,robot.crawl_delay(collector.AGENT) or 0) if robot else 3)
    for path in paths:
        data=json.loads(path.read_text())
        rows={r["url"]:r for r in data["items"]}
        for url,item in fresh.items():
            if rows.get(url,{}).get("status")=="manually_verified" and item.get("status")=="official_api" and rows[url].get("due")==item.get("due"):
                continue
            rows[url]=item
        data["items"]=sorted(rows.values(),key=lambda r:(r.get("due",""),r["url"]))
        data["officialSources"]={"checkedAt":collector.now(),"verifiedNewOrUpdated":len(fresh),"failures":failures,"alioOpenApi":api_status,"alioOpenApiCount":len(api_rows)}
        path.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n")
    print("Verified new or updated:",len(fresh),"Failures:",len(failures))

if __name__=="__main__":main()
