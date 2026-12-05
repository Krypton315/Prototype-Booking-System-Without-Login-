// Tombol salin booking link.
document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const input = btn.parentElement.querySelector("input");
    try { await navigator.clipboard.writeText(input.value); }
    catch (e) { input.select(); document.execCommand("copy"); }
    const old = btn.textContent;
    btn.textContent = "Tersalin";
    setTimeout(() => { btn.textContent = old; }, 1500);
  });
});
