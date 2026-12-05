"""Rate limit (tersimpan di PostgreSQL) untuk endpoint publik.

Aplikasi berjalan dalam Open Demo Mode: tidak ada autentikasi maupun CSRF.
"""
import db


# Disimpan di database (bukan memori proses) agar berlaku lintas instance serverless.
def too_many(key, limit, window_seconds):
    """True jika `key` sudah melewati `limit` hit dalam `window_seconds` (hit ini dihitung)."""
    return db.rate_limit_hit(key, window_seconds) > limit


def reset_rate_limits():
    db.reset_rate_limits()
