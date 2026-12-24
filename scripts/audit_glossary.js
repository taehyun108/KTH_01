// 용어집 화면 점검(로컬 전용 · node + playwright 필요) — 2026-12-24
//   모든 화를 여러 폭으로 띄워 ① 화면 밖으로 나간 요소 ② 그림 이름표끼리·설명과의 겹침 ③ 말풍선 겹침 ④ 없는 파일·스크립트 오류를 찾는다.
//   그림의 상태 단추를 모두 눌러 보고, 접힌 칸도 다 펼쳐 본다. 글감이나 그림을 고친 뒤 한 번 돌린다.
//   쓰는 법: node scripts/audit_glossary.js 320,390,768,1280 [cathode.html …]
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
(async () => {
  const widths = (process.argv[2] || '320,390,768,1280').split(',').map(Number), root = path.join(__dirname, '../site'), T = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.webp': 'image/webp', '.json': 'application/json', '.woff2': 'font/woff2' };
  let pages = process.argv.slice(3); if (!pages.length) pages = fs.readdirSync(root + '/glossary').filter(f => f.endsWith('.html'));
  const s = http.createServer((q, r) => { let f = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (f.endsWith('/')) f += 'index.html'; fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { 'content-type': T[path.extname(f)] || 'application/octet-stream' }); r.end(b); } }); }).listen(0);
  const b = await chromium.launch(); let n = 0;
  const one = async (page, w) => {
    const p = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: 1 }), bad = [];
    p.on('pageerror', e => bad.push('오류 ' + e.message)); p.on('response', r => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); }); p.on('console', m => { if (m.type() === 'error') bad.push('콘솔 ' + m.text()); });
    await p.goto(`http://localhost:${s.address().port}/glossary/${page}`); await p.evaluate(async () => { document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager'); await Promise.all([...document.images].map(i => i.decode().catch(() => 0))); await document.fonts.ready; });
    const measure = () => {
      const W = document.documentElement.clientWidth, o = [];
      if (document.documentElement.scrollWidth > W) o.push('가로 스크롤 ' + document.documentElement.scrollWidth);
      document.querySelectorAll('main *').forEach(e => { if (e.closest('svg') || e.closest('.tbl-scroll') || (e.closest('details') && !e.closest('details').open)) return; const r = e.getBoundingClientRect(); if (r.width && (r.right > W + 1 || r.left < -1)) o.push('넘침 ' + e.tagName + '.' + e.className + ' ' + Math.round(r.left) + '~' + Math.round(r.right) + ' ' + (e.textContent || '').trim().slice(0, 16)); });
      const vis = e => !e.hidden && !e.closest('[hidden]') && getComputedStyle(e).display !== 'none' && getComputedStyle(e).opacity !== '0';
      const X = (a, b, t = 1) => a.left < b.right - t && b.left < a.right - t && a.top < b.bottom - t && b.top < a.bottom - t;
      document.querySelectorAll('.nf').forEach(nf => { const L = [...nf.querySelectorAll('.lb,.un,.ltr')].filter(vis).filter(e => e.textContent).map(e => [e.textContent.slice(0, 18), e.getBoundingClientRect(), e]); for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length; j++) if (X(L[i][1], L[j][1])) o.push('이름표 겹침 ' + (nf.id || '') + ' ' + L[i][0] + ' × ' + L[j][0]); });
      document.querySelectorAll('.nf').forEach(nf => { const f = nf.getBoundingClientRect(); nf.querySelectorAll('.lb').forEach(e => { if (!vis(e) || !e.textContent) return; const r = e.getBoundingClientRect(); if (r.left < f.left + 1 || r.right > f.right - 1) o.push('이름표가 종이 밖 ' + (nf.id || '') + ' ' + e.textContent.slice(0, 20) + ' ' + Math.round(r.left) + '~' + Math.round(r.right)); }); });
      document.querySelectorAll('.cut').forEach((c, k) => { const S = [...c.querySelectorAll('.say,.nar')].map(e => [e.textContent.slice(0, 14), e.getBoundingClientRect()]); for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length; j++) if (X(S[i][1], S[j][1])) o.push('말풍선 겹침 컷' + (k + 1) + ' ' + S[i][0] + ' × ' + S[j][0]); });
      return o;
    };
    let out = await p.evaluate(measure);
    const nb = await p.evaluate(() => Math.max(0, ...[...document.querySelectorAll('.sw')].map(s => s.querySelectorAll('button').length)));
    for (let k = 1; k < nb; k++) { await p.evaluate(k => document.querySelectorAll('.sw').forEach(s => { const x = s.querySelectorAll('button')[k]; if (x) x.click(); }), k); await p.waitForTimeout(380); out = out.concat((await p.evaluate(measure)).filter(x => !x.startsWith('말풍선')).map(x => `[상태${k}] ` + x)); }
    // 접힌 칸 모두 열고
    await p.evaluate(() => document.querySelectorAll('details').forEach(d => d.open = true)); await p.waitForTimeout(120);
    out = out.concat((await p.evaluate(measure)).filter(x => /넘침|스크롤/.test(x)).map(x => '[펼침] ' + x));
    out = [...new Set(out.concat(bad))]; n += out.length; const H = await p.evaluate(() => document.documentElement.scrollHeight); console.log((out.length ? '✗ ' : '✓ ') + page, w, out.length ? '\n    ' + out.slice(0, 14).join('\n    ') + (out.length > 14 ? `\n    … 모두 ${out.length}` : '') : ''); await p.close();
  };
  const jobs = []; for (const pg of pages) for (const w of widths) jobs.push([pg, w]);
  await Promise.all([0, 1, 2].map(async () => { while (jobs.length) { const j = jobs.shift(); try { await one(...j); } catch (e) { n++; console.log('✗ ' + j.join(' ') + ' ' + e.message.slice(0, 160)); } } }));
  console.log('문제 합계', n); await b.close(); s.close(); process.exit(n ? 1 : 0);
})();
