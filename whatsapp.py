"""Pesan WhatsApp terstruktur dan URL wa.me. WhatsApp hanya sebagai communication layer."""
from urllib.parse import quote

from config import AGENT, QUESTIONS
from kpr import rupiah


def label(question_id, value):
    """Label tampilan dari value jawaban (fallback ke value mentah)."""
    for q in QUESTIONS:
        if q["id"] == question_id:
            for opt in q["options"]:
                if opt[0] == value:
                    return opt[1]
    return value


def answer_rows(answers):
    """[(judul pertanyaan, label jawaban)] sesuai urutan pertanyaan, untuk tampilan dashboard."""
    return [(q["title"], label(q["id"], answers[q["id"]])) for q in QUESTIONS if q["id"] in answers]


def build_url(number, message):
    return f"https://wa.me/{number}?text={quote(message)}"


# ---- Client -> Agent (halaman hasil untuk client) ----
def build_client_message(lead, prop, intro, simulation=None):
    answers = lead["answers"]
    lines = [
        f"Halo {AGENT['agent_name']}, saya {lead['name']}.",
        f"Saya tertarik dengan properti {prop['name']} ({prop['location']}).",
        "",
        f"Keperluan: {intro}",
        "",
        "Data kebutuhan saya:",
        f"- Tujuan: {label('purpose', answers['purpose'])}",
        f"- Budget: {label('budget', answers['budget'])}",
        f"- Timeline: {label('timeline', answers['timeline'])}",
        f"- Pembayaran: {label('payment', answers['payment'])}",
    ]
    if "kpr_dp" in answers:
        lines.append(f"- Dana DP: {label('kpr_dp', answers['kpr_dp'])}")
    lines.append(f"- Waktu viewing/konsultasi: {label('viewing', answers['viewing'])}")
    if lead.get("extra_question"):
        lines += ["", f"Pertanyaan: {lead['extra_question']}"]
    if simulation:
        lines += [
            "",
            "Simulasi KPR (estimasi):",
            f"- Harga: {rupiah(simulation['price'])}",
            f"- DP: {simulation['dp_pct']:g}% ({rupiah(simulation['dp_amount'])})",
            f"- Tenor: {simulation['years']} tahun, bunga {simulation['rate_pct']:g}%",
            f"- Cicilan per bulan: {rupiah(simulation['monthly'])}",
        ]
    lines += ["", "Terima kasih."]
    return "\n".join(lines)


# ---- Agent -> Client (tombol di detail lead) ----
def build_agent_message(lead):
    lines = [
        f"Halo {lead['name']}, saya {AGENT['agent_name']} dari {AGENT['name']}.",
        f"Terima kasih sudah tertarik dengan {lead['property_name']} ({lead['property_location']}).",
    ]
    if lead.get("extra_question"):
        lines.append(f"Terkait pertanyaan Anda: \"{lead['extra_question']}\" — dengan senang hati saya bantu jawab.")
    viewing = lead["answers"].get("viewing")
    if viewing in ("minggu-ini", "2-minggu", "bulan-depan"):
        lines.append(f"Anda tertarik viewing ({label('viewing', viewing).lower()}). Kapan waktu yang paling nyaman?")
    else:
        lines.append("Boleh saya tahu informasi apa yang ingin Anda ketahui lebih lanjut?")
    return "\n".join(lines)
