BEGIN IMMEDIATE;
-- Rebuild the status constraint without changing existing bookings.
DROP VIEW slots;
CREATE TABLE appointments_new(
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users,
 service INTEGER NOT NULL REFERENCES services,
 start TEXT NOT NULL,
 finish TEXT NOT NULL CHECK(finish>start),
 cents INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','confirmed','completed','cancelled'))
);
INSERT INTO appointments_new(id,user_id,service,start,finish,cents,status)
 SELECT id,user_id,service,start,finish,cents,status FROM appointments;
DROP TABLE appointments;
ALTER TABLE appointments_new RENAME TO appointments;
CREATE INDEX timeline ON appointments(start,finish) WHERE status!='cancelled';
CREATE INDEX history ON appointments(user_id,start);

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
PRAGMA user_version=3;
COMMIT;
