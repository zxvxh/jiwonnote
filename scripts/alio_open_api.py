"""Authorized public-data API ingestion. Key is only read from the environment."""
import datetime as dt
import json
import os
import re
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from scripts.collect_public_notices import NoRedirect

KST=ZoneInfo("Asia/Seoul")
ENDPOINT="https://apis.data.go.kr/1051000/recruitment/list"
def normalize(row,today):
    if not isinstance(row,dict) or row.get("ongoingYn")!="Y":return None
    sn=str(row.get("recrutPblntSn",""))
    if not re.fullmatch(r"\d{1,16}",sn):return None
    org,title=row.get("instNm"),row.get("recrutPbancTtl")
    if not isinstance(org,str) or not org.strip() or not isinstance(title,str) or not title.strip():return None
    raw=str(row.get("pbancEndYmd",""))
    if re.fullmatch(r"\d{8}",raw):raw=raw[:4]+"-"+raw[4:6]+"-"+raw[6:]
    try:due=dt.date.fromisoformat(raw)
    except ValueError:return None
    if due<today:return None
    hire=str(row.get("hireTypeNmLst") or "")
    tags=[x.strip() for x in str(row.get("ncsCdNmLst") or "").split(",") if x.strip()]
    return {"url":"https://job.alio.go.kr/recruitview.do?idx="+sn,"org":org,"title":title,"kind":"인턴" if "인턴" in hire or "인턴" in title else "채용","due":due.isoformat(),"until":int(dt.datetime.combine(due,dt.time(23,59,59),KST).timestamp()*1000),"tags":tags[:20],"sourceType":"official","status":"official_api","checkedAt":dt.datetime.now(KST).isoformat(timespec="minutes")}

def collect():
    key=os.environ.get("ALIO_SERVICE_KEY","").strip()
    if not key:return [],"key_not_configured"
    today=dt.datetime.now(KST).date()
    rows={}
    try:
        for page in range(1,4):
            params={"serviceKey":urllib.parse.unquote(key),"resultType":"json","ongoingYn":"Y","numOfRows":100,"pageNo":page}
            request=urllib.request.Request(ENDPOINT+"?"+urllib.parse.urlencode(params),headers={"Accept":"application/json","User-Agent":"JiwonNotePublicReader/1.0"})
            with urllib.request.build_opener(NoRedirect()).open(request,timeout=15) as response:
                raw=response.read(2_000_001)
            if len(raw)>2_000_000:raise ValueError()
            data=json.loads(raw)
            if str(data.get("resultCode"))!="200" and str(data.get("resultCode")) not in ("0","00"):raise ValueError()
            result=data.get("result")
            if not isinstance(result,list):raise ValueError()
            for row in result:
                item=normalize(row,today)
                if item:rows[item["url"]]=item
            if len(result)<100:break
        return list(rows.values()),"ok"
    except Exception:
        # Never print exception URLs containing the service key.
        return list(rows.values()),"partial_or_failed"
