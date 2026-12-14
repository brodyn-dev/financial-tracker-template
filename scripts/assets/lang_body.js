
<script>
(function () {
  window.ftApplyStaticI18n();
  document.querySelectorAll('.lang-btn[data-lang]').forEach(function (b) {
    b.classList.toggle('active', b.dataset.lang === window.FT_LANG);
    b.addEventListener('click', function () { window.ftSetLang(this.dataset.lang); });
  });
  function syncTheme() {
    var t = document.documentElement.getAttribute('data-theme');
    document.querySelectorAll('.theme-btn').forEach(function (b) {
      b.classList.toggle('active', b.dataset.themeChoice === t);
    });
  }
  document.querySelectorAll('.theme-btn').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = this.dataset.themeChoice;
      localStorage.setItem('fintrack_theme', t);
      document.documentElement.setAttribute('data-theme', t);
      syncTheme();
    });
  });
  syncTheme();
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
})();
</script>
