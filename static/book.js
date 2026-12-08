// Bar CTA mengambang di ponsel: muncul setelah tombol hero keluar layar, sembunyi saat CTA akhir terlihat.
(function () {
  const bar = document.getElementById("stickyCta");
  const hero = document.getElementById("heroCta");
  const band = document.getElementById("ctaBand");
  if (!bar || !hero || !("IntersectionObserver" in window)) return;
  let heroVisible = true, bandVisible = false;
  const update = () => {
    const show = !heroVisible && !bandVisible;
    bar.classList.toggle("is-on", show);
    bar.setAttribute("aria-hidden", show ? "false" : "true");
    bar.querySelector("a").tabIndex = show ? 0 : -1;
  };
  new IntersectionObserver((e) => { heroVisible = e[0].isIntersecting; update(); }).observe(hero);
  if (band) new IntersectionObserver((e) => { bandVisible = e[0].isIntersecting; update(); }).observe(band);
})();
