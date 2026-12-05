"""Flask app factory: konfigurasi, filter template, header keamanan, CLI. Open Demo Mode: tanpa login/CSRF.

Route ada di public.py (client) dan admin.py (agent/owner); logika bisnis di
qualification.py, whatsapp.py, kpr.py; data di db.py (Supabase PostgreSQL), storage.py (Supabase Storage).
Stateless: tidak ada filesystem persisten maupun state in-memory, sehingga aman di Vercel Serverless.
"""
import os
from datetime import timedelta, timezone, datetime
from urllib.parse import urlparse

import click
from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

import admin
import db
import public
import storage
from config import AGENT, DEMO_PROPERTY, LEAD_STATUSES, TIMEZONE_OFFSET_HOURS
from kpr import rupiah
from qualification import PRIORITIES

CSP_TEMPLATE = (
    "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src 'self' data:{img}; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; connect-src 'self'"
)


def _csp():
    """CSP; origin Supabase Storage ditambahkan ke img-src agar foto property bisa dimuat."""
    parsed = urlparse(os.environ.get("SUPABASE_URL", ""))
    origin = f" {parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
    return CSP_TEMPLATE.format(img=origin)


def _secret_key():
    """Kunci cookie flash message. Tidak ada autentikasi: cookie hanya membawa pesan sesaat.

    Isi SECRET_KEY di production agar stabil lintas instance serverless; fallback tetap aman
    karena cookie tidak menyimpan data sensitif apa pun.
    """
    return os.environ.get("SECRET_KEY") or "open-demo-mode-flash-only"


def create_app(test_config=None):
    app = Flask(__name__)
    on_vercel = bool(os.environ.get("VERCEL"))
    app.config.update(
        SECRET_KEY=_secret_key(),
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        # Vercel membatasi body function 4,5 MB; batas ini lebih kecil agar error ramah muncul dari Flask.
        MAX_CONTENT_LENGTH=4_400_000,  # batas upload gambar; endpoint JSON dicek lebih ketat
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "1" if on_vercel else "0") == "1",
    )
    if test_config:
        app.config.update(test_config)
    if on_vercel or os.environ.get("TRUST_PROXY") == "1":
        # Di belakang proxy Vercel: pakai X-Forwarded-* untuk IP klien, skema https, dan host.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.teardown_appcontext(db.close_db)
    app.register_blueprint(public.bp)
    app.register_blueprint(admin.bp)
    _register_template_helpers(app)
    _register_hooks(app)
    _register_cli(app)
    return app


def _register_template_helpers(app):
    status_labels = dict(LEAD_STATUSES)

    def price_short(amount):
        amount = int(amount)
        if amount >= 1_000_000_000:
            return "Rp " + f"{amount / 1_000_000_000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " M"
        if amount >= 1_000_000:
            return "Rp " + f"{amount / 1_000_000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " jt"
        return rupiah(amount)

    def localtime(value):
        if not value:
            return ""
        dt = value if isinstance(value, datetime) else datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
        return dt.astimezone(timezone(timedelta(hours=TIMEZONE_OFFSET_HOURS))).strftime("%d %b %Y, %H:%M")

    app.jinja_env.filters.update(
        rupiah=rupiah, price_short=price_short, localtime=localtime,
        status_label=lambda s: status_labels.get(s, s),
        priority_label=lambda p: PRIORITIES.get(p, p),
    )
    app.jinja_env.globals.update(AGENT=AGENT, image_url=storage.public_url)


def _register_hooks(app):
    csp = _csp()
    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = csp
        resp.headers["X-Frame-Options"] = "DENY"
        return resp

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Halaman tidak ditemukan."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=getattr(e, "description", "Permintaan tidak valid.")), 400

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("error.html", code=413, message="Ukuran file terlalu besar."), 413


def _register_cli(app):
    @app.cli.command("seed-demo")
    def seed_demo():
        """Tambah properti contoh (The Emerald Residence)."""
        pid = db.create_property(DEMO_PROPERTY, None)
        click.echo(f"Property demo dibuat. Booking link: /book/{pid}")


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
