"""Kalkulator KPR (anuitas) dan format Rupiah."""


def monthly_payment(principal, annual_rate_pct, years):
    """M = P * r(1+r)^n / ((1+r)^n - 1). Bunga 0% ditangani terpisah."""
    n = int(years * 12)
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / n
    factor = (1 + r) ** n
    return principal * r * factor / (factor - 1)


def _num(value, lo, hi, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} tidak valid.")
    if not (lo <= number <= hi):
        raise ValueError(f"{label} harus antara {lo:g} dan {hi:g}.")
    return number


def calculate(price, dp_pct, years, rate_pct):
    """Validasi input lalu hitung simulasi. Raise ValueError jika tidak valid."""
    price = _num(price, 100_000_000, 100_000_000_000, "Harga properti")
    dp_pct = _num(dp_pct, 0, 90, "DP (%)")
    years = _num(years, 1, 30, "Tenor (tahun)")
    rate_pct = _num(rate_pct, 0, 30, "Bunga (%)")

    dp_amount = price * dp_pct / 100
    loan = price - dp_amount
    monthly = monthly_payment(loan, rate_pct, years)
    total_paid = monthly * int(years) * 12
    return {
        "price": round(price),
        "dp_pct": dp_pct,
        "dp_amount": round(dp_amount),
        "loan": round(loan),
        "years": int(years),
        "rate_pct": rate_pct,
        "monthly": round(monthly),
        "total_paid": round(total_paid),
        "total_interest": round(total_paid - loan),
    }


def rupiah(amount):
    return "Rp" + f"{int(amount):,}".replace(",", ".")
