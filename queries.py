"""SQL queries for Qeazy, written with text() and named parameters."""
from sqlalchemy import text

from models import Ticket, db

WAITING_LIST = text("""
    SELECT t.id,
           COALESCE(u.name, 'Removed')  AS person,
           u.student_id,
           s.name                       AS service,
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
    ORDER BY t.created_at, t.id
""")

POSITION = text("""
    WITH line AS (
        SELECT id,
               ROW_NUMBER() OVER (PARTITION BY service_id ORDER BY created_at, id) AS position,
               COUNT(*)     OVER (PARTITION BY service_id)                         AS in_line
        FROM tickets
        WHERE status = 'waiting'
    )
    SELECT position, in_line FROM line WHERE id = :ticket_id
""")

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

def call_next(service_id):
    """Call the oldest waiting ticket for a service. Two staff can never get the same one."""
    stmt = (db.select(Ticket)
            .filter_by(service_id=service_id, status="waiting")
            .order_by(Ticket.created_at, Ticket.id)
            .limit(1)
            .with_for_update(skip_locked=True))
    t = db.session.scalars(stmt).first()
    if t is None:
        return None
    t.status = "called"
    t.called_at = db.func.now()
    db.session.commit()
    return t

def waiting_list(service_id=None):
    return db.session.execute(WAITING_LIST, {"service_id": service_id}).mappings().all()

def queue_position(ticket_id):
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    return (row.position, row.in_line) if row else (None, None)

def estimated_minutes(position, avg_minutes):
    return (position - 1) * avg_minutes if position else None

def daily_summary():
    return db.session.execute(DAILY_SUMMARY).mappings().all()

def services_today():
    return db.session.execute(SERVICES_TODAY).mappings().all()

def no_show_rate():
    return db.session.execute(NO_SHOW_RATE).mappings().all()