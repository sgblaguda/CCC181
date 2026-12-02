# Week 6 Plan: Qeazy

## 1a. Questions the app asks

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Who is waiting, with their name and type of service? | Staff (Rina) | FR-03 | JOIN of three tables |
| What number am I, out of how many, and how long will I wait? | Student (Loi) | FR-02 | Window function |
| How many joined, were served, no-show or left each day, and what was the average wait? | Staff (Rina) | FR-06 | Aggregate with FILTER, in a CTE |
| Which types of service had tickets today, including ones with none? | Staff (Rina) | FR-10 | LEFT JOIN with GROUP BY |
| Who has waited longer than average? | Staff (Rina) | FR-03 | Scalar subquery |
| Which service types have the highest no-show rate? | Staff (Rina) | FR-06 | GROUP BY with HAVING |
| Who gets the next ticket when two staff press Call next together? | Staff (Rina) | FR-03, NFR-06 | Transaction with FOR UPDATE SKIP LOCKED |

## 1b. API endpoints

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services?include_inactive=true` | List active types of service | 200 | | FR-01 |
| `POST /api/v1/services` | Add a type of service | 201 | 400, 409, 422 | FR-11 |
| `PATCH /api/v1/services/{id}` | Rename or switch a service on/off | 200 | 400, 404, 409, 422 | FR-11 |
| `GET /api/v1/tickets?status=waiting&service_id=` | List tickets, filtered and paged | 200 | 400 | FR-03, FR-09 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 422 | FR-01 |
| `GET /api/v1/tickets/{id}?student_id=` | One ticket with position and estimate, found by ticket number and student ID | 200 | 400, 404 | FR-02, FR-12 |
| `PATCH /api/v1/tickets/{id}` | Change status (call, serve, no-show, leave) | 200 | 404, 409, 422 | FR-03, FR-08 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 | FR-14 |
| `POST /api/v1/service/{id}/call-next` | Call the oldest waiting ticket for a service | 200 | 404, 409 | FR-03 |