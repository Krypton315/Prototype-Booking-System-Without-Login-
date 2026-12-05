"""Supabase Storage (REST) untuk foto property. Menggantikan instance/uploads.

Memakai SUPABASE_SERVICE_ROLE_KEY hanya di server (tidak pernah dikirim ke browser).
Bucket bersifat publik-baca, jadi browser memuat gambar langsung dari URL publik Supabase.
"""
import os

import requests

DEFAULT_BUCKET = "property-images"
CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


class StorageError(RuntimeError):
    pass


def _base_url():
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    if not url:
        raise StorageError("SUPABASE_URL belum diatur.")
    return url


def bucket():
    return os.environ.get("SUPABASE_STORAGE_BUCKET", DEFAULT_BUCKET)


def public_url(filename):
    """URL publik objek. Dipakai template; tidak memerlukan secret."""
    if not filename:
        return ""
    return f"{_base_url()}/storage/v1/object/public/{bucket()}/{filename}"


def upload(filename, blob, kind):
    """Unggah `blob` sebagai `filename` ke bucket. Raise StorageError jika gagal."""
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        raise StorageError("SUPABASE_SERVICE_ROLE_KEY belum diatur.")
    try:
        resp = requests.post(
            f"{_base_url()}/storage/v1/object/{bucket()}/{filename}",
            data=blob,
            headers={
                "Authorization": f"Bearer {key}",
                "apikey": key,
                "Content-Type": CONTENT_TYPES[kind],
                "Cache-Control": "max-age=31536000",  # nama acak -> aman di-cache lama
                "x-upsert": "false",
            },
            timeout=15,
        )
    except requests.RequestException as exc:
        raise StorageError(f"Gagal menghubungi Supabase Storage: {exc}") from exc
    if resp.status_code >= 300:
        raise StorageError(f"Upload gagal ({resp.status_code}): {resp.text[:200]}")
