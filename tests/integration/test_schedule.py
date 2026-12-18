from urllib.request import Request, urlopen

from server_case import ServerCase


class ScheduleTests(ServerCase):
    def test_mobile_entry_and_escaping(self):
        token = self.login()
        with urlopen(Request(self.url+'/?q=%3Cscript%3E',headers={'Cookie':token})) as page:
            html = page.read().decode()
            self.assertIn('viewport',html)
            self.assertNotIn('<script>',html)
            self.assertIn('&lt;script&gt;',html)

    def test_completion_requires_end_time(self):
        import sqlite3
        from contextlib import closing
        token = self.login()
        path = 'appointments/status'
        action = dict(id=1, status='completed')
        with closing(sqlite3.connect(self.env['DATABASE'])) as db:
            finish = db.execute('SELECT finish FROM appointments WHERE id=1').fetchone()[0]
            early = self.api(path,action,token,409)[0]
            self.assertIn(finish+' UTC',early['error']['message'])
            self.assertEqual(db.execute('SELECT status FROM appointments WHERE id=1').fetchone()[0],'confirmed')
            db.execute("""UPDATE appointments SET start='2001-01-01 09:00',
                          finish='2001-01-01 09:30' WHERE id=1""")
            db.commit()
        with urlopen(Request(self.url+'/',headers={'Cookie':token})) as page:
            self.assertIn('>Complete</button>',page.read().decode())
        self.api(path,action,token)
        self.api(path,action,token,409)
        self.assertEqual(self.api('appointments?status=completed',cookie=token)[0]['data'][0]['id'],1)
