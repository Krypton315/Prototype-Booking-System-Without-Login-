"""Validasi input server-side untuk form property + upload gambar ke Supabase Storage."""
import re
import secrets

import storage
from config import ALLOWED_IMAGE_TYPES, MAX_UPLOAD_BYTES


def _int(raw, label, lo, hi, required=False):
    text = re.sub(r"[.,\s]", "", str(raw or ""))  # "3.500.000.000" -> 3500000000
    if not text:
        if required:
            raise ValueError(f"{label} wajib diisi.")
        return None
    if not text.isdigit() or not (lo <= int(text) <= hi):
        raise ValueError(f"{label} harus berupa angka {lo:,}–{hi:,}.".replace(",", "."))
    return int(text)


def _text(raw, label, min_len, max_len):
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(raw or "")).strip()
    if len(text) < min_len:
        raise ValueError(f"{label} wajib diisi (minimal {min_len} karakter).")
    if len(text) > max_len:
        raise ValueError(f"{label} maksimal {max_len} karakter.")
    return text


def validate_property(form):
    """Return (data, errors dict)."""
    data, errors = {}, {}
    rules = {
        "name": lambda: _text(form.get("name"), "Nama property", 3, 120),
        "location": lambda: _text(form.get("location"), "Lokasi", 3, 120),
        "price": lambda: _int(form.get("price"), "Harga", 10_000_000, 1_000_000_000_000, required=True),
        "summary": lambda: _text(form.get("summary"), "Deskripsi", 0, 1000),
        "bedrooms": lambda: _int(form.get("bedrooms"), "Kamar tidur", 0, 99),
        "bathrooms": lambda: _int(form.get("bathrooms"), "Kamar mandi", 0, 99),
        "building_area": lambda: _int(form.get("building_area"), "Luas bangunan", 0, 1_000_000),
        "land_area": lambda: _int(form.get("land_area"), "Luas tanah", 0, 1_000_000),
    }
    for field, rule in rules.items():
        try:
            data[field] = rule()
        except ValueError as exc:
            errors[field] = str(exc)
    # Keunggulan: satu per baris, maks 6 baris x 140 karakter
    lines = [ln.strip() for ln in str(form.get("highlights") or "").splitlines() if ln.strip()]
    if len(lines) > 6 or any(len(ln) > 140 for ln in lines):
        errors["highlights"] = "Maksimal 6 baris, masing-masing 140 karakter."
    data["highlights"] = "\n".join(lines[:6])
    return data, errors


def _sniff(head):
    """Tentukan tipe gambar dari magic bytes, bukan dari nama/Content-Type kiriman user."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(file_storage):
    """Validasi lalu unggah gambar ke Supabase Storage. Return (filename|None, error|None). Kosong = tidak ada upload."""
    if not file_storage or not file_storage.filename:
        return None, None
    blob = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if len(blob) > MAX_UPLOAD_BYTES:
        return None, f"Ukuran gambar maksimal {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
    kind = _sniff(blob[:16])
    if kind not in ALLOWED_IMAGE_TYPES:
        return None, "Format gambar harus JPG, PNG, atau WebP."
    name = f"{secrets.token_hex(12)}.{kind}"  # nama acak: tidak memakai nama dari user
    try:
        storage.upload(name, blob, kind)
    except storage.StorageError:
        return None, "Gagal menyimpan gambar. Coba lagi beberapa saat."
    return name, None
