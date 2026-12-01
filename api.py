from flask import Blueprint, abort, current_app, request, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException
import re

from models import Service, Ticket, User, db
from queries import call_next, estimated_minutes, queue_position

api = Blueprint("api", __name__, url_prefix="/api/v1")

STATUSES = {"waiting", "called", "served", "no-show", "left"}
NEXT = {"waiting": {"called", "left"},
        "called": {"served", "no-show", "left"}}

STUDENT_ID = re.compile(r"[0-9-]{4,20}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # A wrong URL or method never reaches the blueprint, so catch it app-wide
    # and answer in JSON only for API paths. Other pages keep Flask's HTML page.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def service_json(s):
    return {"id": s.id, "name": s.name, "avg_minutes": s.avg_minutes, "active": s.active}


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "status": t.status,
        "service_id": t.service_id,
        "service": t.service.name,
        "position": position,
        "in_line": in_line,
        "estimated_minutes": estimated_minutes(position, t.service.avg_minutes),
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
    }

@api.get("/services")
def list_services():
    stmt = db.select(Service).order_by(Service.name)
    if request.args.get("include_inactive") != "true":
        stmt = stmt.filter_by(active=True)
    return [service_json(s) for s in db.session.scalars(stmt)]


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)
    base = db.select(Ticket).filter_by(status=status)
    service_id = request.args.get("service_id", type=int)
    if service_id:
        base = base.filter_by(service_id=service_id)
    total = db.session.scalar(db.select(func.count()).select_from(base.subquery()))
    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id).limit(limit).offset(offset)).all()
    return {"items": [ticket_json(t) for t in items],
            "total": total, "limit": limit, "offset": offset}

@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    student_id = request.args.get("student_id", "").strip().upper()
    if not student_id:
        return problem(400, "The student_id query parameter is required.")
    t = db.get_or_404(Ticket, ticket_id)
    if t.user is None or t.user.student_id != student_id:
        abort(404)  # same answer as a missing ticket
    return ticket_json(t)

def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def validate_ticket(data):
    errors = {}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        errors["name"] = "Required, up to 80 characters."
    sid = data.get("student_id")
    if not isinstance(sid, str) or not STUDENT_ID.fullmatch(sid.strip().upper()):
        errors["student_id"] = "Required: 4 to 20 digits or dashes."
    email = data.get("email")
    if email is not None and (not isinstance(email, str) or len(email.strip()) > 120
                              or (email.strip() and not EMAIL.fullmatch(email.strip()))):
        errors["email"] = "Enter a valid email address, or leave it out."
    service_id = data.get("service_id")
    if not is_int(service_id):
        errors["service_id"] = "Required integer."
    else:
        s = db.session.get(Service, service_id)
        if s is None or not s.active:
            errors["service_id"] = "No such concern."
    return errors

@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)
    name = data["name"].strip()
    student_id = data["student_id"].strip().upper()
    email = (data.get("email") or "").strip().lower() or None
    user = db.session.scalar(db.select(User).filter_by(student_id=student_id))
    if user is None:
        user = User(name=name, student_id=student_id, email=email)
    else:
        user.name = name
        if email:
            user.email = email
    t = Ticket(user=user, service_id=data["service_id"])
    db.session.add(t)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "Could not save the ticket. Please try again.")
    location = url_for("api.get_ticket", ticket_id=t.id, student_id=student_id)
    return ticket_json(t), 201, {"Location": location}

@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})
    new = data["status"]
    if new not in STATUSES:
        return problem(422, "Invalid change.", {"status": f"Must be one of {sorted(STATUSES)}."})
    if new not in NEXT.get(t.status, set()):
        return problem(409, f"Cannot go from {t.status} to {new}.")
    t.status = new
    if new == "called":
        t.called_at = func.now()
    db.session.commit()
    return ticket_json(t)

@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    db.session.delete(db.get_or_404(Ticket, ticket_id))
    db.session.commit()
    return "", 204

@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    db.get_or_404(Service, service_id)
    t = call_next(service_id)
    if t is None:
        return problem(409, "No one is waiting for this concern.")
    return ticket_json(t)

# Service validation

def validate_service(data, partial):
    errors = {}
    if "name" in data or not partial:
        name = data.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
            errors["name"] = "Required, up to 60 characters."
    if "avg_minutes" in data:
        if not is_int(data["avg_minutes"]) or data["avg_minutes"] <= 0:
            errors["avg_minutes"] = "Must be a whole number greater than 0."
    if "active" in data and not isinstance(data["active"], bool):
        errors["active"] = "Must be true or false."
    if partial and not data:
        errors["body"] = "Send at least one of name, avg_minutes, active."
    return errors


@api.post("/services")
def create_service():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_service(data, partial=False)
    if errors:
        return problem(422, "Invalid concern.", errors)
    s = Service(name=data["name"].strip(), avg_minutes=data.get("avg_minutes", 10))
    db.session.add(s)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "A concern with that name already exists.")
    return service_json(s), 201


@api.patch("/services/<int:service_id>")
def update_service(service_id):
    s = db.get_or_404(Service, service_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_service(data, partial=True)
    if errors:
        return problem(422, "Invalid concern.", errors)
    if "name" in data:
        s.name = data["name"].strip()
    if "avg_minutes" in data:
        s.avg_minutes = data["avg_minutes"]
    if "active" in data:
        s.active = data["active"]
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "A concern with that name already exists.")
    return service_json(s)