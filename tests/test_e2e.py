"""Tes end-to-end (Open Demo Mode, tanpa login/CSRF): Dashboard -> Create Property -> Booking link -> Qualification -> Lead -> Dashboard -> WhatsApp.

Butuh PostgreSQL kosong untuk tes (BUKAN database production; tabel akan di-drop):
    TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/booking_test python -m pytest tests -q
Upload ke Supabase Storage di-mock.
"""
import io
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import psycopg
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TEST_DB = os.environ.get("TEST_DATABASE_URL")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")

import qualification as qual  # noqa: E402
import storage  # noqa: E402
from app import create_app  # noqa: E402

pytestmark = pytest.mark.skipif(not TEST_DB, reason="set TEST_DATABASE_URL (PostgreSQL kosong) untuk menjalankan tes")

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


UPLOADS = []


@pytest.fixture()
def client(monkeypatch):
    UPLOADS.clear()
    monkeypatch.setattr(storage, "upload", lambda name, blob, kind: UPLOADS.append((name, kind, len(blob))))
    with psycopg.connect(TEST_DB, autocommit=True) as conn:  # skema bersih tiap tes
        conn.execute("DROP TABLE IF EXISTS leads, properties, rate_limit_hits CASCADE")
        conn.execute((ROOT / "supabase" / "schema.sql").read_text())
    app = create_app({"TESTING": True, "DATABASE_URL": TEST_DB})
    return app.test_client()


def create_property(client, **over):
    data = {"name": "Villa Test", "location": "Surabaya", "price": "3.500.000.000", "summary": "Bagus",
            "bedrooms": "4", "bathrooms": "3", "building_area": "200", "land_area": "300",
            "highlights": "Dekat tol\nCluster aman"}
    data.update(over)
    img = over.pop("image", None) if "image" in over else (io.BytesIO(PNG), "foto.png")
    data["image"] = img
    return client.post("/admin/properties/new", data=data, content_type="multipart/form-data")


GOOD = {"purpose": "hunian", "budget": "2-5m", "timeline": "segera", "payment": "cash",
        "viewing": "minggu-ini", "name": "Budi", "whatsapp": "0812-3456-7890",
        "extra_question": "Apakah bisa nego?"}


def test_full_flow(client):
    # Root langsung ke dashboard, tanpa login
    root = client.get("/")
    assert root.status_code == 302 and root.headers["Location"].endswith("/admin/")
    assert client.get("/admin/").status_code == 200

    # Create property + booking link
    r = create_property(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/admin/properties/1")
    detail = client.get("/admin/properties/1").get_data(as_text=True)
    assert "/book/1" in detail

    # Public booking page (tanpa login)
    anon = client.application.test_client()
    page = anon.get("/book/1").get_data(as_text=True)
    assert "Villa Test" in page and "Surabaya" in page and "https://example.supabase.co/storage/v1/object/public/property-images/" in page and "BlueBin" in page
    assert len(UPLOADS) == 1 and UPLOADS[0][1] == "png"  # gambar diunggah ke Storage, bukan disk lokal
    assert "Rp 3,5 M" in page
    assert anon.get("/book/1/qualify").status_code == 200
    assert anon.get("/book/999").status_code == 404

    # Qualification submit
    resp = anon.post("/book/1/submit", json=GOOD)
    assert resp.status_code == 200
    result_url = resp.get_json()["redirect"]
    result = anon.get(result_url).get_data(as_text=True)
    assert "Budi" in result and "wa.me/6283129571336" in result
    assert "081234567890" not in result and "6281234567890" not in result  # WA client tidak bocor
    assert "High Priority" not in result and "score" not in result.lower()

    # Lead muncul di dashboard + detail
    assert "Budi" in client.get("/admin/").get_data(as_text=True)
    leads = client.get("/admin/leads?property=1&priority=high").get_data(as_text=True)
    assert "Budi" in leads
    d = client.get("/admin/leads/1").get_data(as_text=True)
    assert "Villa Test" in d and "Apakah bisa nego?" in d and "Tempat tinggal sendiri" in d
    assert "High Priority" in d

    # WhatsApp deep link
    wa = re.search(r'id="waLead" class="btn btn-wa" href="([^"]+)"', d).group(1).replace("&amp;", "&")
    u = urlparse(wa)
    assert u.netloc == "wa.me" and u.path == "/6281234567890"
    msg = unquote(parse_qs(u.query)["text"][0])
    assert "Budi" in msg and "Villa Test" in msg

    # Ubah status
    assert client.post("/admin/leads/1/status", data={"status": "contacted"}).status_code == 302
    assert "Contacted" in client.get("/admin/leads").get_data(as_text=True)
    assert client.post("/admin/leads/1/status", data={"status": "hack"}).status_code == 400


def test_admin_open_without_auth(client):
    """Semua halaman admin dapat dibuka langsung tanpa login/session."""
    create_property(client)
    for path in ("/admin/", "/admin/properties", "/admin/properties/new", "/admin/properties/1",
                 "/admin/properties/1/edit", "/admin/leads"):
        assert client.get(path).status_code == 200, path
    assert client.get("/admin/leads/999").status_code == 404  # 404 biasa, bukan redirect login
    for gone in ("/admin/login", "/admin/logout"):
        assert client.get(gone).status_code == 404, gone
        assert client.post(gone).status_code == 404, gone


def test_no_csrf_or_login_ui_left(client):
    create_property(client)
    client.application.test_client().post("/book/1/submit", json=GOOD)
    for path in ("/admin/", "/admin/properties", "/admin/properties/new", "/admin/properties/1",
                 "/admin/leads", "/admin/leads/1"):
        html = client.get(path).get_data(as_text=True)
        assert "_csrf" not in html and "Keluar" not in html and "/login" not in html, path


def test_post_without_token_allowed(client):
    """POST admin tidak lagi membutuhkan token CSRF."""
    assert create_property(client).status_code == 302
    assert client.post("/admin/properties/1/toggle").status_code == 302
    assert client.post("/admin/properties/1/edit", data={
        "name": "Villa Baru", "location": "Malang", "price": "2.000.000.000"}).status_code == 302
    assert "Villa Baru" in client.get("/admin/properties/1").get_data(as_text=True)


def test_property_toggle_roundtrip_and_edit_page(client):
    create_property(client)
    assert "Nonaktifkan link" in client.get("/admin/properties/1").get_data(as_text=True)
    client.post("/admin/properties/1/toggle")
    assert "Aktifkan link" in client.get("/admin/properties/1").get_data(as_text=True)
    client.post("/admin/properties/1/toggle")
    assert client.application.test_client().get("/book/1").status_code == 200


def test_property_validation_and_image(client):
    r = create_property(client, name="x", price="abc")
    assert r.status_code == 200 and "wajib diisi" in r.get_data(as_text=True)
    r = create_property(client, image=(io.BytesIO(b"<?php evil ?>"), "a.php"))
    assert r.status_code == 200 and "Format gambar" in r.get_data(as_text=True)
    r = create_property(client, name="<script>alert(1)</script>")
    assert r.status_code == 302
    page = client.get("/book/1").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page


def test_inactive_property_hidden(client):
    create_property(client)
    client.post("/admin/properties/1/toggle")
    assert client.application.test_client().get("/book/1").status_code == 404
    assert client.application.test_client().post("/book/1/submit", json=GOOD).status_code == 404


def test_submit_validation(client):
    create_property(client)
    anon = client.application.test_client()
    for bad in ({**GOOD, "budget": "bogus"}, {**GOOD, "whatsapp": "abc"}, {**GOOD, "name": " "},
                {k: v for k, v in GOOD.items() if k != "timeline"}):
        assert anon.post("/book/1/submit", json=bad).status_code == 400
    assert anon.post("/book/1/submit", data="notjson", content_type="text/plain").status_code == 400


def test_branching_requires_dp_for_kpr(client):
    create_property(client)
    anon = client.application.test_client()
    kpr = {**GOOD, "payment": "kpr"}
    assert anon.post("/book/1/submit", json=kpr).status_code == 400
    r = anon.post("/book/1/submit", json={**kpr, "kpr_dp": ">20"})
    assert r.status_code == 200
    assert "Simulasi KPR" in anon.get(r.get_json()["redirect"]).get_data(as_text=True)
    token = r.get_json()["redirect"].rsplit("/", 1)[1]
    sim = anon.post(f"/api/kpr/{token}", json={"price": 3.5e9, "dp_pct": 20, "years": 15, "rate_pct": 7.5})
    assert sim.status_code == 200 and sim.get_json()["sim"]["monthly"] > 0
    assert anon.post("/api/kpr/nope", json={}).status_code == 404


def test_duplicate_submit_reuses_lead(client):
    create_property(client)
    anon = client.application.test_client()
    a = anon.post("/book/1/submit", json=GOOD).get_json()["redirect"]
    b = anon.post("/book/1/submit", json=GOOD).get_json()["redirect"]
    assert a == b


def test_honeypot(client):
    create_property(client)
    anon = client.application.test_client()
    anon.post("/book/1/submit", json={**GOOD, "website": "spam"})
    assert "Budi" not in client.get("/admin/leads").get_data(as_text=True)


def test_scoring_and_priorities():
    price = 3_500_000_000
    hot = {"purpose": "hunian", "budget": "5-10m", "timeline": "segera", "payment": "cash", "viewing": "minggu-ini"}
    total, parts = qual.score(hot, price)
    assert total == 100 and parts["R"] == 0 and qual.priority_for(total) == "high"
    mid = {"purpose": "investasi", "budget": "2-5m", "timeline": "3-6bln", "payment": "kpr", "kpr_dp": "10-20",
           "viewing": "bulan-depan"}
    t, _ = qual.score(mid, price)
    assert qual.priority_for(t) == "medium"
    cold = {"purpose": "eksplorasi", "budget": "<1m", "timeline": "eksplorasi", "payment": "belum", "viewing": "belum"}
    t, parts = qual.score(cold, price)
    assert parts["R"] == 25 and t == 0 and qual.priority_for(t) == "review"  # R dikurangkan, skor tak negatif
    assert qual.score({**cold, "budget": "belum"}, price)[1]["B"] == 4  # budget belum ditentukan -> netral


def test_whatsapp_normalize():
    n = qual.normalize_whatsapp
    assert n("0812-3456-7890") == "6281234567890"
    assert n("+62 812 3456 7890") == "6281234567890"
    assert n("6281234567890") == "6281234567890"
    assert n("812345678") == "62812345678"
    assert n("12") is None and n("abc") is None and n("") is None


def test_public_pages_do_not_leak_scores(client):
    create_property(client)
    page = client.application.test_client().get("/book/1/qualify").get_data(as_text=True)
    data = json.loads(re.search(r'id="questions-data">(.*?)</script>', page, re.S).group(1))
    assert all(len(o) == 2 for q in data for o in q["options"])


def test_rate_limit_shared_in_database(client):
    create_property(client)
    anon = client.application.test_client()
    codes = [anon.post("/book/1/submit", json={**GOOD, "whatsapp": f"08123456{i:04d}"}).status_code for i in range(22)]
    assert codes[:20] == [200] * 20 and codes[20:] == [429, 429]


def test_media_redirects_to_supabase(client):
    r = client.get("/media/abc.png")
    assert r.status_code == 301 and r.headers["Location"] == "https://example.supabase.co/storage/v1/object/public/property-images/abc.png"


def test_csp_allows_supabase_images_and_no_service_key_leak(client, monkeypatch):
    create_property(client)
    r = client.get("/book/1")
    assert "https://example.supabase.co" in r.headers["Content-Security-Policy"]
    assert "SERVICE_ROLE" not in r.get_data(as_text=True)


def test_no_csrf_reference_in_sources():
    """Tidak ada sisa referensi CSRF di template, JS, maupun kode backend (kecuali file tes ini)."""
    for path in [*ROOT.glob("*.py"), *ROOT.glob("templates/*"), *ROOT.glob("static/*")]:
        text = path.read_text().lower()
        assert "csrf_token" not in text and "check_csrf" not in text and 'name="_csrf"' not in text, path.name
