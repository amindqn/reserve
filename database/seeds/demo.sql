BEGIN;
INSERT OR IGNORE INTO services VALUES(1,'Initial consultation',30,6500,1),(2,'Follow-up visit',45,8000,1),(3,'Extended consultation',60,11000,1);
WITH RECURSIVE days(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM days WHERE n<13)
INSERT OR IGNORE INTO availability SELECT date('now','+'||n||' days'),'09:00','17:00' FROM days;
INSERT INTO appointments(user_id,service,start,finish,cents,status)
SELECT u.id,service,start,finish,cents,'confirmed' FROM slots,users u WHERE u.email='demo@example.test' AND day=date('now','+1 day') AND service=1 AND start LIKE '% 10:00'
AND NOT EXISTS(SELECT 1 FROM appointments);
COMMIT;
