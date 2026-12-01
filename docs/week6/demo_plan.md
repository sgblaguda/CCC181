# Demo plan: initial presentation (Wednesday, December 2, 2026)

| Time | Part | What I will show |
| --- | --- | --- |
| 1 min | **Problem** | The registrar office: concerns like late enrollment and change of subjects can only be settled at the counter, so students stand in line for hours and risk being sent back at the end. Personas Loi (waiting) and Rina (staff). My MVP: join, see my place, leave, call and serve, and manage concerns. |
| 2 min | **User flow** | On a phone-width window: join the queue (3 taps, no account) → My place shows "number 3 of 3" and the estimate → on the staff dashboard, Call next for that concern, then Serve → the phone updates within 10 seconds to "number 2 of 2" (or "Called"). Show one validation error on the join form. |
| 1 min | **Data** | ERD (users, services, tickets), a ticket row in psql, and the Reports page: last 7 days, today by concern (including a concern with 0 tickets), and no-show rate. |
| 2 min | **API** | Run the Postman collection (24 requests, all tests pass). Then send one request that must fail: `PATCH /tickets/{id}` with `{"status": "waiting"}` on a called ticket → **409**. |
| 1 min | **Code** | `call_next` in `queries.py`: `FOR UPDATE SKIP LOCKED`, explained in my own words. |

## Failure plan

- Before my turn: `docker compose up -d`, check `docker compose ps` shows healthy, run `flask --app app db upgrade` and `flask --app app seed`, start Flask, and open `/staff`, `/join` and Postman.
- Create 3 waiting tickets in advance for one concern so the position demo works at once.
- Screenshots ready in `docs/week6/screenshots/` of: My place (3 of 3 and 2 of 2), the Reports page, the Collection Runner with all tests passing, and a 409 response.
- If the network or Docker fails: show screenshots and walk through the code.

## Questions I expect, and my answers

**Why these tables and keys? What happens on delete?**
Three tables: `users` (the student, with a unique `student_id`), `services` (the type of concern, with `avg_minutes`) and `tickets` (the join between them plus status and times). `tickets.service_id` is `ON DELETE RESTRICT`: a concern with tickets cannot be deleted, so staff switch it off with `active` instead. `tickets.user_id` is `ON DELETE SET NULL`: deleting a student keeps the ticket for the report counts but removes who it belonged to, which is what FR-16 needs (personal details removed after 30 days, counts kept).

**Walk me through this join. Where is your index used?**
The staff dashboard joins `tickets` to `services` and to `users`. I use `LEFT JOIN users` because `user_id` can be NULL after a delete, and an inner join would hide those tickets. It replaced the N+1 pattern: before, there were ___ SELECTs per page load, after, there are ___. The partial index `ix_tickets_waiting` on `(service_id, created_at) WHERE status = 'waiting'` is used by the waiting-line and position queries. In `EXPLAIN ANALYZE` the time went from ___ ms (Seq Scan) to ___ ms (index scan).

**What if two users do this at the same moment?**
For Call next, `FOR UPDATE SKIP LOCKED` makes the second staff member skip the row the first one has locked and get the next ticket. For joining, `UNIQUE (student_id)` stops a duplicate student: the second insert fails, the app catches the `IntegrityError` and answers 409.

**Why this status code? Why PATCH and not PUT?**
201 on create with a `Location` header, 204 for delete with no body, 404 for a missing ticket, 409 when the request is valid but contradicts the ticket's current state (serving a ticket that already left), 422 when the JSON is readable but the values are wrong, and 400 when the body is not JSON at all. PATCH changes only one field (the status), while PUT would replace the whole ticket.

**What stops bad data if someone skips your form?**
The same rules run on the server for both the web form and the API: name length, student ID format, valid email, an active concern, and the allowed status changes in the `NEXT` map. The database backs this up with a CHECK constraint on `status`, a UNIQUE `student_id` and the foreign keys. The API never returns a 500 for bad input.

**Show the issue, branch and pull request for this feature.**
Issue #___ "Week 6: queries, reports and REST API", branch `feature/week6-api`, PR #___ merged into `main`, tagged `week6`.

**Why is there no login on the API?**
Staff login and roles are planned for Week 11 (NFR-03). Until then the staff pages and write endpoints are open, and only valid requests are accepted.