
<script>
(function () {
  // Defaults: Light theme, Bahasa Melayu. Choices made before this default existed are cleared once; later choices are kept.
  if (localStorage.getItem('fintrack_defaults') !== '2') {
    localStorage.removeItem('fintrack_lang'); localStorage.removeItem('fintrack_theme'); localStorage.setItem('fintrack_defaults', '2');
  }
  window.FT_LANG = localStorage.getItem('fintrack_lang') === 'en' ? 'en' : 'ms';
  window.ftApplyTheme = function (t) {
    document.documentElement.setAttribute('data-theme', t);
    var bar = document.querySelector('meta[name="theme-color"]');
    if (bar) bar.content = getComputedStyle(document.documentElement).getPropertyValue('--surface-1').trim();
  };
  window.ftApplyTheme(localStorage.getItem('fintrack_theme') === 'midnight' ? 'midnight' : 'light');
  // The HTML is written in English, so hold the first paint until the Malay text is in place (released in lang_body.js).
  if (window.FT_LANG === 'ms') {
    document.documentElement.classList.add('i18n-wait');
    window.addEventListener('load', function () { document.documentElement.classList.remove('i18n-wait'); });
  }

  window.FT_CATEGORY_EN = {
    "Makanan & Minuman": "Food & Drinks",
    "Minyak/Petrol": "Fuel/Petrol",
    "Tol": "Toll",
    "Pengangkutan Lain": "Other Transport",
    "Bil Elektrik": "Electricity Bill",
    "Bil Air": "Water Bill",
    "Unifi": "Unifi",
    "U Mobile": "U Mobile",
    "Cuckoo": "Cuckoo",
    "Bil & Utiliti Lain": "Other Bills & Utilities",
    "Barangan Runcit": "Groceries",
    "Beli-belah": "Shopping",
    "Hiburan": "Entertainment",
    "Langganan & Perisian": "Subscriptions & Software",
    "Perniagaan": "Business",
    "Insurans Motor": "Motor Insurance",
    "Insurans Lain": "Other Insurance",
    "Insurans Hayat/Takaful": "Life Insurance/Takaful",
    "Insurans Perubatan/Pendidikan": "Medical/Education Insurance",
    "Kesihatan": "Health",
    "Penjagaan Diri": "Personal Care", "Barang Bayi": "Baby Supplies", "Kelengkapan Susu Ibu": "Breastfeeding Equipment", "Taska & Tadika": "Childcare & Kindergarten",
    "Simpanan & Pelaburan": "Savings & Investments",
    "Sewa/Perumahan": "Rent/Housing",
    "Zakat": "Zakat",
    "Derma": "Donations",
    "SSPN": "SSPN",
    "Sukan & Larian": "Sports & Races",
    "Nafkah Isteri": "Spousal Allowance",
    "ATM/Tunai": "ATM/Cash",
    "Gaji": "Salary",
    "Claim": "Claims",
    "Bonus": "Bonus",
    "Pendapatan Lain": "Other Income",
    "Hadiah": "Gift",
    "Dividen & Bonus Pelaburan": "Dividends & Investment Bonus",
    "Yuran Perniagaan/Kerajaan": "Business/Government Fees",
    "Perabot & Peralatan Rumah": "Home Furnishing & Appliances",
    "Game & Hobi": "Games & Hobbies",
    "Pembaikan & Renovation Rumah": "Home Repairs & Renovation",
    "Pinjaman & Ansuran": "Loans & Installments",
    "PTPTN": "PTPTN Loan",
    "Servis Kereta": "Car Service & Repair",
    "Kos Faedah/Profit Pinjaman": "Loan Interest/Profit Charges",
    "Pindahan Akaun Sendiri": "Own Account Transfer",
    "Penginapan": "Accommodation",
    "CCTV & Rumah Pintar": "CCTV & Smart Home",
    "Pendidikan": "Education",
    "Lain-lain": "Other"
  };
  // Malay names that read better than the stored key. The key itself never changes.
  window.FT_CATEGORY_MS = {
    "Claim": "Tuntutan", "Game & Hobi": "Permainan & Hobi", "Pembaikan & Renovation Rumah": "Pembaikan & Ubah Suai Rumah",
    "Kos Faedah/Profit Pinjaman": "Kos Faedah/Keuntungan Pinjaman"
  };
  window.ftCatLabel = function (cat) {
    return (window.FT_LANG === 'en' ? window.FT_CATEGORY_EN : window.FT_CATEGORY_MS)[cat] || cat;
  };

  window.FT_I18N = {
    en: {
      ptHighest: "Highest in {0},", ptSameMonth: "Same every month,", ptSameYear: "Same every year,", ptMoreCat: "{0} more category", ptMoreCats: "{0} more categories",
      ptPeakHour: "Most often around {0}", ptPeakSub: "{0} of {1} trips. Busiest day: {2}.", ptMorePlaza: "{0} more plaza", ptMorePlazas: "{0} more plazas",
      ptAll: "All time", ptYear: "Year",
      ptTrip: "trip", ptTrips: "trips",
      ptLast12: "Last 12 months", ptAria: "Daily spending calendar. Shades run from less to more spending, as in the legend. Use arrow keys to move between days.", ptNoSpend: "No spending",
      mapLibFail: "The map could not load.", mapTilesFail: "Map images could not load. Points and colours still show.", mapNone: "No fuel or toll locations to map yet.", mapVisit: "visit", mapVisits: "visits", mapApprox: "approx. location",
      noData: "No data for this period.", refundsNet: "Refunds (net)", catTotal: "Total", noPriorMonth: "No prior month data",
      pctOfExpense: "% of expenses this period", pctOfIncome: "% of income this period",
      up: "up", down: "down", fromLastMonth: "from last month",
      currentMonth: "Latest month", currentYear: "Current year", allCategoriesOpt: "All categories (income and spending)",
      income: "Income", expense: "Expense", filtering: "Filtering", category: "category",
      allYears: "(all years)", unidentified: "Not categorised yet", allTime: "all time",
      avgPerMonth: "Averaging {0}/month across {1} months tracked \u00b7 peak {2} ({3})",
      avgPerDay: "Averaging {0}/day across {1} days this month \u00b7 peak {2} ({3})",
      tfIncome: "Total income (BE)", tfChargeable: "Chargeable income", tfTaxBefore: "Tax before rebates",
      tfRebate: "Zakat rebate", tfPayable: "Tax payable", tfEcIncome: "Employment income (EC)",
      tfEcEpf: "EPF (employee, EC)", tfEcSocso: "SOCSO (employee, EC)", tfEcZakat: "Zakat via salary (EC)", tfEcPcb: "PCB withheld (EC)",
      tfNoFiled: "No Form BE on record for this year.",
      tfEcOnly: "No Form BE on record for this year - employer statement (EC) shown below.",
      tfFromBe: "From your filed Form BE. Relief total RM{0}, checked against the form: {1}.",
      tfChecked: "matches", tfUnchecked: "NOT verified",
      ccAll: "Pick a single year to see the travel claim cap.",
      ccNote: "Claims received in {0}: {1} of the {2} exemption cap ({3}%). Remaining: {4}.",
      ccOver: "Over the cap by {0}. The excess is taxable unless you keep records of actual official-duty spending (keep 7 years).",
      ccNear: "Close to the cap - the next claim may push it over.",
      savingsRate: "Savings rate", rcMissing: "Missing receipt ({0})", rcAll: "All ({0})",
      rcSummary: "{0} of {1} relief-related expenses have a receipt. Missing: {2}.",
      rcNone: "Nothing to show here.", rcHave: "Have receipt", rcAuto: "from receipt",
      rcColHave: "Have", rcColDate: "Date", rcColDesc: "Description", rcColAmt: "Amount", rcColLink: "Receipt",
      privacyOn: "Show amounts", privacyOff: "Hide amounts",
      rcSynced: "Ticks are saved and shared between your devices.",
      rcLocalOnly: "Saved on this device only.",
      rcSyncFail: "No connection. This tick is saved on this device only.", rcLoading: "Loading ticks...", rcOpen: "Open receipt", rcAllRelief: "All relief types",
      preauthLbl: "Held, then released (no effect)",
      srNone: "Spending was higher than income, so nothing was saved (shown as 0%).",
      upSending: "Sending...", upDone: "Uploaded", upFail: "Failed", upBadType: "File type not allowed (pdf, jpg, png, csv, xlsx, heic, webp only)",
      upTooBig: "Too big (max 25 MB)", upNoServer: "Upload only works when the app is opened online.",
      enAdd: "Add spending", enEdit: "Edit spending", enAmount: "Amount (RM)", enDesc: "What for", enDescEg: "e.g. Rice 5 kg - Mydin", enCat: "Category", enPick: "Choose a category", enOften: "Used often", enAll: "All categories", enDate: "Date", enPay: "Paid with", enBank: "Bank, card or e-wallet", enCash: "Cash", enSave: "Save", enMore: "Save, add another", enDelete: "Delete", enSending: "Saving…", enSaved: "Saved: {0}. Enter the next one.", enFail: "Not saved. Check the connection, then press again.", enBadAmount: "Enter an amount, for example 12.50.", enBadDesc: "Write what it was for.", enBadCat: "Choose a category.", enBadDate: "Choose a date up to today.", enSame: "{0} is already recorded on {1}: {2}. If this is a different one, press Save again.", enSure: "Delete this spending? Press Delete again to confirm.", hiMorning: "Good morning", hiNoon: "Good afternoon", hiAfternoon: "Good afternoon", hiEvening: "Good evening", hmSay: "In {0}, most of your money went to {1} ({2}%).", hmFirst: "This is the first month in your records.", hmUpSay: "You are spending more than the month before.", hmDownSay: "You are spending less than the month before.", hmSameSay: "", noIncomeNote: "These totals appear once income is recorded.", covNote: "Bank statements only cover {0} onwards. Expenses before that are incomplete (receipts and tax documents only), so income minus spending and the savings rate are hidden for periods that include earlier months.",
      hmSpent: "Spent in {0}", hmAsOf: "Recorded up to {0}", hmVs: "Compared with {0}", hmMore: "{0} more", hmLess: "{0} less", hmSame: "About the same", hmNoPrev: "No earlier month yet", hmNet: "Income minus spending: {0}", hmTo: "{0} to {1}",
      ovLast12: "Last 12 months", ovAll: "All history", hiddenIncomplete: "Hidden: this period includes months without full bank statements.",
      mixTitle: "Spending by category", mixOther: "All other", mixSpent: "spent", chartEmpty: "Nothing to show for this period.",
      netNote: "Added up over the period. Below the zero line means you have spent more than you earned so far.", netEnd: "Ends at {0}",
      teIncome: "Income", teRelief: "Relief", teChargeable: "Chargeable income", teTax: "Tax on that", teRebates: "Rebates", tePayable: "Tax payable", tePcb: "PCB already paid", teBal: "To pay (\u2212 refund)",
      teFiled: "Filed (Form BE)", teToday: "Relief today", tePot: "If all receipts found", tePh: "Blank = use filed income",
      teSrcWhat: "What-if: {0} a month x 12 = {1} a year", teSrcFiled: "Using the income on your Form BE: {0}",
      teNoIncome: "No filed income for this year. Enter a monthly salary above to see an estimate.",
      teChkOk: "Check: the tax table reproduces your Form BE tax ({0}).",
      teChkDiff: "Check: the plain table gives {0} on your filed chargeable income, against {1} on your Form BE. The gap is usually income LHDN taxes at a special rate, such as dividends at 2%.",
      teSave: "Finding the missing receipts could lower your tax by about {0}.",
      teZero: "Your tax is already {0} after rebates, so extra relief would not change it this year.",
      teMarg: "While you pay tax, each extra RM 1,000 of relief saves about {0} (the {1}% band).",
      teCliff: "Your chargeable income is {0} above the {1} line. At or below it LHDN gives a {2} rebate.",
      teYa: "YA {0} rates are not published on hasil.gov.my yet, so YA {1} rates are used.",
      teWhatNote: "What-if: EPF and SOCSO relief come from your actual payslips; a full-year salary usually adds more EPF relief (cap RM 4,000). PCB is not estimated.",
      thPick: "Pick a single year to see your relief position.", thSubMore: "of {0} potential. {1} more if you find the {2} missing receipts.", thNone: "Nothing recorded for this year that may qualify.", thSubAll: "All relief-related receipts are in place.", thMeterAria: "{0}% of potential relief is backed by receipts", thBe: "Form BE", thBeDet: "{0} filed", thBeNone: "Not on record", thRc: "Receipts", thRcOk: "All {0} kept", thRcDet: "{0} / {1} kept · {2} missing", thCap: "Travel claim cap", thCapDet: "{0}% used · {1} left", calCap: "Showing the last 12 months. Earlier history has incomplete bank statements.", grpLabel: "Category group", grpAll: "All", grpFixed: "Fixed", grpVariable: "Flexible", grpDebt: "Debt",
      grpFixedTip: "Recurring commitments: rent, bills, insurance, subscriptions, zakat, support, SSPN.", grpVariableTip: "Everything you choose to spend, and could cut back.", grpDebtTip: "Loan repayments and interest: PTPTN, instalments.",
      yoyNew: "new", yoyPP: "percentage points", yoyToDate: "to date", yoyPartial: "partial statements", yoyApprox: "Approximate: one of these two years has incomplete bank statements.",
      bgTitle: "Set a monthly budget", bgNone: "No budgets yet. Pick a category and set a monthly limit.", bgLeft: "{0} left of {1}", bgOver: "{0} over {1}", bgSum: "Budget: {0} left of {1} budgeted", bgSumOver: "Budget: {0} over of {1} budgeted", bgRemove: "Remove",
      clTry: "Laptop|Sports shoes|ChatGPT|Dental|Gym", clYes: "Yes, if it meets the conditions", clAsk: "Not confirmed", clUnlisted: "Not on LHDN's list", clNo: "No, LHDN excludes it",
      clCap: "{0}: up to {1} a year in total", clCapUnknown: "{0}: the yearly limit is not stated on the form", clSub: "Of that, up to {0} for this item", clLeft: "{2}, all items marked as qualifying so far: {0}. Left: {1}.",
      clFrom: "On the list from {0}.", clKeep: "Keep the receipt.", clNone: "Not in this search yet. That does not mean you cannot claim it: check LHDN's list below.", clSource: "Source:", clChecked: "Checked {0}.",
      clNew: "The 2027 form is a short list. Full conditions for 2027 are not in this app yet.",
      bgOnline: "Every device you sign in on shows these limits. A change can take about a minute to appear on another device.", bgLocal: "Limits are saved on this device only.", bgFail: "Not saved online yet. The limits are kept on this device and sent again when you open this page.",
      frAllOk: "Statements are up to date ({0} accounts)", frBehind: "{0} of {1} accounts are missing a recent statement",
      frLast: "Last statement {0}", frBehindBy: "{0} months behind", frBehindBy1: "1 month behind", frOkTxt: "up to date",
      fpDocTitle: "e-Filing summary", fpFile: "e-filing-summary", fpMade: "Made on {0}", fpDocItems: "Items that qualify", fpYes: "Yes", fpNo: "No", fpNotYet: "Not yet",
      fpIndiv: "The automatic individual relief is not included here. Guide only, not tax advice.", fpcRelief: "Relief", fpcCap: "Yearly cap (RM)", fpcCounted: "Counted spend (RM)", fpcWithRc: "With receipt (RM)",
      fpcClaim: "Claimable with receipts (RM)", fpcClaimH: "Claimable", fpcTotal: "Total reliefs", fpcCat: "Category", fpcDate: "Date", fpcItem: "Item", fpcAmt: "Amount (RM)", fpcAmtH: "Amount", fpcFile: "Receipt file", fpcPayslip: "Payslip deductions", fpcNotNeeded: "Not needed",
      zkNoBe: "No BE on record", zkFull: "Claimed in full", zkUnclaimed: "{0} not claimed", zkOver: "Claimed {0} more than paid", zkPaid: "Paid", zkClaimed: "Claimed", rrCap: "Yearly cap", rrNoCap: "No cap or not a relief ({0})", rcDone: "Complete", rcGroupMissing: "{0} missing", rcDoneHidden: "{0} complete categories hidden", fpNow: "Claimable with receipts today", fpPotKpi: "Potential if all receipts found", fpMissKpi: "Receipts still to find", fpFiled: "Filed in Form BE", fpPickYear: "Pick a single year to see the e-Filing summary.", fpQual: "Qualifies", fpPool: "Counted spend", fpWithRc: "With receipt", fpPot: "Potential", fpCapped: "Reliefs with a yearly cap", fpRebates: "Rebates and deductions (no cap)", fpPayslip: "From your payslip deductions: no receipt needed.", fpItemsLine: "{0} items, {1} still without a receipt. Untick Qualifies for anything that does not meet LHDN rules. Lifestyle is auto-ticked only for phones, computers, tablets, books and own-name internet, and Medical only for dental, vaccination, fertility and check-ups. Cinema tickets and ASNB are never auto-ticked. Tick anything else yourself.", fpUnverified: "{0} items in unverified reliefs are left out.", fpNone: "No relief-related spending for this year.", fpRules: "Caps and groups follow the LHDN table for YA {0} (checked {1}). Guide only, not tax advice.", fpRulesNone: "The LHDN table for YA {0} is not recorded here yet, so the latest recorded year (YA {1}) is used. Confirm with LHDN.", fpExtraDev: "Lifestyle: additional PC / smartphone / tablet", fpExtraSport: "Lifestyle: additional sports",
      sgTitle: "Suggest a category", sgFor: "Transaction", sgCurrent: "Current category", sgNew: "New category", sgNote: "Note (optional)", sgSend: "Send suggestion", sgCancel: "Cancel", sgSent: "Suggestion sent. It is checked at the next update.", sgFail: "Could not send. Please try again later.", sgNoServer: "This only works when the app is opened online.", sgSame: "Pick a different category.", sgPending: "suggested",
      txShown: "Showing {0} of {1} transactions", txTotals: "In {0} · Out {1} (self-transfers excluded)", txMore: "Show 200 more", txFilter: "Filter", txNewest: "Newest first", txOldest: "Oldest first", txBigOut: "Largest spending", txBigIn: "Largest income", txNone: "No transactions match these filters.", txAllCats: "All categories", txRcAny: "Receipt: any", txRcHas: "With receipt", txRcNone: "No receipt", txAny: "All types", txOut: "Money out", txIn: "Money in",
      itTaxable: "Taxable", itExempt: "Exempt", itMixed: "Mixed", itReview: "Check", itNone: "No income this year",
      ccScope: "Counts mileage/petrol/toll claims only. Meal allowance (at your employer's written rate) and parking are exempt separately, so they are left out. Guide only, not tax advice."
    },
    ms: {
      ptHighest: "Paling tinggi {0},", ptSameMonth: "Sama setiap bulan,", ptSameYear: "Sama setiap tahun,", ptMoreCat: "{0} kategori lain", ptMoreCats: "{0} kategori lain",
      ptPeakHour: "Paling kerap jam {0}", ptPeakSub: "{0} daripada {1} perjalanan. Hari paling kerap: {2}.", ptMorePlaza: "{0} plaza lain", ptMorePlazas: "{0} plaza lain",
      ptAll: "Semua masa", ptYear: "Tahun",
      ptTrip: "perjalanan", ptTrips: "perjalanan",
      ptLast12: "12 bulan terkini", ptAria: "Kalendar belanja harian. Warna petak ikut petunjuk Kurang ke Lebih. Guna kekunci anak panah untuk bergerak antara hari.", ptNoSpend: "Tiada belanja",
      mapLibFail: "Peta tak dapat dimuatkan.", mapTilesFail: "Gambar peta tak dapat dimuatkan. Titik dan warna masih dipaparkan.", mapNone: "Belum ada lokasi minyak atau tol untuk dipeta.", mapVisit: "lawatan", mapVisits: "lawatan", mapApprox: "lokasi anggaran",
      noData: "Tiada data untuk tempoh ini.", refundsNet: "Bayaran balik (bersih)", catTotal: "Jumlah", noPriorMonth: "Tiada data bulan lepas",
      pctOfExpense: "% daripada belanja tempoh ini", pctOfIncome: "% daripada pendapatan tempoh ini",
      up: "naik", down: "turun", fromLastMonth: "daripada bulan lepas",
      currentMonth: "Bulan terkini", currentYear: "Tahun semasa", allCategoriesOpt: "Semua kategori (masuk dan belanja)",
      income: "Masuk", expense: "Belanja", filtering: "Menapis", category: "kategori",
      allYears: "(semua tahun)", unidentified: "Belum dikategorikan", allTime: "kesemua tempoh",
      avgPerMonth: "Purata {0}/bulan sepanjang {1} bulan direkod \u00b7 tertinggi {2} ({3})",
      avgPerDay: "Purata {0}/hari sepanjang {1} hari bulan ini \u00b7 tertinggi {2} ({3})",
      tfIncome: "Jumlah pendapatan (BE)", tfChargeable: "Pendapatan bercukai", tfTaxBefore: "Cukai sebelum rebat",
      tfRebate: "Rebat zakat", tfPayable: "Cukai kena dibayar", tfEcIncome: "Pendapatan penggajian (EC)",
      tfEcEpf: "KWSP (pekerja, EC)", tfEcSocso: "PERKESO (pekerja, EC)", tfEcZakat: "Zakat potongan gaji (EC)", tfEcPcb: "PCB dipotong (EC)",
      tfNoFiled: "Tiada rekod Borang BE untuk tahun ini.",
      tfEcOnly: "Tiada Borang BE untuk tahun ini - penyata gaji majikan (EC) dipaparkan di bawah.",
      tfFromBe: "Daripada Borang BE yang awak hantar. Jumlah pelepasan RM{0}, semakan dengan borang: {1}.",
      tfChecked: "padan", tfUnchecked: "TAK disahkan",
      ccAll: "Pilih satu tahun untuk lihat had tuntutan perjalanan.",
      ccNote: "Tuntutan diterima dalam {0}: {1} daripada had pengecualian {2} ({3}%). Baki: {4}.",
      ccOver: "Melebihi had sebanyak {0}. Lebihan kena cukai kecuali awak simpan rekod perbelanjaan sebenar tugas rasmi (simpan 7 tahun).",
      ccNear: "Hampir had - tuntutan seterusnya mungkin melepasi.",
      savingsRate: "Kadar simpanan", rcMissing: "Belum ada resit ({0})", rcAll: "Semua ({0})",
      rcSummary: "{0} daripada {1} belanja berkaitan pelepasan ada resit. Belum ada: {2}.",
      rcNone: "Tiada apa nak dipaparkan di sini.", rcHave: "Ada resit", rcAuto: "dari resit",
      rcColHave: "Ada", rcColDate: "Tarikh", rcColDesc: "Deskripsi", rcColAmt: "Amaun", rcColLink: "Resit",
      privacyOn: "Tunjuk amaun", privacyOff: "Sorok amaun",
      rcSynced: "Tanda disimpan dan dikongsi antara peranti awak.",
      rcLocalOnly: "Disimpan pada peranti ini sahaja.",
      rcSyncFail: "Tiada sambungan. Tanda ini disimpan pada peranti ini sahaja.", rcLoading: "Memuatkan tanda...", rcOpen: "Buka resit", rcAllRelief: "Semua jenis pelepasan",
      preauthLbl: "Ditahan kemudian dilepaskan (tiada kesan)",
      srNone: "Belanja lebih daripada pendapatan, jadi tiada simpanan (dipaparkan 0%).",
      upSending: "Menghantar...", upDone: "Berjaya dimuat naik", upFail: "Gagal", upBadType: "Jenis fail tak dibenarkan (pdf, jpg, png, csv, xlsx, heic, webp sahaja)",
      upTooBig: "Terlalu besar (maks 25 MB)", upNoServer: "Muat naik hanya berfungsi bila app dibuka dalam talian.",
      enAdd: "Tambah belanja", enEdit: "Ubah belanja", enAmount: "Amaun (RM)", enDesc: "Untuk apa", enDescEg: "contohnya Beras 5 kg - Mydin", enCat: "Kategori", enPick: "Pilih kategori", enOften: "Selalu guna", enAll: "Semua kategori", enDate: "Tarikh", enPay: "Cara bayar", enBank: "Bank, kad atau e-wallet", enCash: "Tunai", enSave: "Simpan", enMore: "Simpan, tambah lagi", enDelete: "Padam", enSending: "Menyimpan…", enSaved: "Disimpan: {0}. Isi yang seterusnya.", enFail: "Tak dapat simpan. Semak sambungan internet, kemudian tekan semula.", enBadAmount: "Isi amaun, contohnya 12.50.", enBadDesc: "Tulis belanja ini untuk apa.", enBadCat: "Pilih kategori.", enBadDate: "Pilih tarikh hingga hari ini.", enSame: "{0} sudah direkod pada {1}: {2}. Kalau ini belanja lain, tekan Simpan sekali lagi.", enSure: "Padam belanja ini? Tekan Padam sekali lagi untuk sahkan.", hiMorning: "Selamat pagi", hiNoon: "Selamat tengah hari", hiAfternoon: "Selamat petang", hiEvening: "Selamat malam", hmSay: "Dalam {0}, duit awak paling banyak pergi ke {1} ({2}%).", hmFirst: "Ini bulan pertama dalam rekod awak.", hmUpSay: "Belanja awak lebih tinggi daripada bulan sebelumnya.", hmDownSay: "Belanja awak lebih rendah daripada bulan sebelumnya.", hmSameSay: "", noIncomeNote: "Angka ini muncul bila pendapatan direkod.", covNote: "Penyata bank hanya meliputi {0} ke atas. Belanja sebelum itu tak lengkap (resit dan dokumen cukai sahaja), jadi masuk tolak belanja dan kadar simpanan disorok untuk tempoh yang ada bulan lebih awal.",
      hmSpent: "Belanja {0}", hmAsOf: "Rekod setakat {0}", hmVs: "Berbanding {0}", hmMore: "Lebih {0}", hmLess: "Kurang {0}", hmSame: "Lebih kurang sama", hmNoPrev: "Belum ada bulan sebelumnya", hmNet: "Masuk tolak belanja: {0}", hmTo: "{0} hingga {1}",
      ovLast12: "12 bulan terkini", ovAll: "Semua sejarah", hiddenIncomplete: "Disorok: tempoh ini ada bulan tanpa penyata bank penuh.",
      mixTitle: "Belanja ikut kategori", mixOther: "Selebihnya", mixSpent: "dibelanjakan", chartEmpty: "Tiada apa nak dipaparkan untuk tempoh ini.",
      netNote: "Dijumlah sepanjang tempoh. Bawah garis sifar bermakna belanja dah lebih daripada pendapatan setakat ini.", netEnd: "Berakhir pada {0}",
      teIncome: "Pendapatan", teRelief: "Pelepasan", teChargeable: "Pendapatan bercukai", teTax: "Cukai ke atasnya", teRebates: "Rebat", tePayable: "Cukai kena dibayar", tePcb: "PCB yang dah dibayar", teBal: "Kena bayar (\u2212 bayaran balik)",
      teFiled: "Dihantar (Borang BE)", teToday: "Pelepasan hari ini", tePot: "Kalau semua resit dijumpai", tePh: "Kosong = guna pendapatan dihantar",
      teSrcWhat: "Andaian: {0} sebulan x 12 = {1} setahun", teSrcFiled: "Guna pendapatan dalam Borang BE awak: {0}",
      teNoIncome: "Tiada pendapatan dihantar untuk tahun ini. Masukkan gaji sebulan di atas untuk anggaran.",
      teChkOk: "Semakan: jadual cukai menghasilkan cukai Borang BE awak ({0}).",
      teChkDiff: "Semakan: jadual biasa beri {0} atas pendapatan bercukai awak, berbanding {1} dalam Borang BE. Beza biasanya pendapatan yang LHDN kenakan kadar khas, contohnya dividen 2%.",
      teSave: "Jumpa resit yang hilang boleh kurangkan cukai kira-kira {0}.",
      teZero: "Cukai awak dah pun {0} selepas rebat, jadi pelepasan tambahan tak ubah apa-apa tahun ini.",
      teMarg: "Selagi ada cukai, setiap RM 1,000 pelepasan tambahan jimat kira-kira {0} (lapisan {1}%).",
      teCliff: "Pendapatan bercukai awak {0} di atas garisan {1}. Pada atau bawah garisan itu LHDN beri rebat {2}.",
      teYa: "Kadar YA {0} belum diterbitkan di hasil.gov.my, jadi guna kadar YA {1}.",
      teWhatNote: "Andaian: pelepasan KWSP dan PERKESO datang daripada slip gaji sebenar; gaji setahun penuh biasanya tambah pelepasan KWSP (had RM 4,000). PCB tak dianggar.",
      thPick: "Pilih satu tahun untuk lihat kedudukan pelepasan.", thSubMore: "daripada potensi {0}. Tambah {1} kalau {2} resit yang belum ada dijumpai.", thNone: "Belum ada belanja yang mungkin layak untuk tahun ini.", thSubAll: "Semua resit berkaitan pelepasan sudah ada.", thMeterAria: "{0}% pelepasan berpotensi disokong resit", thBe: "Borang BE", thBeDet: "{0} dihantar", thBeNone: "Tiada dalam rekod", thRc: "Resit", thRcOk: "Semua {0} disimpan", thRcDet: "{0} / {1} disimpan · {2} belum ada", thCap: "Had tuntutan perjalanan", thCapDet: "{0}% digunakan · baki {1}", calCap: "Dipaparkan 12 bulan terkini. Sejarah lebih awal tiada penyata bank penuh.", grpLabel: "Kumpulan kategori", grpAll: "Semua", grpFixed: "Tetap", grpVariable: "Boleh ubah", grpDebt: "Hutang",
      grpFixedTip: "Komitmen berulang: sewa, bil, insurans, langganan, zakat, nafkah, SSPN.", grpVariableTip: "Semua yang awak pilih nak belanja, dan boleh dikurangkan.", grpDebtTip: "Bayar hutang dan faedah: PTPTN, ansuran.",
      yoyNew: "baru", yoyPP: "mata peratusan", yoyToDate: "setakat ini", yoyPartial: "penyata tak lengkap", yoyApprox: "Anggaran: salah satu daripada dua tahun ini tiada penyata bank penuh.",
      bgTitle: "Tetapkan bajet bulanan", bgNone: "Belum ada bajet. Pilih kategori dan tetapkan had bulanan.", bgLeft: "baki {0} daripada {1}", bgOver: "lebih {0} daripada {1}", bgSum: "Bajet: baki {0} daripada {1} dibajet", bgSumOver: "Bajet: lebih {0} daripada {1} dibajet", bgRemove: "Buang",
      clTry: "Laptop|Kasut sukan|ChatGPT|Gigi|Gim", clYes: "Boleh, kalau cukup syarat", clAsk: "Belum disahkan", clUnlisted: "Tiada dalam senarai LHDN", clNo: "Tidak, LHDN kecualikan",
      clCap: "{0}: jumlah hingga {1} setahun", clCapUnknown: "{0}: had tahunan tak dinyatakan pada borang", clSub: "Daripada jumlah itu, hingga {0} untuk item ini", clLeft: "{2}, semua yang ditanda layak setakat ini: {0}. Baki: {1}.",
      clFrom: "Masuk senarai mulai {0}.", clKeep: "Simpan resit.", clNone: "Belum ada dalam carian ini. Itu tak bermaksud awak tak boleh tuntut: semak senarai LHDN di bawah.", clSource: "Sumber:", clChecked: "Disemak {0}.",
      clNew: "Borang 2027 ialah senarai ringkas. Syarat penuh untuk 2027 belum ada dalam app ini.",
      bgOnline: "Semua peranti yang awak log masuk tunjuk had yang sama. Perubahan mungkin ambil masa kira-kira seminit untuk muncul di peranti lain.", bgLocal: "Had ini disimpan pada peranti ini sahaja.", bgFail: "Belum disimpan dalam talian. Had ini ada pada peranti ini dan akan dihantar semula bila awak buka page ini.",
      frAllOk: "Penyata dah terkini ({0} akaun)", frBehind: "{0} daripada {1} akaun belum ada penyata terkini",
      frLast: "Penyata terakhir {0}", frBehindBy: "tertinggal {0} bulan", frBehindBy1: "tertinggal 1 bulan", frOkTxt: "terkini",
      fpDocTitle: "Ringkasan untuk e-Filing", fpFile: "ringkasan-e-filing", fpMade: "Dijana pada {0}", fpDocItems: "Item yang layak", fpYes: "Ya", fpNo: "Tidak", fpNotYet: "Belum ada",
      fpIndiv: "Pelepasan individu automatik tak termasuk di sini. Panduan sahaja, bukan nasihat cukai.", fpcRelief: "Pelepasan", fpcCap: "Had tahunan (RM)", fpcCounted: "Belanja dikira (RM)", fpcWithRc: "Ada resit (RM)",
      fpcClaim: "Boleh dituntut dengan resit (RM)", fpcClaimH: "Boleh dituntut", fpcTotal: "Jumlah pelepasan", fpcCat: "Kategori", fpcDate: "Tarikh", fpcItem: "Butiran", fpcAmt: "Amaun (RM)", fpcAmtH: "Amaun", fpcFile: "Fail resit", fpcPayslip: "Potongan slip gaji", fpcNotNeeded: "Tak perlu",
      zkNoBe: "Tiada BE dalam rekod", zkFull: "Dituntut penuh", zkUnclaimed: "{0} belum dituntut", zkOver: "Dituntut {0} lebih daripada dibayar", zkPaid: "Dibayar", zkClaimed: "Dituntut", rrCap: "Had tahunan", rrNoCap: "Tiada had atau bukan pelepasan ({0})", rcDone: "Lengkap", rcGroupMissing: "{0} belum ada", rcDoneHidden: "{0} kategori lengkap disembunyikan", fpNow: "Boleh dituntut dengan resit hari ini", fpPotKpi: "Potensi kalau semua resit dijumpai", fpMissKpi: "Resit belum ada", fpFiled: "Dihantar dalam Borang BE", fpPickYear: "Pilih satu tahun untuk lihat Ringkasan untuk e-Filing.", fpQual: "Layak", fpPool: "Belanja dikira", fpWithRc: "Ada resit", fpPot: "Potensi", fpCapped: "Pelepasan ada had tahunan", fpRebates: "Rebat dan potongan (tiada had)", fpPayslip: "Daripada potongan slip gaji: tak perlu resit.", fpItemsLine: "{0} item, {1} belum ada resit. Buang tanda Layak untuk apa-apa yang tak menepati syarat LHDN. Gaya hidup ditanda automatik hanya untuk telefon, komputer, tablet, buku dan internet nama sendiri, dan Perubatan hanya untuk gigi, vaksin, kesuburan dan pemeriksaan. Tiket wayang dan ASNB tak ditanda automatik. Tanda sendiri yang lain.", fpUnverified: "{0} item dalam pelepasan belum disahkan ditinggalkan.", fpNone: "Tiada belanja berkaitan pelepasan untuk tahun ini.", fpRules: "Had dan kumpulan ikut jadual LHDN untuk YA {0} (disemak {1}). Panduan sahaja, bukan nasihat cukai.", fpRulesNone: "Jadual LHDN untuk YA {0} belum direkod di sini, jadi tahun terkini yang direkod (YA {1}) dipakai. Sahkan dengan LHDN.", fpExtraDev: "Gaya hidup: tambahan PC / telefon / tablet", fpExtraSport: "Gaya hidup: tambahan sukan",
      sgTitle: "Cadang kategori", sgFor: "Transaksi", sgCurrent: "Kategori sekarang", sgNew: "Kategori baru", sgNote: "Nota (tak wajib)", sgSend: "Hantar cadangan", sgCancel: "Batal", sgSent: "Cadangan dihantar. Ia disemak pada kemas kini seterusnya.", sgFail: "Gagal hantar. Cuba lagi nanti.", sgNoServer: "Ini hanya berfungsi bila app dibuka dalam talian.", sgSame: "Pilih kategori yang berbeza.", sgPending: "dicadang",
      txShown: "Papar {0} daripada {1} transaksi", txTotals: "Masuk {0} · Keluar {1} (pindahan sendiri tak dikira)", txMore: "Papar 200 lagi", txFilter: "Tapis", txNewest: "Terbaru dahulu", txOldest: "Terlama dahulu", txBigOut: "Belanja terbesar", txBigIn: "Duit masuk terbesar", txNone: "Tiada transaksi sepadan dengan tapisan ini.", txAllCats: "Semua kategori", txRcAny: "Resit: semua", txRcHas: "Ada resit", txRcNone: "Tiada resit", txAny: "Semua jenis", txOut: "Duit keluar", txIn: "Duit masuk",
      itTaxable: "Kena cukai", itExempt: "Dikecualikan", itMixed: "Campur", itReview: "Semak", itNone: "Tiada pendapatan tahun ini",
      ccScope: "Kira tuntutan perbatuan, petrol dan tol sahaja. Elaun makan (ikut kadar bertulis majikan) dan parkir dikecualikan berasingan, jadi tak dikira. Panduan sahaja, bukan nasihat cukai."
    }
  };
  window.ftT = function (key) {
    var d = window.FT_I18N[window.FT_LANG] || window.FT_I18N.en;
    return d[key] !== undefined ? d[key] : (window.FT_I18N.en[key] || key);
  };
  // Pautan resit kecil dlm sel keterangan jadual (Overview/Yearly/Monthly/Transaksi). Kunci = tarikh|deskripsi|amaun keluar (sama dgn page Tax).
  window.ftReceiptList = function (date, desc, moneyOut) {
    return ((window.APP_DATA || {}).receiptLinks || {})[date + '|' + desc + '|' + Number(moneyOut).toFixed(2)] || [];
  };
  // Kunci susun lajur Resit: ada resit dulu (a-z ikut nama fail), tiada resit di hujung.
  window.ftReceiptSortKey = function (date, desc, moneyOut) {
    var rl = window.ftReceiptList(date, desc, moneyOut);
    return rl.length ? rl[0].toLowerCase() : '￿';
  };
  window.ftReceiptChips = function (cell, date, desc, moneyOut) {
    var rl = window.ftReceiptList(date, desc, moneyOut);
    var ms = window.FT_LANG === 'ms';
    rl.forEach(function (href, i) {
      var a = document.createElement('a'); a.className = 'rc-chip'; a.href = encodeURI(href); a.target = '_blank'; a.rel = 'noopener';
      a.textContent = (ms ? 'Resit' : 'Receipt') + (rl.length > 1 ? ' ' + (i + 1) : '') + ' ↗';
      a.setAttribute('aria-label', (ms ? 'Buka resit: ' : 'Open receipt: ') + desc);
      cell.appendChild(document.createTextNode(' ')); cell.appendChild(a);
    });
  };
  window.ftFmt = function (key, args) {
    var s = window.ftT(key);
    args.forEach(function (a, i) { s = s.replace('{' + i + '}', a); });
    return s;
  };

  window.ftApplyStaticI18n = function () {
    var lang = window.FT_LANG;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var val = lang === 'ms' ? el.dataset.ms : el.dataset.en;
      if (val === undefined) return;
      var target = el.dataset.i18nTarget;
      if (target === 'placeholder') el.placeholder = val;
      else if (target === 'ariaLabel') el.setAttribute('aria-label', val);
      else if (target === 'content') el.setAttribute('content', val);
      else if (el.dataset.i18nHtml) el.innerHTML = val;
      else el.textContent = val;
      if (el.hasAttribute('title')) el.title = val;
    });
    document.querySelectorAll('[data-cat-label]').forEach(function (el) { el.textContent = window.ftCatLabel(el.getAttribute('data-cat-label')); });
    document.querySelectorAll('[data-tooltip-en]').forEach(function (el) {
      el.setAttribute('data-tooltip', lang === 'ms' ? el.dataset.tooltipMs : el.dataset.tooltipEn);
    });
  };

  window.ftSetLang = function (lang) {
    window.FT_LANG = lang;
    localStorage.setItem('fintrack_lang', lang);
    document.documentElement.lang = lang;
    document.querySelectorAll('.lang-btn[data-lang]').forEach(function (b) {
      b.classList.toggle('active', b.dataset.lang === lang);
    });
    window.ftApplyStaticI18n();
    if (typeof window.ftOnLangChange === 'function') window.ftOnLangChange();
  };

  document.documentElement.lang = window.FT_LANG;
})();
</script>
