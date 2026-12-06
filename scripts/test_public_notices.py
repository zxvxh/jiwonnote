import unittest
from collect_public_notices import extract_schedule, parse_body, valid_url

class Tests(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(extract_schedule("서류 합격 발표: 2027-01-15 14:00\n최종 발표: 개별 통보"),["서류 합격 발표: 2027-01-15 14:00","최종 발표: 개별 통보"])
    def test_identity(self):
        row={"org":"가상 회사","title":"인버터 개발 인턴"}
        self.assertEqual(parse_body(row,"<h1>가상 회사 인버터 개발 인턴</h1><p>서류 합격 발표: 2027-01-15</p>"),["서류 합격 발표: 2027-01-15"])
        with self.assertRaises(ValueError):
            parse_body(row,"<h1>다른 회사 인버터 개발 인턴</h1><p>서류 합격 발표: 2027-01-15</p>")
    def test_allowlist(self):
        self.assertTrue(valid_url("https://careers.lg.com/apply/detail?id=1002461"))
        self.assertFalse(valid_url("https://careers.lg.com.evil.example/"))
        self.assertFalse(valid_url("https://user@careers.lg.com/"))
        self.assertFalse(valid_url("http://127.0.0.1/"))
if __name__=="__main__":
    unittest.main()
