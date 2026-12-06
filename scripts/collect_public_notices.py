"""Collect public posting facts outside the visitor's browser.
No user URLs, uploads, logins, cookies, proxy, or access-control bypass.
Respect robots.txt; stop on access denial, redirects, rate limit or missing identity.
Only small metadata and dated schedule evidence are published.
"""
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/"preview/public-notices.json"
AGENT="JiwonNotePublicReader"
UA=AGENT+"/1.0 (public career notice metadata)"
MAX_BYTES=1_500_000
ALLOWED={"linkareer.com","careers.lg.com"}
KST=ZoneInfo("Asia/Seoul")

def now():
    return dt.datetime.now(KST).isoformat(timespec="minutes")

def norm(s):
    return re.sub(r"[\W_]+","",str(s or "").lower())

def valid_url(url):
    u=urllib.parse.urlsplit(url)
    return u.scheme=="https" and u.hostname in ALLOWED and not u.username and not u.password and u.port in (None,443)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

OPENER=urllib.request.build_opener(NoRedirect())
ROBOTS={}

def get(url,limit=MAX_BYTES):
    if not valid_url(url):
        raise ValueError("unapproved_host")
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,text/plain,application/xhtml+xml"})
    with OPENER.open(req,timeout=12) as r:
        raw=r.read(limit+1)
        if len(raw)>limit:
            raise ValueError("too_large")
        return raw.decode(r.headers.get_content_charset() or "utf-8",errors="replace"),r.headers.get_content_type()

def allowed(url):
    host=urllib.parse.urlsplit(url).hostname
    if host not in ROBOTS:
        try:
            body,_=get("https://"+host+"/robots.txt",200_000)
            if "<html" in body.lower():
                raise ValueError("robots_not_text")
            robot=urllib.robotparser.RobotFileParser()
            robot.parse(body.splitlines())
            ROBOTS[host]=robot
        except Exception:
            ROBOTS[host]=None
    robot=ROBOTS[host]
    return bool(robot and robot.can_fetch(AGENT,url))

class NoticeHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=0
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","nav","footer","noscript","svg","head"):
            self.skip+=1
        if not self.skip and tag in ("p","div","li","tr","td","th","br","h1","h2","h3"):
            self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in ("script","style","nav","footer","noscript","svg","head"):
            self.skip=max(0,self.skip-1)
        if not self.skip and tag in ("p","div","li","tr","td","th","h1","h2","h3"):
            self.parts.append("\n")
    def handle_data(self,data):
        if not self.skip:
            self.parts.append(data)

PHASE=re.compile(r"^(?:[-•·*]\s*|\d+[.)]\s*)?(?:진출팀\s*발표|최종\s*발표\s*및\s*시상식|서류(?:\s*전형)?\s*(?:합격자?\s*)?(?:결과\s*)?(?:발표|통보)|최종\s*(?:합격자?\s*)?(?:결과\s*)?(?:발표|통보)|(?:합격자|결과|선정\s*결과)\s*발표|발표일|필기(?:\s*(?:시험|전형))|인적성(?:\s*검사)?|과제\s*전형|[12]\s*차\s*면접|면접\s*전형)")
DATE=re.compile(r"20\d{2}\s*[년./-]\s*\d{1,2}\s*[월./-]\s*\d{1,2}")
UNKNOWN=re.compile(r"미정|추후|개별|별도|잠정|미확정|변경\s*가능|예시|취소")
def extract_schedule(body):
    lines=[re.sub(r"[ \t]+"," ",x).strip() for x in body.splitlines() if x.strip()]
    result=[]
    for i,line in enumerate(lines):
        if not PHASE.match(line):
            continue
        following=lines[i+1] if i+1<len(lines) else ""
        if not DATE.search(line) and not UNKNOWN.search(line) and re.match(r"^(?:20\d{2}|미정|추후|개별|별도|잠정)",following):
            line+=" "+following
        if (DATE.search(line) or UNKNOWN.search(line)) and len(line)<=220 and line not in result:
            result.append(line)
    return result[:12]

def parse_body(row,html):
    parser=NoticeHTML()
    parser.feed(html)
    body="".join(parser.parts)
    org,title=norm(row.get("org")),norm(row.get("title"))
    # A same-domain homepage or other posting is not enough.
    if len(org)<2 or len(title)<4 or org not in norm(body) or title not in norm(body):
        raise ValueError("identity_unconfirmed")
    return extract_schedule(body)

def collect(row):
    url=row["url"]
    base={k:row[k] for k in ("url","org","title","kind","due","dueTime","tags","sourceType") if k in row}
    base.update(checkedAt=now(),schedule=[],status="unavailable")
    if not allowed(url):
        base["note"]="robots 확인 불가 또는 자동 수집 제한"
        return base
    try:
        html,kind=get(url)
        if kind not in ("text/html","application/xhtml+xml"):
            raise ValueError("unsupported_content")
        schedule=parse_body(row,html)
        base.update(status="public_body_checked",schedule=schedule,note="공개 원문에서 기관·공고명 확인; 발표일은 명시된 경우만 사용")
    except urllib.error.HTTPError as e:
        base["note"]="원문 접근 제한 또는 응답 오류: HTTP "+str(e.code)
    except Exception as e:
        base["note"]="원문 정보 검증 실패: "+(str(e) if isinstance(e,ValueError) else type(e).__name__)
    return base

def main():
    catalog=json.loads((ROOT/"opportunities.json").read_text())["items"]
    curated=json.loads((ROOT/"scripts/official-notice-sources.json").read_text())["items"]
    previous=json.loads(CACHE.read_text()) if CACHE.exists() else {"items":[]}
    old={x["url"]:x for x in previous["items"]}
    rows={x["url"]:x for x in catalog if valid_url(x["url"])}
    for row in curated:
        rows[row["url"]]={**old.get(row["url"],{}),**row}
    today=dt.datetime.now(KST).date().isoformat()
    # Small bounded batches, oldest checks first. Respect crawl delay.
    ordered=sorted(rows.values(),key=lambda x:(0 if x.get("sourceType")=="official" else 1,old.get(x["url"],{}).get("checkedAt",""),x.get("due","")<today,x["url"]))
    blocked_hosts=set()
    checked=0
    for row in ordered[:24]:
        host=urllib.parse.urlsplit(row["url"]).hostname
        if host in blocked_hosts:
            continue
        item=collect(row);checked+=1
        prior=old.get(row["url"],{})
        if item["status"]!="public_body_checked" and prior.get("status") in ("public_body_checked","indexed_metadata"):
            item={**prior,"lastAttempt":item["checkedAt"],"lastAttemptNote":item["note"],"stale":True}
        old[row["url"]]=item
        if "HTTP 429" in item.get("note","") or "HTTP 403" in item.get("note","") or "HTTP 429" in item.get("lastAttemptNote","") or "HTTP 403" in item.get("lastAttemptNote","") or ROBOTS.get(host) is None:
            blocked_hosts.add(host)
        time.sleep(max(1.5,ROBOTS[host].crawl_delay(AGENT) or 0) if ROBOTS.get(host) else 1.5)
    result={"schema":1,"updated":now(),"items":[old[k] for k in sorted(old) if k in rows]}
    CACHE.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n")
    print("Checked",checked,"Cached",len(result["items"]),"body verified",sum(x["status"]=="public_body_checked" for x in result["items"]))

if __name__=="__main__":
    main()
