"""Qualification: validasi jawaban + scoring rule-based  S = B + T + I + C + V - R.

Murni Python tanpa dependensi Flask. Semua bobot/ambang ada di config.py.
Skor hanya decision-support untuk agent; client tidak melihat angkanya.
"""
import re

from config import (
    BUDGET_MAX, BUDGET_RATIO_POINTS, BUDGET_UNDECIDED_POINTS, NAME_MAX_LEN,
    QUESTION_MAX_LEN, QUESTIONS, RISK, THRESHOLDS,
)

# Priority internal -> label untuk agent. Tier "review" = perlu dicek manual (bukan ditolak).
PRIORITIES = {
    "high": "High Priority",
    "medium": "Medium Priority",
    "review": "Review",
}

# Teks untuk client (tanpa angka/label internal)
CLIENT_COPY = {
    "high": {
        "headline": "Terima kasih, Anda siap melangkah.",
        "body": "Agent kami akan segera menghubungi Anda via WhatsApp untuk menjadwalkan viewing.",
        "cta": "Chat Agent Sekarang",
        "intro": "Booking / jadwal viewing",
    },
    "medium": {
        "headline": "Terima kasih, kebutuhan Anda sudah kami terima.",
        "body": "Agent kami akan menghubungi Anda via WhatsApp untuk mendiskusikan opsi terbaik.",
        "cta": "Konsultasikan Kebutuhan Saya",
        "intro": "Konsultasi kebutuhan",
    },
    "review": {
        "headline": "Terima kasih, data Anda sudah kami terima.",
        "body": "Tidak masalah masih eksplorasi. Agent kami akan menghubungi Anda, atau Anda bisa bertanya langsung.",
        "cta": "Tanya Agent via WhatsApp",
        "intro": "Tanya informasi",
    },
}


def _question(qid):
    return next(q for q in QUESTIONS if q["id"] == qid)


def is_visible(question, answers):
    """Pertanyaan tampil jika show_if terpenuhi (atau tidak ada show_if)."""
    cond = question.get("show_if")
    if not cond:
        return True
    return all(answers.get(k) in allowed for k, allowed in cond.items())


def clean_name(raw):
    """Sanitasi nama: buang simbol aneh, rapikan spasi, batasi panjang."""
    text = re.sub(r"[^\w\s.'-]", "", str(raw or ""), flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()[:NAME_MAX_LEN]


def normalize_whatsapp(raw):
    """Ubah input nomor ke format wa.me (62xxxxxxxxxx). Return None jika tidak valid.

    Terima: 08123456789, +62 812-3456-789, 62812..., 812...
    """
    digits = re.sub(r"[\s().-]", "", str(raw or ""))
    if digits.startswith("+"):
        digits = digits[1:]
    if not digits.isdigit():
        return None
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    if not (9 <= len(digits) <= 15) or digits.startswith("0"):
        return None
    return digits


def clean_extra(raw):
    """Pertanyaan tambahan (opsional): buang karakter kontrol, batasi panjang."""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(raw or "")).strip()
    return text[:QUESTION_MAX_LEN]


def validate(payload):
    """Return (data, error). data = {answers, name, whatsapp, extra_question}.

    Hanya menerima nilai yang ada di daftar opsi; pertanyaan cabang hanya
    diwajibkan jika kondisinya terpenuhi.
    """
    if not isinstance(payload, dict):
        return None, "Data tidak valid."
    answers = {}
    for q in QUESTIONS:  # berurutan agar show_if memakai jawaban sebelumnya
        if not is_visible(q, answers):
            continue
        value = payload.get(q["id"])
        if value not in {opt[0] for opt in q["options"]}:
            return None, f"Mohon lengkapi: {q['title']}"
        answers[q["id"]] = value
    name = clean_name(payload.get("name"))
    if len(name) < 2:
        return None, "Mohon isi nama Anda."
    whatsapp = normalize_whatsapp(payload.get("whatsapp"))
    if not whatsapp:
        return None, "Nomor WhatsApp tidak valid. Contoh: 081234567890."
    return {
        "answers": answers, "name": name, "whatsapp": whatsapp,
        "extra_question": clean_extra(payload.get("extra_question")),
    }, None


def _points(qid, value):
    for opt in _question(qid)["options"]:
        if opt[0] == value:
            return opt[2]
    return 0


def _budget_ratio(answers, price):
    upper = BUDGET_MAX.get(answers["budget"])
    return None if upper is None or not price else upper / price


def score(answers, price):
    """Hitung S dan rinciannya. Return (total 0-100, breakdown dict I/B/T/C/V/R)."""
    ratio = _budget_ratio(answers, price)
    if ratio is None:
        b = BUDGET_UNDECIDED_POINTS
    else:
        b = next(pts for min_ratio, pts in BUDGET_RATIO_POINTS if ratio >= min_ratio)

    c = _points("payment", answers["payment"])
    if "kpr_dp" in answers:
        c += _points("kpr_dp", answers["kpr_dp"])

    r = 0
    if ratio is not None and ratio < RISK["budget_far_below_ratio"]:
        r += RISK["budget_far_below"]
    if answers["purpose"] == "eksplorasi" and answers["timeline"] in ("eksplorasi", ">6bln"):
        r += RISK["browsing_only"]
    if answers.get("kpr_dp") == "<10":
        r += RISK["low_down_payment"]

    parts = {
        "I": _points("purpose", answers["purpose"]),
        "B": b,
        "T": _points("timeline", answers["timeline"]),
        "C": c,
        "V": _points("viewing", answers["viewing"]),
        "R": r,
    }
    total = parts["B"] + parts["T"] + parts["I"] + parts["C"] + parts["V"] - parts["R"]
    return max(0, min(100, total)), parts


def priority_for(total):
    if total >= THRESHOLDS["high"]:
        return "high"
    if total >= THRESHOLDS["medium"]:
        return "medium"
    return "review"


def qualify(answers, price):
    """Hasil lengkap untuk disimpan sebagai lead."""
    total, breakdown = score(answers, price)
    return {
        "score": total,
        "breakdown": breakdown,
        "priority": priority_for(total),
        "wants_kpr": answers["payment"] in ("kpr", "kombinasi"),
    }
