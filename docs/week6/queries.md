# Week 6 Queries

SELECT queries before: 7

SELECT queries after: 4

With the query ` SELECT count(*) FROM tickets WHERE status IN ('waiting', 'called'); ` it outputs 4.

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary, today | joined 5, served 2, no-show 0, left 1, 40.0% |	joined 5, served 2, no-show	0, left 1	40.0% | Yes |
| Today by service | Late enrollment 2, Crediting 2, Change of subjects 1, Record correction 0 | Crediting 2, Late enrollment 2, Change of subjects 1 | Yes |

-------------

# Queries

```
DAILY_SUMMARY = text("""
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
""")
```

```
SERVICES_TODAY = text("""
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
""")
```

```
NO_SHOW_RATE = text("""
    SELECT s.name,
           COUNT(*)                                   AS closed,
           COUNT(*) FILTER (WHERE t.status = 'no-show') AS no_show,
           ROUND(100.0 * COUNT(*) FILTER (WHERE t.status = 'no-show') / COUNT(*), 1) AS no_show_pct
    FROM tickets t
    JOIN services s ON s.id = t.service_id
    WHERE t.status IN ('served', 'no-show')
    GROUP BY s.name
    HAVING COUNT(*) >= 2
    ORDER BY no_show_pct DESC, s.name
""")
```
