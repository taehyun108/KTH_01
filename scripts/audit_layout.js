// 페이지 가독성 자동 점검(로컬 전용 · node + playwright 필요) — 2026-12-08
//   휴대폰(390px)·PC(1280px) 폭에서 ① 화면 밖으로 나간 요소 ② 부모보다 넓은 표
//   ③ SVG 그림 속 글자 겹침·그림 밖으로 나간 글자·9px 미만 글씨를 찾는다.
//   쓰는 법: node scripts/audit_layout.js $PWD/site/trade/index.html   (용어집은 scripts/audit_glossary.js)
//   움직이는 이온 표시(Li⁺ 등)는 애니메이션 위치 때문에 '밖·겹침'으로 잡힐 수 있다 — 무시해도 된다.
const { chromium } = require('playwright');
const pages = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    for (const url of pages) {
      const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
      await p.route('**/fonts.googleapis.com/**', r => r.abort());
      await p.route('**/fonts.gstatic.com/**', r => r.abort());
      await p.goto('file://' + url);
      await p.waitForTimeout(800);
      const r = await p.evaluate(() => {
        const W = window.innerWidth, out = { docOverflow: document.documentElement.scrollWidth - W, wide: [], tables: [], svgs: [] };
        const desc = el => (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''));
        // 화면 밖으로 나간 요소(가장 바깥 것만)
        for (const el of document.querySelectorAll('main *, header *, body > section *')) {
          const rc = el.getBoundingClientRect();
          if (rc.width === 0) continue;
          let sc = el.parentElement, scroll = false;
          while (sc) { const ox = getComputedStyle(sc).overflowX; if (ox === 'auto' || ox === 'scroll') { scroll = true; break; } sc = sc.parentElement; }
          if (!scroll && rc.right > W + 1 && !(el.parentElement && el.parentElement.getBoundingClientRect().right > W + 1)) out.wide.push(desc(el) + ' right=' + Math.round(rc.right));
        }
        for (const t of document.querySelectorAll('table')) {
          const par = t.parentElement, pr = par.getBoundingClientRect(), tr = t.getBoundingClientRect();
          if (tr.width > pr.width + 1) out.tables.push(desc(t) + ` ${Math.round(tr.width)}>${Math.round(pr.width)}`);
        }
        let si = 0;
        for (const svg of document.querySelectorAll('svg')) {
          si++;
          const sr = svg.getBoundingClientRect();
          if (sr.width < 40) continue;
          const texts = [...svg.querySelectorAll('text')].map(t => ({ t, r: t.getBoundingClientRect(), s: t.textContent.trim().slice(0, 18) })).filter(x => x.r.width > 0 && x.s);
          const small = texts.filter(x => x.r.height < 9).length;
          const outside = texts.filter(x => x.r.left < sr.left - 1 || x.r.right > sr.right + 1 || x.r.top < sr.top - 1 || x.r.bottom > sr.bottom + 1).map(x => x.s);
          const over = [];
          for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
            const a = texts[i].r, c = texts[j].r;
            const ix = Math.min(a.right, c.right) - Math.max(a.left, c.left), iy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
            if (ix > 1 && iy > 1 && ix * iy > 0.15 * Math.min(a.width * a.height, c.width * c.height)) over.push(texts[i].s + ' ⟷ ' + texts[j].s);
          }
          const minH = texts.length ? Math.min(...texts.map(x => x.r.height)) : 0;
          if (small || outside.length || over.length) {
            const cap = svg.closest('figure, .diagram, details, section');
            out.svgs.push({ i: si, where: cap ? desc(cap) : '', w: Math.round(sr.width), texts: texts.length, small, minH: Math.round(minH * 10) / 10, outside: outside.slice(0, 6), over: over.slice(0, 8) });
          }
        }
        out.wide = out.wide.slice(0, 15);
        return out;
      });
      const name = url.split('/site/')[1];
      console.log(`\n### ${name} @${w}px  문서 가로넘침=${r.docOverflow}`);
      if (r.wide.length) console.log('  화면 밖:', r.wide.join(' | '));
      if (r.tables.length) console.log('  표 넘침:', r.tables.join(' | '));
      for (const s of r.svgs) console.log(`  SVG#${s.i} ${s.where} w=${s.w} 글자${s.texts} 작은글씨(<9px)=${s.small} 최소=${s.minH}px 밖=${JSON.stringify(s.outside)} 겹침=${JSON.stringify(s.over)}`);
      await p.close();
    }
  }
  await b.close();
})();
