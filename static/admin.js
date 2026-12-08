// UI admin: salin booking link, panel filter lead, pratinjau foto property.
// Tidak ada business logic di sini.

// Tombol salin booking link (input readonly berada di sebelah tombol, dalam parent yang sama).
document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const input = btn.parentElement.querySelector("input");
    if (!input) return;
    try { await navigator.clipboard.writeText(input.value); }
    catch (e) { input.select(); document.execCommand("copy"); }
    const label = btn.querySelector(".copy-label") || btn;
    const old = label.textContent;
    label.textContent = "Tersalin";
    btn.classList.add("is-done");
    setTimeout(() => { label.textContent = old; btn.classList.remove("is-done"); }, 1500);
  });
});

// Panel filter lead: selalu terbuka di desktop, bisa dilipat di ponsel. Filter diterapkan saat pilihan berubah.
(function () {
  const panel = document.getElementById("filterPanel");
  const form = document.getElementById("filterForm");
  if (!panel || !form) return;
  const mq = window.matchMedia("(min-width: 900px)");
  const sync = () => { if (mq.matches) panel.open = true; };
  sync();
  (mq.addEventListener ? mq.addEventListener("change", sync) : mq.addListener(sync));
  form.querySelectorAll("select").forEach((s) => s.addEventListener("change", () => form.submit()));
})();

// Pratinjau foto sebelum diunggah.
(function () {
  const input = document.getElementById("imageInput");
  const preview = document.getElementById("imagePreview");
  if (!input || !preview) return;
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file || !file.type.startsWith("image/")) { preview.hidden = true; return; }
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
  });
})();
