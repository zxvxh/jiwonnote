"""Public notice metadata API. No user documents, accounts, or arbitrary proxy."""
import datetime as dt
import ipaddress
import json
import re
import socket
import threading
import time
import urllib.parse as u
from html.parser import HTMLParser
from scripts import collect_public_notices as collector

# Exact hosts, public detail routes, known numeric query parameters only.
RULES = {
    "linkareer.com": (r"/activity/\d+/?", (), ()),
    "careers.lg.com": (r"/apply/detail", ("id",), ("id",)),
    "job.alio.go.kr": (r"/(?:recruitview\.do|mobile2021/recruit/recruitView\.do)", ("idx",), ("idx",)),
    "www.jbnu.ac.kr": (r"/web/Board/\d+/detailView\.do", ("menu","pageIndex","category"), ()),
    "jbnu.ac.kr": (r"/web/Board/\d+/detailView\.do", ("menu","pageIndex","category"), ()),
    "history.jbnu.ac.kr": (r"/bbs/history/\d+/\d+/artclView\.do", (), ()),
    "www.saramin.co.kr": (r"/zf_user/jobs/relay/view", ("rec_idx",), ("rec_idx",)),
    "www.jobkorea.co.kr": (r"/Recruit/GI_Read/\d+/?", (), ()),
}
collector.ALLOWED.update(RULES)
KST = collector.KST
LOCK = threading.Lock()
LAST = {}
CACHE = {}
BLOCKED = {}
LIMIT = threading.BoundedSemaphore(3)

def canonical(raw):
    if not isinstance(raw,str) or len(raw)>1500 or any(ord(c)<33 or ord(c)>126 for c in raw):
        raise ValueError("unsupported_url")
    p=u.urlsplit(raw)
    if p.scheme!="https" or p.hostname not in RULES or p.netloc!=p.hostname or p.username or p.password:
        raise ValueError("unsupported_url")
    pattern,keys,required=RULES[p.hostname]
    if not re.fullmatch(pattern,p.path):
        raise ValueError("unsupported_url")
    params={}
    for k,v in u.parse_qsl(p.query,keep_blank_values=True,max_num_fields=16):
        if k.startswith("utm_") or k in ("fbclid","gclid"):
            continue
        if k not in keys or k in params or not re.fullmatch(r"\d{1,16}",v):
            raise ValueError("unsupported_query")
        params[k]=v
    if not set(required)<=params.keys():
        raise ValueError("missing_notice_id")
    return u.urlunsplit(("https",p.hostname,p.path,u.urlencode(sorted(params.items())),""))

def public_dns(host):
    addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("unsafe_address")

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta={}; self.headings=[]; self.jobs=[]; self.tag=None; self.buf=[]; self.ld=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta":
            self.meta[a.get("property",a.get("name",""))]=a.get("content","")
        if tag=="script" and a.get("type")=="application/ld+json":
            self.tag=tag; self.buf=[]; self.ld=True
        elif tag in ("h1","h2","h3","title") and self.tag is None:
            self.tag=tag; self.buf=[]
    def handle_data(self,data):
        if self.tag:self.buf.append(data)
    def handle_endtag(self,tag):
        if tag!=self.tag:return
        value=" ".join("".join(self.buf).split())
        if self.ld:
            try:self.walk(json.loads("".join(self.buf)))
            except (ValueError,RecursionError):pass
        else:self.headings.append((tag,value))
        self.tag=None;self.ld=False;self.buf=[]
    def walk(self,v,depth=0):
        if depth>8:return
        if isinstance(v,list):
            for x in v[:100]:self.walk(x,depth+1)
        elif isinstance(v,dict):
            types=v.get("@type")
            if types=="JobPosting" or isinstance(types,list) and "JobPosting" in types:self.jobs.append(v)
            if "@graph" in v:self.walk(v["@graph"],depth+1)

DATE=re.compile(r"(?<!\d)(20\d{2}|\d{2})\s*[년./-]\s*(\d{1,2})\s*[월./-]\s*(\d{1,2})(?!\d)")
def parse_date(match):
    y,m,d=map(int,match.groups())
    return dt.date(y if y>=2000 else y+2000,m,d).isoformat()

def extract_deadline(lines):
    results=[]
    for i,line in enumerate(lines):
        if not re.match(r"^(?:접수\s*(?:기간|마감(?:일시|일)?)|지원\s*(?:기간|마감(?:일시|일)?)|채용기간|모집기간|신청기간|마감일(?:시)?)\s*(?:[:：]|$|\d)",line):continue
        evidence=line
        if not DATE.search(line) and i+1<len(lines):evidence+=" "+lines[i+1]
        if collector.UNKNOWN.search(evidence):continue
        matches=list(DATE.finditer(evidence))
        if not matches:continue
        try: day=parse_date(matches[-1])
        except ValueError:continue
        if len(matches)==1:
            # Never mistake the opening day of a partially written date range for the deadline.
            tail=evidence[matches[0].end():]
            if re.search(r"~|～|부터|–",tail):continue
            if re.search(r"기간",line) and not re.search(r"까지|마감",evidence):continue
        if len(matches)>2:continue
        if len(matches)==2 and not re.search(r"~|～|부터|까지|–",evidence):continue
        results.append((day,evidence[:220]))
    if len({r[0] for r in results})==1:return results[0]
    return None

def parse_page(url,html):
    page=Page();page.feed(html)
    body=collector.NoticeHTML();body.feed(html)
    lines=[" ".join(s.split()) for s in "".join(body.parts).splitlines() if s.strip()]
    text="\n".join(lines)
    host=u.urlsplit(url).hostname
    if len(page.jobs)>1:raise ValueError("multiple_postings")
    job=page.jobs[0] if page.jobs else {}
    hiring=job.get("hiringOrganization")
    org=hiring.get("name","") if isinstance(hiring,dict) else ""
    title=job.get("title","")
    for i,line in enumerate(lines):
        label=re.match(r"^(기관명|기업명|회사명|채용기관|주최기관|주관기관|공고명|채용공고명|모집명)\s*[:：]?\s*(.*)$",line)
        if not label:continue
        value=label[2] or (lines[i+1] if i+1<len(lines) else "")
        if len(value)>180:continue
        if label[1] in ("공고명","채용공고명","모집명"):title=title or value
        else:org=org or value
    # The university is the publisher, not necessarily the external organizer.
    if host in ("www.jbnu.ac.kr","jbnu.ac.kr","history.jbnu.ac.kr"):
        title=title or next((v for k,v in page.headings if k in ("h1","h2","h3") and re.search(r"모집|선발|신청|공고|인턴|장학",v)),"")
        org=org or "전북대학교"
    if host=="job.alio.go.kr":
        # JOB-ALIO detail uses an organization heading followed by the posting title.
        title=title or next((line for line in lines if re.search(r"채용\s*공고|채용공고|채용\s*모집|모집\s*공고",line) and 8<len(line)<180),"")
        if not org and title:
            org=next((v for k,v in page.headings if k=="h2" and v in text and v not in ("공공기관 채용정보","채용정보") and len(v)<60),"")
    if not title:title=page.meta.get("og:title","")
    if not isinstance(title,str) or not isinstance(org,str):raise ValueError("identity_unconfirmed")
    title=title.strip();org=org.strip()
    if not (4<=len(title)<=250 and 2<=len(org)<=100) or not re.search(r"모집|채용|인턴|공모|선발|지원|교육|프로그램|신청|공고|연구|직무",title):
        raise ValueError("identity_unconfirmed")
    if not job and (collector.norm(title) not in collector.norm(text) or (host not in ("www.jbnu.ac.kr","jbnu.ac.kr","history.jbnu.ac.kr") and collector.norm(org) not in collector.norm(text))):
        raise ValueError("identity_unconfirmed")
    result={"org":org,"title":title,"url":url,"schedule":collector.extract_schedule(text),"checkedAt":collector.now(),"status":"public_body_checked"}
    deadline=extract_deadline(lines)
    stamp=job.get("validThrough")
    if isinstance(stamp,str):
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}",stamp):
                deadline=(dt.date.fromisoformat(stamp).isoformat(),"JobPosting.validThrough")
            else:
                value=dt.datetime.fromisoformat(stamp.replace("Z","+00:00"))
                if value.tzinfo:
                    value=value.astimezone(KST)
                    deadline=(value.date().isoformat(),"JobPosting.validThrough")
                    result["dueTime"]=value.strftime("%H:%M")
        except ValueError:pass
    if deadline:result.update(due=deadline[0],deadlineEvidence=deadline[1])
    return result

def analyze(raw):
    url=canonical(raw);host=u.urlsplit(url).hostname
    if not LIMIT.acquire(blocking=False):raise ValueError("busy")
    try:
        with LOCK:
            now=time.monotonic()
            if url in CACHE and now-CACHE[url][0]<300:return CACHE[url][1]
            if now<BLOCKED.get(host,0) or now-LAST.get(host,-1e9)<3:raise ValueError("rate_limited")
            LAST[host]=now
        public_dns(host)
        # Fail closed on robots failure. Refresh robots at most every hour.
        with LOCK:
            robot_at=LAST.get("robots:"+host,-1e9)
            if time.monotonic()-robot_at>3600:
                collector.ROBOTS.pop(host,None);LAST["robots:"+host]=time.monotonic()
            permitted=collector.allowed(url)
            robot=collector.ROBOTS.get(host)
            if robot:
                delay=robot.crawl_delay(collector.AGENT) or 0
                if delay>3:BLOCKED[host]=time.monotonic()+delay
        if not permitted:raise ValueError("robots_or_access_restricted")
        try:
            html,kind=collector.get(url)
        except collector.urllib.error.HTTPError as e:
            with LOCK:BLOCKED[host]=time.monotonic()+300
            raise ValueError("upstream_http_"+str(e.code)) from None
        if kind not in ("text/html","application/xhtml+xml"):raise ValueError("unsupported_content")
        result=parse_page(url,html)
        with LOCK:
            if len(CACHE)>=200:CACHE.pop(next(iter(CACHE)))
            CACHE[url]=(time.monotonic(),result)
        return result
    finally:LIMIT.release()
