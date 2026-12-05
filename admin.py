"""Route agent/owner: dashboard, property, lead. Open Demo Mode: dapat diakses langsung tanpa login."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
import forms
import whatsapp
from config import LEAD_STATUSES
from qualification import PRIORITIES

bp = Blueprint("admin", __name__, url_prefix="/admin")

STATUS_KEYS = {key for key, _ in LEAD_STATUSES}


# ---------- dashboard ----------
@bp.route("/")
def dashboard():
    return render_template(
        "dashboard.html", counts=db.lead_counts(), statuses=LEAD_STATUSES, priorities=PRIORITIES,
        properties=db.list_properties(), leads=db.list_leads(limit=10),
    )


# ---------- property ----------
def _booking_url(property_id):
    return url_for("public.book", property_id=property_id, _external=True)


@bp.route("/properties")
def properties():
    items = [dict(p, booking_url=_booking_url(p["id"])) for p in db.list_properties()]
    return render_template("properties.html", properties=items)


def _property_form(prop=None):
    errors, values = {}, (dict(prop) if prop else {})
    if request.method == "POST":
        values = request.form
        data, errors = forms.validate_property(request.form)
        image, img_error = forms.save_image(request.files.get("image")) if not errors else (None, None)
        if img_error:
            errors["image"] = img_error
        if not errors:
            if prop:
                db.update_property(prop["id"], data, image)
                pid = prop["id"]
                flash("Property diperbarui.")
            else:
                pid = db.create_property(data, image)
                flash("Property dibuat. Booking link siap dibagikan.")
            return redirect(url_for("admin.property_detail", property_id=pid))
    return render_template("property_form.html", prop=prop, values=values, errors=errors)


@bp.route("/properties/new", methods=["GET", "POST"])
def property_new():
    return _property_form()


@bp.route("/properties/<int:property_id>")
def property_detail(property_id):
    prop = db.get_property(property_id) or abort(404)
    return render_template(
        "property_detail.html", prop=prop, booking_url=_booking_url(property_id),
        leads=db.list_leads(property_id=property_id),
    )


@bp.route("/properties/<int:property_id>/edit", methods=["GET", "POST"])
def property_edit(property_id):
    return _property_form(db.get_property(property_id) or abort(404))


@bp.post("/properties/<int:property_id>/toggle")
def property_toggle(property_id):
    prop = db.get_property(property_id) or abort(404)
    db.set_property_active(property_id, not prop["is_active"])
    flash("Booking link dinonaktifkan." if prop["is_active"] else "Booking link diaktifkan.")
    return redirect(url_for("admin.property_detail", property_id=property_id))


# ---------- lead ----------
@bp.route("/leads")
def leads():
    prop_id = request.args.get("property", type=int)
    status = request.args.get("status")
    priority = request.args.get("priority")
    return render_template(
        "leads.html",
        leads=db.list_leads(
            property_id=prop_id,
            status=status if status in STATUS_KEYS else None,
            priority=priority if priority in PRIORITIES else None,
        ),
        properties=db.list_properties(), statuses=LEAD_STATUSES, priorities=PRIORITIES,
        f={"property": prop_id, "status": status, "priority": priority},
    )


@bp.route("/leads/<int:lead_id>")
def lead_detail(lead_id):
    lead = db.get_lead(lead_id) or abort(404)
    return render_template(
        "lead_detail.html", lead=lead, statuses=LEAD_STATUSES,
        answers=whatsapp.answer_rows(lead["answers"]),
        wa_url=whatsapp.build_url(lead["whatsapp"], whatsapp.build_agent_message(lead)),
    )


@bp.post("/leads/<int:lead_id>/status")
def lead_status(lead_id):
    db.get_lead(lead_id) or abort(404)
    status = request.form.get("status")
    if status not in STATUS_KEYS:
        abort(400, "Status tidak valid.")
    db.update_lead_status(lead_id, status)
    flash("Status lead diperbarui.")
    return redirect(url_for("admin.lead_detail", lead_id=lead_id))
