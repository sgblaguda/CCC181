# Performance

Data: 200,000 generated tickets over 90 days, about 2% waiting.
Query: the waiting line for one concern.

## Before (no index)

```
QUERY PLAN                                                           
-------------------------------------------------------------------------------------------------------------------------------
 Gather Merge  (cost=4437.39..4506.16 rows=598 width=12) (actual time=27.809..30.641 rows=976 loops=1)
   Workers Planned: 1
   Workers Launched: 1
   ->  Sort  (cost=3437.38..3438.88 rows=598 width=12) (actual time=20.937..20.976 rows=488 loops=2)
         Sort Key: created_at, id
         Sort Method: quicksort  Memory: 43kB
         Worker 0:  Sort Method: quicksort  Memory: 37kB
         ->  Parallel Seq Scan on tickets  (cost=0.00..3409.80 rows=598 width=12) (actual time=0.026..20.613 rows=488 loops=2)
               Filter: ((service_id = 2) AND ((status)::text = 'waiting'::text))
               Rows Removed by Filter: 99518
 Planning Time: 0.386 ms
 Execution Time: 30.769 ms
(12 rows)
```

Plan: Parallel Seq Scan on tickets, Execution time: 30.769 ms.

## After (ix_tickets_waiting)

```
QUERY PLAN                                                              
--------------------------------------------------------------------------------------------------------------------------------------
 Sort  (cost=1587.48..1589.97 rows=996 width=12) (actual time=1.414..1.467 rows=976 loops=1)
   Sort Key: created_at, id
   Sort Method: quicksort  Memory: 55kB
   ->  Bitmap Heap Scan on tickets  (cost=28.00..1537.88 rows=996 width=12) (actual time=0.271..1.205 rows=976 loops=1)
         Recheck Cond: ((service_id = 2) AND ((status)::text = 'waiting'::text))
         Heap Blocks: exact=748
         ->  Bitmap Index Scan on ix_tickets_waiting  (cost=0.00..27.75 rows=996 width=0) (actual time=0.164..0.165 rows=976 loops=1)
               Index Cond: (service_id = 2)
 Planning Time: 1.857 ms
 Execution Time: 1.547 ms
(10 rows)
```

Plan: Bitmap Index Scan on ix_tickets_waiting, Execution time: 1.857 ms.

## Comparison

Before, PostgreSQL read all 976 rows and filtered them. After, it used a small partial index that holds only waiting tickets for each concern, so it reads only the rows it needs. The time dropped from 30.769 ms to 1.547 ms. The cost is that each index uses disk space and slows `INSERT` and `UPDATE` slightly, so I only added indexes for queries the app runs.