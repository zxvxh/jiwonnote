"""Read real generated binary files using the shipped browser bundle."""
import io
import json
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime,timedelta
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
            def local_page(**kwargs):
                page=browser.new_page(**kwargs)
                page.route("**/api-config.js",lambda route:route.fulfill(status=200,content_type="application/javascript",body='window.JIWON_NOTICE_API_BASE = "";'))
                return page
            page=local_page()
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
                route.fulfill(status=200,content_type="application/json",body=json.dumps({"ok":True,"notice":{"org":"가상 공단","title":"신규 사무직 채용 공고","url":"https://job.alio.go.kr/recruitview.do?idx=999999","due":"2027-01-15","schedule":[],"status":"public_body_checked","checkedAt":datetime.now().astimezone().isoformat()}},ensure_ascii=False))
            page.route("**/api/analyze",mock_notice)
            page.locator('#quick-capture textarea').fill("https://job.alio.go.kr/recruitview.do?idx=999999")
            page.locator('#quick-capture').get_by_role("button",name="바로 분석").click()
            review.wait_for(state="visible")
            assert "신규 사무직 채용 공고" in review.inner_text() and "2027-01-15" in review.inner_text(),review.inner_text()
            page.unroute("**/api/analyze")
            assert "공개 공고 주소 확인 중" not in page.locator("#quick-capture").inner_text()
            print("PASS URL-to-draft integration (fixture API response)")
            # Public verified fallback must still work when the upstream API is down.
            # Fixture is rechecked at test time, not a claim of a fresh real-world verification.
            verified_fixture=json.loads((ROOT/"official-verified.json").read_text(encoding="utf-8"))
            for item in verified_fixture["items"]:
                item["checkedAt"]=datetime.now().astimezone().isoformat()
            page.route("**/official-verified.json",lambda route:route.fulfill(json=verified_fixture))
            page.reload()
            page.locator("#quick-capture").wait_for()
            page.route("**/api/analyze",lambda route:route.fulfill(status=503,content_type="application/json",body='{"ok":false,"error":"upstream_unavailable"}'))
            page.locator('#quick-capture textarea').fill("https://job.alio.go.kr/recruitview.do?idx=307610")
            page.locator('#quick-capture').get_by_role("button",name="바로 분석").click()
            review.wait_for(state="visible")
            assert "한국보훈복지의료공단" in review.inner_text(),review.inner_text()
            assert "2026-12-14" in review.inner_text(),review.inner_text()
            page.unroute("**/api/analyze")
            assert "공개 공고 주소 확인 중" not in page.locator("#quick-capture").inner_text()
            print("PASS verified official URL when live API is unavailable")
            # New visitors must not inherit a fictional profile or a school.
            fresh=local_page(viewport={"width":390,"height":844})
            fresh.add_init_script('localStorage.setItem("jiwonnote.guide.v2","seen");')
            deadline=(datetime.now()+timedelta(days=3)).date().isoformat()
            until=int((time.time()+3*86400)*1000)
            fixture={"updated":"2099-01-01T00:00+09:00","items":[
                {"url":"https://linkareer.com/activity/999991","org":"가상 공개기관","title":"가상 마케팅 인턴 모집","kind":"인턴","tags":["마케팅"],"due":deadline,"until":until},
                {"url":"https://www.jbnu.ac.kr/web/Board/999999/detailView.do","org":"전북대학교","title":"가상 교내 교육","kind":"교육","tags":["교육"],"due":deadline,"until":until,"school":"전북대학교","audience":"campus"},
                {"url":"https://example.edu/campus/1","org":"가상 타대학교","title":"가상 타학교 교육","kind":"교육","tags":["교육"],"due":deadline,"until":until,"school":"가상대학교","audience":"campus"}
            ]}
            fresh.route("**/opportunities.json",lambda route:route.fulfill(json=fixture))
            fresh.goto("http://127.0.0.1:8080/")
            fresh.locator("nav").get_by_role("button",name="공고 찾기",exact=True).click()
            fresh.get_by_placeholder("기업·직무·공고명").fill("가상")
            fresh.locator(".op-card").get_by_text("가상 마케팅 인턴 모집",exact=True).wait_for()
            assert fresh.locator(".op-card").count()==1,fresh.locator(".op-grid").inner_text()
            assert "적합도" not in fresh.locator(".op-grid").inner_text()
            assert "%" not in fresh.locator(".op-grid").inner_text()
            assert fresh.evaluate('localStorage.getItem("jiwon.workspace.demo.v2")') is None
            fresh.get_by_text("소속 학교 설정 (선택)",exact=True).click()
            fresh.get_by_placeholder("예: 전북대학교, 서울대학교").fill("전북대")
            fresh.get_by_role("button",name="학교 저장",exact=True).click()
            fresh.locator(".op-card").get_by_text("가상 교내 교육",exact=True).wait_for()
            assert "가상 타학교 교육" not in fresh.locator(".op-grid").inner_text()
            fresh.get_by_role("button",name="학교 지우기",exact=True).click()
            assert fresh.locator(".op-card").count()==1
            fresh.get_by_label("희망 직무").select_option("마케팅·콘텐츠")
            fresh.locator(".op-card").get_by_text("관심 정보와 관련 있음",exact=True).wait_for()
            assert "%" not in fresh.locator(".op-grid").inner_text()
            fresh.get_by_label("희망 직무").select_option("")
            assert fresh.locator(".op-card").get_by_text("관심 정보와 관련 있음",exact=True).count()==0
            fresh.close()
            print("PASS neutral mobile discovery, explicit campus selection and clear, evidence-only role matching")
            # First visit without any preseeded browser data, on a phone-size screen.
            first=local_page(viewport={"width":390,"height":844},accept_downloads=True)
            first.goto("http://127.0.0.1:8080/")
            start=first.locator(".empty-start")
            start.wait_for()
            assert start.locator(".start-options button").count()==2
            assert first.locator(".tour-layer,.tutorial-entry,.summary-grid,.dashboard-grid,.week-plan").count()==0
            assert first.evaluate('localStorage.getItem("jiwon.workspace.demo.v2")') is None
            assert first.get_by_role("button",name="기록 백업(내보내기)",exact=True).is_visible()
            assert first.get_by_role("button",name="불러오기",exact=True).is_visible()
            # Explicit demo, then return to a clean personal workspace.
            first.get_by_role("button",name="예시 체험",exact=True).click()
            first.locator(".summary-grid").wait_for()
            assert first.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.demo.v2")).entries.length')>0
            first.get_by_role("button",name="내 기록 시작",exact=True).click()
            start.wait_for()
            assert first.locator(".summary-grid").count()==0
            start.get_by_role("button",name="내가 지원한 곳 1건 바로 적기").click()
            form=first.get_by_role("dialog",name="첫 지원 기록 입력")
            form.get_by_label("기관명",exact=True).fill("테스트 기관")
            form.get_by_label("지원명 / 공고명").fill("첫 지원 테스트")
            form.get_by_role("button",name="기록 저장").click()
            first.locator(".summary-grid").wait_for()
            assert first.locator(".empty-start").count()==0
            assert "첫 지원 테스트" in first.locator(".dashboard-grid").inner_text()
            assert first.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1")).entries.length')==1
            # Top-level backup must round-trip across two independent browser contexts.
            with first.expect_download() as info:
                first.get_by_role("button",name="기록 백업(내보내기)",exact=True).click()
            backup=json.loads(info.value.path().read_text(encoding="utf-8"))
            assert backup["space"]=="personal" and len(backup["data"]["entries"])==1
            other=local_page(viewport={"width":1280,"height":800})
            other.goto("http://127.0.0.1:8080/")
            other.locator(".empty-start").wait_for()
            other.on("dialog",lambda dialog:dialog.accept())
            other.locator('.workspace-backup input[type=file]').set_input_files({"name":"backup.json","mimeType":"application/json","buffer":json.dumps(backup,ensure_ascii=False).encode()})
            other.locator(".summary-grid").wait_for()
            assert "첫 지원 테스트" in other.locator(".dashboard-grid").inner_text()
            other.close()
            # URL network error must surface Korean guidance and a usable manual form.
            first.route("**/api/analyze",lambda route:route.abort("failed"))
            first.route("https://example.invalid/**",lambda route:route.abort("failed"))
            first.locator("#quick-capture > textarea").fill("https://example.invalid/new-post")
            first.locator("#quick-capture").get_by_role("button",name="바로 분석").click()
            fallback=first.get_by_role("region",name="공고 정보 직접 입력")
            fallback.wait_for(timeout=20000)
            assert "보안 정책상 이 링크는 본문을 자동으로 읽어올 수 없어요" in first.locator("#quick-capture").inner_text()
            assert "Failed to fetch" not in first.locator("#quick-capture").inner_text()
            assert "공개 공고 주소 확인 중" not in first.locator("#quick-capture").inner_text()
            assert "공고를 확인하고 있어요…" not in first.locator("#quick-capture").inner_text()
            print("PASS no stale link progress after failure")
            fallback.get_by_label("기관명",exact=True).fill("직접 확인 기관")
            fallback.get_by_label("공고명",exact=True).fill("직접 확인 지원")
            fallback.get_by_label("마감일 (선택)").fill(deadline)
            fallback.get_by_role("button",name="입력한 정보로 계속").click()
            preview=first.locator("#quick-capture .quick-preview")
            preview.wait_for()
            assert "직접 확인 지원" in preview.inner_text()
            assert deadline in preview.inner_text()
            first.close()
            print("PASS clean first visit, explicit demo isolation, first record dashboard reveal, cross-device backup restore, Korean URL failure manual entry")
            # Menu, history, interest chips, real experience snippets and category checklist.
            workflow=local_page(viewport={"width":390,"height":844})
            workflow.route("**/opportunities.json",lambda route:route.fulfill(json=fixture))
            workflow.goto("http://127.0.0.1:8080/")
            workflow.locator(".empty-start").wait_for()
            nav=workflow.locator("nav")
            assert nav.get_by_role("button").count()==6
            nav.get_by_role("button",name="지원 관리",exact=True).click()
            workflow.get_by_text("변경 이력 보기 · 0건",exact=True).click()
            assert workflow.get_by_text("아직 변경 이력이 없어요.",exact=True).is_visible()
            nav.get_by_role("button",name="내 프로필·자료",exact=True).click()
            workflow.get_by_label("내 경험",exact=True).fill("마케팅 캠페인 기획 및 콘텐츠 제작\n로봇 제어 실험")
            workflow.get_by_role("button",name="경험 저장",exact=True).click()
            nav.get_by_role("button",name="공고 찾기",exact=True).click()
            interest=workflow.locator(".interest-quick")
            interest.locator("summary").click()
            interest.get_by_label("마케팅",exact=True).check()
            interest.get_by_label("기획",exact=True).check()
            interest.get_by_role("button",name="관심 공고만 보기",exact=True).click()
            workflow.locator(".op-card").get_by_text("가상 마케팅 인턴 모집",exact=True).wait_for()
            assert workflow.get_by_text("관심 공고만 표시 중",exact=True).is_visible()
            workflow.locator(".op-card").filter(has_text="가상 마케팅 인턴 모집").get_by_role("button",name="내 지원에 추가").click()
            drawer=workflow.locator(".application-drawer")
            drawer.wait_for()
            assert drawer.get_by_label("공고 유형",exact=True).input_value()=="인턴"
            assert drawer.get_by_text("공고 자격·우대사항 확인",exact=True).is_visible()
            assert drawer.locator(".experience-matches").get_by_text("마케팅 캠페인 기획 및 콘텐츠 제작",exact=True).is_visible()
            assert "로봇 제어 실험" not in drawer.locator(".experience-matches").inner_text()
            drawer.locator(".experience-matches").get_by_role("button",name="초안에 추가",exact=True).click()
            assert "마케팅 캠페인 기획" in drawer.get_by_label("지원서 초안").input_value()
            drawer.get_by_role("button",name="저장",exact=True).click()
            workflow.get_by_text("변경 이력 보기 · 1건",exact=True).wait_for()
            workflow.get_by_text("변경 이력 보기 · 1건",exact=True).click()
            workflow.on("dialog",lambda dialog:dialog.accept())
            workflow.get_by_role("button",name="이력 전체 지우기",exact=True).click()
            assert workflow.get_by_text("변경 이력 보기 · 0건",exact=True).is_visible()
            assert workflow.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1")).entries.length')==1
            workflow.close()
            print("PASS five navigation items, history controls, quick interest filtering, experience snippets, type-specific checklist")
            # Existing personal data (old schema) must open without any forced migration.
            old=local_page(viewport={"width":390,"height":844})
            legacy={"entries":[{"id":"old1","org":"기존 기관","title":"교육 프로그램","stage":"준비 중","due":"","meeting":"","note":"기존 메모","url":""}],"history":[],"experience":""}
            old.add_init_script("localStorage.setItem('jiwon.workspace.v1',"+json.dumps(json.dumps(legacy,ensure_ascii=False))+");")
            old.goto("http://127.0.0.1:8080/")
            old.locator(".summary-grid").wait_for()
            old.locator(".dashboard-grid").get_by_role("button").filter(has_text="교육 프로그램").click()
            detail=old.locator(".application-drawer")
            detail.wait_for()
            assert detail.get_by_text("내 프로필에 프로젝트나 활동을 적어 두면, 지원할 때마다 맞는 경험을 자동으로 골라 띄워줘요.",exact=True).is_visible()
            old.on("dialog",lambda d:d.accept())
            detail.get_by_role("button",name="내 프로필·자료로 이동").click()
            old.get_by_label("내 경험",exact=True).wait_for()
            assert old.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1")).entries[0].note')=="기존 메모"
            old.close()
            # Four matching saved experiences: show exactly three, copy to note, and update preparation KPI instantly.
            stage2=local_page(viewport={"width":390,"height":844})
            stage2.goto("http://127.0.0.1:8080/")
            stage2.locator(".empty-start").wait_for()
            stage2.locator("nav").get_by_role("button",name="내 프로필·자료").click()
            stage2.get_by_label("내 경험",exact=True).fill("콘텐츠 마케팅 기획 A\n콘텐츠 마케팅 기획 B\n콘텐츠 마케팅 기획 C\n콘텐츠 마케팅 기획 D\n회계 감사 경험")
            stage2.get_by_role("button",name="경험 저장",exact=True).click()
            stage2.locator("nav").get_by_role("button",name="지원 현황").click()
            stage2.get_by_role("button",name="내가 지원한 곳 1건 바로 적기").click()
            entry=stage2.get_by_role("dialog",name="첫 지원 기록 입력")
            entry.get_by_label("기관명",exact=True).fill("테스트 기관")
            entry.get_by_label("지원명 / 공고명").fill("콘텐츠 마케팅 기획 인턴")
            entry.get_by_label("공고 유형 (선택)",exact=True).select_option("인턴")
            entry.get_by_role("button",name="기록 저장").click()
            kpi=stage2.locator(".summary-grid > div").filter(has_text="평균 준비 완료율")
            kpi.wait_for()
            assert "0%" in kpi.inner_text()
            stage2.locator(".dashboard-grid").get_by_role("button").filter(has_text="콘텐츠 마케팅 기획 인턴").click()
            detail=stage2.locator(".application-drawer")
            assert detail.locator(".experience-match").count()==3
            assert detail.locator(".experience-badges span").count()>=3
            detail.get_by_role("button",name="지원 메모에 복사",exact=True).first.click()
            assert "콘텐츠 마케팅 기획 A" in detail.get_by_label("준비 메모",exact=True).input_value()
            detail.get_by_label("공고 자격·우대사항 확인",exact=True).check()
            assert "25%" in detail.locator(".detail-prep-kpi").inner_text()
            assert "25%" in kpi.inner_text()
            assert stage2.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1")).entries[0].tasks[0].done') is True
            detail.get_by_role("button",name="저장",exact=True).click()
            stage2.locator("nav").get_by_role("button",name="지원 현황").click()
            stage2.locator(".summary-grid").wait_for()
            assert "25%" in kpi.inner_text()
            stage2.get_by_role("button",name="백업 코드",exact=True).click()
            codeDialog=stage2.get_by_role("dialog",name="백업 코드로 기록 옮기기")
            codeDialog.get_by_role("button",name="백업 코드 복사",exact=True).click()
            codeField=codeDialog.get_by_label("생성된 백업 코드",exact=True)
            codeField.wait_for()
            code=codeField.input_value()
            assert code.startswith("JN1.G.") and "\n" not in code
            receiver=local_page(viewport={"width":1280,"height":800})
            receiver.goto("http://127.0.0.1:8080/")
            receiver.locator(".empty-start").wait_for()
            receiver.get_by_role("button",name="백업 코드",exact=True).click()
            rd=receiver.get_by_role("dialog",name="백업 코드로 기록 옮기기")
            rd.get_by_label("복원할 백업 코드",exact=True).fill("JN1.G.invalid")
            rd.get_by_role("button",name="코드 붙여넣기로 복원",exact=True).click()
            rd.get_by_text("올바른 지원노트 백업 코드인지 확인해 주세요. 기존 기록은 변경되지 않았어요.",exact=True).wait_for()
            assert receiver.evaluate('localStorage.getItem("jiwon.workspace.v1")') is None
            receiver.on("dialog",lambda d:d.accept())
            rd.get_by_label("복원할 백업 코드",exact=True).fill(code)
            rd.get_by_role("button",name="코드 붙여넣기로 복원",exact=True).click()
            receiver.locator(".summary-grid").wait_for()
            restored=receiver.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1"))')
            original=stage2.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1"))')
            assert restored["entries"][0]["tasks"]==original["entries"][0]["tasks"]
            assert restored["entries"][0]["note"]==original["entries"][0]["note"]
            assert restored["experience"]==original["experience"]
            # Verify explicitly configured HTTPS API, without a live external service.
            receiver.evaluate('window.JIWON_NOTICE_API_BASE="https://api.example.invalid"')
            def configured_api(route):
                assert route.request.post_data_json["url"]=="https://example.invalid/notice-new"
                route.fulfill(status=200,headers={"Access-Control-Allow-Origin":"*"},json={"ok":True,"notice":{"org":"검증 기관","title":"교육 수강생 모집","url":"https://example.invalid/notice-new","due":deadline,"kind":"교육","tags":["교육"],"status":"public_body_checked","checkedAt":datetime.now().astimezone().isoformat()}})
            receiver.route("https://api.example.invalid/api/analyze",configured_api)
            receiver.locator("#quick-capture > textarea").fill("https://example.invalid/notice-new")
            receiver.locator("#quick-capture").get_by_role("button",name="바로 분석").click()
            receiver.locator("#quick-capture .quick-preview").get_by_text("검증 기관 · 교육 수강생 모집",exact=False).wait_for()
            receiver.close()
            stage2.close()
            print("PASS legacy profile, max three experience snippets, note copy, instant checklist KPI, compressed code roundtrip, corrupt code safety, configured API path")
            # Verify actual card geometry, not just the presence of styling.
            cards=local_page(viewport={"width":1440,"height":1000})
            mixed={"updated":"2099-01-01T00:00+09:00","items":[
                {"url":"https://linkareer.com/activity/99000"+str(i),"org":("가상 검증기관의 매우 긴 기관명 부서명 " * 3 if i==0 else "검증기관"),"title":"정렬검증 "+title,"kind":"인턴","tags":tags,"due":deadline,"dueTime":"18:00" if i%2 else "","until":until}
                for i,(title,tags) in enumerate([
                    ("마케팅",["전체"]),
                    ("콘텐츠 마케팅 기획 및 운영 담당자 모집 "+("상세 모집 내용과 긴 공고 제목 "*5),["마케팅","콘텐츠","기획","디자인"]),
                    ("짧은 공고",[]),
                    ("디자인 및 연구",["디자인"]),
                    ("콘텐츠 기획",["기획","마케팅"]),
                    ("채용 안내",[]),
                    ("교육 운영",["교육","운영"]),
                    ("데이터 분석",["데이터"]),
                    ("행정 지원",[])
                ])
            ]}
            cards.route("**/opportunities.json",lambda route:route.fulfill(json=mixed))
            cards.goto("http://127.0.0.1:8080/")
            cards.locator("nav").get_by_role("button",name="공고 찾기",exact=True).click()
            cards.get_by_placeholder("기업·직무·공고명").fill("정렬검증")
            cards.wait_for_function("document.querySelectorAll('.op-card').length===9")
            def geometry():
                return cards.locator(".op-card").evaluate_all("""els=>els.map(e=>{let b=e.getBoundingClientRect(),p=sel=>{let x=e.querySelector(sel).getBoundingClientRect();return {top:x.top-b.top,height:x.height,left:x.left-b.left,right:x.right-b.left}};return {top:b.top,left:b.left,height:b.height,width:b.width,title:p('.op-title'),tags:p('.op-tags'),date:p('.op-deadline'),actions:p('.op-actions'),button:p('.op-actions button'),link:p('.op-actions a')}})""")
            def aligned(rows,personalized=False):
                assert len({round(x["left"]) for x in rows})>=2,rows
                for field in ["title","tags","date"]:
                    assert max(x[field]["top"] for x in rows)-min(x[field]["top"] for x in rows)<=1,(field,rows)
                for top in {round(x["top"]) for x in rows}:
                    group=[x for x in rows if round(x["top"])==top]
                    for field in ["actions","button"]:
                        assert max(x[field]["top"] for x in group)-min(x[field]["top"] for x in group)<=1,(field,group)
                    assert max(x["height"] for x in group)-min(x["height"] for x in group)<=1,group
                assert max(x["height"] for x in rows)<=(315 if personalized else 245),rows
                assert all(abs(x["button"]["height"]-40)<=1 and x["button"]["right"]<=x["width"] and x["link"]["right"]<=x["button"]["left"] for x in rows),rows
            aligned(geometry())
            assert cards.locator(".op-card").first.locator(".op-tags").inner_text()==""
            cards.get_by_label("희망 직무").select_option("마케팅·콘텐츠")
            cards.wait_for_function("document.querySelectorAll('.op-match-slot').length===9")
            assert cards.locator(".op-match-slot.match").count()>0 and cards.locator(".op-match-empty").count()>0
            assert cards.locator(".op-match-empty").first.evaluate("e=>e.getBoundingClientRect().height") == 0
            aligned(geometry(),personalized=True)
            print("PASS compact card height bounds and zero empty matching slot", [round(x["height"]) for x in geometry()])
            cards.set_viewport_size({"width":1024,"height":900})
            cards.wait_for_timeout(150)
            rows=geometry()
            if len({round(x["left"]) for x in rows})>=2: aligned(rows,personalized=True)
            cards.set_viewport_size({"width":390,"height":844})
            cards.wait_for_timeout(150)
            rows=geometry()
            assert len({round(x["left"]) for x in rows})==1,rows
            assert all(x["button"]["right"]<=x["width"] and x["link"]["right"]<=x["button"]["left"] for x in rows),rows
            assert cards.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            assert cards.locator(".op-title").nth(1).evaluate("e=>e.scrollHeight<=e.clientHeight+1")
            cards.locator(".op-card").first.get_by_role("button",name="내 지원에 추가").click()
            cards.locator(".application-drawer").wait_for()
            panel=cards.locator(".application-drawer .extract").filter(has_text="지원한 공고의 전형 일정")
            panel.locator(".notice-primary-actions").wait_for()
            panel.get_by_text("원문 확인 및 직접 가져오기",exact=True).click()
            for width in [320,390,768,1440]:
                cards.set_viewport_size({"width":width,"height":900})
                cards.wait_for_timeout(100)
                result=panel.locator(".notice-action-row").evaluate_all("""rows=>rows.filter(r=>r.getBoundingClientRect().height>0).map(r=>{const b=r.getBoundingClientRect(),items=[...r.children].map(e=>e.getBoundingClientRect());return {count:items.length,inside:items.every(x=>x.left>=b.left-1&&x.right<=b.right+1),spaced:items.every((a,i)=>items.slice(i+1).every(b=>a.right+7<=b.left||b.right+7<=a.left||a.bottom+7<=b.top||b.bottom+7<=a.top))}})""")
                assert len(result)>=2 and all(x["inside"] and x["spaced"] for x in result),(width,result)
            print("PASS notice schedule action spacing at 320,390,768,1440px")
            cards.close()
            print("PASS aligned card geometry, mixed title/tag lengths, personalized rows, tablet/mobile no overflow, add action")
            # Campus menu uses verified fixture data without treating publishing school as eligibility.
            campus=local_page(viewport={"width":390,"height":844})
            registry=json.loads((ROOT/"campus-sources.json").read_text())
            rows=[]
            for i,(school,department,audience,st,title) in enumerate([
                ("전북대학교","","school","body_checked","교내 장학생 모집"),
                ("전북대학교","전기공학과","department","body_checked","학과 연수 모집"),
                ("전북대학교","경영학과","department","body_checked","타 학과 현장실습 모집"),
                ("연세대학교","","public","body_checked","전국 대학생 공모전"),
                ("연세대학교","","school","body_checked","타 학교 장학 모집"),
                ("전북대학교","","unknown","list_only","대상 미확인 모집")
            ]):
                rows.append({"sourceId":"jbnu-main","school":school,"department":department,"org":school,"title":title,"url":"https://www.jbnu.ac.kr/web/Board/"+str(990000+i)+"/detailView.do","category":"기타 모집","kind":"대외활동","due":deadline,"dueTime":"","audience":audience,"eligibility":"","status":st,"checkedAt":datetime.now().astimezone().isoformat()})
            campus.route("**/campus-sources.json",lambda route:route.fulfill(json=registry))
            campus.route("**/campus-notices.json",lambda route:route.fulfill(json={"version":1,"checkedAt":datetime.now().astimezone().isoformat(),"items":rows,"sources":[{"id":"jbnu-main","state":"restricted","count":0}]}))
            campus.goto("http://127.0.0.1:8080/")
            campus.locator("nav").get_by_role("button",name="교내·학과 공지",exact=True).click()
            campus.get_by_text("전국 대학생 공모전",exact=True).wait_for()
            assert campus.locator(".campus-card").count()==1
            campus.get_by_label("교내공지 소속 학교").fill("전북대")
            campus.get_by_label("교내공지 소속 학과").fill("전기공학과")
            campus.get_by_role("button",name="소속 저장").click()
            campus.get_by_text("학과 연수 모집",exact=True).wait_for()
            assert campus.locator(".campus-card").count()==3
            assert campus.get_by_text("타 학과 현장실습 모집",exact=True).count()==0
            assert campus.get_by_text("대상 미확인 모집",exact=True).count()==0
            campus.get_by_role("button",name="다른 학교 포함 전체 탐색").click()
            assert campus.locator(".campus-card").count()==6
            campus.get_by_label("탐색 학교").select_option("연세대학교")
            assert campus.locator(".campus-card").count()==2
            campus.get_by_label("탐색 학교").select_option("전북대학교")
            assert campus.get_by_text("교내공지 · 자동 접근 제한",exact=True).is_visible()
            campus.get_by_label("탐색 학과").select_option("경영학과")
            assert campus.locator(".campus-card").count()==1
            campus.get_by_text("내 학과·학교 공지 주소 직접 등록",exact=True).click()
            campus.get_by_label("출처 이름",exact=True).fill("직접 등록 학과")
            campus.get_by_label("공식 공지 URL",exact=True).fill("https://example.com/notice")
            campus.get_by_role("button",name="직접 확인 주소 등록").click()
            assert campus.get_by_text("대학교 공식 HTTPS(.ac.kr) 주소와 이름을 입력해 주세요.",exact=True).is_visible()
            campus.get_by_label("공식 공지 URL",exact=True).fill("https://ee.jbnu.ac.kr/ee/3483/subview.do")
            campus.get_by_role("button",name="직접 확인 주소 등록").click()
            assert campus.get_by_text("사용자 등록 · 직접 확인 전용",exact=True).is_visible()
            campus.get_by_role("button",name="최신 결과 새로고침").click()
            campus.get_by_text("타 학과 현장실습 모집",exact=True).wait_for()
            campus.locator(".campus-card").get_by_role("button",name="내 지원에 추가").click()
            campus.locator(".application-drawer").wait_for()
            assert campus.locator(".application-drawer").get_by_label("지원명",exact=True).input_value()=="타 학과 현장실습 모집"
            campus.locator(".application-drawer").get_by_role("button",name="닫기",exact=True).click()
            assert campus.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            campus.reload()
            campus.locator("nav").get_by_role("button",name="교내·학과 공지",exact=True).click()
            campus.get_by_text("학과 연수 모집",exact=True).wait_for()
            assert campus.evaluate('JSON.parse(localStorage.getItem("jiwon.workspace.v1")).campusLinks.length')==1
            campus.close()
            print("PASS campus scope, other-school browse, restricted source labels, safe direct registration, refresh, save, mobile")
            browser.close()
    finally:
        proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":run()
