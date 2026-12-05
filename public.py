"""Route publik untuk client: halaman booking, qualification, hasil.

Token pada /result/<token> hanyalah identifier acak milik lead (bukan autentikasi); dipertahankan
agar halaman hasil tidak bisa ditebak lewat id berurutan.
"""
import secrets

from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

import db
import kpr
import qualification as qual
import security
import storage
import whatsapp
from config import AGENT, QUESTIONS

bp = Blueprint("public", __name__)


def _active_property_or_404(property_id):
    prop = db.get_property(property_id)
    if not prop or not prop["is_active"]:
        abort(404)
    return prop


@bp.route("/")
def index():
    return redirect(url_for("admin.dashboard"))


@bp.route("/media/<path:filename>")
def media(filename):
    """Kompatibilitas URL lama: arahkan ke Supabase Storage (template memakai image_url langsung)."""
    return redirect(storage.public_url(filename), code=301)


@bp.route("/book/<int:property_id>")
def book(property_id):
    prop = _active_property_or_404(property_id)
    highlights = [h for h in prop["highlights"].splitlines() if h]
    return render_template("book.html", agent=AGENT, prop=prop, highlights=highlights)


@bp.route("/book/<int:property_id>/qualify")
def qualify(property_id):
    prop = _active_property_or_404(property_id)
    public_questions = [  # bobot score tidak pernah dikirim ke browser
        {"id": q["id"], "title": q["title"], "subtitle": q.get("subtitle", ""),
         "show_if": q.get("show_if"), "options": [[o[0], o[1]] for o in q["options"]]}
        for q in QUESTIONS
    ]
    return render_template("qualify.html", agent=AGENT, prop=prop, questions=public_questions)


@bp.post("/book/<int:property_id>/submit")
def submit(property_id):
    prop = _active_property_or_404(property_id)
    if request.content_length and request.content_length > 8 * 1024:
        return jsonify(error="Data terlalu besar."), 413
    payload = request.get_json(silent=True)
    if isinstance(payload, dict) and payload.get("website"):  # honeypot: bot mengisi field tersembunyi
        return jsonify(redirect=url_for("public.index"))
    if security.too_many(f"submit:{request.remote_addr}", limit=20, window_seconds=3600):
        return jsonify(error="Terlalu banyak percobaan. Coba lagi nanti."), 429
    data, error = qual.validate(payload)
    if error:
        return jsonify(error=error), 400
    result = qual.qualify(data["answers"], prop["price"])
    token = db.create_lead(secrets.token_urlsafe(12), prop["id"], data, result)
    return jsonify(redirect=url_for("public.result", token=token))


@bp.route("/result/<token>")
def result(token):
    lead = db.get_lead_by_token(token)
    if not lead:
        abort(404)
    prop = db.get_property(lead["property_id"])
    copy = qual.CLIENT_COPY[lead["priority"]]
    msg = whatsapp.build_client_message(lead, prop, copy["intro"])
    return render_template(
        "result.html", agent=AGENT, prop=prop, token=token, lead=lead, copy=copy,
        wants_kpr=lead["answers"]["payment"] in ("kpr", "kombinasi"),
        wa_url=whatsapp.build_url(AGENT["whatsapp"], msg),
    )


@bp.post("/api/kpr/<token>")
def kpr_simulation(token):
    """Hitung simulasi KPR + URL WhatsApp ke agent yang menyertakan hasilnya."""
    lead = db.get_lead_by_token(token)
    if not lead:
        abort(404)
    data = request.get_json(silent=True) or {}
    try:
        sim = kpr.calculate(data.get("price"), data.get("dp_pct"), data.get("years"), data.get("rate_pct"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    prop = db.get_property(lead["property_id"])
    copy = qual.CLIENT_COPY[lead["priority"]]
    msg = whatsapp.build_client_message(lead, prop, copy["intro"], simulation=sim)
    return jsonify(sim=sim, wa_url=whatsapp.build_url(AGENT["whatsapp"], msg))
