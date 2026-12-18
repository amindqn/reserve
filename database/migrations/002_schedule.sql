BEGIN IMMEDIATE;
CREATE TABLE services(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 70),
 minutes INTEGER NOT NULL CHECK(typeof(minutes)='integer' AND minutes BETWEEN 15 AND 480 AND minutes%15=0),
 cents INTEGER NOT NULL CHECK(typeof(cents)='integer' AND cents BETWEEN 0 AND 10000000),active INTEGER DEFAULT 1);
CREATE TABLE availability(day TEXT PRIMARY KEY NOT NULL CHECK(day IS date(day,'+0 days') AND day>='2000-01-01'),
 start TEXT NOT NULL CHECK(start IS strftime('%H:%M',start) AND start<'24:00'),
 end TEXT NOT NULL CHECK(end IS strftime('%H:%M',end) AND end<'24:00' AND end>start));
CREATE TABLE appointments(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users,
 service INTEGER NOT NULL REFERENCES services,start TEXT NOT NULL,finish TEXT NOT NULL CHECK(finish>start),
 cents INTEGER NOT NULL,status TEXT DEFAULT 'confirmed' CHECK(status IN ('confirmed','completed','cancelled')));
CREATE INDEX timeline ON appointments(start,finish) WHERE status!='cancelled';
CREATE INDEX history ON appointments(user_id,start);
CREATE TABLE offsets(n INTEGER PRIMARY KEY);
WITH RECURSIVE seq(x) AS (VALUES(0) UNION ALL SELECT x+15 FROM seq WHERE x<1425)
INSERT INTO offsets SELECT x FROM seq;
CREATE VIEW slots AS
 SELECT a.day,s.id service,strftime('%Y-%m-%d %H:%M',a.day||' '||a.start,'+'||n||' minutes') start,
 strftime('%Y-%m-%d %H:%M',a.day||' '||a.start,'+'||(n+s.minutes)||' minutes') finish,s.cents
 FROM availability a CROSS JOIN services s CROSS JOIN offsets
 WHERE s.active=1 AND n+s.minutes <= (unixepoch(a.day||' '||a.end)-unixepoch(a.day||' '||a.start))/60
 AND unixepoch(a.day||' '||a.start)+n*60>unixepoch()
 AND NOT EXISTS(SELECT 1 FROM appointments p WHERE p.status!='cancelled'
 AND p.start<strftime('%Y-%m-%d %H:%M',a.day||' '||a.start,'+'||(n+s.minutes)||' minutes')
 AND p.finish>strftime('%Y-%m-%d %H:%M',a.day||' '||a.start,'+'||n||' minutes'));
CREATE TRIGGER valid_booking BEFORE INSERT ON appointments BEGIN
 SELECT RAISE(ABORT,'unavailable') WHERE NOT EXISTS(SELECT 1 FROM slots WHERE day=substr(NEW.start,1,10)
 AND service=NEW.service AND start=NEW.start AND finish=NEW.finish AND cents=NEW.cents);
END;
PRAGMA user_version=2;
COMMIT;
