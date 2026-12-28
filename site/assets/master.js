/* 마스터 모드 · 비밀번호 · GitHub 요청 — 목록 화면(app.js)과 관리자 화면(admin.js)이 함께 쓴다.

   비밀번호는 화면을 가리는 자물쇠다. 사이트도 저장소도 공개라 이것만으로 지켜지는 것은 없다. 실제로 바꾸는 권한은
   GitHub 로그인이 지킨다 — 요청은 모두 'GitHub 새 이슈'로 나가고, 워크플로는 저장소 주인이 연 이슈만 처리한다.
   그래서 여기에는 비밀번호도 열쇠(토큰)도 두지 않는다. 비밀번호는 ../data/lock.json 의 해시와 견줘 보기만 한다. */
const Master = (() => {
  const REPO = 'taehyun108/KTH_01';
  const KEY = 'bra_master', ASKED = 'bra_request', MISS = 'bra_miss';
  const ROUNDS = 600000;              // 해시를 되풀이하는 횟수(admin_apply.py 가 받는 범위 안)
  const ALERT_AT = 3;                 // 잇달아 이만큼 틀리면 메일로 알린다
  const store = {                     // 저장소를 막아 둔 브라우저에서도 화면은 나오게
    get: (k) => { try { return sessionStorage.getItem(k) || ''; } catch { return ''; } },
    set: (k, v) => { try { if (v) sessionStorage.setItem(k, v); else sessionStorage.removeItem(k); } catch { /* 이 탭에서만 잊는다 */ } },
  };
  // 예전 '🔑 토큰' 버튼이 이 브라우저에 남겨 둔 GitHub 열쇠를 치운다(2026-12-28 에 없앤 기능)
  try { localStorage.removeItem('bra_gh_token'); } catch { /* 없으면 그만 */ }

  const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ── 비밀번호 ─────────────────────────────────────────────
  const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
  const unhex = (s) => new Uint8Array((String(s).match(/../g) || []).map((h) => parseInt(h, 16)));

  async function digest(pw, salt, rounds) {
    if (!window.crypto || !crypto.subtle) throw new Error('https 로 시작하는 주소로 열어야 비밀번호를 확인할 수 있습니다.');
    const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw.normalize('NFC')), 'PBKDF2', false, ['deriveBits']);
    return hex(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: unhex(salt), iterations: rounds }, key, 256));
  }
  async function readLock() {
    const res = await fetch('../data/lock.json', { cache: 'no-store' });
    if (!res.ok) throw new Error('비밀번호 파일을 받지 못했습니다. 잠시 뒤 다시 해 주세요.');
    return res.json();
  }
  // 켠 표시로 해시의 앞부분을 적어 둔다 — 비밀번호가 바뀌면 옛 표시로 열린 화면은 저절로 잠긴다
  const mark = (lock) => lock.hash.slice(0, 12);
  const isOn = () => store.get(KEY) !== '';
  const off = () => store.set(KEY, '');
  const allow = (lock) => store.set(KEY, [...new Set([...store.get(KEY).split(','), mark(lock)])].filter(Boolean).join(','));      // 방금 바꾼 새 비밀번호도(사이트에는 1~2분 뒤에 바뀐다)

  // 잇달아 틀린 횟수 — 새로 고쳐도 이어지게 브라우저에 적어 두고, 한 시간 동안 틀리지 않으면 잊는다
  let miss = { n: 0, at: 0, told: 0 };
  const missed = () => {
    try { miss = JSON.parse(localStorage.getItem(MISS)) || miss; } catch { /* 이 화면에서만 센다 */ }
    return Date.now() - miss.at < 36e5 ? miss : { n: 0, at: 0, told: 0 };
  };
  const setMiss = (m) => { miss = m; try { localStorage.setItem(MISS, JSON.stringify(m)); } catch { /* 이 화면에서만 센다 */ } };

  /* 맞으면 빈 글, 틀리면 화면에 보일 까닭 */
  async function unlock(pw) {
    const lock = await readLock(), was = missed();
    if (was.n >= 5) await sleep(Math.min(30, (was.n - 4) * 5) * 1000);      // 잇달아 틀리면 점점 천천히
    if ((await digest(pw.trim(), lock.salt, lock.iter)) === lock.hash) { setMiss({ n: 0, at: 0, told: 0 }); allow(lock); return ''; }
    const n = was.n + 1, to = await receivers(), due = n >= ALERT_AT && to.length > 0 && Date.now() - was.told > 600e3;      // 메일은 10분에 한 번만
    setMiss({ n, at: Date.now(), told: due ? Date.now() : was.told });
    if (due) Promise.all(to.map((a) => alarm(a.code, n))).then((ok) => { if (!ok.some(Boolean)) setMiss({ ...miss, told: 0 }); });       // 하나도 못 보냈으면 다음에 틀릴 때 다시
    if (!to.length) return '비밀번호가 맞지 않습니다.';
    return n < ALERT_AT ? `비밀번호가 맞지 않습니다. ${ALERT_AT}번 틀리면 관리자에게 메일로 알립니다(지금 ${n}번).`
      : due ? `비밀번호를 ${n}번 틀렸습니다. 관리자에게 메일로 알립니다.` : '비밀번호가 맞지 않습니다. 관리자에게 이미 알렸습니다.';
  }

  // ── 메일 ────────────────────────────────────────────────
  /* 이 사이트에는 서버가 없어 FormSubmit(가입 없이 쓰는 무료 메일 전달)이 대신 보낸다. 자료에는 메일 주소가 아니라 그곳에서 준
     문자열만 있다 — 사이트도 저장소도 공개라서다. 적은 비밀번호는 어디에도 보내지 않는다(본인이 한 글자 틀린 것일 수 있다). */
  async function receivers() {
    try { const s = await (await fetch('../data/settings.json', { cache: 'no-store' })).json(); return Array.isArray(s.alerts) ? s.alerts : []; } catch { return []; }
  }
  /* to: FormSubmit 문자열(처음 등록할 때만 주소) · rows: {칸 이름: 내용}. 틀려도 200 으로 답하고 success 를 글자로 준다("true"·"false"). */
  async function mail(to, subject, rows) {
    const post = (s) => fetch(`https://formsubmit.co/ajax/${encodeURI(to)}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      // _url 을 늘 같게 — 보낸 화면마다 따로 확인을 받으려 들지 않게
      body: JSON.stringify({ _subject: s, _template: 'box', _captcha: 'false', _url: new URL('../admin/', location.href).href, ...rows }),
    });
    let res = await post(subject);
    if (res.status >= 500) res = await post('KTH_01 master password alert');       // 제목에 받지 못하는 글자가 있으면 500 으로 답한다는 기록이 있다
    const got = await res.json();
    return { ok: String(got.success) === 'true', say: String(got.message || '') };
  }
  const now = () => new Date().toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'long', timeStyle: 'short' });
  function device() {
    const u = navigator.userAgent, pick = (rows) => (rows.find(([re]) => re.test(u)) || [0, '알 수 없음'])[1];
    return `${pick([[/Android/, '안드로이드'], [/iPhone|iPad/, '아이폰·아이패드'], [/Windows/, '윈도우'], [/Mac OS/, '맥'], [/Linux/, '리눅스']])} · ${
      pick([[/KAKAOTALK/, '카카오톡'], [/SamsungBrowser/, '삼성 인터넷'], [/Whale/, '웨일'], [/Edg/, '엣지'], [/Chrome|CriOS/, '크롬'], [/Firefox|FxiOS/, '파이어폭스'], [/Safari/, '사파리']])}`;
  }
  async function alarm(code, n) {
    try {
      return (await mail(code, `[이차전지 리포트] 마스터 비밀번호를 ${n}번 틀렸습니다`, {
        '무슨 일': `마스터 비밀번호를 잇달아 ${n}번 잘못 넣었습니다.`,
        '언제': `${now()} (한국 시각)`,
        '어디서': location.pathname.includes('/admin/') ? '관리자 페이지' : '리포트 목록 화면',
        '어떤 기기': device(),
        '본인이 아니라면': '비밀번호만으로는 글이나 채널을 바꿀 수 없습니다. GitHub 로그인이 따로 필요합니다. 그래도 걱정되면 관리자 페이지의 비밀번호 탭에서 새로 정해 주세요.',
        '비밀번호를 잊었다면': `https://github.com/${REPO}/actions/workflows/admin.yml 에서 Run workflow 를 누르고 칸에 reset 이라고 적어 실행하면 처음 비밀번호로 돌아갑니다.`,
      })).ok;
    } catch { return false; }
  }
  /* 켜 둔 사이에 비밀번호가 바뀌었으면 끈다. 파일을 받지 못했으면 그대로 둔다. */
  async function recheck() {
    if (!isOn()) return false;
    try { if (!store.get(KEY).split(',').includes(mark(await readLock()))) off(); } catch { /* 연결이 끊긴 때 */ }
    return isOn();
  }
  async function newLock(pw) {
    const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
    return { salt, iter: ROUNDS, hash: await digest(pw.trim(), salt, ROUNDS) };
  }

  /* 비밀번호를 묻는 창. 맞으면 true, 그만두면 false. */
  function ask(why) {
    return new Promise((done) => {
      const d = document.createElement('dialog');
      d.className = 'mdlg';
      d.innerHTML = `<form method="dialog" novalidate>
        <h2>마스터 비밀번호</h2>
        ${why ? `<p class="mdlg-why">${esc(why)}</p>` : ''}
        <input type="text" name="user" value="master" autocomplete="username" hidden />
        <input class="mdlg-pw" type="password" name="pw" autocomplete="current-password" aria-label="마스터 비밀번호" />
        <p class="mdlg-err" role="alert"></p>
        <div class="mdlg-btns"><button type="button" class="btn">취소</button><button type="submit" class="btn solid">열기</button></div>
      </form>`;
      const [pw, err, cancel, go] = ['.mdlg-pw', '.mdlg-err', '[type=button]', '.solid'].map((s) => d.querySelector(s));
      let ok = false;
      cancel.onclick = () => d.close();
      d.onclick = (e) => { if (e.target === d) d.close(); };
      d.onclose = () => { d.remove(); done(ok); };
      d.querySelector('form').onsubmit = async (e) => {
        e.preventDefault();
        if (!pw.value.trim()) { pw.focus(); return; }
        go.disabled = true; go.textContent = '확인 중…'; err.textContent = '';
        try {
          const why = await unlock(pw.value);
          if (!why) { ok = true; d.close(); return; }
          err.textContent = why;
        } catch (ex) { err.textContent = ex.message; }
        go.disabled = false; go.textContent = '열기'; pw.select();
      };
      document.body.appendChild(d);
      d.showModal();
      pw.focus();
    });
  }

  // ── GitHub 요청 ─────────────────────────────────────────
  const issueUrl = (title, body) => `https://github.com/${REPO}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;

  /* 로그인 없이 볼 수 있는 조회 — 한 시간에 60번까지라 아껴 쓴다. */
  async function api(path, raw) {
    const res = await fetch(`https://api.github.com/repos/${REPO}/${path}${path.includes('?') ? '&' : '?'}_=${Date.now()}`,
      { cache: 'no-store', headers: { Accept: raw ? 'application/vnd.github.raw+json' : 'application/vnd.github+json' } });
    if (res.status === 403 || res.status === 429) { const e = new Error('GitHub 조회 한도(한 시간 60번)를 넘었습니다'); e.limited = true; throw e; }
    if (!res.ok) throw new Error(`GitHub 가 답하지 않았습니다(${res.status})`);
    return res.json();
  }

  const BEATS = [5, 6, 7, 8, 10, 10, 12, 15, 15, 20, 20, 30, 30, 45, 45, 60, 60, 60, 60];      // 초 — 모두 8분 남짓, 스무 번 안쪽
  const shown = () => document.visibilityState === 'visible';
  const until = (ok) => new Promise((r) => {       // GitHub 창에 가 있는 동안은 묻지 않고 기다린다
    if (ok()) { r(); return; }
    const f = () => { if (ok()) { document.removeEventListener('visibilitychange', f); r(); } };
    document.addEventListener('visibilitychange', f);
  });

  /* 요청이 이슈로 올라왔는지, 끝났는지 본다. alive 가 거짓이 되면 그만 묻는다. */
  async function watch(title, since, say, alive) {
    let issue = null, fails = 0;
    for (const s of BEATS) {
      await sleep(s * 1000);
      await until(shown);
      if (!alive()) return null;
      try { const got = await look(); if (got) return got; fails = 0; }
      catch (e) { if (e.limited || ++fails > 2) throw e; }        // 잠깐 끊긴 것은 다음 번에 다시 본다
    }
    return { issue, late: true };

    async function look() {
      if (!issue) {
        const rows = await api('issues?state=all&sort=created&direction=desc&per_page=10');
        issue = rows.find((x) => x.title.trim() === title.trim() && Date.parse(x.created_at) >= since - 600e3) || null;      // 기기 시계가 몇 분 틀려도 찾는다
        if (issue && issue.user && issue.user.login.toLowerCase() !== REPO.split('/')[0].toLowerCase()) {
          return { issue, text: `⚠️ 저장소 주인 계정으로 보낸 요청이 아니라 처리되지 않습니다\nGitHub 에서 ${REPO.split('/')[0]} 계정으로 로그인한 뒤 다시 보내 주세요.` };
        }
        if (issue) say('work', issue);
      } else issue = await api(`issues/${issue.number}`);
      if (issue && issue.state === 'closed') {
        const said = await api(`issues/${issue.number}/comments?per_page=5`);
        return { issue, text: said.length ? said[said.length - 1].body : '처리가 끝났습니다.' };
      }
      return null;
    }
  }

  /* 요청 하나를 GitHub 창으로 보내고, 화면 아래 칸에서 끝날 때까지 따라간다.
     열리지 않은 창(팝업 차단)이나 다시 온 화면에서도 이어 갈 수 있게 링크와 기록을 남긴다. */
  let panel = null, quit = () => {};
  function draw(job, step, extra) {
    if (!panel) { panel = document.createElement('aside'); panel.className = 'rq'; panel.setAttribute('aria-live', 'polite'); document.body.appendChild(panel); }
    const at = { open: 0, work: 1, done: 2, bad: 2, late: 2 }[step];
    const link = extra && extra.issue ? `<a href="${esc(extra.issue.html_url)}" target="_blank" rel="noopener">이슈 #${extra.issue.number} 보기</a>` : '';
    const steps = [
      at === 0 ? `<b>GitHub 창에서 초록 버튼(Create)을 누르세요</b><br><a class="rq-go" href="${esc(job.url)}" target="_blank" rel="noopener">GitHub 창 열기 ↗</a>` : 'GitHub 에 보냈습니다',
      at < 1 ? '확인하고 반영하기' : at === 1 ? `<b>확인하고 반영하는 중입니다</b> <span class="rq-dim">보통 30초</span> ${link}` : '확인하고 반영하기',
      at < 2 ? '결과' : step === 'late' ? `<b>아직 끝나지 않았습니다</b> ${link || '초록 버튼을 누르지 않았다면 요청이 가지 않은 것입니다.'}`
        : `<div class="rq-text">${esc(extra.text.replace(/^[^\p{L}\p{N}]+/u, '')).split('\n').map((l) => (l.startsWith('- ') ? `<span class="rq-li">${l.slice(2)}</span>` : l ? `<b>${l}</b>` : '')).join('')}</div>`,
    ];
    panel.className = `rq ${step}`;
    panel.innerHTML = `<div class="rq-head"><strong>${esc(job.name)}</strong><button type="button" class="rq-x" aria-label="닫기">✕</button></div>
      <ol>${steps.map((t, i) => `<li class="${i < at ? 'past' : i === at ? 'now' : ''}">${t}</li>`).join('')}</ol>`;
    panel.querySelector('.rq-x').onclick = () => { quit(); store.set(ASKED, ''); panel.remove(); panel = null; };
  }
  /* 끝난 결과. 칸을 닫았거나 다른 요청을 새로 보냈으면 null */
  async function follow(job) {
    quit();
    let mine = true;
    const left = new Promise((r) => { quit = () => { mine = false; r(null); }; });
    const say = (step, issue) => { if (mine) draw(job, step, { issue }); };
    store.set(ASKED, JSON.stringify(job));
    say('open');
    let got;
    try { got = await Promise.race([watch(job.title, job.at, say, () => mine), left]); }
    catch (e) { got = { text: `⚠️ ${e.message}\n결과는 GitHub 이슈에서 볼 수 있습니다.` }; }
    if (!mine || !got) return null;
    store.set(ASKED, '');
    const ok = !got.late && !/^(⚠️|⏳)/.test(got.text || '');
    draw(job, got.late ? 'late' : ok ? 'done' : 'bad', got);
    document.dispatchEvent(new CustomEvent('master:done', { detail: { job, ok, ...got } }));
    return { ok, ...got };
  }
  /* name: 화면에 보일 일 이름 · title·body: 이슈 제목과 본문 · auto: 누른 자리에서 바로 창을 열까(기다린 뒤라면 막힐 수 있어 링크로만) */
  function request({ name, title, body, auto = true }) {
    const job = { name, title, url: issueUrl(title, body), at: Date.now() };
    if (auto) window.open(job.url, '_blank', 'noopener');
    return follow(job);
  }
  /* GitHub 창에 다녀오는 사이 화면이 새로 열렸으면 이어서 따라간다. 따라갈 것이 없으면 null (휴대폰은 뒤에 둔 화면을 자주 닫는다) */
  function resume() {
    try {
      const job = JSON.parse(store.get(ASKED) || 'null');
      if (job && Date.now() - job.at < 15 * 60e3) return follow(job);
    } catch { /* 깨진 기록은 버린다 */ }
    store.set(ASKED, '');
    return null;
  }

  return { REPO, isOn, off, allow, ask, unlock, recheck, readLock, newLock, mail, issueUrl, request, resume, api, esc };
})();
