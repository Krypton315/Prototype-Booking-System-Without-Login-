"""Konfigurasi statis: profil agent, pertanyaan qualification, bobot scoring.

Branching dideklarasikan lewat `show_if` pada tiap pertanyaan, sehingga
menambah cabang baru cukup dengan menambah entri di QUESTIONS.

Scoring rule-based (lihat qualification.py):  S = B + T + I + C + V - R
  I = intent/minat, B = budget (dibanding harga property), T = timeline,
  C = kapasitas pembayaran, V = kesiapan viewing, R = red flag (pengurang).
Ubah bobot di QUESTIONS / BUDGET_MAX / RISK dan ambang di THRESHOLDS.
"""
import os

# ---------- Agent (satu owner/admin untuk MVP) ----------
AGENT = {
    "name": "BlueBin Property",
    "tagline": "Agent properti premium Surabaya & sekitarnya",
    "profile": (
        "Lebih dari 10 tahun mendampingi keluarga dan investor menemukan hunian "
        "dan aset properti yang tepat, dengan proses yang transparan dan tanpa tekanan."
    ),
    "agent_name": "BlueBin",
    # Nomor WhatsApp agent (format internasional tanpa + / 0 di depan). Bisa di-override via env.
    "whatsapp": os.environ.get("AGENT_WHATSAPP", "6283129571336"),
    "stats": [("10+", "Tahun pengalaman"), ("250+", "Transaksi"), ("4.9", "Rating klien")],
}

# Properti contoh untuk `flask --app app seed-demo`
DEMO_PROPERTY = {
    "name": "The Emerald Residence",
    "location": "Citraland, Surabaya Barat",
    "price": 3_500_000_000,
    "summary": (
        "Rumah 2 lantai dengan desain modern tropis di kawasan cluster premium "
        "dengan keamanan 24 jam, akses tol, dan fasilitas lengkap."
    ),
    "bedrooms": 4,
    "bathrooms": 3,
    "building_area": 220,
    "land_area": 300,
    "highlights": (
        "10 menit ke akses tol, mal, dan sekolah internasional\n"
        "Kawasan berkembang dengan permintaan sewa dan jual kembali yang kuat\n"
        "One gate system, taman privat, dan clubhouse untuk penghuni\n"
        "Bisa cash, KPR, maupun kombinasi dengan simulasi cicilan transparan"
    ),
}

# ---------- Qualification ----------
# Tiap opsi: (value, label, poin). Poin dipakai qualification.py; tidak pernah dikirim ke browser.
# Pertanyaan "budget" dinilai terhadap harga property, bukan lewat poin tetap (lihat BUDGET_MAX).
QUESTIONS = [
    {   # I: intent / minat (maks 15)
        "id": "purpose",
        "group": "I",
        "title": "Apa tujuan Anda mencari properti?",
        "options": [
            ("hunian", "Tempat tinggal sendiri", 15),
            ("investasi", "Investasi", 15),
            ("disewakan", "Dibeli untuk disewakan", 15),
            ("eksplorasi", "Masih mencari informasi", 3),
        ],
    },
    {   # B: budget (maks 20, dihitung terhadap harga property)
        "id": "budget",
        "group": "B",
        "title": "Kisaran budget Anda?",
        "options": [
            ("<1m", "Di bawah Rp1 M", 0),
            ("1-2m", "Rp1 – 2 M", 0),
            ("2-5m", "Rp2 – 5 M", 0),
            ("5-10m", "Rp5 – 10 M", 0),
            (">10m", "Di atas Rp10 M", 0),
            ("belum", "Belum menentukan", 0),
        ],
    },
    {   # T: timeline (maks 25)
        "id": "timeline",
        "group": "T",
        "title": "Kapan rencana pembelian?",
        "options": [
            ("segera", "Secepatnya", 25),
            ("1-3bln", "1 – 3 bulan", 20),
            ("3-6bln", "3 – 6 bulan", 10),
            (">6bln", "Lebih dari 6 bulan", 4),
            ("eksplorasi", "Masih eksplorasi", 0),
        ],
    },
    {   # C: kapasitas pembayaran (maks 15 = metode maks 15, atau 10 + DP maks 5)
        "id": "payment",
        "group": "C",
        "title": "Rencana metode pembayaran?",
        "options": [
            ("cash", "Cash", 15),
            ("kpr", "KPR", 10),
            ("kombinasi", "Kombinasi cash & KPR", 10),
            ("belum", "Belum menentukan", 4),
        ],
    },
    {   # C (cabang): hanya jika KPR / kombinasi
        "id": "kpr_dp",
        "group": "C",
        "title": "Perkiraan dana DP yang tersedia?",
        "subtitle": "Kami tidak meminta data pribadi atau rekening, hanya gambaran kesiapan.",
        "show_if": {"payment": ["kpr", "kombinasi"]},
        "options": [
            ("<10", "Kurang dari 10%", 0),
            ("10-20", "10 – 20%", 3),
            (">20", "Lebih dari 20%", 5),
            ("belum", "Belum tahu", 1),
        ],
    },
    {   # V: kesiapan viewing (maks 25)
        "id": "viewing",
        "group": "V",
        "title": "Kapan Anda bisa viewing / konsultasi?",
        "options": [
            ("minggu-ini", "Minggu ini", 25),
            ("2-minggu", "Dalam 2 minggu", 18),
            ("bulan-depan", "Bulan depan", 10),
            ("online", "Konsultasi online dulu", 7),
            ("belum", "Belum tahu", 0),
        ],
    },
]

# Batas atas tiap rentang budget (Rupiah). "belum" sengaja tidak ada -> poin netral.
BUDGET_MAX = {"<1m": 1_000_000_000, "1-2m": 2_000_000_000, "2-5m": 5_000_000_000,
              "5-10m": 10_000_000_000, ">10m": 1_000_000_000_000}

# B = poin berdasar rasio (batas atas budget / harga property). Dicek berurutan.
BUDGET_RATIO_POINTS = [(1.0, 20), (0.8, 12), (0.6, 6), (0.0, 0)]
BUDGET_UNDECIDED_POINTS = 4

# R: pengurang (red flag)
RISK = {
    "budget_far_below": 15,        # batas atas budget < 60% harga property
    "budget_far_below_ratio": 0.6,
    "browsing_only": 10,           # tujuan "eksplorasi" dan timeline >6 bulan / eksplorasi
    "low_down_payment": 5,         # KPR dengan DP < 10%
}

# Ambang priority (skor 0-100). Hanya decision-support, bukan penolakan.
THRESHOLDS = {"high": 70, "medium": 40}

# ---------- Lead ----------
LEAD_STATUSES = [
    ("new", "New"),
    ("review", "Review"),
    ("qualified", "Qualified"),
    ("contacted", "Contacted"),
    ("viewing_scheduled", "Viewing Scheduled"),
    ("completed", "Completed"),
    ("closed", "Closed"),
]

NAME_MAX_LEN = 40
QUESTION_MAX_LEN = 500
TIMEZONE_OFFSET_HOURS = 7  # WIB, untuk tampilan waktu di dashboard

# ---------- Upload gambar ----------
MAX_UPLOAD_BYTES = 4 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"jpg", "png", "webp"}
