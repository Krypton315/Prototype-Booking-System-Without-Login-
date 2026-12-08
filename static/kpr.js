// Kalkulator KPR: perhitungan dilakukan di server (kpr.py), satu sumber kebenaran.
(function () {
  const $ = (id) => document.getElementById(id);
  const calc = $("calc");
  const rp = (n) => "Rp" + Math.round(n).toLocaleString("id-ID");

  $("calcBtn").addEventListener("click", async () => {
    $("calcError").textContent = "";
    const body = {
      price: $("price").value, dp_pct: $("dp").value,
      years: $("years").value, rate_pct: $("rate").value,
    };
    try {
      const res = await fetch(`/api/kpr/${calc.dataset.token}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) { $("calcError").textContent = data.error || "Input tidak valid."; return; }
      $("oLoan").textContent = rp(data.sim.loan);
      $("oMonthly").textContent = rp(data.sim.monthly);
      $("oTotal").textContent = rp(data.sim.total_paid);
      $("calcOut").hidden = false;
      $("waSim").href = data.wa_url;
      $("waSim").hidden = false;
    } catch (err) {
      $("calcError").textContent = "Koneksi bermasalah. Coba lagi.";
    }
  });
})();
