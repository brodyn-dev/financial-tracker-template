
<script>
(function () {
  window.ftApplyStaticI18n();
  document.documentElement.classList.remove('i18n-wait');
  document.querySelectorAll('.lang-btn[data-lang]').forEach(function (b) {
    b.classList.toggle('active', b.dataset.lang === window.FT_LANG);
    b.addEventListener('click', function () { window.ftSetLang(this.dataset.lang); });
  });
  function syncTheme() {
    var t = document.documentElement.getAttribute('data-theme');
    document.querySelectorAll('.theme-btn').forEach(function (b) {
      b.classList.toggle('active', b.dataset.themeChoice === t);
      b.setAttribute('aria-pressed', b.dataset.themeChoice === t ? 'true' : 'false');
    });
  }
  document.querySelectorAll('.theme-btn').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = this.dataset.themeChoice;
      localStorage.setItem('fintrack_theme', t);
      window.ftApplyTheme(t);
      syncTheme();
    });
  });
  syncTheme();
  // Phone: "More" sheet (other pages, theme, language). A tap outside the sheet closes it.
  var sheet = document.getElementById('more-dlg'), mb = document.getElementById('nav-more');
  if (sheet && mb && sheet.showModal) {
    mb.addEventListener('click', function () { if (!sheet.open) sheet.showModal(); });
    document.getElementById('more-x').addEventListener('click', function () { sheet.close(); });
    sheet.addEventListener('click', function (e) { if (e.target === sheet) sheet.close(); });
  }
  var pb = document.getElementById('privacy-btn');
  if (pb) {
    function syncPrivacy() {
      var on = document.documentElement.classList.contains('privacy');
      pb.classList.toggle('active', on); pb.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    pb.addEventListener('click', function () {
      var on = document.documentElement.classList.toggle('privacy');
      try { localStorage.setItem('ftPrivacy', on ? '1' : '0'); } catch (e) {}
      syncPrivacy();
    });
    syncPrivacy();
  }

  // Mod privasi: buang tooltip (title / data-tooltip) yg memuatkan amaun atau berada dlm elemen yg dikaburkan (Round 180).
  // Asal disimpan dlm data-ft-title / data-ft-tooltip & dipulihkan bila mod dimatikan. Pemerhati menangkap kandungan yg dirender kemudian.
  (function () {
    var root = document.documentElement;
    var MONEY = /(^|[^\w])[-+]?RM\s?-?\d|\d[\d,]*\.\d{2}(?!\d)/;
    var ATTRS = [['title', 'data-ft-title'], ['data-tooltip', 'data-ft-tooltip']];
    var busy = false;
    function scrub(scope) {
      busy = true;
      ATTRS.forEach(function (a) {
        (scope || document).querySelectorAll('[' + a[0] + ']').forEach(function (el) {
          var v = el.getAttribute(a[0]) || '';
          if (el.id === 'viz-tooltip') return;
          if (MONEY.test(v) || el.closest('.desc, .amt, .priv, .bar-amount')) { el.setAttribute(a[1], v); el.removeAttribute(a[0]); }
        });
      });
      busy = false;
    }
    function restore() {
      busy = true;
      ATTRS.forEach(function (a) {
        document.querySelectorAll('[' + a[1] + ']').forEach(function (el) { el.setAttribute(a[0], el.getAttribute(a[1])); el.removeAttribute(a[1]); });
      });
      busy = false;
      if (window.wireTooltips) window.wireTooltips();
    }
    function sync() { if (root.classList.contains('privacy')) scrub(); else restore(); }
    new MutationObserver(function (ms) {
      if (busy || !root.classList.contains('privacy')) return;
      scrub();
    }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['title', 'data-tooltip'] });
    new MutationObserver(sync).observe(root, { attributes: true, attributeFilter: ['class'] });
    sync();
  })();
})();
</script>
