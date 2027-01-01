/* Spending typed in the app. api/entries.js sets window.FT_ENTRIES = records not yet in the published pages, then calls ftEntriesReady.
   Pages never wait for it: they draw the published figures, and draw again (window.ftRedraw) only when that list changes them.
   Without that server (pages opened from a file or the local nginx) the "Add spending" button stays hidden. */
(function () {
  var SENT = 'ftSent', ONLINE = 'ftOnline', ops = {}, ids = [], D = null, all = [], merge = null;
  // Whether the server answered earlier in this tab, so the button is there from the start on the next pages.
  var online = false;
  try { online = sessionStorage.getItem(ONLINE) === '1'; } catch (e) { /* found out when the list arrives */ }

  // Records sent from this tab in the last 10 minutes: the online list can be a few seconds behind.
  function sent() {
    try { return (JSON.parse(sessionStorage.getItem(SENT)) || []).filter(function (o) { return o.rev > Date.now() - 600000; }); } catch (e) { return []; }
  }
  function collect() {
    ops = {};
    (window.FT_ENTRIES || []).concat(online ? sent() : []).forEach(function (o) { if (!ops[o.id] || ops[o.id].rev < o.rev) ops[o.id] = o; });
    ids = Object.keys(ops);
  }
  function state() { return online + ids.map(function (id) { return id + ops[id].rev; }).sort().join(); }
  collect();

  // The list arrived, or there is no server to send it.
  window.ftEntriesReady = function () {
    var before = state();
    online = Array.isArray(window.FT_ENTRIES);
    try { if (online) sessionStorage.setItem(ONLINE, '1'); else sessionStorage.removeItem(ONLINE); } catch (e) { /* only costs the button a moment */ }
    collect(); showButton();
    if (state() === before || !merge) return;
    merge();
    if (window.ftRedraw) window.ftRedraw();
  };

  // data.transactions rows: [date, category, in, out, description, own transfer]; data.ids runs parallel when present.
  window.ftMergeEntries = function (data) {
    data.receiptLinks = {};
    var base = data.transactions.map(function (t, i) {   // unpack what _txn_data_js (ft_render.py) packed
      var files = data.receipts[i];
      if (files) data.receiptLinks[t[0] + '|' + t[4] + '|' + t[3].toFixed(2)] = files.map(function (p) { return 'receipts/' + p; });
      return [t[0], data.cats[t[1]], t[2], t[3], t[4], t[5] === 1];
    }), baseIds = data.ids;
    D = data;
    merge = function () { data.transactions = base; data.ids = baseIds; mergeRows(data); };
    merge();
  };
  function mergeRows(data) {
    all = data.transactions;
    if (!ids.length) return;
    var key = data.ids || all.map(function () { return ''; });
    var rows = all.map(function (t, i) { return [t, key[i]]; });
    ids.forEach(function (id) {
      var o = ops[id], p = data.posted[id];
      if (p) {
        for (var i = 0; i < rows.length; i++) {
          var t = rows[i][0];
          if (rows[i][1] === id || (!rows[i][1] && t[0] === p[0] && t[1] === p[1] && t[3] === p[2] && t[4] === p[3])) { rows.splice(i, 1); break; }
        }
      }
      if (!o.deleted) rows.push([[o.date, o.cat, 0, o.amount, o.desc, false], id]);
    });
    rows.sort(function (a, b) { return a[0][0] < b[0][0] ? -1 : (a[0][0] > b[0][0] ? 1 : 0); });
    all = data.transactions = rows.map(function (r) { return r[0]; });
    if (data.ids) data.ids = rows.map(function (r) { return r[1]; });
  }

  // Patterns page: daily and category totals instead of rows.
  window.ftMergeTotals = function (data) {
    var base = JSON.stringify([data.days, data.cats, data.latest]);
    merge = function () { var b = JSON.parse(base); data.days = b[0]; data.cats = b[1]; data.latest = b[2]; mergeTotals(data); };
    merge();
  };
  function mergeTotals(data) {
    function add(date, cat, v) {
      if (data.income.indexOf(cat) >= 0) return;
      data.days[date] = (data.days[date] || 0) + v;
      var c = data.cats[cat] = data.cats[cat] || {}, m = date.slice(0, 7);
      c[m] = (c[m] || 0) + v;
      if (data.days[date] < 0.005) delete data.days[date];
      if (c[m] < 0.005) delete c[m];
      if (!Object.keys(c).length) delete data.cats[cat];
    }
    ids.forEach(function (id) {
      var o = ops[id], p = data.posted[id];
      if (p) add(p[0], p[1], -p[2]);
      if (o.deleted) return;
      add(o.date, o.cat, o.amount);
      if (o.date > data.latest) data.latest = o.date;
    });
  }

  // The entry as it is now, or null when the id is not typed spending (or cannot be edited here).
  window.ftEntry = function (id) {
    if (!online || !D || !/^en-/.test(id)) return null;
    if (ops[id]) return ops[id].deleted ? null : ops[id];
    var p = D.posted[id];
    return p ? { id: id, date: p[0], cat: p[1], amount: p[2], desc: p[3], pay: p[4] } : null;
  };

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function today() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function newId() {
    var d = new Date(), c = 'abcdefghijklmnopqrstuvwxyz0123456789', r = crypto.getRandomValues(new Uint8Array(6)), s = '';
    for (var i = 0; i < 6; i++) s += c.charAt(r[i] % 36);
    return 'en-' + today().replace(/-/g, '') + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds()) + '-' + s;
  }

  var dlg = null, f = {}, cur = null, added = false, warned = '';
  function make(tag, props, kids) {
    var e = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) { e[k] = props[k]; });
    (kids || []).forEach(function (k) { e.appendChild(k); });
    return e;
  }
  function field(key, el) { return make('label', { className: 'sg-row' }, [make('span', { textContent: window.ftT(key) }), el]); }
  function button(key, cls, fn) { var b = make('button', { type: 'button', className: cls, textContent: window.ftT(key) }); b.addEventListener('click', fn); return b; }

  function fillCategories(sel, chosen) {
    var count = {};
    all.slice(-400).forEach(function (t) { count[t[1]] = (count[t[1]] || 0) + 1; });
    var cats = D.spendCategories.slice();
    if (chosen && cats.indexOf(chosen) < 0) cats.push(chosen);
    function byLabel(a, b) { return window.ftCatLabel(a) < window.ftCatLabel(b) ? -1 : 1; }
    var top = cats.filter(function (c) { return count[c]; }).sort(function (a, b) { return count[b] - count[a]; }).slice(0, 6);
    sel.appendChild(make('option', { value: '', textContent: window.ftT('enPick') }));
    [['enOften', top], ['enAll', cats.filter(function (c) { return top.indexOf(c) < 0; }).sort(byLabel)]].forEach(function (g) {
      if (!g[1].length) return;
      sel.appendChild(make('optgroup', { label: window.ftT(g[0]) }, g[1].map(function (c) { return make('option', { value: c, textContent: window.ftCatLabel(c) }); })));
    });
    sel.value = chosen || '';
  }

  function open(entry) {
    cur = { id: entry ? entry.id : newId(), edit: !!entry }; added = false; warned = '';
    if (dlg) dlg.remove();
    f = {
      amount: make('input', { type: 'text', inputMode: 'decimal', autocomplete: 'off', maxLength: 12, placeholder: '0.00', value: entry ? entry.amount.toFixed(2) : '' }),
      desc: make('input', { type: 'text', autocomplete: 'off', maxLength: 80, placeholder: window.ftT('enDescEg'), value: entry ? entry.desc.slice(0, 80) : '' }),
      cat: make('select'), date: make('input', { type: 'date', max: today(), value: entry ? entry.date : today() }),
      pay: make('select', {}, [make('option', { value: 'bank', textContent: window.ftT('enBank') }), make('option', { value: 'cash', textContent: window.ftT('enCash') })]),
      status: make('div', { className: 'en-status' })
    };
    f.status.setAttribute('role', 'status');
    fillCategories(f.cat, entry && entry.cat); f.pay.value = entry ? entry.pay : 'bank';
    f.save = button('enSave', 'up-btn', function () { save(false); });
    f.more = cur.edit ? button('enDelete', 'fp-btn en-del', remove) : button('enMore', 'fp-btn', function () { save(true); });
    dlg = make('dialog', { id: 'en-dlg' }, [
      make('h2', { id: 'en-title', textContent: window.ftT(cur.edit ? 'enEdit' : 'enAdd') }),
      field('enAmount', f.amount), field('enDesc', f.desc), field('enCat', f.cat), field('enDate', f.date), field('enPay', f.pay), f.status,
      make('div', { className: 'sg-actions' }, [button('sgCancel', 'fp-btn', function () { dlg.close(); }), f.more, f.save])]);
    dlg.setAttribute('aria-labelledby', 'en-title');
    dlg.addEventListener('close', function () { if (added) location.reload(); });
    dlg.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); save(false); } });
    document.body.appendChild(dlg);
    dlg.showModal(); f.amount.focus();
  }
  window.ftOpenEntry = open;

  function say(text, el) { f.status.textContent = text; if (el) el.focus(); }
  function busy(on) { f.save.disabled = f.more.disabled = on; }

  function send(body, then) {
    var rev = Date.now(), name = cur.id + '.' + rev;
    busy(true); say(window.ftT('enSending'));
    fetch('api/entries/' + name + '.json', { method: 'PUT', headers: { 'X-FT': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) {
        if (r.status !== 201) throw new Error('http ' + r.status);
        body.id = cur.id; body.rev = rev; added = true;
        try { sessionStorage.setItem(SENT, JSON.stringify(sent().concat([body]))); } catch (e) { /* the online list still has it */ }
        busy(false); then();
      })
      .catch(function () { busy(false); say(window.ftT('enFail')); });
  }

  function save(more) {
    var raw = f.amount.value.replace(/\s|RM/gi, '').replace(/,(?=\d{3}(\D|$))/g, '');
    var amount = /^\d+(\.\d{1,2})?$/.test(raw) ? parseFloat(raw) : 0, desc = f.desc.value.trim();
    if (!(amount > 0 && amount <= 1000000)) { say(window.ftT('enBadAmount'), f.amount); return; }
    if (!desc) { say(window.ftT('enBadDesc'), f.desc); return; }
    if (!f.cat.value) { say(window.ftT('enBadCat'), f.cat); return; }
    if (!f.date.value || f.date.value < '2000-01-01' || f.date.value > today()) { say(window.ftT('enBadDate'), f.date); return; }
    // Same amount and category within 3 days may be the same payment (for example already in a bank statement): ask once.
    // Lain-lain = a bank row nobody has sorted yet, so it can be anything.
    var same = cur.edit ? null : all.filter(function (t) {
      return Math.abs(t[3] - amount) < 0.005 && !t[5] && (t[1] === f.cat.value || t[1] === 'Lain-lain') && Math.abs(new Date(t[0]) - new Date(f.date.value)) <= 3 * 864e5;
    }).pop(), sig = f.date.value + amount;
    if (same && warned !== sig) { warned = sig; say(window.ftFmt('enSame', ['RM ' + amount.toFixed(2), same[0], same[4].slice(0, 40)])); return; }
    var body = { date: f.date.value, amount: amount, desc: desc, cat: f.cat.value, pay: f.pay.value };
    send(body, function () {
      if (!more) { dlg.close(); return; }
      all = all.concat([[body.date, body.cat, 0, body.amount, body.desc, false]]);
      cur = { id: newId(), edit: false }; warned = '';
      f.amount.value = ''; f.desc.value = '';   // date, category and payment usually repeat on one receipt
      say(window.ftFmt('enSaved', [body.desc]), f.amount);
    });
  }

  function remove() {
    if (warned !== 'del') { warned = 'del'; say(window.ftT('enSure')); return; }
    send({ deleted: true }, function () { dlg.close(); });
  }

  function showButton() { var b = document.getElementById('en-add'); if (b) b.hidden = !online; }
  document.addEventListener('DOMContentLoaded', function () {
    var b = document.getElementById('en-add');
    if (b) b.addEventListener('click', function () { open(null); });
    showButton();
  });

  // Coming from another page of the app: keep showing that page until this one is complete, then fade (base.css).
  if (window.navigation && navigation.activation && navigation.activation.from) {
    var wait = document.createElement('link'); wait.rel = 'expect'; wait.href = '#page-end'; wait.setAttribute('blocking', 'render');
    document.head.appendChild(wait);
  }
})();
