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
            browser.close()
    finally:
        proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":run()
