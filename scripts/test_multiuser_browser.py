"""Browser flow, using fictional mail and intercepted API responses."""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run():
    from playwright.sync_api import sync_playwright
    proc=subprocess.Popen([sys.executable,'-m','http.server','8765','--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                urllib.request.urlopen('http://127.0.0.1:8765/',timeout=1).close();break
            except OSError:time.sleep(.25)
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
            tokens=[]
            for width in [390,1440]:
                page=browser.new_page(viewport={'width':width,'height':900})
                page.add_init_script("localStorage.setItem('jiwon.workspace.mode.v2','personal');localStorage.setItem('jiwonnote.guide.v2','seen');")
                state={'connected':False}
                seen=[]
                def mock(route):
                    req=route.request
                    headers={'access-control-allow-origin':'*','access-control-allow-headers':'authorization, content-type','access-control-allow-methods':'GET, POST, DELETE, OPTIONS'}
                    if req.method=='OPTIONS':return route.fulfill(status=204,headers=headers,body='')
                    auth=req.headers.get('authorization','')
                    assert auth.startswith('Bearer ') and len(auth)==71,auth
                    seen.append(auth)
                    path=req.url.split('/api/')[-1]
                    if path=='mail-connection' and req.method=='POST':
                        assert req.post_data_json['password']=='fictional-app-password'
                        state['connected']=True; data={'connected':True}
                    elif path=='sync-mail':
                        data={'enabled':state['connected'],'connection':{'address':'test@naver.com','provider':'naver'} if state['connected'] else None,'candidates':[]}
                    elif path=='analyze-text':
                        data={'ok':True,'org':'가상 기관','title':'가상 공고','type':'인턴','summary':'테스트','checklist':[]}
                    else: data={}
                    route.fulfill(status=200,headers=headers,content_type='application/json',body=json.dumps(data,ensure_ascii=False))
                page.route('https://jiwonnote-live.onrender.com/api/**',mock)
                page.goto('http://127.0.0.1:8765/')
                panel=page.locator('.agent-panel')
                panel.get_by_role('button',name='AI 공고 분석·메일 연결').click()
                panel.get_by_label('공고 본문').fill('가상의 공개 모집 공고 본문입니다. 지원 자격을 확인합니다.')
                panel.get_by_role('button',name='본문 분석',exact=True).click()
                panel.get_by_text('가상 기관 · 가상 공고').wait_for()
                panel.get_by_role('button',name='내 메일 연결하기',exact=True).click()
                dialog=page.get_by_role('dialog',name='내 메일 연결하기')
                dialog.wait_for()
                dialog.get_by_label('이메일 주소').fill('test@naver.com')
                dialog.get_by_label('앱 비밀번호',exact=True).fill('fictional-app-password')
                dialog.get_by_role('checkbox').check()
                dialog.get_by_role('button',name='동의하고 메일 연결').click()
                dialog.get_by_text('연결된 메일: test@naver.com').wait_for()
                assert dialog.evaluate('e=>e.getBoundingClientRect().width <= innerWidth')
                dialog.get_by_role('button',name='닫기').click()
                saved=page.evaluate("localStorage.getItem('jiwon.agent.session.v3')")
                assert saved and all(x=='Bearer '+saved for x in seen)
                assert 'fictional-app-password' not in page.evaluate('JSON.stringify(localStorage)')
                tokens.append(saved)
                page.reload()
                assert page.evaluate("localStorage.getItem('jiwon.agent.session.v3')")==saved
                page.close()
            assert tokens[0]!=tokens[1]
            browser.close()
        print('PASS multi-user mail modal, AI without mail, persistent separate sessions')
    finally:
        proc.terminate();proc.wait(timeout=10)
if __name__=='__main__':run()
