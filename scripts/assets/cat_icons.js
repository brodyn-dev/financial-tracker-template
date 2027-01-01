/* Category icons: one hand-drawn line set on a 24px grid, same stroke as the sidebar icons. Decorative only (aria-hidden);
   the category name always stays next to the icon. Related categories share an icon; unknown categories get the tag. */
(function () {
  var P = {
    food: 'M5 3v5a3 3 0 0 0 6 0V3M8 3v18M18 21V3c-2.5 1.5-4 4-4 7v3h4',
    fuel: 'M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M7 7h4v4H7zM14 12h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V9l-3-3',
    toll: 'M4 9h5v12H4zM2 21h9M9 12l12-7M13 9.7l1.2 2.1M17 7.3l1.2 2.1',
    bus: 'M5 4h14a1 1 0 0 1 1 1v12H4V5a1 1 0 0 1 1-1zM4 11h16M7 17v3M17 17v3M8 14h.01M16 14h.01',
    bolt: 'M13 3L5 14h6l-1 7 8-11h-6z',
    drop: 'M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z',
    wifi: 'M3 9a13 13 0 0 1 18 0M6 12.5a8.5 8.5 0 0 1 12 0M9 16a4 4 0 0 1 6 0M12 19.5h.01',
    phone: 'M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11 18h2',
    glass: 'M6 4h12l-1.5 16h-9zM7 11h10',
    bottle: 'M10 7V5a2 2 0 0 1 4 0v2M7 7h10v3H7zM8 10v9a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2v-9M8 14h3M8 17h3',
    bill: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6',
    cart: 'M3 4h2l2.5 11h10L20 7H6M9 20h.01M17 20h.01',
    bag: 'M5 8h14l1 13H4zM9 11V7a3 3 0 0 1 6 0v4',
    dumbbell: 'M7 7v10M17 7v10M4 9.5v5M20 9.5v5M7 12h10',
    ticket: 'M4 6h16v4a2 2 0 0 0 0 4v4H4v-4a2 2 0 0 0 0-4zM14 6v12',
    briefcase: 'M4 8h16v12H4zM9 8V5h6v3M4 13h16',
    repeat: 'M4 12a8 8 0 0 1 13.7-5.6L20 8.5M20 4v4.5h-4.5M20 12a8 8 0 0 1-13.7 5.6L4 15.5M4 20v-4.5h4.5',
    shield: 'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z',
    cross: 'M9 4h6v5h5v6h-5v5H9v-5H4V9h5z',
    scissors: 'M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM8.2 8.2L20 20M8.2 15.8L20 4',
    vault: 'M4 4h16v15H4zM12 15a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM7 19v2M17 19v2',
    trend: 'M4 17l5-5 4 3 7-8M15 7h5v5',
    home: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z',
    moon: 'M19 14.5A8 8 0 1 1 10 4a6.5 6.5 0 0 0 9 10.5z',
    heart: 'M12 20s-8-5-8-10.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8 2.5C20 15 12 20 12 20z',
    people: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM3 20c0-4 2.5-6 6-6s6 2 6 6M16 4.5a3.5 3.5 0 0 1 0 6.3M17.5 14.3c2.2.7 3.5 2.6 3.5 5.7',
    cash: 'M3 6h18v12H3zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 9.5h.01M18 14.5h.01',
    claim: 'M6 5h12v16H6zM9 3h6v4H9zM9 14l2 2 4-4',
    star: 'M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.9l-5.2 2.8 1-5.9L3.5 9.7l5.9-.8z',
    wallet: 'M4 7h15a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1zM4 7a2 2 0 0 1 2-2h11v2M16 13.5h.01',
    incoming: 'M12 4v10M8 10l4 4 4-4M4 16v4h16v-4',
    gift: 'M4 9h16v4H4zM6 13v8h12v-8M12 9v12M12 9c-4 0-5-5-2.5-5S12 9 12 9s0-5 2.5-5S16 9 12 9',
    landmark: 'M3 9l9-5 9 5zM5 9v8M10 9v8M14 9v8M19 9v8M3 20h18',
    camera: 'M3 7h12v10H3zM15 11l6-3v8l-6-3',
    sofa: 'M5 11V7a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4M3 11h3v4h12v-4h3v7H3zM6 18v2M18 18v2',
    game: 'M7 7h10a5 5 0 0 1 4.5 8l-1 2.5a2 2 0 0 1-3.5.5L15 15H9l-2 3a2 2 0 0 1-3.5-.5L2.5 15A5 5 0 0 1 7 7zM8 10v3M6.5 11.5h3M16 11.5h.01',
    roller: 'M5 4h13v5H5zM18 6h2v6h-8v3M10.5 15h3v6h-3z',
    cap: 'M2 9l10-5 10 5-10 5zM6 11.5V16c3 2.5 9 2.5 12 0v-4.5M22 9v5',
    wrench: 'M20 7a5 5 0 0 1-6.6 5.2L7 19a2 2 0 0 1-3-3l6.7-6.4A5 5 0 0 1 17 4l-3 3 .5 2.5L17 10z',
    card: 'M3 6h18v12H3zM3 10h18M7 15h4',
    percent: 'M19 5L5 19M7.5 10a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM16.5 19a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    swap: 'M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4',
    bed: 'M3 5v14M3 16h18v3M21 16v-3a3 3 0 0 0-3-3h-8v6M6.5 13h.01',
    unknown: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1.9-1.1 1.8M12 16.5h.01',
    tag: 'M4 4h8l8 8-8 8-8-8zM8 8h.01'
  };
  var MAP = {
    'Makanan & Minuman': 'food', 'Minyak/Petrol': 'fuel', 'Tol': 'toll', 'Pengangkutan Lain': 'bus',
    'Bil Elektrik': 'bolt', 'Bil Air': 'drop', 'Unifi': 'wifi', 'U Mobile': 'phone', 'Bil & Utiliti Lain': 'bill',
    'Cuckoo': 'glass',
    'Barangan Runcit': 'cart', 'Beli-belah': 'bag', 'Sukan & Larian': 'dumbbell', 'Hiburan': 'ticket', 'Game & Hobi': 'game',
    'Perniagaan': 'briefcase', 'Langganan & Perisian': 'repeat', 'Yuran Perniagaan/Kerajaan': 'landmark',
    'Insurans Motor': 'shield', 'Insurans Lain': 'shield', 'Insurans Hayat/Takaful': 'shield', 'Insurans Perubatan/Pendidikan': 'shield',
    'Kesihatan': 'cross', 'Penjagaan Diri': 'scissors', 'Barang Bayi': 'bottle', 'Kelengkapan Susu Ibu': 'bottle', 'Taska & Tadika': 'cap', 'SSPN': 'vault', 'Simpanan & Pelaburan': 'trend', 'Dividen & Bonus Pelaburan': 'trend',
    'Sewa/Perumahan': 'home', 'Zakat': 'moon', 'Derma': 'heart', 'Nafkah Isteri': 'people', 'ATM/Tunai': 'cash',
    'Claim': 'claim', 'Bonus': 'star', 'Gaji': 'wallet', 'Pendapatan Lain': 'incoming', 'Hadiah': 'gift',
    'CCTV & Rumah Pintar': 'camera', 'Perabot & Peralatan Rumah': 'sofa', 'Pembaikan & Renovation Rumah': 'roller',
    'PTPTN': 'cap', 'Pendidikan': 'cap', 'Servis Kereta': 'wrench', 'Pinjaman & Ansuran': 'card', 'Kos Faedah/Profit Pinjaman': 'percent',
    'Pindahan Akaun Sendiri': 'swap', 'Penginapan': 'bed', 'Lain-lain': 'unknown'
  };
  var NS = 'http://www.w3.org/2000/svg';
  window.ftCatIcon = function (cat) {
    var key = Object.prototype.hasOwnProperty.call(MAP, cat) ? MAP[cat] : 'tag';
    var svg = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', 'cat-ic'); svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('focusable', 'false');
    path.setAttribute('d', P[key]); svg.appendChild(path);
    return svg;
  };
  // Icon + label (+ optional trailing element) as one unit, for table cells.
  window.ftCatCell = function (host, cat, extra) {
    var wrap = document.createElement('span'), text = document.createElement('span');
    wrap.className = 'cat-lab'; text.textContent = window.ftCatLabel(cat);
    if (extra) { text.appendChild(document.createTextNode('\u00a0')); text.appendChild(extra); }
    wrap.appendChild(window.ftCatIcon(cat)); wrap.appendChild(text); host.appendChild(wrap);
  };
})();
