// Wizard qualification: satu pertanyaan per langkah; cabang ditentukan oleh show_if.
// Langkah terakhir = kontak (nama, WhatsApp, pertanyaan opsional). Skor dihitung di server.
(function () {
  const wizard = document.getElementById("wizard");
  const questions = JSON.parse(document.getElementById("questions-data").textContent);
  const answers = {};
  let index = 0;

  const $ = (id) => document.getElementById(id);
  const el = {
    bar: $("bar"), count: $("count"), title: $("title"), subtitle: $("subtitle"),
    options: $("options"), form: $("contactForm"), name: $("nameInput"), wa: $("waInput"),
    extra: $("extraInput"), hp: $("website"), submit: $("submitBtn"), error: $("error"), back: $("back"),
    pane: $("stepPane"), progress: $("progress"),
  };

  // UI saja: transisi ringan antarlangkah (dilewati jika pengguna memilih reduced motion).
  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function animateIn() {
    if (reduceMotion || !el.pane) return;
    el.pane.classList.remove("is-entering");
    void el.pane.offsetWidth;
    el.pane.classList.add("is-entering");
  }

  const isVisible = (q) =>
    !q.show_if || Object.entries(q.show_if).every(([k, allowed]) => allowed.includes(answers[k]));

  const steps = () => [...questions.filter(isVisible), { id: "contact" }];

  function render() {
    const list = steps();
    const q = list[index];
    el.error.textContent = "";
    el.count.textContent = `Langkah ${index + 1} dari ${list.length}`;
    const pct = ((index + 1) / list.length) * 100;
    el.bar.style.width = `${pct}%`;
    if (el.progress) el.progress.setAttribute("aria-valuenow", String(Math.round(pct)));
    animateIn();
    el.back.style.visibility = index === 0 ? "hidden" : "visible";
    el.options.innerHTML = "";

    if (q.id === "contact") {
      el.title.textContent = "Ke mana agent boleh menghubungi Anda?";
      el.subtitle.textContent = "Cukup nama dan nomor WhatsApp. Tidak perlu data lain.";
      el.form.hidden = false;
      el.name.focus();
      return;
    }
    el.form.hidden = true;
    el.title.textContent = q.title;
    el.subtitle.textContent = q.subtitle || "";
    q.options.forEach(([value, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "option" + (answers[q.id] === value ? " selected" : "");
      btn.textContent = label;
      btn.addEventListener("click", () => choose(q.id, value));
      el.options.appendChild(btn);
    });
  }

  function choose(id, value) {
    answers[id] = value;
    // Buang jawaban cabang yang tidak lagi relevan (mis. ganti KPR -> Cash)
    questions.forEach((q) => { if (!isVisible(q)) delete answers[q.id]; });
    index += 1;
    render();
  }

  el.back.addEventListener("click", () => { if (index > 0) { index -= 1; render(); } });

  el.form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (el.submit.disabled) return;
    const body = {
      ...answers, name: el.name.value.trim(), whatsapp: el.wa.value.trim(),
      extra_question: el.extra.value.trim(), website: el.hp.value,
    };
    if (body.name.length < 2) { el.error.textContent = "Mohon isi nama Anda."; return; }
    if (!/^[+\d][\d\s().-]{7,}$/.test(body.whatsapp)) { el.error.textContent = "Mohon isi nomor WhatsApp yang valid."; return; }
    el.submit.disabled = true;
    try {
      const res = await fetch(wizard.dataset.submitUrl, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) { el.error.textContent = data.error || "Terjadi kesalahan."; el.submit.disabled = false; return; }
      window.location.href = data.redirect;
    } catch (err) {
      el.error.textContent = "Koneksi bermasalah. Coba lagi.";
      el.submit.disabled = false;
    }
  });

  render();
})();
