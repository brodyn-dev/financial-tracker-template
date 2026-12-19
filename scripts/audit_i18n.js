/* Audit terjemahan BM utk satu page dashboard (disuntik oleh scripts/audit_i18n.py dlm mod BM). Tiga semakan:
   1) dict   : kunci dlm FT_I18N.en tanpa padanan dlm FT_I18N.ms (jatuh balik ke EN), atau nilai ms == en utk ayat berbilang perkataan.
   2) static : elemen [data-i18n] tanpa data-ms, atau data-ms == data-en utk ayat berbilang perkataan; [data-tooltip-en] tanpa -ms.
   3) runtime: teks kelihatan yg SAMA dlm paparan EN dan BM dan mengandungi perkataan Inggeris lazim (selepas ftSetLang('en') <-> 'ms').
              Data pengguna (penerangan transaksi, nama akaun/bank/produk) dikecualikan.
   Pulangan: {lang, dict:[...], static:[...], runtime:[{where,text}]}. */
(function () {
  var STOP = /\b(the|and|of|for|to|your|you|with|from|is|are|was|were|this|that|not|or|by|at|as|it|be|can|will|per|all|last|month|months|year|years|total|latest|upload|show|hide|more|less|view|add|none|missing|receipt|receipts|spending|income|expense|expenses|balance|statement|statements|bills?|no|yes|new|old|filed|paid|claimed|review|details|note|guide|only|every|each|than|higher|lower|same|days|day|week|average|biggest|saved|nothing)\b/i;
  var USER_DATA = '.desc, .fr-name, .acct-name, .tx-name, .cr-name, .bar-label, .acct-bank, .rc-name, [data-user], table.txn-table td, #txn-slot td, td.cat, .tx-catbtn';
  function words(s) { return (s.match(/[A-Za-z]{2,}/g) || []).length; }
  function esc(s) { return String(s).replace(/\s+/g, ' ').trim(); }

  var out = { lang: window.FT_LANG, dict: [], static: [], runtime: [], cats: [], stats: {} };
  var en = (window.FT_I18N && window.FT_I18N.en) || {}, ms = (window.FT_I18N && window.FT_I18N.ms) || {};
  Object.keys(en).forEach(function (k) {
    if (ms[k] === undefined) out.dict.push('TIADA ms: ' + k + ' = "' + esc(en[k]).slice(0, 50) + '"');
    else if (typeof en[k] === 'string' && ms[k] === en[k] && words(en[k]) >= 2 && STOP.test(en[k])) out.dict.push('SAMA: ' + k + ' = "' + esc(en[k]).slice(0, 50) + '"');
  });
  document.querySelectorAll('[data-i18n]').forEach(function (el) {
    var e = el.dataset.en, m = el.dataset.ms;
    if (e !== undefined && (m === undefined || m === '')) out.static.push('tiada data-ms: "' + esc(e).slice(0, 50) + '"');
    else if (e !== undefined && m === e && words(e) >= 2 && STOP.test(e)) out.static.push('data-ms == data-en: "' + esc(e).slice(0, 50) + '"');
  });
  document.querySelectorAll('[data-tooltip-en]').forEach(function (el) {
    if (!el.dataset.tooltipMs) out.static.push('tiada data-tooltip-ms: "' + esc(el.dataset.tooltipEn).slice(0, 50) + '"');
  });

  function collect() {
    var m = {}, w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      var n = w.currentNode, t = esc(n.textContent); if (t.length < 4) continue;
      var el = n.parentElement;
      if (!el || el.closest('script,style,noscript,[hidden],#__audit_out,.lang-toggle,.theme-toggle')) continue;
      var r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      var w2 = (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : el.tagName.toLowerCase());
      m[t] = m[t] || { where: w2, user: !!el.closest(USER_DATA), cat: !!el.closest('.cr-name, .bar-label, .tx-catbtn, td.cat, .tx-name') };
    }
    return m;
  }
  if (window.FT_LANG === 'ms' && typeof window.ftSetLang === 'function') {
    var M = collect();
    window.ftSetLang('en');
    var E = collect();
    window.ftSetLang('ms');
    out.stats.textsMs = Object.keys(M).length; out.stats.textsEn = Object.keys(E).length;
    out.stats.sameInBoth = Object.keys(M).filter(function (t) { return E[t]; }).length;
    Object.keys(M).forEach(function (t) {
      if (E[t] && M[t].cat && STOP.test(t) === false && /^[A-Za-z][A-Za-z &\/'.-]{2,}$/.test(t) && out.cats.indexOf(t) < 0) out.cats.push(t);
      if (E[t] && !M[t].user && !E[t].user && STOP.test(t) && words(t) >= 1) out.runtime.push({ where: M[t].where, text: t.slice(0, 80) });
    });
  }
  out.stats.enKeys = Object.keys(en).length; out.stats.msKeys = Object.keys(ms).length; out.stats.staticEls = document.querySelectorAll('[data-i18n]').length;
  return out;
})();
