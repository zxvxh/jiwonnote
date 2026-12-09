"""No live credentials or external network required."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
try:
    from fastapi.testclient import TestClient
    from cryptography.fernet import Fernet
    import server
except ImportError:
    server=None

@unittest.skipIf(server is None,'Install requirements.txt for agent tests')
class MultiUser(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        key=Fernet.generate_key()
        self.addCleanup(patch.stopall)
        patch.object(server,'DB',Path(self.tmp.name)/'test.db').start()
        patch.dict(os.environ,{'APP_SECRET_KEY':key.decode()}).start()
        server.init()
        self.client=TestClient(server.app)
        self.addCleanup(self.client.close)
        self.a={'Authorization':'Bearer '+'a'*64}
        self.b={'Authorization':'Bearer '+'b'*64}
    def post(self,h,org='기관'):
        return self.client.post('/api/applications',headers=h,json={'expected_revision':0,'application':{'id':'same','org':org,'title':'공고'}})
    def test_scope_crud(self):
        self.assertEqual(self.client.get('/api/applications').status_code,401)
        self.assertEqual(self.post(self.a).status_code,200)
        self.assertEqual(self.client.get('/api/applications/same',headers=self.b).status_code,404)
        self.assertEqual(self.client.delete('/api/applications/same',headers={**self.b,'If-Match':'1'}).status_code,409)
        self.assertEqual(self.post(self.b,'다른 기관').status_code,200)
        for h,org in [(self.a,'기관'),(self.b,'다른 기관')]:
            data=self.client.get('/api/applications',headers=h).json()['applications']
            self.assertEqual(len(data),1)
            self.assertEqual(data[0]['org'],org)
            self.assertNotIn('user_token',data[0])
        self.assertEqual(self.client.delete('/api/applications/same',headers={**self.a,'If-Match':'1'}).status_code,200)
        self.assertEqual(self.client.get('/api/applications/same',headers=self.b).status_code,200)
    def test_connections_and_candidate_scope(self):
        fake=MagicMock()
        fake.__enter__.return_value.select.return_value=('OK',[])
        with patch.object(server.imaplib,'IMAP4_SSL',return_value=fake):
            for h,address in [(self.a,'a@naver.com'),(self.b,'b@gmail.com')]:
                res=self.client.post('/api/mail-connection',headers=h,json={'provider':'auto','address':address,'password':'fake-password','consent':True})
                self.assertEqual(res.status_code,200,res.text)
        ua=server.user(self.a['Authorization']); ub=server.user(self.b['Authorization'])
        with server.db() as c:
            rows=c.execute('SELECT * FROM mail_connections').fetchall()
            self.assertEqual(len(rows),2)
            self.assertTrue(all(b'fake-password' not in r['encrypted_password'] for r in rows))
            self.assertTrue(all(server.cipher().decrypt(r['encrypted_password'])==b'fake-password' for r in rows))
        for uid in [ua,ub]:
            with server.db() as c:
                outcome=server.process_mail(c,uid,'same-message',server.MailResult(org='기관',title='공고',detected_status='서류 합격',evidence_quote='서류 합격'), '서류 합격')
                self.assertEqual(outcome,'candidate')
        with server.db() as c:
            self.assertEqual(server.process_mail(c,ua,'same-message',server.MailResult(),'서류 합격'),'duplicate')
        self.client.delete('/api/mail-candidates/same-message',headers=self.a)
        self.assertEqual(len(self.client.get('/api/sync-mail',headers=self.b).json()['candidates']),1)
        self.client.delete('/api/mail-connection',headers=self.a)
        self.assertFalse(self.client.get('/api/mail-connection',headers=self.a).json()['connected'])
        b=self.client.get('/api/mail-connection',headers=self.b).json()
        self.assertEqual(b['connection']['address'],'b@gmail.com')
        self.assertNotIn('password',str(b))
    def test_validation_and_ai_without_mail(self):
        res=self.client.post('/api/mail-connection',headers=self.a,json={'provider':'auto','address':'a@invalid.test','password':'do-not-echo','consent':False})
        self.assertEqual(res.status_code,422)
        self.assertNotIn('do-not-echo',res.text)
        with patch.object(server,'analyze_text',return_value=server.Notice(org='기관',title='공고')):
            self.assertEqual(self.client.post('/api/analyze-text',headers=self.a,json={'text':'가상의 공개 공고 본문입니다. 모집 정보를 확인합니다.'}).status_code,200)
        with patch.object(server.imaplib,'IMAP4_SSL') as imap:
            res=self.client.post('/api/mail-connection',headers=self.a,json={'provider':'auto','address':'a@invalid.test','password':'test','consent':True})
            self.assertEqual(res.status_code,422)
            imap.assert_not_called()
