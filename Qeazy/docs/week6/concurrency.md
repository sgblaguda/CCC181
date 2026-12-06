# Concurrency

## Two-terminal test

**Test 1: `FOR UPDATE`**

Terminal 1 ran `BEGIN; SELECT ... FOR UPDATE;` and returned ticket 21.
Terminal 2 ran the same query and returned ticket 21 until terminal 1 committed.

```
# Terminal 1
qeazy=*# SELECT id FROM tickets WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE;
 id 
----
 21
(1 row)

# Terminal 2 (only returned after executing COMMIT; in terminal 1)
qeazy=*# SELECT id FROM tickets WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE;
 id 
----
 21
(1 row)
```

**Test 2: `FOR UPDATE SKIP LOCKED`**

Terminal 1 returned ticket 24. Terminal 2 did not wait and returned ticket 21.

```
# Terminal 1
qeazy=# SELECT id FROM tickets WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED;
 id 
----
 24
(1 row)
  
# Terminal 2
qeazy=*# SELECT id FROM tickets WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED;
 id 
----
 21
(1 row)
```

**Why this matters for Call next:** two staff pressing Call Next at once each get a different student, and nobody is called twice.

Screenshot: ![Terminal test](screenshots/terminal_test.png)

## A race in Qeazy: the same student joining twice at once

In `/join`, the app looks up the `User` by `student_id` and, if none exists, creates one. If the same student taps Join twice at the same moment (or two requests arrive together), both requests can see "no user yet" and both try to insert one.

**What protects it:** the `UNIQUE` constraint on `users.student_id`. The database rejects the second insert with an `IntegrityError`, which `join()` catches, rolls back, and answers with a 409 and a friendly message. Ticket numbers (NFR-06) are protected by the primary key sequence, which never hands out the same id twice.

**Row lock vs UNIQUE:** Call next uses a row lock, because the conflict is over an existing row. Join uses a UNIQUE constraint, because the conflict is over a row that doesn't exist yet, and there is nothing to lock.