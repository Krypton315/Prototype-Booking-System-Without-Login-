"""PostgreSQL (Supabase): koneksi per-request, dan query (repository sederhana).

Skema ada di supabase/schema.sql (dijalankan sekali di Supabase SQL Editor).
Untuk Vercel gunakan connection string *pooler* Supabase (transaction mode, port 6543).
"""
from datetime import datetime, timedelta, timezone

import psycopg
from flask import current_app, g
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def get_db():
    if "db" not in g:
        url = current_app.config.get("DATABASE_URL")
        if not url:
            raise RuntimeError("DATABASE_URL belum diatur (connection string Supabase PostgreSQL).")
        # prepare_threshold=None: kompatibel dengan pooler transaction mode (PgBouncer/Supavisor).
        g.db = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None, connect_timeout=10)
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------- properties ----------
PROPERTY_FIELDS = ("name", "location", "price", "summary", "bedrooms", "bathrooms",
                   "building_area", "land_area", "highlights")


def create_property(data, image):
    db = get_db()
    row = db.execute(
        f"INSERT INTO properties ({', '.join(PROPERTY_FIELDS)}, image) "
        f"VALUES ({', '.join(['%s'] * len(PROPERTY_FIELDS))}, %s) RETURNING id",
        [data[f] for f in PROPERTY_FIELDS] + [image],
    ).fetchone()
    db.commit()
    return row["id"]


def update_property(property_id, data, image=None):
    db = get_db()
    sets = ", ".join(f"{f} = %s" for f in PROPERTY_FIELDS)
    params = [data[f] for f in PROPERTY_FIELDS]
    if image:
        sets += ", image = %s"
        params.append(image)
    db.execute(f"UPDATE properties SET {sets} WHERE id = %s", params + [property_id])
    db.commit()


def set_property_active(property_id, active):
    db = get_db()
    db.execute("UPDATE properties SET is_active = %s WHERE id = %s", (bool(active), property_id))
    db.commit()


def get_property(property_id):
    return get_db().execute("SELECT * FROM properties WHERE id = %s", (property_id,)).fetchone()


def list_properties():
    return get_db().execute(
        "SELECT p.*, (SELECT COUNT(*) FROM leads l WHERE l.property_id = p.id) AS lead_count "
        "FROM properties p ORDER BY p.id DESC"
    ).fetchall()


# ---------- leads ----------
def create_lead(token, property_id, data, result):
    """Simpan lead. Submit ganda (properti + WhatsApp sama dalam 10 menit) memakai lead lama."""
    db = get_db()
    since = datetime.now(timezone.utc) - timedelta(minutes=10)
    dup = db.execute(
        "SELECT public_token FROM leads WHERE property_id = %s AND whatsapp = %s AND created_at >= %s",
        (property_id, data["whatsapp"], since),
    ).fetchone()
    if dup:
        return dup["public_token"]
    db.execute(
        "INSERT INTO leads (public_token, property_id, name, whatsapp, answers, extra_question, "
        "score, score_breakdown, priority, status) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'new')",
        (token, property_id, data["name"], data["whatsapp"], Jsonb(data["answers"]),
         data["extra_question"], result["score"], Jsonb(result["breakdown"]), result["priority"]),
    )
    db.commit()
    return token


_LEAD_SELECT = (
    "SELECT l.*, p.name AS property_name, p.location AS property_location "
    "FROM leads l JOIN properties p ON p.id = l.property_id"
)


def _lead_row(row):
    # answers / score_breakdown adalah JSONB -> psycopg sudah mengembalikan dict.
    return dict(row) if row is not None else None


def get_lead(lead_id):
    return _lead_row(get_db().execute(_LEAD_SELECT + " WHERE l.id = %s", (lead_id,)).fetchone())


def get_lead_by_token(token):
    return _lead_row(get_db().execute(_LEAD_SELECT + " WHERE l.public_token = %s", (token,)).fetchone())


def list_leads(property_id=None, status=None, priority=None, limit=None):
    where, params = [], []
    for col, val in (("l.property_id", property_id), ("l.status", status), ("l.priority", priority)):
        if val is not None:
            where.append(f"{col} = %s")
            params.append(val)
    sql = _LEAD_SELECT + (" WHERE " + " AND ".join(where) if where else "")
    sql += " ORDER BY l.created_at DESC, l.id DESC"
    if limit:
        sql += " LIMIT %s"
        params.append(limit)
    return [_lead_row(r) for r in get_db().execute(sql, params).fetchall()]


def update_lead_status(lead_id, status):
    db = get_db()
    db.execute("UPDATE leads SET status = %s, updated_at = now() WHERE id = %s", (status, lead_id))
    db.commit()


def lead_counts():
    """Ringkasan untuk dashboard: total, per status, per priority."""
    db = get_db()
    by_status = {r["status"]: r["n"] for r in db.execute("SELECT status, COUNT(*) AS n FROM leads GROUP BY status")}
    by_priority = {r["priority"]: r["n"] for r in db.execute("SELECT priority, COUNT(*) AS n FROM leads GROUP BY priority")}
    return {"total": sum(by_status.values()), "status": by_status, "priority": by_priority}


# ---------- rate limit (state bersama lintas instance serverless) ----------
def rate_limit_hit(key, window_seconds):
    """Catat satu hit untuk `key`, kembalikan jumlah hit dalam `window_seconds` (termasuk hit ini)."""
    db = get_db()
    since = datetime.now(timezone.utc) - timedelta(seconds=window_seconds)
    db.execute("INSERT INTO rate_limit_hits (key) VALUES (%s)", (key,))
    count = db.execute("SELECT COUNT(*) AS n FROM rate_limit_hits WHERE key = %s AND hit_at >= %s",
                       (key, since)).fetchone()["n"]
    # Bersihkan hit lama milik key ini agar tabel tidak membesar.
    db.execute("DELETE FROM rate_limit_hits WHERE key = %s AND hit_at < %s", (key, since))
    db.commit()
    return count


def reset_rate_limits():
    db = get_db()
    db.execute("DELETE FROM rate_limit_hits")
    db.commit()
