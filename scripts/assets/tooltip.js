
<div id="viz-tooltip"></div>
<script>
(function () {
  var tip = document.getElementById('viz-tooltip');
  function show(el) {
    var t = el.getAttribute('data-tooltip') || '';
    if (!t) { tip.style.display = 'none'; return; }   // tooltip dibuang dlm mod privasi
    tip.textContent = t;
    tip.style.display = 'block';
  }
  function hide() { tip.style.display = 'none'; }
  function move(e) {
    var x = e.clientX, y = e.clientY;
    tip.style.left = Math.min(x + 14, window.innerWidth - 290) + 'px';
    tip.style.top = Math.max(y - 10, 8) + 'px';
  }
  function wire(root) {
    (root || document).querySelectorAll('[data-tooltip]').forEach(function (el) {
      if (el.dataset.ttWired) return;
      el.dataset.ttWired = '1';
      el.setAttribute('tabindex', '0');
      el.addEventListener('pointerenter', function () { show(el); });
      el.addEventListener('pointermove', move);
      el.addEventListener('pointerleave', hide);
      el.addEventListener('focus', function (e) { show(el); move(e); });
      el.addEventListener('blur', hide);
    });
  }
  window.wireTooltips = wire;
  wire();
})();
</script>
