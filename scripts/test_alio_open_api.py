import datetime as dt
import unittest
from scripts.alio_open_api import normalize,collect
from unittest.mock import patch

class AlioTests(unittest.TestCase):
    def test_open(self):
        row={"ongoingYn":"Y","recrutPblntSn":123,"instNm":"가상 기관","recrutPbancTtl":"홍보 인턴 모집","pbancEndYmd":"20261221","hireTypeNmLst":"청년인턴","ncsCdNmLst":"홍보,디자인"}
        out=normalize(row,dt.date(2026,12,7))
        self.assertEqual(out["url"],"https://job.alio.go.kr/recruitview.do?idx=123")
        self.assertEqual(out["kind"],"인턴")
        self.assertEqual(out["tags"],["홍보","디자인"])
        self.assertIsNone(normalize({**row,"ongoingYn":"N"},dt.date(2026,12,7)))
        self.assertIsNone(normalize(row,dt.date(2026,12,22)))
    def test_no_key(self):
        with patch.dict("os.environ",{"ALIO_SERVICE_KEY":""}):
            self.assertEqual(collect(),([],"key_not_configured"))
