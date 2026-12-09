import json
import unittest
from pathlib import Path
from scripts.collect_campus import Board, detail_url, scope_from_body, REGISTRY

class CampusTests(unittest.TestCase):
    def setUp(self):
        self.sources=json.loads(REGISTRY.read_text())["sources"]
        self.source=next(s for s in self.sources if s["id"]=="jbnu-ee")
    def test_registry(self):
        self.assertEqual(len({s["id"] for s in self.sources}),len(self.sources))
        self.assertGreaterEqual(len({s["school"] for s in self.sources}),9)
        self.assertTrue(all(s["url"].startswith("https://") and ".ac.kr/" in s["url"] for s in self.sources))
    def test_only_registered_detail_route(self):
        self.assertEqual(detail_url(self.source,"/bbs/ee/123/456/artclView.do"),"https://ee.jbnu.ac.kr/bbs/ee/123/456/artclView.do")
        for bad in ["https://example.com/bbs/ee/123/456/artclView.do","http://ee.jbnu.ac.kr/bbs/ee/123/456/artclView.do","/bbs/other/123/456/artclView.do","/bbs/ee/123/456/artclView.do?token=secret","/bbs/ee/123/456/download.do"]:
            self.assertIsNone(detail_url(self.source,bad),bad)
    def test_board_no_admin_noise(self):
        p=Board(self.source)
        p.feed('<a href="/bbs/ee/123/456/artclView.do">학생 교육 프로그램 모집</a><a href="/bbs/ee/123/457/artclView.do">기말고사 시험 유의 안내</a><a href="/bbs/ee/123/458/artclView.do">장학생 선발 결과</a>')
        self.assertEqual(list(p.rows.values()),["학생 교육 프로그램 모집"])
    def test_explicit_scope_only(self):
        self.assertEqual(scope_from_body(self.source,["모집대상: 전국 대학생"])[0],"public")
        self.assertEqual(scope_from_body(self.source,["지원 자격: 전북대학교 재학생"])[0],"school")
        self.assertEqual(scope_from_body(self.source,["신청대상: 전북대학교 전기공학과 재학생"])[0],"department")
        for lines in [["전북대학교 재학생 모집"],["신청대상: 전북대학교 재학생 중 3학년"],["지원 대상: 전북대학교 재학생","지원 대상: 다른 대학 학생"],["모집대상: 전국 대학생 (4학년 제외)"],["모집대상: 학부 재학생"]]:
            self.assertEqual(scope_from_body(self.source,lines)[0],"unknown")
if __name__=="__main__":unittest.main()
