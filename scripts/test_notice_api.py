import unittest
from unittest.mock import patch
from scripts.notice_api import canonical, parse_page, analyze, public_dns

class NoticeTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(canonical("https://job.alio.go.kr/recruitview.do?idx=307833&utm_source=test"),"https://job.alio.go.kr/recruitview.do?idx=307833")
        self.assertTrue(canonical("https://www.jbnu.ac.kr/web/Board/216397/detailView.do?menu=2377"))
        for url in ("http://127.0.0.1","https://localhost/","https://job.alio.go.kr.evil.test/recruitview.do?idx=1","https://user@job.alio.go.kr/recruitview.do?idx=1","https://job.alio.go.kr/recruitview.do?idx=1&next=http://127.0.0.1","https://job.alio.go.kr/recruitview.do?idx=1&idx=2","https://job.alio.go.kr/login"):
            with self.subTest(url=url),self.assertRaises(ValueError):canonical(url)
    def test_structured_job(self):
        url="https://linkareer.com/activity/123"
        html='<script type="application/ld+json">{"@type":"JobPosting","title":"인버터 개발 인턴","hiringOrganization":{"name":"가상 기업"},"validThrough":"2027-01-15T08:00:00Z"}</script><p>서류 합격 발표: 2027-01-20</p><p>최종 발표: 개별 통보</p>'
        result=parse_page(url,html)
        self.assertEqual((result["org"],result["due"],result["dueTime"]),("가상 기업","2027-01-15","17:00"))
        self.assertEqual(len(result["schedule"]),2)
    def test_unknown(self):
        url="https://www.jbnu.ac.kr/web/Board/123/detailView.do"
        result=parse_page(url,"<h2>학생 멘토 모집</h2><p>최종 발표: 추후 공지</p>")
        self.assertNotIn("due",result)
        self.assertEqual(result["schedule"],["최종 발표: 추후 공지"])
    def test_alio_range(self):
        html="<h2>가상 공단</h2><p>사무원 채용 공고</p><table><tr><th>채용기간</th><td>26.12.04 ~ 26.12.11</td></tr></table>"
        result=parse_page("https://job.alio.go.kr/recruitview.do?idx=1",html)
        self.assertEqual(result["due"],"2026-12-11")
    def test_no_identity(self):
        with self.assertRaises(ValueError):parse_page("https://linkareer.com/activity/1","<h1>로그인</h1>")
    def test_private_dns(self):
        with patch("scripts.notice_api.socket.getaddrinfo",return_value=[(0,0,0,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):public_dns("job.alio.go.kr")
    def test_robots_denied(self):
        with patch("scripts.notice_api.public_dns"),patch("scripts.notice_api.collector.allowed",return_value=False),patch("scripts.notice_api.collector.get") as get:
            with self.assertRaises(ValueError):analyze("https://careers.lg.com/apply/detail?id=98765")
            get.assert_not_called()
if __name__=="__main__":unittest.main()
