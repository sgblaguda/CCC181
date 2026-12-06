# Qeazy API

Base URL: `http://127.0.0.1:5000/api/v1`. All bodies and responses are JSON, keys are `snake_case`, and dates are ISO 8601.

**Error format** (every error, including 404, 405 and 500):

```json
{ "title": "Invalid ticket.", "status": 422, "errors": { "student_id": "Required: 4 to 20 digits or dashes." } }
```

`errors` appears only for validation problems (422). Ticket responses never include a student's name, student ID or email.

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /services` | List active types of concern (`?include_inactive=true` for all) | 200 | | FR-01, FR-11 |
| `POST /services` | Add a type of concern | 201 | 400, 409, 422 | FR-11 |
| `PATCH /services/{id}` | Rename, change average minutes, or switch on/off | 200 | 400, 404, 409, 422 | FR-11 |
| `GET /tickets` | List tickets, filtered and paged | 200 | 400 | FR-03, FR-09 |
| `POST /tickets` | Join the queue | 201 | 400, 409, 422 | FR-01 |
| `GET /tickets/{id}?student_id=` | One ticket with position and estimate | 200 | 400, 404 | FR-02, FR-12 |
| `PATCH /tickets/{id}` | Change status | 200 | 404, 409, 422 | FR-03, FR-08 |
| `DELETE /tickets/{id}` | Remove a mistaken ticket | 204 | 404 | FR-14 |
| `POST /services/{id}/call-next` | Call the oldest waiting ticket for a concern | 200 | 404, 409 | FR-03 |

### GET /services

List active types of concern. Add `?include_inactive=true` to include switched-off ones.

**200 OK**

```json
[
    {
        "active": true,
        "avg_minutes": 10,
        "id": 2,
        "name": "Change of subjects"
    },
    {
        "active": true,
        "avg_minutes": 15,
        "id": 3,
        "name": "Crediting"
    },
    {
        "active": true,
        "avg_minutes": 15,
        "id": 1,
        "name": "Late enrollment"
    },
    {
        "active": true,
        "avg_minutes": 10,
        "id": 4,
        "name": "Record correction"
    }
]
```

**404 Not Found** (wrong URL, e.g. `/api/v1/service`)

```json
{
    "status": 404,
    "title": "Not Found"
}
```

### POST /services

Add a type of concern.

**Body**

```json
{
  "name": "Concern {{$timestamp}}",
  "avg_minutes": 12
}
```

`name` is required (up to 60 characters). `avg_minutes` is optional (whole number above 0, default 10).

**201 Created**

```json
{
    "active": true,
    "avg_minutes": 12,
    "id": 6,
    "name": "Concern 1796124714"
}
```

**422 Unprocessable**

```json
{
    "errors": {
        "avg_minutes": "Must be a whole number greater than 0.",
        "name": "Required, up to 60 characters."
    },
    "status": 422,
    "title": "Invalid concern."
}
```

A name that already exists returns **409**.

### PATCH /services/{id}

Change any of `name`, `avg_minutes`, `active`.

**Body**

```json
{
  "avg_minutes": 15,
  "active": false
}
```

**200 OK**

```json
{
    "active": false,
    "avg_minutes": 15,
    "id": 6,
    "name": "Concern 1796124714"
}
```

**422 Unprocessable**

```json
{
    "errors": {
        "avg_minutes": "Must be a whole number greater than 0."
    },
    "status": 422,
    "title": "Invalid concern."
}
```

### GET /tickets

List tickets in order of arrival.

**Query:** `status` (waiting, called, served, no-show, left; default `waiting`), `service_id`, `limit` (1 to 100, default 20), `offset` (default 0).

**200 OK**

```json
{
    "items": [
        {
            "called_at": null,
            "created_at": "2026-12-06T14:49:05.624866+00:00",
            "estimated_minutes": 0,
            "id": 1,
            "in_line": 2,
            "position": 1,
            "service": "Change of subjects",
            "service_id": 2,
            "status": "waiting"
        },
        {
            "called_at": null,
            "created_at": "2026-12-06T15:13:57.806678+00:00",
            "estimated_minutes": 10,
            "id": 2,
            "in_line": 2,
            "position": 2,
            "service": "Change of subjects",
            "service_id": 2,
            "status": "waiting"
        }
    ],
    "limit": 5,
    "offset": 0,
    "total": 2
}
```

**400 Bad Request** (`?status=nope`)

```json
{
    "status": 400,
    "title": "Unknown status 'nope'."
}
```

### POST /tickets

Join the queue. A student ID that already exists reuses that student.

**Body**

```json
{
  "name": "Test",
  "student_id": "2026-0001",
  "email": "test@g.msuiit.edu.ph",
  "service_id": {{service_id}}
}
```

`email` is optional.

**201 Created** · `Location: /api/v1/tickets/57?student_id=2026-0001`

```json
{
    "called_at": null,
    "created_at": "2026-12-01T11:34:35.882488+00:00",
    "estimated_minutes": 20,
    "id": 8,
    "in_line": 3,
    "position": 3,
    "service": "Change of subjects",
    "service_id": 2,
    "status": "waiting"
}
```

**422 Unprocessable**

```json
{
    "errors": {
        "name": "Required, up to 80 characters.",
        "service_id": "No such concern.",
        "student_id": "Required: 4 to 20 digits or dashes."
    },
    "status": 422,
    "title": "Invalid ticket."
}
```

A body that is not a JSON object returns **400**.

### GET /tickets/{id}?student_id=

One ticket. `student_id` is required and must belong to the ticket.

**200 OK**

```json
{
    "called_at": null,
    "created_at": "2026-12-01T11:34:35.882488+00:00",
    "estimated_minutes": 20,
    "id": 8,
    "in_line": 3,
    "position": 3,
    "service": "Change of subjects",
    "service_id": 2,
    "status": "waiting"
}
```

**404 Not Found** (no such ticket, or the student ID does not match)

```json
{
    "status": 404,
    "title": "Not Found"
}
```

A missing `student_id` returns **400**.

### PATCH /tickets/{id}

Change status. Allowed changes: waiting → called or left; called → served, no-show or left.

**Body**

```json
{
  "status": "called"
}
```

**200 OK**

```json
{
    "called_at": "2026-12-01T11:39:39.972722+00:00",
    "created_at": "2026-12-01T11:34:35.882488+00:00",
    "estimated_minutes": null,
    "id": 8,
    "in_line": null,
    "position": null,
    "service": "Change of subjects",
    "service_id": 2,
    "status": "called"
}
```

**409 Conflict**

```json
{
    "status": 409,
    "title": "Cannot go from called to waiting."
}
```

An unknown status returns **422**.

### DELETE /tickets/{id}

Remove a ticket created by mistake.

**204 No Content** (empty body)

**404 Not Found** (deleting it again)

```json
{
    "status": 404,
    "title": "Not Found"
}
```

### POST /services/{id}/call-next

Call the oldest waiting ticket for that concern. Two staff calling at the same moment never get the same ticket.

**200 OK** (the ticket that was called, same shape as `PATCH /tickets/{id}`)

**409 Conflict**

```json
{
    "status": 409,
    "title": "No one is waiting for this concern."
}
```

An unknown service returns **404**.
