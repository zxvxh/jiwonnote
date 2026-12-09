"""Collect only registered public university boards; no login, redirects or arbitrary URL fetching."""
import datetime as dt
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode
from scripts.notice_api import public_dns, extract_deadline, parse_page, KST
from scripts import collect_public_notices as collector

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/"campus-sources.json"
INTEREST=re.compile(r"모집|선발|신청|공모전|경진대회|해커톤|장학|인턴|현장실습|특강|연수|교육|참가|지원사업|멘토|서포터즈")
EXCLUDE=re.compile(r"합격자|선정 결과|선발 결과|모집 결과|입학전형|대학원 신입생|직원 채용|교원 채용|수강정정|등록금 납부|졸업요건|성적 열람|시험 유의|취소 안내")
QUERY={"menu","pageIndex","category","articleNo","article.offset","articleLimit","bbs_cde","menu_idx","num","btin_seq","board_seq","mode"}
def detail_url(source,href):
    try:
        p=urlsplit(urljoin(source["url"],href))
        base=urlsplit(source["url"])
        if p.scheme!="https" or p.netloc!=base.netloc or not source.get("detailPattern") or not re.fullmatch(source["detailPattern"],p.path):return None
        q=parse_qsl(p.query,keep_blank_values=True,max_num_fields=20)
        if len({k for k,v in q})!=len(q):return None
        params={}
        for k,v in q:
            if k not in QUERY:return None
            if k=="mode":
                if v not in ("view","V"):return None
            elif not re.fullmatch(r"\d{1,20}",v):return None
            params[k]=v
        if p.path==base.path and not (params.get("mode") in ("view","V") and params.get("articleNo")):return None
        if p.path.endswith("/view.action") and not any(k in params for k in ("num","btin_seq","board_seq")):return None
        return urlunsplit(("https",p.netloc,p.path,urlencode(sorted(params.items())),""))
    except (ValueError,TypeError):return None

class Board(HTMLParser):
    def __init__(self,source):
        super().__init__(convert_charrefs=True);self.source=source;self.anchor=None;self.parts=[];self.rows={}
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            self.anchor=detail_url(self.source,dict(attrs).get("href",""));self.parts=[]
    def handle_data(self,text):
        if self.anchor:self.parts.append(text)
    def handle_endtag(self,tag):
        if tag=="a" and self.anchor:
            title=" ".join(" ".join(self.parts).split())
            if 6<=len(title)<=220 and INTEREST.search(title) and not EXCLUDE.search(title):
                self.rows.setdefault(self.anchor,title)
            self.anchor=None

def scope_from_body(source,lines):
    # Only explicit eligibility labels; publisher or department alone is NOT eligibility.
    candidates=[]
    for i,line in enumerate(lines):
        m=re.match(r"^(?:[-•·ㅇ]\s*)?(?:지원\s*(?:자격|대상)|신청\s*(?:자격|대상)|모집\s*대상|참가\s*(?:자격|대상)|선발\s*대상|교육\s*대상)\s*[:：]?\s*(.*)$",line)
        if m:
            value=m.group(1).strip() or (lines[i+1] if i+1<len(lines) else "")
            if 4<=len(value)<=180:candidates.append(value)
    if not candidates:return "unknown",""
    if len(set(candidates))!=1:return "unknown"," / ".join(candidates)[:180]
    evidence=candidates[0]
    # Strict positive cases, no claims about grades, year, nationality or full eligibility.
    if re.search(r"제외|한정|소속.*중|전공자|이상|이하|학년|학점|추천|우대|및|또는|,|/|\(|※",evidence):return "unknown",evidence
    if re.fullmatch(r"(?:전국|국내)\s*(?:대학교|대학)\s*(?:재학생|재\s*[·ㆍ]\s*휴학생)|(?:전국|국내)\s*대학생",evidence):return "public",evidence
    if source.get("department") and re.fullmatch(re.escape(source["school"])+r"\s*"+re.escape(source["department"])+r"\s*재학생",evidence):return "department",evidence
    if re.fullmatch(re.escape(source["school"])+r"\s*재학생",evidence):return "school",evidence
    return "unknown",evidence

def category(title):
    for pattern,kind in [(r"장학","장학"),(r"인턴|현장실습","현장실습·인턴"),(r"공모전|경진대회|해커톤","공모전"),(r"연수|교환학생|해외|국제교류","국제교류"),(r"창업","창업"),(r"특강|교육|프로그램","교육·비교과")]:
        if re.search(pattern,title):return kind
    return "기타 모집"

def read_public(url):
    host=urlsplit(url).hostname
    public_dns(host)
    if not collector.allowed(url):raise ValueError("robots_or_access_restricted")
    html,kind=collector.get(url)
    if kind not in ("text/html","application/xhtml+xml"):raise ValueError("unsupported_content")
    return html

def collect_source(source,old):
    state={"id":source["id"],"checkedAt":collector.now(),"state":"direct","count":0}
    if source["mode"]!="auto":return state,[]
    host=urlsplit(source["url"]).hostname
    collector.ALLOWED.add(host)
    try:
        html=read_public(source["url"])
        parser=Board(source);parser.feed(html)
        if not parser.rows:raise ValueError("no_supported_opportunity_links")
        state["state"]="list_checked"
        rows=[]
        robot=collector.ROBOTS.get(host)
        delay=max(3,robot.crawl_delay(collector.AGENT) or 0) if robot else 3
        if delay>15:raise ValueError("crawl_delay_too_long")
        for url,title in list(parser.rows.items())[:4]:
            row={"sourceId":source["id"],"school":source["school"],"department":source["department"],"org":source["school"]+((" "+source["department"]) if source["department"] else ""),"title":title,"url":url,"category":category(title),"kind":"교육" if category(title)=="교육·비교과" else "공모전" if category(title)=="공모전" else "인턴" if category(title)=="현장실습·인턴" else "대외활동","due":"","dueTime":"","audience":"unknown","eligibility":"","status":"list_only","checkedAt":collector.now()}
            time.sleep(delay)
            try:
                detail=read_public(url)
                p=collector.NoticeHTML();p.feed(detail)
                lines=[" ".join(x.split()) for x in "".join(p.parts).splitlines() if x.strip()]
                if collector.norm(title) not in collector.norm(" ".join(lines)):
                    raise ValueError("identity_unconfirmed")
                row["status"]="body_checked"
                row["audience"],row["eligibility"]=scope_from_body(source,lines)
                deadline=extract_deadline(lines)
                if deadline:row["due"],row["deadlineEvidence"]=deadline
            except Exception as e:
                row["detailError"]=str(e)[:80] if isinstance(e,ValueError) else type(e).__name__
                # Keep previously verified evidence only, clearly label it old.
                previous=old.get(url)
                if previous and previous.get("status") in ("body_checked","manual"):
                    row={**previous,"status":"previous_check","detailError":row["detailError"]}
            rows.append(row)
        state["count"]=len(rows)
        state["bodyCount"]=sum(r["status"]=="body_checked" for r in rows)
        state["state"]="body_checked" if state["bodyCount"] else "list_checked"
        return state,rows
    except Exception as e:
        state["state"]="restricted" if isinstance(e,ValueError) and str(e)=="robots_or_access_restricted" else "unavailable"
        state["reason"]=str(e)[:100] if isinstance(e,ValueError) else type(e).__name__
        return state,[]

def main():
    registry=json.loads(REGISTRY.read_text())
    sources=registry["sources"]
    prior=json.loads((ROOT/"campus-notices.json").read_text())
    old={r["url"]:r for r in prior["items"]}
    # Group by exact host so same university host is not hit concurrently.
    groups={}
    for source in sources:groups.setdefault(urlsplit(source["url"]).hostname,[]).append(source)
    def group_collect(group):
        output=[]
        for source in group:
            output.append(collect_source(source,old))
            if len(group)>1:time.sleep(3)
        return output
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=[pair for group in pool.map(group_collect,groups.values()) for pair in group]
    states=[state for state,_ in results]
    fresh={r["url"]:r for _,rows in results for r in rows}
    today=dt.datetime.now(KST).date().isoformat()
    # Retain previously dated evidence until its deadline, but never relabel it as freshly verified.
    for url,row in old.items():
        if url not in fresh and row.get("due","")>=today and row.get("status") in ("manual","body_checked","previous_check"):
            fresh[url]={**row,"status":"previous_check" if row["status"]!="manual" else "manual"}
    data={"version":1,"checkedAt":collector.now(),"sources":states,"items":sorted(fresh.values(),key=lambda r:(r.get("due") or "9999",r["url"]))}
    for path in (ROOT/"campus-notices.json",ROOT/"preview/campus-notices.json"):
        path.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n")
    print(json.dumps({"sources":len(states),"listOrBody":sum(s["state"] in ("list_checked","body_checked") for s in states),"bodyVerified":sum(r["status"]=="body_checked" for r in data["items"]),"items":len(data["items"]),"states":states},ensure_ascii=False))
if __name__=="__main__":main()
