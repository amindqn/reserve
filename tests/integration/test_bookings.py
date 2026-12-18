from server_case import ServerCase


class BookingTests(ServerCase):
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
