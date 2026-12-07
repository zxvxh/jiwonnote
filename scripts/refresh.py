"""Refresh public listing metadata. Keep prior records on partial source failures."""
import concurrent.futures, datetime as dt, html, json, pathlib, re, sys, urllib.request
from zoneinfo import ZoneInfo
KST = ZoneInfo('Asia/Seoul')
sources = {'/list/intern':'인턴','/list/recruit':'채용','/list/contest':'공모전','/list/activity':'대외활동','/list/education':'교육','/list/club':'동아리','/recruit-home':'채용','/':'기타'}
def collect(task):
    path, fallback = task
    req = urllib.request.Request('https://linkareer.com'+path,headers={'User-Agent':'Jiwonnote public listings/1.0'})
    raw = urllib.request.urlopen(req,timeout=25).read().decode()
    state = json.loads(re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>',raw,re.S)[1])['props']['pageProps']['__APOLLO_STATE__']
    rows = []
    for obj in state.values():
        if not isinstance(obj,dict) or not str(obj.get('id','')).isdigit() or not obj.get('title') or not obj.get('recruitCloseAt'): continue
        kind = {1:'대외활동',2:'동아리',3:'공모전',6:'교육'}.get(obj.get('type') or obj.get('activityTypeID'),fallback)
        jobs = obj.get('jobTypes') or []
        if obj.get('type')==5 or obj.get('activityTypeID')==5 or fallback=='인턴':
            kind='인턴' if 'INTERN' in jobs or '인턴' in obj['title'] or fallback=='인턴' else '채용'
        if kind=='기타': continue
        stamp=obj['recruitCloseAt']
        if not isinstance(stamp,(int,float)) or not 0<stamp<4102444800000: continue
        deadline=dt.datetime.fromtimestamp(stamp/1000,KST)
        tags=[state.get(ref.get('__ref',''),{}).get('name','') for ref in (obj.get('categories') or []) if isinstance(ref,dict)]
        rows.append(dict(url='https://linkareer.com/activity/'+str(obj['id']),title=html.unescape(obj['title']),org=obj.get('organizationName') or '원문에서 확인',kind=kind,due=deadline.date().isoformat(),until=int(stamp),tags=list(dict.fromkeys(t for t in tags if t))[:20]))
    if not rows: raise ValueError(path+' returned no dated records')
    return rows
def main():
    file=pathlib.Path('opportunities.json')
    old=json.loads(file.read_text()) if file.exists() else {'items':[]}
    rows={r['url']:r for r in old['items']}; fresh={}; failures=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        tasks={pool.submit(collect,item):item[0] for item in sources.items()}
        for task in concurrent.futures.as_completed(tasks):
            try:
                for row in task.result():
                    prior=fresh.get(row['url'])
                    if not prior or len(row['tags'])>len(prior['tags']): fresh[row['url']]=row
            except Exception as error: failures.append(tasks[task]);print(str(error),file=sys.stderr)
    if len(fresh)<10: raise SystemExit('Insufficient verified data; previous file retained')
    rows.update(fresh)
    now=dt.datetime.now(KST)
    items=sorted((r for r in rows.values() if r['due']>=(now.date()-dt.timedelta(days=60)).isoformat()),key=lambda r:(r['due'],r['url']))
    file.write_text(json.dumps(dict(old,updated=now.isoformat(timespec='minutes'),failed=sorted(failures),items=items),ensure_ascii=False,separators=(',',':'))+'\n')
    print(len(items),'total',len(fresh),'read',len(failures),'source failures')
if __name__=='__main__':main()
