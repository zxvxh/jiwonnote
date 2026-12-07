"""Read real generated binary files using the shipped browser bundle."""
import io
import json
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def archive(name,xml):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:z.writestr(name,xml)
    return out.getvalue()
def docx(text):
    return archive("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'+text+'</w:t></w:r></w:p></w:body></w:document>')
def hwpx(text):
    return archive("Contents/section0.xml",'<hp:sec xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"><hp:p><hp:run><hp:t>'+text+'</hp:t></hp:run></hp:p></hp:sec>')
def run():
    from playwright.sync_api import sync_playwright
    proc=subprocess.Popen([sys.executable,"server.py"],cwd=ROOT)
    try:
        for _ in range(40):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8080/api/health",timeout=1) as r:
                    assert json.load(r)["ok"];break
            except OSError:time.sleep(.25)
        else:raise RuntimeError("API failed to start")
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
            page=browser.new_page()
            page.add_init_script('localStorage.setItem("jiwonnote.guide.v2","seen");localStorage.setItem("jiwon.workspace.mode.v2","demo");')
            page.goto("http://127.0.0.1:8080/")
            page.wait_for_function("typeof window.jiwonReadFile === 'function'")
            files=[
                ("engineering.docx",docx("기관명: 가상 전자기업"),"가상 전자기업"),
                ("humanities.docx",docx("지원명: 가상 홍보 마케팅"),"가상 홍보 마케팅"),
                ("application.hwpx",hwpx("지원명: 가상 청년 교육"),"가상 청년 교육"),
                ("interview.eml",b"Subject: Interview\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"+ "1차 면접: 2027-01-15 14:00".encode(),"1차 면접"),
                ("notice.txt","최종 발표: 개별 통보".encode(),"개별 통보"),
            ]
            for filename,content,expected in files:
                text=page.evaluate("""async ([name,bytes]) => await window.jiwonReadFile(new File([new Uint8Array(bytes)],name))""",[filename,list(content)])
                assert expected in text,(filename,text)
                print("PASS",filename)
            result=page.evaluate("""()=>window.jiwonParseDetails("1차 면접: 2027-01-15 14:00",()=>({}))""")
            assert result.get("meeting")=="2027-01-15T14:00",result
            result=page.evaluate("""()=>window.jiwonParseDetails("2차 면접: 추후 안내",()=>({}))""")
            assert not result.get("second"),result
            # API security and an actual HTTP request, not a browser mock.
            result=page.evaluate("""async()=>{const r=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:'http://127.0.0.1/'})});return [r.status,await r.json()]}""")
            assert result[0]==422 and not result[1]["ok"],result
            # Exercise the release UI, including the actual file upload and review flow.
            table=archive("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tr><w:tc><w:p><w:r><w:t>기관명</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>가상 검증기관</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:tc><w:p><w:r><w:t>공고명</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>미래 기술 인턴</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
            page.locator('#quick-capture input[type=file]').set_input_files({"name":"table_application.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":table})
            review=page.locator("#quick-capture .quick-preview")
            review.wait_for(state="visible")
            assert "가상 검증기관" in review.inner_text() and "미래 기술 인턴" in review.inner_text(),review.inner_text()
            assert "마감 미확인" in review.inner_text(),review.inner_text()
            assert page.evaluate('localStorage.getItem("jiwon.workspace.mode.v2")')=="demo"
            print("PASS release UI DOCX table, missing deadline, legacy storage key")
            # A restricted legacy HWP should give explicit conversion advice, not fabricated text.
            result=page.evaluate("""async()=>{try{await window.jiwonReadFile(new File([new Uint8Array([1,2,3])],"legacy.hwp"));return ""}catch(e){return e.message}}""")
            assert "HWPX" in result,result
            print("PASS legacy HWP conversion guidance")
            # Mock only the public upstream response at the browser boundary to verify URL-to-draft wiring.
            def mock_notice(route):
                route.fulfill(status=200,content_type="application/json",body=json.dumps({"ok":True,"notice":{"org":"가상 공단","title":"신규 사무직 채용 공고","url":"https://job.alio.go.kr/recruitview.do?idx=999999","due":"2027-01-15","schedule":[],"status":"public_body_checked","checkedAt":"2026-12-07T04:00:00+09:00"}},ensure_ascii=False))
            page.route("**/api/analyze",mock_notice)
            page.locator('#quick-capture textarea').fill("https://job.alio.go.kr/recruitview.do?idx=999999")
            page.locator('#quick-capture').get_by_role("button",name="바로 분석").click()
            review.wait_for(state="visible")
            assert "신규 사무직 채용 공고" in review.inner_text() and "2027-01-15" in review.inner_text(),review.inner_text()
            page.unroute("**/api/analyze")
            print("PASS URL-to-draft integration (fixture API response)")
            # Public verified fallback must still work when the upstream API is down.
            page.route("**/api/analyze",lambda route:route.fulfill(status=503,content_type="application/json",body='{"ok":false,"error":"upstream_unavailable"}'))
            page.locator('#quick-capture textarea').fill("https://job.alio.go.kr/recruitview.do?idx=307610")
            page.locator('#quick-capture').get_by_role("button",name="바로 분석").click()
            review.wait_for(state="visible")
            assert "한국보훈복지의료공단" in review.inner_text(),review.inner_text()
            assert "2026-12-14" in review.inner_text(),review.inner_text()
            page.unroute("**/api/analyze")
            print("PASS verified official URL when live API is unavailable")
            browser.close()
    finally:
        proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":run()
