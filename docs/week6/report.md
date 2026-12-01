# Week 6 Report: Qeazy

## 1. Title details

| | |
| --- | --- |
| **App** | Qeazy |
| **Name** | Sam Gabriel Benedict A. Laguda|
| **Student ID** | 2024-1024 |
| **Section** | CS3A |
| **Pull request** | https://github.com/sgblaguda/CCC181/pull/8 |

## 2. Plan

I planned seven questions the app must answer and nine API endpoints before writing code, each linked to a requirement ID (FR-01 to FR-14). Full plan: [plan.md](plan.md). API reference: [../api.md](../api.md).

## 3. Queries

All queries are in `queries.py`, use `text()` with named parameters, and contain no f-strings.

### Staff dashboard: three-table join (FR-03, FR-09)

```sql
SELECT t.id,
       COALESCE(u.name, '(removed)') AS person,
       u.student_id,
       s.name                        AS service,
       t.status,
       t.created_at,
       t.created_at < now() - (
           SELECT AVG(called_at - created_at)
           FROM tickets
           WHERE called_at IS NOT NULL
       ) AS waiting_long
FROM tickets t
LEFT JOIN users u ON u.id = t.user_id
JOIN services s   ON s.id = t.service_id
WHERE t.status IN ('waiting', 'called')
  AND (CAST(:service_id AS integer) IS NULL OR t.service_id = :service_id)
ORDER BY t.status <> 'called', t.created_at, t.id
```

The page now makes one query for the queue instead of one per ticket. `LEFT JOIN users` keeps tickets whose student was removed. The `waiting_long` column is a scalar **subquery** (the average wait) that flags tickets older than average.

![Staff dashboard](screenshots/dashboard.png)

### Position in line: window function (FR-02)

```sql
WITH line AS (
    SELECT id,
           ROW_NUMBER() OVER (PARTITION BY service_id ORDER BY created_at, id) AS position,
           COUNT(*)     OVER (PARTITION BY service_id)                         AS in_line
    FROM tickets
    WHERE status = 'waiting'
)
SELECT position, in_line FROM line WHERE id = :ticket_id
```


![My place, 2 of 2](screenshots/position-2of2.png)

### Daily summary: GROUP BY, FILTER and a CTE (FR-06)

```sql
WITH daily AS (
    SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           COUNT(*)                                     AS joined,
           COUNT(*) FILTER (WHERE status = 'served')    AS served,
           COUNT(*) FILTER (WHERE status = 'no-show')   AS no_show,
           COUNT(*) FILTER (WHERE status = 'left')      AS left_queue,
           AVG(called_at - created_at)                  AS avg_wait
    FROM tickets
    GROUP BY 1
)
SELECT day, joined, served, no_show, left_queue, avg_wait,
       ROUND(100.0 * served / joined, 1) AS served_pct
FROM daily
ORDER BY day DESC
LIMIT 7
```

### Today by concern: LEFT JOIN (FR-10)

```sql
SELECT s.name,
       COUNT(t.id) AS tickets,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM services s
LEFT JOIN tickets t
       ON t.service_id = s.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
          = (now() AT TIME ZONE 'Asia/Manila')::date
GROUP BY s.name
ORDER BY tickets DESC, s.name
```

The date condition is in `ON`, not `WHERE`, so a concern with no tickets today is still listed.

### Rina's report: no-show rate by concern (HAVING)

```sql
SELECT s.name,
       COUNT(*)                                     AS closed,
       COUNT(*) FILTER (WHERE t.status = 'no-show') AS no_show,
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.status = 'no-show') / COUNT(*), 1) AS no_show_pct
FROM tickets t
JOIN services s ON s.id = t.service_id
WHERE t.status IN ('served', 'no-show')
GROUP BY s.name
HAVING COUNT(*) >= 2
ORDER BY no_show_pct DESC, s.name
```

This serves Rina's frustration that students leave and do not come back when called, and it shows which concerns lose the most counter time.

![Reports page](screenshots/reports.png)

## 4. Correctness

I created five tickets today (two served, one left, two still waiting), worked out the numbers on paper, then compared them with the Reports page.

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary, today | joined 5, served 2, no-show 0, left 1, 40.0% | joined 5, served 2, no-show 0, left 1 40.0%| Yes |
| Today by concern | Late enrollment 2, Crediting 2, Change of subjects 1, Record correction 0 |Crediting 2, Late enrollment 2, Change of subjects 1| Yes|

## 5. Concurrency

Two psql terminals, same query. With `FOR UPDATE`, the second terminal hanged until the first committed. With `FOR UPDATE SKIP LOCKED`, the second terminal did not wait and returned ticket #21 while the first held #24.

![Two-terminal test](screenshots/terminal_test.png)

`call_next` uses `with_for_update(skip_locked=True)`, and the API's call-next endpoint reuses it.

**A race in Qeazy:** the same student joining twice at the same moment. Both requests can see "no user yet" and both try to insert. The `UNIQUE` constraint on `users.student_id` makes the database reject the second one; the app catches the `IntegrityError`, rolls back and answers 409. Details: [concurrency.md](concurrency.md).

## 6. Performance

Data: 200,000 generated tickets over 90 days, about 2% waiting.
Query: the waiting line for one concern.

| | Plan | Execution time |
| --- | --- | --- |
| Before | Parallel Seq Scan on tickets | 30.769 ms |
| After | Bitmap Index Scan on ix_tickets_waiting) | 1.857 ms |

The partial, composite index holds only waiting tickets, ordered by concern and arrival time, so PostgreSQL reads just the rows it needs. The cost is extra disk space and slightly slower writes, so I only indexed queries the app runs. The indexes are in a reviewed migration. Full output: [performance.md](performance.md).

## 7. API

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /api/v1/services` | List active concerns | 200 | |
| `POST /api/v1/services` | Add a concern | 201 | 400, 409, 422 |
| `PATCH /api/v1/services/{id}` | Rename or switch a concern on/off | 200 | 400, 404, 409, 422 |
| `GET /api/v1/tickets` | List tickets, filtered and paged | 200 | 400 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 409, 422 |
| `GET /api/v1/tickets/{id}?student_id=` | One ticket with position and estimate | 200 | 400, 404 |
| `PATCH /api/v1/tickets/{id}` | Change status | 200 | 404, 409, 422 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 |
| `POST /api/v1/services/{id}/call-next` | Call the oldest waiting ticket | 200 | 404, 409 |

![Success response](screenshots/api_success.png)
![Error response](screenshots/api_error.png)

## 8. Tests

The exported Postman collection ([Qeazy.postman_collection.json](qeazy.postman_collection.json)) has 24 requests, a success and a failure for every endpoint, and every test passes in the Collection Runner.

![Collection Runner results](screenshots/runner.png)

## 9. Reflection

**Hardest part:** The hardest part would be the implementation of the API onto the program. This is my first time actually applying an API to optimize the functions of the app instead of relying on helper functions.

## 10. Declaration

**Claude** was used to explain API concepts, draft code that I adapted and tested, and draft documentation that I edited."