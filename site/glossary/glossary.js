/* 만화로 보는 배터리 용어집 — 그림 상태 바꾸기, 주소로 들어온 칸 열기, 용어 찾기 */
(function () {
  'use strict';
  var calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var each = function (l, f) { Array.prototype.forEach.call(l, f); };

  /* 1. 논문 그림: 단추를 누르면 사진을 바꾸고, 리튬(초록)과 전자(노랑)를 길 따라 움직인다. */
  each(document.querySelectorAll('.nf'), function (fig) {
    var btns = fig.querySelectorAll('.sw button'), flows = [], dir = 1, on = false, last = 0, seen = false;
    each(fig.querySelectorAll('.flow'), function (svg) {
      each(svg.querySelectorAll('path'), function (p) {
        var len = p.getTotalLength(), n = +p.dataset.n || 1, big = svg.viewBox.baseVal.width / (p.dataset.k === 'e' ? 34 : 24);
        for (var i = 0; i < n; i++) {
          var im = document.createElementNS('http://www.w3.org/2000/svg', 'image');
          im.setAttribute('href', 'img/sp_' + p.dataset.k + '.webp'); im.setAttribute('width', big); im.setAttribute('height', big); svg.appendChild(im);
          flows.push({ p: p, len: len, im: im, r: big / 2, t: (i + .35) / n });
        }
      });
    });
    function put() { flows.forEach(function (f) { var q = f.p.getPointAtLength(f.t * f.len); f.im.setAttribute('x', q.x - f.r); f.im.setAttribute('y', q.y - f.r); f.im.setAttribute('opacity', Math.min(1, f.t * 9, (1 - f.t) * 9)); }); }
    function step(now) {
      if (!on || !seen) { last = 0; return; }
      var dt = last ? Math.min(.05, (now - last) / 1000) : 0; last = now;
      flows.forEach(function (f) { f.t = (f.t + dir * dt * .22 + 1) % 1; }); put(); requestAnimationFrame(step);
    }
    function set(i) {
      each(btns, function (b, k) { b.setAttribute('aria-pressed', k === i ? 'true' : 'false'); });
      each(fig.querySelectorAll('.im'), function (box) { var st = box.querySelectorAll('.st'); if (st.length > 1) each(st, function (m) { m.classList.toggle('off', !m.classList.contains('st-' + i)); }); });
      each(fig.querySelectorAll('[data-on]'), function (m) { m.hidden = m.dataset.on.indexOf(i) < 0; });
      dir = i === 1 ? -1 : 1;
    }
    each(btns, function (b, i) { b.addEventListener('click', function () { set(i); if (flows.length && !calm && !on) { on = true; requestAnimationFrame(step); } }); });
    if (btns.length) set(0);
    put();
    if (flows.length && 'IntersectionObserver' in window) new IntersectionObserver(function (e) { seen = e[0].isIntersecting; if (seen && on) requestAnimationFrame(step); }).observe(fig); else seen = true;
  });

  /* 2. #칸 으로 들어오면 접힌 칸을 열고 그 자리로 간다. 예전 주소(#cathode 등)는 새 쪽으로 보낸다. */
  function go() {
    var id = decodeURIComponent(location.hash.slice(1)); if (!id) return;
    var el = document.getElementById(id);
    if (!el) { if (document.querySelector('.hub') && document.querySelector('a[href="' + CSS.escape(id) + '.html"]')) location.replace(id + '.html'); return; }
    var d = el.closest('details'); if (d) d.open = true;
    requestAnimationFrame(function () { el.scrollIntoView({ block: 'start', behavior: 'instant' }); });
  }
  window.addEventListener('hashchange', go); go();

  each(document.querySelectorAll('.dp'), function (d) {
    function more() { if (d.open) each(d.querySelectorAll('.tbl-scroll'), function (s) { s.classList.toggle('more', s.scrollWidth > s.clientWidth + 6); }); }
    d.addEventListener('toggle', more); more();
  });

  /* 3. 용어 찾기 — 처음 누를 때 낱말 목록을 받아 온다. */
  var q = document.getElementById('q'); if (!q) return;
  var out = document.getElementById('qr'), note = document.getElementById('qn'), first = note.textContent, list = null, wait = null;
  var norm = function (s) { return s.toLowerCase().normalize('NFKC').replace(/[\s·\-_/()]/g, ''); };
  function load() { return wait || (wait = fetch('terms.json').then(function (r) { return r.json(); }).then(function (l) { l.forEach(function (x) { x.a = norm(x.t); x.b = norm(x.e || ''); x.c = norm(x.d || ''); }); list = l; }, function () { wait = null; note.textContent = '낱말 목록을 받지 못했습니다. 잠시 뒤 다시 입력해 주십시오.'; })); }
  function show() {
    var k = norm(q.value); out.textContent = ''; if (!k) { note.textContent = first; return; } if (!list) return;
    var hit = list.map(function (x) { var s = x.a === k || x.b === k ? 0 : x.a.indexOf(k) === 0 || x.b.indexOf(k) === 0 ? 1 : x.a.indexOf(k) > 0 || x.b.indexOf(k) > 0 ? 2 : x.c.indexOf(k) >= 0 ? 4 : 9; return [s + (x.k === 1 ? 0 : x.k === 2 ? .6 : .3), x]; }).filter(function (h) { return h[0] < 9; }).sort(function (a, b) { return a[0] - b[0]; });
    note.textContent = hit.length ? hit.length + '개를 찾았습니다' + (hit.length > 12 ? '. 가까운 것부터 12개만 보입니다.' : '.') : '"' + q.value + '"에 맞는 낱말이 없습니다. 짧게 줄이거나 영문 약자로 찾아 보십시오.';
    hit.slice(0, 12).forEach(function (h) {
      var x = h[1], li = document.createElement('li'), a = document.createElement('a'), b = document.createElement('b'); a.href = x.u; if (x.n) { var n = document.createElement('i'); n.textContent = x.n; a.appendChild(n); } b.textContent = x.t; a.appendChild(b);
      if (x.e) { var s = document.createElement('small'); s.textContent = x.e; a.appendChild(s); }
      if (x.d) { var d = document.createElement('span'); d.textContent = x.d; a.appendChild(d); }
      li.appendChild(a); out.appendChild(li);
    });
  }
  q.addEventListener('focus', load, { once: true });
  q.addEventListener('input', function () { load().then(show); });
})();
