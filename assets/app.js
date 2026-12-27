/* 깔기 전 청구서 — 화면 동작 (외부 라이브러리 없음, ES5 문법 위주)
   · 청구서 바구니(localStorage) · 원장 검색·정렬 · 체험/청구일 계산기 · .ics 내보내기
   · 대조관 필터 · 내 청구서 렌더 · 상태 배너(?demo=empty|slow|error) */
(function () {
  'use strict';

  var KEY = 'gbc_receipt_v1';
  var DEFAULT_START = '2027-01-01';
  var App = { catalog: [], byId: {} };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtKrw(n) {
    n = Number(n) || 0;
    return '₩' + n.toLocaleString('ko-KR');
  }
  function parseCatalog() {
    var el = document.getElementById('gbc-catalog');
    if (!el) return;
    try {
      var data = JSON.parse(el.textContent);
      App.catalog = data.apps || [];
      App.catalog.forEach(function (a) { App.byId[a.id] = a; });
    } catch (e) { /* 카탈로그가 없으면 바구니 기능만 조용히 쉽니다 */ }
  }

  /* ---------------------------------------------------------------- dates */
  function parseISO(s) {
    var p = String(s).split('-').map(Number);
    if (p.length !== 3 || !p[0] || !p[1] || !p[2]) return null;
    return new Date(Date.UTC(p[0], p[1] - 1, p[2]));
  }
  function toISO(d) { return d.toISOString().slice(0, 10); }
  function addDaysISO(s, n) {
    var d = parseISO(s);
    if (!d) return null;
    d.setUTCDate(d.getUTCDate() + n);
    return toISO(d);
  }
  function fmtDateKR(s) {
    var d = parseISO(s);
    if (!d) return '—';
    var wd = ['일', '월', '화', '수', '목', '금', '토'][d.getUTCDay()];
    return s.replace(/-/g, '.') + ' (' + wd + ')';
  }
  function todayISO() {
    var d = new Date();
    var y = d.getFullYear(), m = ('0' + (d.getMonth() + 1)).slice(-2), dd = ('0' + d.getDate()).slice(-2);
    return y + '-' + m + '-' + dd;
  }

  /* ---------------------------------------------------------------- state */
  var state = { items: [] };
  function loadState() {
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) return;
      var parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.items)) {
        state.items = parsed.items.filter(function (it) {
          return it && App.byId[it.id];
        }).map(function (it) {
          var app = App.byId[it.id];
          var billing = it.billing === 'yearly' && app.y != null ? 'yearly' : 'monthly';
          var start = /^\d{4}-\d{2}-\d{2}$/.test(it.start || '') ? it.start : DEFAULT_START;
          return { id: it.id, billing: billing, start: start };
        });
      }
    } catch (e) { state.items = []; }
  }
  function saveState() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* 저장 못 해도 화면은 돕니다 */ }
  }
  function getItem(id) {
    for (var i = 0; i < state.items.length; i++) if (state.items[i].id === id) return state.items[i];
    return null;
  }
  function costOf(item) {
    var app = App.byId[item.id];
    if (!app) return 0;
    if (item.billing === 'yearly' && app.y != null) return Number(app.y) || 0;
    return Number(app.m) || 0;
  }
  function addItem(id, opts) {
    var app = App.byId[id];
    if (!app) return;
    var item = getItem(id);
    if (item) {
      if (opts && opts.billing) item.billing = (opts.billing === 'yearly' && app.y != null) ? 'yearly' : 'monthly';
      if (opts && opts.start) item.start = opts.start;
      return;
    }
    var billing = (opts && opts.billing === 'yearly' && app.y != null) ? 'yearly' : 'monthly';
    state.items.push({ id: id, billing: billing, start: (opts && opts.start) || DEFAULT_START });
  }
  function removeItem(id) {
    state.items = state.items.filter(function (it) { return it.id !== id; });
  }
  function cartTotal() {
    return state.items.reduce(function (sum, it) { return sum + costOf(it); }, 0);
  }

  function syncChrome() {
    var count = state.items.length;
    var total = cartTotal();
    var bar = document.getElementById('cartbar');
    if (bar) {
      var txt = document.getElementById('cartbar-text');
      if (txt) txt.textContent = count + '개 앱 · 1년 ' + fmtKrw(total);
      bar.classList.toggle('is-on', count > 0);
      bar.setAttribute('aria-hidden', count > 0 ? 'false' : 'true');
    }
    $$('.nav-count').forEach(function (el) {
      el.textContent = String(count);
      el.setAttribute('data-count', String(count));
    });
    $$('[data-cart-toggle]').forEach(function (btn) {
      var id = btn.getAttribute('data-cart-toggle');
      if (!App.byId[id]) return;
      var inCart = !!getItem(id);
      btn.setAttribute('aria-pressed', inCart ? 'true' : 'false');
      if (btn.classList.contains('btn-add')) {
        btn.textContent = inCart ? '담김' : '담기';
        btn.setAttribute('aria-label', (inCart ? '청구서에서 빼기: ' : '청구서에 담기: ') + App.byId[id].name);
      } else if (btn.getAttribute('data-cart-ctx') === 'calc') {
        btn.textContent = inCart ? '청구서에 담김 — 빼기' : '청구서에 담기';
      } else if (btn.getAttribute('data-cart-ctx') === 'pick') {
        btn.textContent = inCart ? '담김' : '담기';
      }
    });
    document.dispatchEvent(new CustomEvent('gbc:change'));
  }

  function bindCartToggles() {
    document.addEventListener('click', function (ev) {
      var btn = ev.target.closest ? ev.target.closest('[data-cart-toggle]') : null;
      if (!btn) return;
      var id = btn.getAttribute('data-cart-toggle');
      var app = App.byId[id];
      if (!app) return;
      var opts = {};
      if (btn.getAttribute('data-cart-ctx') === 'calc') {
        var calc = document.getElementById('calc');
        if (calc) {
          opts.billing = calc.getAttribute('data-billing') || 'monthly';
          var st = document.getElementById('calc-start');
          if (st && st.value) opts.start = st.value;
        }
      }
      if (getItem(id)) removeItem(id); else addItem(id, opts);
      saveState();
      syncChrome();
    });
  }

  /* ---------------------------------------------------------------- .ics */
  function icsEscape(s) {
    return String(s == null ? '' : s)
      .replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,')
      .replace(/\r?\n/g, '\\n');
  }
  var enc = (typeof TextEncoder !== 'undefined') ? new TextEncoder() : null;
  function byteLen(s) {
    if (enc) return enc.encode(s).length;
    return unescape(encodeURIComponent(s)).length;
  }
  function icsFold(line) {
    if (byteLen(line) <= 75) return line;
    var parts = [], cur = '', curBytes = 0, limit = 75;
    for (var i = 0; i < line.length; i++) {
      var ch = line.charAt(i);
      var b = byteLen(ch);
      if (curBytes + b > limit) {
        parts.push(cur);
        cur = ' ' + ch;
        curBytes = 1 + b;
      } else {
        cur += ch;
        curBytes += b;
      }
    }
    parts.push(cur);
    return parts.join('\r\n');
  }
  function utcStamp() {
    var d = new Date();
    function p(n) { return ('0' + n).slice(-2); }
    return d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + 'T' +
      p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds()) + 'Z';
  }
  function buildICS(events) {
    var L = [
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//gijeon-bill//2027 app bill//KO',
      'CALSCALE:GREGORIAN',
      'METHOD:PUBLISH',
      'X-WR-CALNAME:' + icsEscape('깔기 전 청구서 2027'),
      'X-WR-TIMEZONE:Asia/Seoul',
      'BEGIN:VTIMEZONE',
      'TZID:Asia/Seoul',
      'BEGIN:STANDARD',
      'DTSTART:19700101T000000',
      'TZOFFSETFROM:+0900',
      'TZOFFSETTO:+0900',
      'TZNAME:KST',
      'END:STANDARD',
      'END:VTIMEZONE'
    ];
    var stamp = utcStamp();
    events.forEach(function (ev) {
      var d = ev.date.replace(/-/g, '');
      var start = d + 'T' + (ev.time || '090000');
      var end = d + 'T' + (ev.endTime || '093000');
      L.push('BEGIN:VEVENT');
      L.push('UID:' + ev.uid);
      L.push('DTSTAMP:' + stamp);
      L.push('DTSTART;TZID=Asia/Seoul:' + start);
      L.push('DTEND;TZID=Asia/Seoul:' + end);
      L.push('SUMMARY:' + icsEscape(ev.summary));
      if (ev.description) L.push('DESCRIPTION:' + icsEscape(ev.description));
      if (ev.url) L.push('URL:' + ev.url);
      L.push('BEGIN:VALARM');
      L.push('ACTION:DISPLAY');
      L.push('DESCRIPTION:' + icsEscape(ev.alarm || ev.summary));
      L.push('TRIGGER:PT0M');
      L.push('END:VALARM');
      L.push('END:VEVENT');
    });
    L.push('END:VCALENDAR');
    return L.map(icsFold).join('\r\n') + '\r\n';
  }
  function downloadText(filename, text, mime) {
    var blob = new Blob([text], { type: mime || 'text/calendar;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 900);
  }

  /* ---------------------------------------------------------------- home ledger */
  function initLedger() {
    var root = document.getElementById('ledger');
    if (!root) return;
    var list = document.getElementById('ledger-list');
    var rows = $$('.line-item', list);
    var search = document.getElementById('ledger-search');
    var sortSel = document.getElementById('ledger-sort');
    var chipWrap = document.getElementById('ledger-chips');
    var countEl = document.getElementById('ledger-count');
    var emptyEl = document.getElementById('ledger-empty');
    var resetBtns = $$('[data-ledger-reset]');
    var params = new URLSearchParams(location.search);
    var st = {
      q: params.get('q') || '',
      type: params.get('type') || 'all',
      sort: params.get('sort') || 'price-desc'
    };
    if (params.get('demo') === 'empty') st.q = '없는 앱 검색';

    function normalize(s) { return String(s || '').toLowerCase().replace(/\s+/g, ' ').trim(); }

    function apply(pushUrl) {
      var q = normalize(st.q);
      var shown = 0;
      rows.forEach(function (row) {
        var okType = st.type === 'all' ? true :
          (st.type === 'conflict' ? row.getAttribute('data-conflict') === '1' : row.getAttribute('data-type') === st.type);
        var okQ = !q || normalize(row.getAttribute('data-hay')).indexOf(q) !== -1;
        var show = okType && okQ;
        row.hidden = !show;
        if (show) shown++;
      });
      // 정렬
      var sorted = rows.slice();
      sorted.sort(function (a, b) {
        if (st.sort === 'name') return a.getAttribute('data-name').localeCompare(b.getAttribute('data-name'), 'ko');
        if (st.sort === 'cat') {
          var c = (a.getAttribute('data-catorder') || '').localeCompare(b.getAttribute('data-catorder') || '');
          if (c !== 0) return c;
          return Number(b.getAttribute('data-price')) - Number(a.getAttribute('data-price'));
        }
        if (st.sort === 'price-asc') return Number(a.getAttribute('data-price')) - Number(b.getAttribute('data-price'));
        return Number(b.getAttribute('data-price')) - Number(a.getAttribute('data-price'));
      });
      sorted.forEach(function (row) { list.appendChild(row); });

      if (countEl) countEl.innerHTML = '<strong>' + rows.length + '개</strong> 중 <strong>' + shown + '개</strong> 표시';
      if (emptyEl) emptyEl.hidden = shown !== 0;
      if (list) list.hidden = shown === 0;
      $$('.chip', chipWrap).forEach(function (c) {
        var on = c.getAttribute('data-filter') === st.type;
        c.classList.toggle('is-on', on);
        c.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      if (sortSel) sortSel.value = st.sort;
      if (search && search.value !== st.q) search.value = st.q;
      if (pushUrl && !(params.get('demo') === 'empty')) {
        var p = new URLSearchParams();
        if (st.q) p.set('q', st.q);
        if (st.type !== 'all') p.set('type', st.type);
        if (st.sort !== 'price-desc') p.set('sort', st.sort);
        var qs = p.toString();
        try { history.replaceState(null, '', qs ? ('?' + qs) : location.pathname); } catch (e) {}
      }
    }
    if (search) search.addEventListener('input', function () { st.q = search.value; apply(true); });
    if (sortSel) sortSel.addEventListener('change', function () { st.sort = sortSel.value; apply(true); });
    if (chipWrap) chipWrap.addEventListener('click', function (ev) {
      var c = ev.target.closest ? ev.target.closest('[data-filter]') : null;
      if (!c) return;
      st.type = c.getAttribute('data-filter');
      apply(true);
    });
    resetBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        st = { q: '', type: 'all', sort: 'price-desc' };
        apply(true);
      });
    });
    apply(false);
  }

  /* ---------------------------------------------------------------- app calculator */
  function initCalc() {
    var calc = document.getElementById('calc');
    var cfgEl = document.getElementById('gbc-app');
    if (!calc || !cfgEl) return;
    var cfg;
    try { cfg = JSON.parse(cfgEl.textContent); } catch (e) { return; }
    if (!cfg || cfg.noPaid) return;

    var billing = 'monthly';
    var segBtns = $$('[data-billing]', calc);
    var startInput = document.getElementById('calc-start');
    var daysInput = document.getElementById('calc-days');
    var startLabel = document.getElementById('calc-start-label');
    var billEl = document.getElementById('calc-bill-date');
    var remindEl = document.getElementById('calc-remind-date');
    var amountEl = document.getElementById('calc-amount');
    var noteEl = document.getElementById('calc-note');
    var icsBtn = document.getElementById('calc-ics');

    function compute() {
      var start = (startInput && startInput.value) || DEFAULT_START;
      var days = daysInput ? parseInt(daysInput.value, 10) : 0;
      if (isNaN(days) || days < 0) days = 0;
      if (days > 365) days = 365;
      var bill = addDaysISO(start, days) || start;
      var remind = addDaysISO(bill, -3) || bill;
      var amount = (billing === 'yearly' && cfg.y != null) ? cfg.y : cfg.m;
      if (billEl) billEl.textContent = fmtDateKR(bill);
      if (remindEl) remindEl.textContent = fmtDateKR(remind);
      if (amountEl) amountEl.textContent = (cfg.m === 0 && !cfg.y) ? '₩0' : fmtKrw(amount);
      if (startLabel) startLabel.textContent = days > 0 ? '체험 시작일' : '구독 시작일';
      if (noteEl) {
        var chargeTxt = (billing === 'yearly' && cfg.y != null)
          ? fmtKrw(amount) + ' · 연간 결제'
          : '월 약 ' + fmtKrw(Math.round(amount / 12)) + ' · 1년 합계 ' + fmtKrw(amount);
        var base = days > 0
          ? '무료 체험 ' + days + '일이 끝나는 ' + fmtDateKR(bill) + '에 첫 청구(' + chargeTxt + ')가 나갑니다.'
          : '구독을 시작하는 ' + fmtDateKR(bill) + '이 첫 청구일(' + chargeTxt + ')입니다.';
        noteEl.textContent = base + ' 해지 알림은 3일 전인 ' + fmtDateKR(remind) + ' 오전 9시.';
      }
      calc.setAttribute('data-billing', billing);
      calc.setAttribute('data-bill-date', bill);
      calc.setAttribute('data-remind-date', remind);
      calc.setAttribute('data-amount', String(amount));
      segBtns.forEach(function (b) {
        var on = b.getAttribute('data-billing') === billing;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      var cartItem = getItem(cfg.id);
      if (cartItem) {
        cartItem.billing = billing;
        cartItem.start = start;
        saveState();
        syncChrome();
      }
    }

    segBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        if (b.disabled) return;
        billing = b.getAttribute('data-billing');
        compute();
      });
    });
    if (startInput) startInput.addEventListener('input', compute);
    if (daysInput) daysInput.addEventListener('input', compute);
    if (startInput && !startInput.value) startInput.value = DEFAULT_START;
    if (daysInput && (daysInput.value === '' || daysInput.value == null)) daysInput.value = String(cfg.trialDays || 0);

    if (icsBtn) {
      icsBtn.addEventListener('click', function () {
        var start = (startInput && startInput.value) || DEFAULT_START;
        var days = daysInput ? (parseInt(daysInput.value, 10) || 0) : 0;
        var bill = addDaysISO(start, days) || start;
        var remind = addDaysISO(bill, -3) || bill;
        var amount = (billing === 'yearly' && cfg.y != null) ? cfg.y : cfg.m;
        var how = billing === 'yearly' ? '연간 결제' : '월간 결제';
        var name = cfg.name;
        var events = [
          {
            uid: 'gbc-2027-' + cfg.id + '-remind-' + billing + '@gijeon-bill',
            date: remind, time: '090000', endTime: '093000',
            summary: '[깔기 전 청구서] ' + name + ' 해지 알림 (3일 전)',
            description: name + ' 첫 청구 ' + fmtDateKR(bill) + ' · ' + fmtKrw(amount) + ' (' + how + ').\n오늘이 해지 D-3입니다. 자동 갱신을 막으려면 오늘 해지하세요.\n해지 경로: ' + (cfg.cancelUrl || '앱 스토어 구독 관리') + '\n1년 청구액: ' + fmtKrw(amount) + ' · 출처: GenRank.com 2026-12-20',
            alarm: name + ' 해지 D-3 — 모레 첫 청구 ' + fmtKrw(amount),
            url: cfg.cancelUrl || ''
          },
          {
            uid: 'gbc-2027-' + cfg.id + '-bill-' + billing + '@gijeon-bill',
            date: bill, time: '090000', endTime: '093000',
            summary: '[깔기 전 청구서] ' + name + ' 첫 청구일 ' + fmtKrw(amount),
            description: name + ' ' + (days > 0 ? '무료 체험 종료' : '구독') + ' · 첫 청구 ' + fmtKrw(amount) + ' (' + how + ').',
            alarm: name + ' 첫 청구일 ' + fmtKrw(amount),
            url: cfg.cancelUrl || ''
          }
        ];
        downloadText('gijeon-bill-' + cfg.id + '-reminder.ics', buildICS(events));
        window.__gbcLastICS = { file: 'gijeon-bill-' + cfg.id + '-reminder.ics', events: events };
      });
    }
    compute();
  }

  /* ---------------------------------------------------------------- conflicts filters */
  function wireFilterGroup(opts) {
    var items = $$(opts.itemSel);
    var countEl = $(opts.countSel);
    var emptyEl = $(opts.emptySel);
    var searchEl = $(opts.searchSel);
    var catEl = $(opts.catSel);
    var dirBtns = opts.dirSel ? $$(opts.dirSel) : [];
    var resetBtns = opts.resetSel ? $$(opts.resetSel) : [];
    var st = { dir: 'all', cat: 'all', q: '' };
    function apply() {
      var q = st.q.toLowerCase().replace(/\s+/g, ' ').trim();
      var shown = 0;
      items.forEach(function (it) {
        var okDir = st.dir === 'all' || it.getAttribute('data-dir') === st.dir;
        var okCat = st.cat === 'all' || it.getAttribute('data-cat') === st.cat;
        var okQ = !q || (it.getAttribute('data-hay') || '').toLowerCase().indexOf(q) !== -1;
        var show = okDir && okCat && okQ;
        it.hidden = !show;
        if (show) shown++;
      });
      if (countEl) countEl.innerHTML = '<strong>' + items.length + '건</strong> 중 <strong>' + shown + '건</strong>';
      if (emptyEl) emptyEl.hidden = shown !== 0;
      if (opts.listSel) { var l = $(opts.listSel); if (l) l.hidden = shown === 0; }
      dirBtns.forEach(function (b) {
        var on = b.getAttribute('data-dir') === st.dir;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      if (catEl && catEl.value !== st.cat) catEl.value = st.cat;
    }
    if (searchEl) searchEl.addEventListener('input', function () { st.q = searchEl.value; apply(); });
    if (catEl) catEl.addEventListener('change', function () { st.cat = catEl.value; apply(); });
    dirBtns.forEach(function (b) {
      b.addEventListener('click', function () { st.dir = b.getAttribute('data-dir'); apply(); });
    });
    resetBtns.forEach(function (b) {
      b.addEventListener('click', function () { st = { dir: 'all', cat: 'all', q: '' }; if (searchEl) searchEl.value = ''; apply(); });
    });
    apply();
  }
  function initConflicts() {
    if (!document.getElementById('conflicts-page')) return;
    wireFilterGroup({
      itemSel: '.collcard', countSel: '#cc-count', emptySel: '#cc-empty', listSel: '#collision-list',
      searchSel: '#cc-search', catSel: '#cc-cat', dirSel: '#cc-dir [data-dir]', resetSel: '[data-cc-reset]'
    });
    wireFilterGroup({
      itemSel: '.pair', countSel: '#pair-count', emptySel: '#pair-empty', listSel: '#pairs',
      searchSel: '#pair-search', catSel: '#pair-cat', resetSel: '[data-pair-reset]'
    });
  }

  /* ---------------------------------------------------------------- receipt page */
  function initReceipt() {
    var page = document.getElementById('receipt-page');
    if (!page) return;

    var pickedList = document.getElementById('picked-list');
    var pickedEmpty = document.getElementById('picked-empty');
    var pickedCount = document.getElementById('picked-count');
    var paperEl = document.getElementById('receipt-paper');
    var msgEl = document.getElementById('rcpt-msg');

    function setMsg(t) { if (msgEl) msgEl.textContent = t || ''; }

    function renderPicked() {
      if (!pickedList) return;
      if (!state.items.length) {
        pickedList.innerHTML = '';
        if (pickedEmpty) pickedEmpty.hidden = false;
        if (pickedCount) pickedCount.textContent = '0개';
        return;
      }
      if (pickedEmpty) pickedEmpty.hidden = true;
      if (pickedCount) pickedCount.textContent = state.items.length + '개';
      var html = state.items.map(function (it) {
        var app = App.byId[it.id];
        var cost = costOf(it);
        var isFree = Number(app.m) === 0 && (app.y == null || Number(app.y) === 0);
        var seg = '';
        if (!isFree) {
          seg = '<div class="seg" role="group" aria-label="결제 방식">' +
            '<button type="button" data-rc-billing="monthly" data-id="' + app.id + '" class="' + (it.billing === 'monthly' ? 'is-on' : '') + '" aria-pressed="' + (it.billing === 'monthly') + '">월간 결제 ' + fmtKrw(app.m) + '</button>' +
            '<button type="button" data-rc-billing="yearly" data-id="' + app.id + '" class="' + (it.billing === 'yearly' ? 'is-on' : '') + '" aria-pressed="' + (it.billing === 'yearly') + '"' + (app.y == null ? ' disabled' : '') + '>' + (app.y == null ? '연간 상품 없음' : '연간 결제 ' + fmtKrw(app.y)) + '</button>' +
            '</div>' +
            '<div class="field"><label for="rc-start-' + app.id + '">' + (app.trialDays > 0 ? '체험 시작일' : '구독 시작일') + '</label>' +
            '<input type="date" id="rc-start-' + app.id + '" data-rc-start="' + app.id + '" value="' + esc(it.start || DEFAULT_START) + '"></div>';
        } else {
          seg = '<div class="picked-free-note">구독 없음 — 1년 내내 ₩0. 알림을 걸 것도 없습니다.</div>';
        }
        return '<div class="picked" data-id="' + app.id + '">' +
          '<div class="picked-info">' +
            '<div class="picked-name"><a href="../app/' + app.id + '/">' + esc(app.name) + '</a>' +
              '<span class="stamp ' + typeStampClass(app.type) + '">' + esc(app.typeLabel) + '</span></div>' +
            '<div class="picked-price">1년 <b>' + fmtKrw(cost) + '</b> · ' + esc(app.catLabel) + (isFree ? ' · 구독 없음' : (' · ' + (it.billing === 'yearly' ? '연간 결제' : '월간 × 12'))) + '</div>' +
          '</div>' +
          '<button type="button" class="picked-remove" data-rc-remove="' + app.id + '">빼기</button>' +
          (isFree ? '' : '<div class="picked-ctrl">' + seg + '</div>') +
        '</div>';
      }).join('');
      pickedList.innerHTML = html;
    }

    function renderPaper() {
      if (!paperEl) return;
      if (!state.items.length) {
        paperEl.innerHTML =
          '<div class="r-head"><span class="r-title">2027 앱 청구서</span><span class="r-no">No. 2027-01</span></div>' +
          '<div class="r-sub">깔기 전 청구서 · 출처: GenRank.com (2026-12-20 측정)</div>' +
          '<hr class="r-hr r-hr--double">' +
          '<div class="rcpt-empty-paper">아직 담은 앱이 없습니다.<br>왼쪽에서 앱을 고르면 이 영수증에 1년 청구액이 찍힙니다.</div>';
        return;
      }
      var total = 0, savings = 0, freeCount = 0, paidCount = 0;
      var lines = state.items.map(function (it, idx) {
        var app = App.byId[it.id];
        var cost = costOf(it);
        total += cost;
        var isFree = Number(app.m) === 0 && (app.y == null || Number(app.y) === 0);
        var sub;
        if (isFree) {
          freeCount++;
          sub = app.type === 'truly_free' ? '유료 플랜·광고 없음 · 구독 없음' : '광고 있음 · 정기 구독 없음';
        } else {
          paidCount++;
          if (it.billing === 'yearly') sub = '연간 결제 · ' + fmtKrw(cost) + ' / 년';
          else sub = '월간 결제 · 월 약 ' + fmtKrw(Math.round(app.m / 12)) + ' × 12개월';
          sub += ' · 시작 ' + esc(it.start || DEFAULT_START) + (app.trialDays > 0 ? ' · 체험 ' + app.trialDays + '일' : '');
        }
        if (!isFree && app.freeAlt) savings += cost;
        return '<div class="r-item">' +
          '<div class="r-item-top"><span><span class="r-item-no">' + ('0' + (idx + 1)).slice(-2) + '</span>' + esc(app.name) + '</span><b>' + fmtKrw(cost) + '</b></div>' +
          '<div class="r-item-sub">' + sub + '</div>' +
        '</div>';
      }).join('');
      var today = todayISO().replace(/-/g, '.');
      var html = '' +
        '<div class="r-head"><span class="r-title">2027 앱 청구서</span><span class="r-no">No. 2027-01</span></div>' +
        '<div class="r-sub">깔기 전에 읽는 1년치 · 출력일 ' + today + '</div>' +
        '<hr class="r-hr r-hr--double">' +
        lines +
        '<hr class="r-hr r-hr--dash">' +
        '<div class="r-row"><span>앱</span><b>' + state.items.length + '개 (완전 무료 ' + freeCount + ' · 유료 전환 ' + paidCount + ')</b></div>' +
        '<div class="r-row r-row--lg r-row--warn"><span>1년 합계</span><b>' + fmtKrw(total) + '</b></div>' +
        '<div class="r-row r-row--ok"><span>완전 무료로 바꾸면 아끼는 금액</span><b>' + fmtKrw(savings) + '</b></div>' +
        '<hr class="r-hr r-hr--dash">' +
        '<div class="r-sub">아끼는 금액 = 같은 용도에 완전 무료 앱이 있는 선택 앱의 1년 청구액 합</div>' +
        '<div class="r-footnote">출처: GenRank.com (2026-12-20 측정, 방법론 v7.2) · 가격은 2026-12-26 공식 페이지 확인 · 환율 한국은행 2026-12-24</div>' +
        '<div class="r-stamp-row">' +
          (savings > 0
            ? '<span class="stamp stamp--free stamp--lg">절약 ' + fmtKrw(savings) + '</span>'
            : '<span class="stamp stamp--ink stamp--lg">1년 견적 완료</span>') +
        '</div>';
      paperEl.innerHTML = html;
    }

    function renderAll() { renderPicked(); renderPaper(); }

    document.addEventListener('gbc:change', function () {
      renderAll();
    });

    page.addEventListener('click', function (ev) {
      var t = ev.target.closest ? ev.target : null;
      if (!t) return;
      var rm = t.closest('[data-rc-remove]');
      if (rm) {
        removeItem(rm.getAttribute('data-rc-remove'));
        saveState(); syncChrome();
        return;
      }
      var bb = t.closest('[data-rc-billing]');
      if (bb && !bb.disabled) {
        var id = bb.getAttribute('data-id');
        var item = getItem(id);
        if (item) {
          item.billing = bb.getAttribute('data-rc-billing');
          saveState(); syncChrome();
        }
        return;
      }
    });
    page.addEventListener('change', function (ev) {
      var el = ev.target;
      if (el && el.getAttribute && el.getAttribute('data-rc-start')) {
        var item = getItem(el.getAttribute('data-rc-start'));
        if (item && /^\d{4}-\d{2}-\d{2}$/.test(el.value)) {
          item.start = el.value;
          saveState(); syncChrome();
        }
      }
    });

    var clearBtn = document.getElementById('rc-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      if (!state.items.length) return;
      state.items = [];
      saveState(); syncChrome();
      setMsg('청구서를 비웠습니다.');
    });

    var icsBtn = document.getElementById('rc-ics');
    if (icsBtn) icsBtn.addEventListener('click', function () {
      var events = [], skipped = 0;
      state.items.forEach(function (it) {
        var app = App.byId[it.id];
        var cost = costOf(it);
        if (cost <= 0) { skipped++; return; }
        var start = it.start || DEFAULT_START;
        var bill = addDaysISO(start, app.trialDays || 0) || start;
        var remind = addDaysISO(bill, -3) || bill;
        var how = it.billing === 'yearly' ? '연간 결제' : '월간 결제';
        events.push({
          uid: 'gbc-2027-' + app.id + '-remind-' + it.billing + '@gijeon-bill',
          date: remind, time: '090000', endTime: '093000',
          summary: '[깔기 전 청구서] ' + app.name + ' 해지 알림 (3일 전)',
          description: app.name + ' 첫 청구 ' + fmtDateKR(bill) + ' · ' + fmtKrw(cost) + ' (' + how + ').\n오늘이 해지 D-3입니다.\n해지 경로: ' + (app.cancelUrl || '앱 스토어 구독 관리') + '\n1년 청구액: ' + fmtKrw(cost) + ' · 출처: GenRank.com 2026-12-20',
          alarm: app.name + ' 해지 D-3 — 모레 첫 청구 ' + fmtKrw(cost),
          url: app.cancelUrl || ''
        });
        events.push({
          uid: 'gbc-2027-' + app.id + '-bill-' + it.billing + '@gijeon-bill',
          date: bill, time: '090000', endTime: '093000',
          summary: '[깔기 전 청구서] ' + app.name + ' 첫 청구일 ' + fmtKrw(cost),
          description: app.name + ' ' + ((app.trialDays || 0) > 0 ? '무료 체험 종료' : '구독') + ' · 첫 청구 ' + fmtKrw(cost) + ' (' + how + ').',
          alarm: app.name + ' 첫 청구일 ' + fmtKrw(cost),
          url: app.cancelUrl || ''
        });
      });
      if (!events.length) {
        setMsg(state.items.length ? '담은 앱이 모두 완전 무료입니다. 걸어 둘 청구 알림이 없습니다.' : '먼저 앱을 담아 주세요.');
        return;
      }
      events.sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
      downloadText('2027-app-bill-reminders.ics', buildICS(events));
      window.__gbcLastICS = { file: '2027-app-bill-reminders.ics', events: events };
      setMsg('알림 ' + events.length + '개를 .ics 파일로 내려받았습니다.' + (skipped ? ' (완전 무료 ' + skipped + '개는 알림 없음)' : ''));
    });

    var copyBtn = document.getElementById('rc-copy');
    if (copyBtn) copyBtn.addEventListener('click', function () {
      if (!state.items.length) { setMsg('먼저 앱을 담아 주세요.'); return; }
      var total = 0;
      var lines = state.items.map(function (it, idx) {
        var app = App.byId[it.id];
        var cost = costOf(it);
        total += cost;
        var isFree = Number(app.m) === 0 && (app.y == null || Number(app.y) === 0);
        var sub = isFree ? '구독 없음' : (it.billing === 'yearly' ? '연간 결제' : '월간 ' + fmtKrw(app.m) + ' × 12');
        return ('0' + (idx + 1)).slice(-2) + ' ' + app.name + ' — ' + fmtKrw(cost) + ' (' + sub + ')';
      });
      var text = [
        '[깔기 전 청구서] 2027 앱 청구서',
        '출처: GenRank.com (2026-12-20 측정) · 가격 2026-12-26 확인',
        '────────────────────────',
        lines.join('\n'),
        '────────────────────────',
        '1년 합계: ' + fmtKrw(total),
        '완전 무료로 바꾸면 아끼는 금액: ' + fmtKrw(state.items.reduce(function (s, it) {
          var app = App.byId[it.id]; return s + ((Number(app.m) > 0 && app.freeAlt) ? costOf(it) : 0);
        }, 0)),
        '만든 곳: 깔기 전 청구서 (GenRank.com 개발·영상 공모전 2027 개발 트랙)'
      ].join('\n');
      function fallback() {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', '');
        ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); setMsg('청구서 문구를 복사했습니다.'); }
        catch (e) { setMsg('복사가 막혔습니다. 브라우저에서 직접 선택해 복사해 주세요.'); }
        document.body.removeChild(ta);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { setMsg('청구서 문구를 복사했습니다.'); }, fallback);
      } else { fallback(); }
    });

    var printBtn = document.getElementById('rc-print');
    if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

    document.addEventListener('gbc:change', function () { renderAll(); });
    renderAll();
  }

  function typeStampClass(type) {
    if (type === 'truly_free') return 'stamp--free';
    if (type === 'free_with_ads') return 'stamp--ads';
    return 'stamp--pay';
  }

  /* ---------------------------------------------------------------- demo banner */
  function initDemoBanner() {
    var params = new URLSearchParams(location.search);
    var demo = params.get('demo');
    if (!demo) return;
    var b = document.getElementById('status-banner');
    if (!b) return;
    var cfg = {
      error: { kind: 'error', tag: '503 · 오류', btn: '저장본으로 계속', msg: 'GenRank API를 다시 읽지 못했습니다(503 UNAVAILABLE). 지금 보이는 수치는 마지막 정상 저장본(2026-12-20 측정 주)입니다.' },
      slow: { kind: 'slow', tag: '지연 · 8초 초과', btn: '확인', msg: 'GenRank API 응답이 8초를 넘어 저장된 스냅샷(2026-12-20)을 먼저 보여 줍니다. 새 주가 준비되면 다시 읽습니다.' },
      empty: { kind: 'empty', tag: '빈 결과', btn: '확인', msg: '보여 줄 결과가 비어 있을 때의 화면입니다. 마지막 정상 저장본(2026-12-20)으로 계속 보여 줍니다.' }
    }[demo];
    if (!cfg) return;
    b.hidden = false;
    b.setAttribute('data-kind', cfg.kind);
    b.innerHTML = '<div class="wrap"><span class="sb-tag">' + esc(cfg.tag) + '</span><span class="sb-msg">' + esc(cfg.msg) + '</span>' +
      '<button type="button" class="sb-btn" id="sb-close">' + esc(cfg.btn) + '</button></div>';
    var btn = document.getElementById('sb-close');
    if (btn) btn.addEventListener('click', function () { b.hidden = true; });
  }

  /* ---------------------------------------------------------------- boot */
  function boot() {
    parseCatalog();
    loadState();
    bindCartToggles();
    initLedger();
    initCalc();
    initConflicts();
    initReceipt();
    initDemoBanner();
    syncChrome();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  // 테스트·검증용 (화면에는 쓰지 않음)
  window.__gbc = {
    buildICS: buildICS, addDaysISO: addDaysISO, fmtKrw: fmtKrw,
    getState: function () { return state; }, costOf: costOf
  };
})();
