import json, os, socket, subprocess, tempfile, time, unittest
from urllib.request import urlopen, Request
from urllib.error import HTTPError

class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        cls.url = f'http://127.0.0.1:{port}'
        cls.env = dict(os.environ, PORT=str(port), DATABASE=cls.tmp.name+'/test.db')
        subprocess.run(["./build/server"],env=dict(cls.env,INIT_ONLY="1",DEMO="1"),check=True)
        cls.proc = subprocess.Popen(['./build/server'], env=cls.env)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.addClassCleanup(cls.stop)
        for _ in range(100):
            try:
                urlopen(cls.url+'/api/v1/health', timeout=1).close()
                return
            except OSError:
                time.sleep(.04)
        raise RuntimeError('server unavailable')

    @classmethod
    def stop(cls):
        cls.proc.terminate()
        try:
            assert cls.proc.wait(timeout=5) == 0
        finally:
            if cls.proc.poll() is None: cls.proc.kill()

    def test_health(self):
        with urlopen(self.url+'/api/v1/health') as response:
            self.assertTrue(json.load(response)['data']['ok'])

    def test_database(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.env["DATABASE"])) as db:
            self.assertGreaterEqual(db.execute('pragma user_version').fetchone()[0], 1)
            self.assertEqual(db.execute('pragma foreign_key_check').fetchall(), [])

    def api(self, path, body=None, cookie='', status=200, method=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.url+'/api/v1/'+path, data, {'Content-Type':'application/json','Cookie':cookie, **(headers or {})}, method=method)
        try:
            response = urlopen(req, timeout=12)
        except HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            self.assertEqual(response.status, status, raw[:200])
            return json.loads(raw), response.headers.get('Set-Cookie','').split(';')[0]

    def account(self, name):
        return self.api('auth/register',dict(email=name+'@example.test',password='Test-password-42'),status=201)[1]

    def test_auth(self):
        token = self.account('member')
        self.assertTrue(token.startswith('reserve_sid='))
        self.api('auth/me',cookie='sid='+token.split('=',1)[1],status=401)
        self.api('auth/me',cookie='sid=unrelated; '+token)
        self.api('auth/me',status=401)
        self.api('auth/login',dict(email='member@example.test',password='bad-password'),status=401)
        self.assertEqual(self.api('auth/me',cookie=token)[0]['data']['role'],'customer')
        self.api('auth/logout',{},token,headers={'Origin':'https://other.invalid'},status=403)
        _, cleared = self.api('auth/logout',{},token)
        self.assertEqual(cleared, 'reserve_sid=')
        self.api('auth/me',cookie=token,status=401)

    def login(self,email='admin@example.test'):
        return self.api('auth/login',dict(email=email,password='Demo-pass-42'))[1]

    def test_schedule(self):
        from concurrent.futures import ThreadPoolExecutor
        from datetime import date, timedelta
        day = str(date.today()+timedelta(days=3))
        admin, user = self.login(), self.login('demo@example.test')
        svc = dict(name='Review',minutes=45,cents=5500)
        self.api('services',svc,user,403)
        self.api('services',dict(svc,minutes=-1),admin,400)
        service = self.api('services',svc,admin,201)[0]['data']['id']
        self.api('availability',dict(day=day,start='09:00',end='11:00'),admin)
        path = f'slots?day={day}&service={service}'
        slots = self.api(path,cookie=user)[0]['data']
        self.assertEqual(len(slots),6)
        body = dict(service=service,start=slots[0]['start'])
        for start in ['2001-01-01 09:00',day+' 10:30',day+' 09:01','invalid']:
            self.api('appointments',dict(body,start=start),user,409)
        def book(_):
            try:
                return self.api('appointments',body,user,201)[0]['data']['id']
            except AssertionError as err:
                if '409 != 201' not in str(err): raise
        with ThreadPoolExecutor(5) as pool:
            ids = list(filter(None,pool.map(book,range(5))))
        self.assertEqual(len(ids),1)
        self.api('appointments',dict(body,start=slots[1]['start']),user,409)
        self.assertEqual(len(self.api(path,cookie=user)[0]['data']),3)
        cancel = dict(id=ids[0],status='cancelled')
        self.api('appointments/status',cancel,self.account('stranger'),409)
        self.api('appointments/status',dict(cancel,status='completed'),user,403)
        self.api('appointments/status',cancel,user)
        self.assertEqual(len(self.api(path,cookie=user)[0]['data']),6)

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

    def test_customer_booking_requires_approval(self):
        from datetime import datetime, timedelta, timezone
        day = (datetime.now(timezone.utc)+timedelta(days=5)).date().isoformat()
        customer, admin = self.login('demo@example.test'), self.login()
        booking = dict(service=1, start=day+' 10:00', status='confirmed')
        created = self.api('appointments',booking,customer,201)[0]['data']
        self.assertEqual(created.get('status'),'pending')
        pending = self.api('appointments?status=pending',cookie=admin)[0]['data']
        self.assertIn(created['id'],[item['id'] for item in pending])
        self.api('appointments',booking,admin,409)
        path = 'appointments/status'
        approval = dict(id=created['id'],status='confirmed')
        self.api(path,approval,customer,403)
        self.api(path,dict(approval,status='completed'),admin,409)
        self.api(path,approval,admin)
        self.api(path,approval,admin,409)
        history = self.api('appointments?status=confirmed',cookie=customer)[0]['data']
        self.assertIn(created['id'],[item['id'] for item in history])
        self.api(path,dict(approval,status='cancelled'),customer)
        direct = self.api('appointments',booking,admin,201)[0]['data']
        self.assertEqual(direct['status'],'confirmed')
