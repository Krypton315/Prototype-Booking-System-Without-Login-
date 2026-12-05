# Booking System MVP

Property → Booking Link → Qualification → Lead → Dashboard → WhatsApp.
Stack: Python, Flask, Jinja, Vanilla JS, Supabase (PostgreSQL + Storage), deploy di Vercel Serverless.

## Menjalankan lokal
```bash
pip install -r requirements.txt
cp .env.example .env   # isi nilainya, lalu: set -a; source .env; set +a
FLASK_DEBUG=1 python app.py      # http://127.0.0.1:5000
```
- Butuh project Supabase (database + storage) — lihat langkah deploy di bawah. Tidak ada SQLite / file lokal.
- Property contoh: `flask --app app seed-demo`
- Tes (butuh PostgreSQL **kosong**, tabel di-drop): `TEST_DATABASE_URL=postgresql://... python -m pytest tests -q`

**Open Demo Mode:** tidak ada login. Membuka `/` langsung menampilkan Admin Dashboard, dan siapa pun dapat memakai seluruh fitur admin. Jangan dipakai untuk data sensitif/production.

Alur: buka `/admin/` → Property baru → salin link `/book/<id>` → client mengisi → lead muncul di `/admin/`.

## Deploy: Supabase + Vercel
**1. Supabase**
1. Buat project di supabase.com.
2. SQL Editor → tempel & jalankan `supabase/schema.sql` (membuat tabel, RLS, dan bucket publik `property-images`).
3. Ambil dari dashboard: *Project Settings → Database → Connection string → Transaction pooler* (port 6543) untuk `DATABASE_URL`; *Project Settings → API* untuk `SUPABASE_URL` dan `service_role` key.

**2. Vercel**
1. Push repo ke GitHub → *Add New Project* di Vercel → import repo (framework: Other; `vercel.json` sudah disiapkan).
2. Isi Environment Variables (lihat `.env.example`): `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, opsional `SECRET_KEY` (cookie flash message) dan `AGENT_WHATSAPP`.
3. Deploy. Dashboard langsung terbuka tanpa login.
4. Atau via CLI: `npm i -g vercel && vercel --prod`.

Catatan: gunakan connection string **pooler** (koneksi direct Supabase hanya IPv6, tidak didukung Vercel). `SUPABASE_SERVICE_ROLE_KEY` hanya dipakai server untuk upload; jangan pernah diberi prefix publik. Body request function Vercel maks 4,5 MB, jadi upload gambar dibatasi 4 MB.

## Konfigurasi (`config.py`)
Profil agent & nomor WhatsApp (`AGENT`, atau env `AGENT_WHATSAPP`), pertanyaan + branching (`QUESTIONS`, `show_if`),
bobot scoring, `THRESHOLDS`, `LEAD_STATUSES`. Semua secret lewat environment variables (`.env.example`). Cookie `Secure` otomatis aktif di Vercel.

## Struktur
| File | Peran |
|---|---|
| `app.py` | App factory, filter template, header keamanan (CSP), CLI |
| `api/index.py`, `vercel.json` | Entrypoint & konfigurasi Vercel Serverless |
| `storage.py` | Upload/URL publik foto di Supabase Storage |
| `supabase/schema.sql` | Skema PostgreSQL, RLS, bucket storage |
| `public.py` | Route client: `/book/<id>`, qualify, submit, `/result/<token>`, KPR |
| `admin.py` | Route agent: dashboard, property, lead, ubah status |
| `qualification.py` | Validasi + scoring `S = B + T + I + C + V − R` |
| `whatsapp.py` | Pesan prefilled + URL `wa.me` |
| `db.py` | Query PostgreSQL (properties, leads, rate limit) |
| `security.py` | Rate limit di DB |
| `forms.py` | Validasi form property + upload gambar |
| `kpr.py` | Kalkulator KPR (dari prototype) |
