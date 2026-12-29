/* 관리자 페이지 — 현황 · 채널 · 발행 · 실행 · 글 · 비밀번호.

   화면은 ../data/ 의 자료를 읽어 보여 주기만 한다. 바꾸는 일은 모두 GitHub 새 이슈로 나가고, 저장소 주인이 연 것만
   admin.yml 이 받아 확인한 뒤 반영한다(master.js 의 request). 여기서 보내는 일의 이름과 한도는 scripts/admin_apply.py 의
   OPS·RUNS, scripts/site_settings.py 와 같아야 한다 — 다르면 scripts/regression_admin.py 가 잡는다. */
(() => {
  'use strict';
  const { esc } = Master;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const num = (n) => Number(n || 0).toLocaleString('ko-KR');
  const HUB = `https://github.com/${Master.REPO}`;

  const LIMIT = { channels: 60, words: 50, posts: 30, mails: 5, since: '2020-01-01' };
  // 모델마다 하루에 보낼 수 있는 무료 요청 수 — scripts/video_budget.py 와 같게
  const QUOTA = [['gemini-3.5-flash-lite', 500, '주력 모델'], ['gemini-3.1-flash-lite', 500, '보조 모델'],
    ['gemini-3.8-flash', 20, '예비 모델'], ['gemini-3.6-flash', 20, '예비 모델']];
  // 직접 돌릴 수 있는 일 — [이름표, 이름, 하는 일, 걸리는 시간, 워크플로, 자동으로 도는 때]
  const RUNS = [
    ['archive', '새 글 발행', '채널에서 새 영상을 찾아 글을 만들고, 남는 무료 한도로 지난 영상을 채웁니다.', '2~45분', 'archive.yml', '하루 10번'],
    ['news', '경제 뉴스 토론', '오늘 경제 뉴스를 다시 모아 거장들의 뉴스 토론만 새로 씁니다.', '3분쯤', 'investors.yml', '매일 아침'],
    ['investors', '투자 거장 전체', '시세와 실적을 다시 받아 추천 종목부터 토론까지 모두 새로 만듭니다.', '7~12분', 'investors.yml', '평일 장 마감 뒤'],
    ['trade', '통상 소식 점검', '지난 7일의 통상 소식을 모아 GitHub 이슈로 알려 줍니다. 통상현황 페이지는 바꾸지 않습니다.', '1~2분', 'trade-watch.yml', '매주 월요일'],
    ['deploy', '사이트 다시 배포', '저장소에 있는 지금 내용을 사이트에 다시 올립니다.', '1분 안쪽', 'pages.yml', '글이 바뀔 때마다'],
  ];
  const FLOWS = { 'archive.yml': '새 글 발행', 'investors.yml': '투자 거장', 'trade-watch.yml': '통상 소식 점검', 'pages.yml': '사이트 배포', 'admin.yml': '관리자 요청',
    'summarize-url.yml': '주소로 글 만들기', 'delete-report.yml': '글 지우기', 'send-report.yml': '텔레그램으로 보내기', 'afternoon.yml': '낮 실행 기다리기', 'verify.yml': '코드 점검' };
  const HELPERS = ['afternoon.yml', 'verify.yml', 'pages.yml'];      // 다른 일에 딸려 도는 것 — 실패했을 때만 보인다

  // base: 저장소에 있는 설정 · draft: 화면에서 고치는 중인 설정 · sum: 세어 둔 것 · inv: 투자 거장 자료(실행 탭을 열 때 받는다) · mail: 알림 메일 칸에 보일 말
  // gs: 구글 계정에 붙여 넣을 코드(mail.gs) · post: 그 스크립트가 알려 준 것(보내는 계정·받는 곳)
  const S = { base: null, draft: null, sending: false, lock: null, posts: null, back: null, used: null, sum: null, runs: null, more: {}, inv: undefined, mail: null, gs: undefined, post: null, picked: new Set(), q: '', show: 30 };
  const keep = {
    get: (k) => { try { return JSON.parse(sessionStorage.getItem(k) || 'null'); } catch { return null; } },
    set: (k, v) => { try { if (v) sessionStorage.setItem(k, JSON.stringify(v)); else sessionStorage.removeItem(k); } catch { /* 못 적어도 화면은 된다 */ } },
  };
  const DRAFT = 'bra_admin_draft', FRESH = 'bra_admin_settings', JOIN = 'bra_admin_mail';      // JOIN: 확인 숫자를 기다리는 일(이 탭에만 — 메일함에 다녀와도 이어지게)

  // ── 날짜(모두 한국 시각) ──────────────────────────────────
  const DAY = 864e5;
  const kst = (t = Date.now()) => new Date(t + 9 * 36e5).toISOString();
  const today = () => kst().slice(0, 10);
  const shift = (day, n) => new Date(Date.parse(day) + n * DAY).toISOString().slice(0, 10);
  const md = (day) => `${+day.slice(5, 7)}월 ${+day.slice(8, 10)}일`;
  const clock = (iso) => { const t = kst(Date.parse(iso)); const d = t.slice(0, 10); return `${d === today() ? '오늘' : d === shift(today(), -1) ? '어제' : `${+d.slice(5, 7)}/${+d.slice(8)}`} ${t.slice(11, 16)}`; };
  const span = (min) => (min < 60 ? `${Math.max(1, Math.round(min))}분` : `${Math.floor(min / 60)}시간${Math.round(min % 60) ? ` ${Math.round(min % 60)}분` : ''}`);
  /* 구글 무료 한도는 미국 서부 자정(한국 시각 오후 5시, 서머타임에는 4시)에 다시 채워진다. */
  const west = (opt) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Los_Angeles', hourCycle: 'h23', ...opt }).format(new Date());
  const quotaDay = () => west({ year: 'numeric', month: '2-digit', day: '2-digit' });
  const untilReset = () => { const [h, m] = west({ hour: '2-digit', minute: '2-digit' }).split(':').map(Number); return 1440 - h * 60 - m; };

  // ── 자료 ────────────────────────────────────────────────
  const file = async (name) => {
    const res = await fetch(`../data/${name}.json`, { cache: name === 'reports' ? 'no-cache' : 'no-store' });
    if (!res.ok) throw new Error(`${name} ${res.status}`);
    return res.json();
  };
  /* 채널마다·달마다·날마다 센다. 끄거나 뺀 채널, 정한 날짜보다 앞선 영상은 '남음'에 넣지 않는다. */
  function count() {
    const ch = new Map(), months = new Map(), days = new Map();
    const at = (m, k, blank) => { if (!m.has(k)) m.set(k, blank()); return m.get(k); };
    const chan = (n) => at(ch, n, () => ({ n: 0, left: 0, last: '' }));
    const month = (d) => at(months, d.slice(0, 7), () => ({ n: 0, left: 0 }));
    for (const r of S.posts) {
      const c = chan(r.channel); c.n++; if (r.date > c.last) c.last = r.date;
      month(r.date).n++;
      if (r.at) at(days, r.at.slice(0, 10), () => [0, 0])[Date.parse(r.at.slice(0, 10)) - Date.parse(r.date) > 3 * DAY ? 1 : 0]++;
    }
    const on = new Set(S.base.channels.filter((c) => c.on).map((c) => c.name)), since = S.base.past.since, recent = shift(today(), -3);
    let left = 0, next = '';            // left: 올라온 지 사흘 넘은 '지난 영상'만 — 그보다 새것은 앞으로 볼 새 영상이다
    for (const row of Object.values(S.back.items)) {
      const [day, score, name] = row.split('|');
      if (score === '0' || day < since) continue;        // 배터리·경제와 상관없는 영상 · 보지 않기로 한 때
      chan(name).left++;
      if (!on.has(name)) continue;
      month(day).left++;
      if (day < recent) { left++; if (day > next) next = day; }
    }
    const seen = Object.entries(S.back.seen || {}).filter(([d]) => d < today()).sort().slice(-3).map(([, n]) => n);
    const pace = seen.length ? Math.round(seen.reduce((a, b) => a + b, 0) / seen.length) : 0;
    const order = S.back.order || {};   // 마지막 실행이 스스로 적은 순서 점검(scripts/backlog.py watch)
    S.sum = { ch, months, days, left, pace, order, next: ((order.next || [])[0] || next).slice(0, 10) };
  }

  // ── 바꾼 것 ──────────────────────────────────────────────
  const copy = (x) => JSON.parse(JSON.stringify(x));
  /* 지금 설정과 견줘 할 일 목록과 사람이 읽을 말을 만든다 — [{op…}, '채널 끄기: 삼프로TV'] */
  function changes() {
    const a = S.base, b = S.draft, out = [];
    if (!a || !b) return out;
    for (const c of a.channels) {
      const now = b.channels.find((x) => x.id === c.id);
      if (!now) out.push([{ op: 'channel.remove', id: c.id }, `채널 빼기: ${c.name}`]);
      else if (now.on !== c.on) out.push([{ op: now.on ? 'channel.on' : 'channel.off', id: c.id }, `채널 ${now.on ? '켜기' : '끄기'}: ${c.name}`]);
    }
    for (const url of b.add) out.push([{ op: 'channel.add', url }, `채널 추가: ${url}`]);
    if (a.past.on !== b.past.on || a.past.since !== b.past.since) out.push([{ op: 'past', ...b.past }, `지난 영상: ${b.past.on ? `${b.past.since} 까지 채우기` : '채우지 않기'}`]);
    if (a.skip_words.join('\n') !== b.skip_words.join('\n')) out.push([{ op: 'skip_words', words: b.skip_words }, `건너뛸 낱말: ${b.skip_words.join(', ') || '없음'}`]);
    if (a.alert !== b.alert) out.push([{ op: 'alert', id: b.alert }, `비밀번호 오류 알림 메일: ${b.alert ? '켜기' : '끄기'}`]);
    if (a.telegram !== b.telegram) out.push([{ op: 'telegram', on: b.telegram }, `텔레그램 새 글 알림: ${b.telegram ? '켜기' : '끄기'}`]);
    return out;
  }
  function edit(fn) { fn(S.draft); keep.set(DRAFT, changes().length ? { on: S.base.changed, draft: S.draft } : null); draw(); }
  function settle(settings) { S.base = { alert: '', ...settings }; S.draft = { ...copy(S.base), add: [] }; keep.set(DRAFT, null); }

  /* 할 일을 GitHub 새 이슈로 보낸다. 끝나면 결과를 돌려준다(그만두면 null). GitHub 는 8천 자가 넘는 주소를 받지 않는다. */
  async function send(name, rows, auto = true) {
    const title = `[관리] ${name} · #${Math.random().toString(36).slice(2, 6)}`;
    const said = rows.map(([, t]) => `- ${t.length > 60 ? t.slice(0, 60) + '…' : t}`);
    const list = said.length > 12 ? [...said.slice(0, 12), `- 그 밖에 ${said.length - 12}가지`] : said;
    const body = (lines) => `관리자 페이지에서 보낸 요청입니다. 초록 버튼을 누르면 자동으로 반영되고 이 이슈는 닫힙니다.\n\n${lines.join('\n')}\n\n\`\`\`json\n${JSON.stringify({ v: 1, ops: rows.map(([op]) => op) })}\n\`\`\`\n`;
    const text = [body(list), body([])].find((t) => Master.issueUrl(title, t).length < 7800);
    if (text) return Master.request({ name, auto, title, body: text });
    await tell('한 번에 보내기에는 너무 많습니다', '일부만 되돌리고 나누어 저장해 주세요.');
    return null;
  }
  function save() {
    const rows = changes();
    if (rows.length) adopt(send(rows.length === 1 ? rows[0][1].split(':')[0] : `설정 ${rows.length}가지 바꾸기`, rows));
  }
  /* 설정을 바꾸는 요청이 끝나면 저장소에 있는 것을 다시 받아 보여 준다 — 일부만 됐어도 그것이 정답이다. */
  async function adopt(asked) {
    const sent = copy(S.draft), before = new Set(S.base.channels.map((c) => c.id));
    S.sending = true; draw();
    const got = await asked;
    S.sending = false;
    if (got && got.text) {
      const later = JSON.stringify(S.draft) !== JSON.stringify(sent) && S.draft;
      try { settle(await Master.api('contents/site/data/settings.json?ref=main', true)); keep.set(FRESH, S.base); }
      catch { if (got.ok) { const { add, ...rest } = sent; settle(rest); } }
      if (later) {              // 보내 놓고 기다리는 동안 더 바꾼 것은 남긴다
        later.add = later.add.filter((u) => !sent.add.includes(u));
        later.channels.push(...copy(S.base.channels.filter((c) => !before.has(c.id))));
        edit((d) => Object.assign(d, later));
      }
      if (S.posts) count();
    }
    draw();
  }

  // ── 조각 ────────────────────────────────────────────────
  const sw = (on, id, label) => `<button type="button" class="a-sw" role="switch" aria-checked="${on}" data-sw="${esc(id)}" aria-label="${esc(label)}"><i></i></button>`;
  const box = (title, body, lead = '') => `<section class="a-box"><h2>${title}</h2>${lead ? `<p class="a-lead">${lead}</p>` : ''}${body}</section>`;
  const wait = '<p class="a-wait">불러오는 중…</p>';
  const tell = (title, text) => sure({ title, html: `<p>${esc(text)}</p>`, yes: '알겠습니다', only: true });
  function sure({ title, html, yes, danger, only }) {
    return new Promise((done) => {
      const d = document.createElement('dialog');
      d.className = 'mdlg';
      d.innerHTML = `<h2>${esc(title)}</h2><div class="a-sure">${html}</div><div class="mdlg-btns"><button type="button" class="btn" ${only ? 'hidden' : ''}>취소</button><button type="button" class="btn ${danger ? 'danger' : 'solid'}">${esc(yes)}</button></div>`;
      const [no, go] = $$('button', d);
      let ok = false;
      no.onclick = () => d.close();
      go.onclick = () => { ok = true; d.close(); };
      d.onclick = (e) => { if (e.target === d) d.close(); };
      d.onclose = () => { d.remove(); done(ok); };
      document.body.appendChild(d); d.showModal(); (only ? go : no).focus();
    });
  }

  // ── 현황 ────────────────────────────────────────────────
  function tabNow() {
    if (!S.posts) return wait;
    const { days, left, pace } = S.sum;
    const [fresh, old] = days.get(today()) || [0, 0];
    const live = S.used.date === quotaDay() ? S.used.requests || {} : {};
    const spent = QUOTA.map(([m, max]) => Math.min(max, Math.round(live[m] || 0))), all = QUOTA.reduce((a, [, max]) => a + max, 0);
    const used = spent.reduce((a, b) => a + b, 0);
    const stats = [
      [num(fresh + old), '오늘 올린 글', fresh + old ? `새 영상 ${num(fresh)} · 지난 영상 ${num(old)}` : '아직 없습니다'],
      [num(S.posts.length), '전체 글', `채널 ${S.base.channels.filter((c) => c.on).length}곳`],
      [num(left), '남은 지난 영상', !S.base.past.on ? '채우기를 꺼 두었습니다' : !left ? '모두 봤습니다' : pace ? `하루 ${num(pace)}편쯤 봅니다` : ''],
      [`${Math.round(used / all * 100)}%`, '오늘 쓴 무료 한도', `${span(untilReset())} 뒤 다시 찹니다`],
    ];
    return `<dl class="a-stats">${stats.map(([n, t, s]) => `<div><dt>${t}</dt><dd>${n}</dd><dd class="sub">${s}</dd></div>`).join('')}</dl>
      <div class="a-two">
        ${box('지난 영상, 어디까지 채웠나', ladder(), progress(left, pace))}
        <div>
          ${box('날마다 올린 글', daily(), '사이트에 올린 날 기준입니다.')}
          ${box('오늘의 무료 한도', quota(spent), `보낼 수 있는 요청 ${num(all)}번 가운데 ${num(used)}번을 썼습니다.`)}
        </div>
      </div>
      ${unfinished()}
      ${box('최근 실행 <button type="button" class="a-text" id="again">새로 고침</button>', runList())}`;
  }
  /* 모델마다 쓴 요청과, 남은 것을 왜 남겼는지. 까닭은 발행 실행이 끝나면서 적어 둔 말이다(generate_report.why_left) — 한도가 새로 찬 뒤에는 지난 이야기라 보이지 않는다 */
  function quota(spent) {
    const left = S.back.left || {}, why = left.day === quotaDay() ? left.why || {} : {};
    const rows = QUOTA.map(([m, max, what], i) => `<li><span>${m.replace('gemini-', '').replace(/-/g, ' ')}<small>${what}</small></span><i class="a-meter"><b style="width:${spent[i] / max * 100}%"></b></i><em>${num(spent[i])} / ${num(max)}</em>${why[m] && spent[i] < max ? `<p>${esc(why[m])}</p>` : ''}</li>`);
    return `<ul class="a-quota">${rows.join('')}</ul>${Object.keys(why).length ? `<p class="a-note">남긴 까닭은 ${clock(`${left.at}:00+09:00`)} 실행이 끝났을 때 기준입니다.</p>` : ''}`;
  }
  /* 아직 글이 되지 못한 영상 — 제목과 까닭. 까닭의 말은 발행 코드가 적어 둔 것을 그대로 쓴다(scripts/backlog.py WHY → backlog.json 의 why) */
  function unfinished() {
    const { items, stuck = {}, lost = {}, closed = {}, why, not_past: weak = [] } = S.back;
    if (!why) return '';                // 까닭을 적기 전의 자료
    const on = new Set(S.base.channels.filter((c) => c.on).map((c) => c.name)), since = S.base.past.since;
    const film = ([id, day, name, min, again, title]) => `<li><time>${+day.slice(5, 7)}/${+day.slice(8, 10)}</time><div><a href="https://www.youtube.com/watch?v=${encodeURIComponent(id)}" target="_blank" rel="noopener">${esc(title || '제목은 다음 실행이 채웁니다')}</a><small>${esc(name)}${+min ? ` · ${span(+min)}` : ''}${again ? ` · ${md(again)}에 다시 봅니다` : ''}</small></div></li>`;
    const newest = (rows) => rows.sort((a, b) => (a[1] < b[1] ? 1 : a[1] > b[1] ? -1 : 0)).map(film).join('');
    const fold = (id, head, rows, text, open) => (rows.length ? `<details class="a-why" id="why-${esc(id)}" ${open ? 'open' : ''}><summary><b>${esc(head)}</b><span>${num(rows.length)}편</span></summary><p class="a-note">${esc(text)}</p><ul>${newest(rows)}</ul></details>` : '');
    const groups = Object.fromEntries(Object.keys(why).map((k) => [k, []]));
    let tried = 0, unseen = 0;
    for (const [id, row] of Object.entries(items)) {
      const [day, score, name] = row.split('|');
      if (score === '0' || day < since || !on.has(name)) continue;
      const [kind, min, again, ...title] = (stuck[id] || (weak.includes(id) ? 'main|0||' : '')).split('|');
      if (groups[kind]) { tried++; groups[kind].push([id, day, name, min, again, title.join('|')]); } else unseen++;
    }
    const shut = Object.entries(closed).map(([id, row]) => { const [day, name, ...t] = row.split('|'); return [id, day, name, 0, '', t.join('|')]; }).filter(([, day, name]) => day >= since && on.has(name));
    const gone = Object.entries(lost).map(([id, row]) => { const [day, name, kind, min, ...t] = row.split('|'); return [id, day, why[kind] ? `${name} · ${why[kind][0]}` : name, min, '', t.join('|')]; }).filter(([, day]) => day >= since);
    const lead = tried ? `열어 봤지만 끝내지 못한 영상이 <b>${num(tried)}편</b>, 아직 열지 않은 영상이 <b>${num(unseen)}편</b>입니다. 끝내지 못한 것은 까닭마다 모아 두었습니다.`
      : unseen ? `열어 봤지만 끝내지 못한 영상은 없습니다. <b>${num(unseen)}편</b>이 차례를 기다립니다.` : '남은 영상이 없습니다.';
    return box(`아직 글이 되지 못한 영상 <small>${num(tried + unseen)}편</small>`,
      Object.entries(why).map(([k, [head, text]]) => fold(k, head, groups[k], text, k !== 'main')).join('')
      + fold('lost', '여러 번 열어 봐도 안 돼 그만 본 영상', gone, '더 보지 않습니다. 꼭 필요하면 글 탭에서 영상 주소를 넣어 만들어 보세요.', false)
      + fold('closed', '회원 전용이라 열 수 없는 영상', shut, '구글도 열지 못해 열어 보기 전에 뺍니다. 위의 남은 편수에는 들어 있지 않습니다.', false), lead);
  }
  const monthName = (m, first) => `${first || m.endsWith('-12') ? `<small>${m.slice(0, 4)}</small>` : ''}${+m.slice(5)}월`;
  function progress(left, pace) {
    const { next } = S.sum, past = S.base.past;
    const goal = `${past.since.slice(0, 4)}년 ${+past.since.slice(5, 7)}월`;
    if (!past.on) return `지난 영상 채우기를 꺼 두어 새 영상만 봅니다. ${num(left)}편이 기다리고 있습니다.`;
    if (!left) return `${goal} 영상까지 다 봤습니다. 이제 새 영상만 올라옵니다. 더 거슬러 가려면 <a href="#settings">설정</a> 탭에서 날짜를 앞당기세요.`;
    return `<b>최신 날짜부터</b> 거꾸로 봅니다. 다음 차례는 <b>${md(next)}</b> 영상입니다. ` + (pace ? `이대로면 <b>${md(shift(today(), Math.ceil(left / pace)))}쯤</b> ${goal} 영상까지 다 봅니다.` : `${goal} 영상까지 볼 차례입니다.`);
  }
  /* 마지막 실행이 지난 영상을 어디부터 어디까지 봤고 왜 멈췄나 — 순서가 어긋났으면 숨기지 않는다 */
  function lastRun(o) {
    const why = o.why ? esc(o.why) : '';
    if (!o.n) return `마지막 실행에서는 지난 영상을 보지 않았습니다${why ? `. 까닭은 '${why}'입니다` : ''}.`;
    return `마지막 실행에서는 ${md(o.from)}부터 ${md(o.to)} 영상까지 ${num(o.n)}편을 봤습니다.`
      + (o.again ? ` 그보다 최근인 영상 ${num(o.again)}편은 열어 봤지만 끝까지 보지 못해 나중에 다시 봅니다.` : o.passed ? '' : ' 그보다 최근인 것은 남김없이 봤습니다.')
      + (why ? ` 거기서 멈춘 까닭은 '${why}'입니다.` : '')
      + (o.passed ? ` <b>더 최근인 영상 ${num(o.passed)}편을 열어 보지도 않고 건너뛰었습니다. 순서가 어긋난 것이니 고쳐야 합니다.</b>` : '');
  }
  /* 달마다 올린 글과 남은 영상 — 위에서 아래로 채워 내려간다 */
  function ladder() {
    const { months, left, order } = S.sum;
    const from = S.base.past.since.slice(0, 7), rows = [];
    for (const m of [...months.keys()].filter((k) => k >= from).sort().reverse()) rows.push([m, months.get(m)]);
    const max = Math.max(1, ...rows.map(([, r]) => r.n + r.left));
    return `<ol class="a-ladder">${rows.map(([m, r], i) => `<li title="${m} · 올린 글 ${num(r.n)}편 · 남은 영상 ${num(r.left)}편"><span>${monthName(m, i === 0)}</span>
        <i>${r.n ? `<b style="width:${r.n / max * 100}%"></b>` : ''}${r.left ? `<u style="width:${r.left / max * 100}%"></u>` : ''}</i>
        <em>${r.n ? `<span>${num(r.n)}</span>` : ''}${r.left ? `<small>${num(r.left)} 남음</small>` : ''}</em></li>`).join('')}</ol>
      <p class="a-key"><i class="k1"></i>올린 글<i class="k0"></i>아직 안 본 영상</p>
      ${order.at && (order.n || left) ? `<p class="a-note">${lastRun(order)}</p>` : ''}
      <p class="a-note">안 본 영상이 모두 글이 되지는 않습니다. 배터리·경제와 상관없으면 건너뜁니다.</p>`;
  }
  function daily() {
    const { days } = S.sum, first = [...days.keys()].sort()[0] || today(), cols = [];
    for (let i = 13; i >= 0; i--) { const d = shift(today(), -i); if (d >= first) cols.push([d, ...(days.get(d) || [0, 0])]); }
    const max = Math.max(1, ...cols.map(([, a, b]) => a + b));
    return `<div class="a-days" role="img" aria-label="${cols.map(([d, a, b]) => `${md(d)} ${a + b}편`).join(', ')}">${cols.map(([d, a, b]) => `<div title="${md(d)} · 새 영상 ${num(a)}편 · 지난 영상 ${num(b)}편"><em>${num(a + b)}</em><span>${b ? `<u style="height:${b / max * 100}%"></u>` : ''}${a ? `<b style="height:${a / max * 100}%"></b>` : ''}</span><small>${+d.slice(8)}일</small></div>`).join('')}</div>
      <p class="a-key"><i class="k1"></i>새 영상<i class="k2"></i>지난 영상</p>`;
  }
  const RESULT = { success: ['ok', '끝남'], failure: ['bad', '실패'], timed_out: ['bad', '시간 초과'], cancelled: ['dim', '취소됨'], startup_failure: ['bad', '시작 못 함'] };
  const state = (r) => (r.status !== 'completed' ? ['go', r.status === 'in_progress' ? '도는 중' : '기다리는 중'] : RESULT[r.conclusion] || ['dim', r.conclusion || '']);
  const fileOf = (r) => String(r.path || '').split('/').pop().split('@')[0];
  const peek = (r) => fileOf(r) === 'investors.yml' && r.event === 'workflow_run' && r.status === 'completed' && Date.parse(r.updated_at) - Date.parse(r.run_started_at) < 6e4;      // 할 일이 있나 깨어 보기만 한 것
  const took = (r) => span(((r.status === 'completed' ? Date.parse(r.updated_at) : Date.now()) - Date.parse(r.run_started_at)) / 6e4);
  function runList() {
    if (S.runs === null) return wait;
    if (typeof S.runs === 'string') return `<p class="a-note">${esc(S.runs)} <a href="${HUB}/actions" target="_blank" rel="noopener">GitHub 에서 보기</a></p>`;
    const rows = S.runs.filter((r) => r.conclusion !== 'skipped' && (state(r)[0] === 'bad' || (!HELPERS.includes(fileOf(r)) && !peek(r)))).slice(0, 8);
    return `<ul class="a-runs">${rows.map((r) => { const [cls, t] = state(r); return `<li><span class="a-dot ${cls}">${t}</span><a href="${esc(r.html_url)}" target="_blank" rel="noopener">${esc(FLOWS[fileOf(r)] || r.name)}</a><span>${clock(r.run_started_at)}</span><span>${took(r)}</span></li>`; }).join('')}</ul>`;
  }
  async function loadRuns() {
    try { S.runs = (await Master.api('actions/runs?per_page=60')).workflow_runs || []; }
    catch (e) { S.runs = e.limited ? 'GitHub 조회 한도(한 시간 60번)를 넘어 실행 기록을 잠시 볼 수 없습니다.' : '실행 기록을 받지 못했습니다.'; }
    if (['now', 'run'].includes(where())) draw();
  }

  // ── 채널 ────────────────────────────────────────────────
  function tabChannels() {
    const d = S.draft, on = d.channels.filter((c) => c.on).length;
    const rows = S.base.channels.map((c) => {
      const now = d.channels.find((x) => x.id === c.id), t = (S.sum && S.sum.ch.get(c.name)) || { n: 0, left: 0, last: '' };
      const facts = [['글', num(t.n)], ['남음', num(t.left)], ['마지막', t.last ? `${+t.last.slice(5, 7)}/${+t.last.slice(8)}` : '–']];
      return `<li class="${!now ? 'gone' : now.on !== c.on ? 'edited' : ''}${now && !now.on ? ' off' : ''}">
        ${now ? sw(now.on, c.id, `${c.name} 켜기`) : '<span></span>'}
        <a href="https://www.youtube.com/channel/${esc(c.id)}" target="_blank" rel="noopener" title="유튜브에서 보기">${esc(c.name)}</a>
        <small>${facts.map(([k, v]) => `<span data-k="${k}">${S.sum ? v : ''}</span>`).join('')}</small>
        <button type="button" class="a-text" data-${now ? 'drop' : 'back'}="${esc(c.id)}">${now ? '빼기' : '되돌리기'}</button></li>`;
    });
    rows.push(...d.add.map((u, i) => `<li class="edited new"><span class="a-new">추가</span><b>${esc(u)}</b><small>저장하면 유튜브에서 채널을 찾아 이름까지 넣습니다</small><button type="button" class="a-text" data-undo="${i}">취소</button></li>`));
    return box('채널 추가', `<form class="a-add" id="add-ch"><input name="u" type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://www.youtube.com/@채널이름" aria-label="채널 주소" /><button class="btn solid">추가</button></form><p class="a-err" id="ch-err" role="alert"></p>`,
      '채널 주소나 @이름을 넣으세요. 그 채널의 영상 주소를 넣어도 됩니다.')
      + box(`채널 ${S.base.channels.length}곳 <small>켜 둔 곳 ${on}</small>`, `<ul class="a-ch"><li class="th" aria-hidden="true"><span></span><span>채널</span><small><span>올린 글</span><span>남은 지난 영상</span><span>마지막 영상</span></small><span></span></li>${rows.join('')}</ul>`,
        '<b>끄면</b> 새로 보지만 않고 기다리는 지난 영상은 그대로 둡니다. <b>빼면</b> 기다리는 목록까지 지웁니다. 어느 쪽이든 이미 올린 글은 남습니다.');
  }
  const CH_ID = /(?:^|[^\w-])(UC[\w-]{22})(?![\w-])/;
  function addChannel(text) {
    const u = text.trim();
    if (!u) return '';
    let plain = u; try { plain = decodeURIComponent(u); } catch { /* % 가 섞인 이름 */ }
    const id = (CH_ID.exec(plain) || [])[1];
    const known = id && S.draft.channels.find((c) => c.id === id);
    if (known) return `이미 목록에 있는 채널입니다: ${known.name}`;
    if (S.draft.add.includes(plain)) return '방금 넣은 주소입니다.';
    if (/\s/.test(plain) || (!id && /[/.]/.test(plain) && !/youtu\.?be/i.test(plain))) return '유튜브 채널 주소가 아닙니다. 예) https://www.youtube.com/@syukaworld';
    if (S.draft.channels.length + S.draft.add.length >= LIMIT.channels) return `채널은 ${LIMIT.channels}곳까지 넣을 수 있습니다.`;
    edit((d) => d.add.push(plain));
    return '';
  }

  // ── 설정 ────────────────────────────────────────────────
  function tabSettings() {
    const d = S.draft, b = S.base;
    let tip = '';
    if (S.sum && d.past.on && d.past.since < b.past.since) {
      const full = [...S.sum.months.entries()].filter(([m]) => m >= b.past.since.slice(0, 7) && m < today().slice(0, 7)).map(([, r]) => r.n + r.left);
      const more = Math.round((Date.parse(b.past.since) - Date.parse(d.past.since)) / DAY / 30.4 * (full.reduce((x, y) => x + y, 0) / Math.max(1, full.length)));
      tip = `영상이 ${num(more)}편쯤 더 늘어납니다.${S.sum.pace ? ` 지금 속도로 ${Math.ceil(more / S.sum.pace)}일쯤 더 걸립니다.` : ''}`;
    } else if (d.past.since > b.past.since && S.back) {
      const cut = Object.values(S.back.items).filter((r) => r.slice(0, 10) < d.past.since && r.split('|')[1] !== '0').length;
      tip = `그보다 앞선 영상 ${num(cut)}편은 기다리는 목록에서 빠집니다. 이미 올린 글은 남습니다.`;
    }
    return box('지난 영상 채우기', `<div class="a-row">${sw(d.past.on, 'past', '지난 영상 채우기')}<div><b>${d.past.on ? '켜짐' : '꺼짐'}</b><small>새 영상을 먼저 보고, 남는 무료 한도로만 지난 영상을 봅니다.</small></div></div>
        <label class="a-field ${d.past.on ? '' : 'off'}">어디까지 거슬러 갈까요<input type="date" id="since" value="${esc(d.past.since)}" min="${LIMIT.since}" max="${today()}" ${d.past.on ? '' : 'disabled'} /></label><p class="a-note">${tip}</p>`)
      + box('건너뛸 제목 낱말', `<form class="a-add" id="add-word"><input name="w" type="text" maxlength="30" autocomplete="off" placeholder="예) 생중계" aria-label="건너뛸 낱말" /><button class="btn">넣기</button></form><p class="a-err" id="w-err" role="alert"></p>
        <p class="a-words">${d.skip_words.map((w, i) => `<button type="button" data-word="${i}" title="누르면 뺍니다">${esc(w)} ✕</button>`).join('') || '<span>아직 없습니다.</span>'}</p>`,
      '제목에 이 낱말이 있는 영상은 글로 만들지 않습니다. 띄어쓰기와 대소문자는 가리지 않습니다. 이미 올린 글은 그대로입니다.')
      + box('텔레그램 새 글 알림', `<div class="a-row">${sw(d.telegram, 'telegram', '텔레그램 새 글 알림')}<div><b>${d.telegram ? '켜짐' : '꺼짐'}</b><small>새 글이 올라오면 텔레그램 채널로 알립니다. 꺼도 글마다 직접 보낼 수 있습니다.</small></div></div>`);
  }
  function addWord(text) {
    const w = text.replace(/\s+/g, ' ').trim();
    if (!w) return '';
    if (w.length < 2) return '두 글자 이상으로 적어 주세요. 한 글자는 엉뚱한 제목까지 걸립니다.';
    if (S.draft.skip_words.includes(w)) return '이미 있는 낱말입니다.';
    if (S.draft.skip_words.length >= LIMIT.words) return `${LIMIT.words}개까지 넣을 수 있습니다.`;
    edit((d) => d.skip_words.push(w));
    return '';
  }

  // ── 실행 ────────────────────────────────────────────────
  const last = (f) => (Array.isArray(S.runs) && S.runs.find((r) => fileOf(r) === f && r.conclusion !== 'skipped')) || S.more[f];
  async function runNow(key) {
    const [, name, , , f] = RUNS.find((r) => r[0] === key), r = last(f);
    if (r && state(r)[0] === 'go' && !(await sure({ title: '지금 돌고 있습니다', html: `<p>${esc(FLOWS[f])} 실행이 아직 끝나지 않았습니다. 끝난 뒤에 한 번 더 돌릴까요?</p>`, yes: '한 번 더' }))) return;
    const got = await send(name, [[{ op: 'run', what: key }, `${name} 실행`]]);
    if (got && got.ok) setTimeout(loadRuns, 5e3);
  }
  function tabRun() {
    const made = { news: S.inv && (S.inv.news || {}).at, investors: S.inv && S.inv.generated_at };       // 둘은 같은 워크플로라, 페이지에 적힌 때를 쓴다
    return box('지금 바로 실행하기', `<ul class="a-list a-do">${RUNS.map(([k, name, what, min, f, auto]) => {
      const r = f !== 'investors.yml' && last(f), st = r && state(r);
      const when = r ? `<a href="${esc(r.html_url)}" target="_blank" rel="noopener">${clock(r.run_started_at)} ${st[1]}</a>` : made[k] ? `${clock(made[k].slice(0, 16).replace(' ', 'T') + ':00+09:00')} 갱신` : '';
      return `<li><div><b>${name}</b><p>${what}</p><small>${auto} 자동 실행 · ${min} 걸림${when ? ` · 마지막 ${when}` : ''}</small></div><button type="button" class="btn" data-run="${k}">실행</button></li>`;
    }).join('')}</ul>`, '모두 정해진 때에 자동으로 실행됩니다. 기다리지 않고 지금 돌리고 싶을 때만 누르세요. 무료 한도는 함께 씁니다.')
      + `<p class="a-note">실행 기록 전체는 <a href="${HUB}/actions" target="_blank" rel="noopener">GitHub Actions</a> 에 있습니다.</p>`;
  }
  /* 최근 60번 안에 없는 일(매주 한 번 도는 통상 점검)과 투자 거장을 고친 때는 이 탭을 열 때 따로 물어본다 */
  async function loadRare() {
    if (S.inv === undefined) { S.inv = null; file('investors').then((d) => { S.inv = d; if (where() === 'run') draw(); }).catch(() => {}); }
    if (!Array.isArray(S.runs)) return;
    for (const f of new Set(RUNS.map((r) => r[4]))) {
      if (f in S.more || S.runs.some((r) => fileOf(r) === f && r.conclusion !== 'skipped')) continue;
      S.more[f] = null;
      try { S.more[f] = (await Master.api(`actions/workflows/${f}/runs?per_page=1`)).workflow_runs[0] || null; } catch { /* 없으면 비워 둔다 */ }
      if (where() === 'run') draw();
    }
  }

  // ── 글 ──────────────────────────────────────────────────
  function found() {
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean);
    return words.length ? S.posts.filter((r) => { const t = `${r.title} ${r.channel} ${r.summary}`.toLowerCase(); return words.every((w) => t.includes(w)); }) : S.posts;
  }
  function postRows() {
    const rows = found();
    return `<p class="a-count">${S.q ? `찾은 글 ${num(rows.length)}편` : `최근에 올린 순서 · 모두 ${num(rows.length)}편`}</p>
      <ul class="a-list a-posts">${rows.slice(0, S.show).map((r) => `<li><label><input type="checkbox" data-pick="${esc(r.video_id)}" ${S.picked.has(r.video_id) ? 'checked' : ''} /><span><b>${esc(r.title)}</b><small>${esc(r.channel)} · ${esc(r.date)} 영상${r.at ? ` · ${clock(r.at + ':00+09:00')} 올림` : ''}</small></span></label>
        <a class="a-text" href="../news/${esc(encodeURIComponent(r.url))}" target="_blank" rel="noopener">보기</a></li>`).join('') || '<li class="a-none">맞는 글이 없습니다.</li>'}</ul>
      ${rows.length > S.show ? '<button type="button" class="btn a-more" id="more">더 보기</button>' : ''}`;
  }
  function tabPosts() {
    if (!S.posts) return wait;
    return box('유튜브 주소로 글 만들기', `<form class="a-add" id="make"><input name="u" type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://www.youtube.com/watch?v=…" aria-label="유튜브 영상 주소" /><button class="btn solid">만들기</button></form><p class="a-err" id="mk-err" role="alert"></p>`,
      '채널 목록에 없는 영상도 됩니다. 1~3분 뒤 목록에 올라옵니다.')
      + box('올린 글 관리', `<input id="q" class="a-q" type="search" value="${esc(S.q)}" placeholder="제목·채널·내용으로 찾기" aria-label="글 찾기" /><div id="rows">${postRows()}</div>`, '고른 글을 지우거나 텔레그램으로 보냅니다.');
  }
  const picked = () => S.posts.filter((r) => S.picked.has(r.video_id));
  async function dropPosts() {
    const rows = picked();
    if (!(await sure({ title: `글 ${rows.length}편을 지울까요?`, danger: true, yes: '지우기',
      html: `<p>사이트에서 사라지고, 같은 영상으로 글을 다시 만들지 않습니다.</p><ul>${rows.slice(0, 8).map((r) => `<li>${esc(r.title)}</li>`).join('')}${rows.length > 8 ? `<li>그 밖에 ${rows.length - 8}편</li>` : ''}</ul>` }))) return;
    const got = await send(`글 ${rows.length}편 지우기`, [[{ op: 'post.delete', videos: rows.map((r) => r.video_id) }, rows.map((r) => r.title.slice(0, 24)).slice(0, 5).join(' / ')]]);
    if (got && got.ok) { S.posts = S.posts.filter((r) => !S.picked.has(r.video_id)); S.picked.clear(); count(); draw(); }
  }
  async function tellPost() {
    const [r] = picked();
    const got = await Master.request({ name: '텔레그램으로 보내기', title: `[전송] ${r.id}`, body: `아래 글의 전문과 영상 링크를 텔레그램으로 보내 주세요.\n\n- id: ${r.id}\n- 제목: ${r.title}\n` });
    if (got && got.ok) { S.picked.clear(); draw(); }
  }

  // ── 비밀번호 ─────────────────────────────────────────────
  function tabPassword() {
    const field = (name, label, auto) => `<label class="a-field">${label}<input type="password" name="${name}" autocomplete="${auto}" /></label>`;
    return '<div class="a-two"><div>' + box('마스터 비밀번호 바꾸기', `<form id="pw" class="a-pw" novalidate><input type="text" name="user" value="master" autocomplete="username" hidden />
        ${field('old', '지금 비밀번호', 'current-password')}${field('new1', '새 비밀번호', 'new-password')}${field('new2', '새 비밀번호 한 번 더', 'new-password')}
        <label class="a-show"><input type="checkbox" id="show" /> 비밀번호 보기</label><p class="a-err" id="pw-err" role="alert"></p><button class="btn solid">바꾸기</button></form>`,
      '여덟 글자 이상으로, 숫자만 쓰지는 마세요.')
      + mailBox() + '</div>' + box('알아 두세요', `<ul class="a-plain">
        <li><b>다른 곳에서 쓰는 비밀번호는 넣지 마세요.</b> 사이트와 저장소에는 비밀번호 자체를 두지 않지만, 확인용 값은 공개된 저장소에 남습니다. 짧거나 흔하면 누군가 맞혀 볼 수 있습니다.${S.draft.alert ? ' 알림 메일에 적기로 한 비밀번호는 내 구글 스크립트와 메일함에도 남습니다.' : ''}</li>
        <li><b>이 비밀번호는 화면을 잠그는 자물쇠입니다.</b> 실제로 바꾸는 권한은 GitHub 로그인이 지킵니다. 비밀번호가 새더라도 저장소 주인으로 로그인하지 않은 사람은 아무것도 바꿀 수 없습니다.</li>
        <li><b>잊었다면</b> <a href="${HUB}/actions/workflows/admin.yml" target="_blank" rel="noopener">GitHub 의 Admin request</a> 에서 Run workflow 를 누르고 칸에 reset 이라고 적어 실행하세요. 처음 비밀번호로 돌아갑니다.</li></ul>`) + '</div>';
  }
  async function changePassword(f) {
    const [old, a, b] = ['old', 'new1', 'new2'].map((n) => f.elements[n].value.trim()), err = $('#pw-err'), go = $('button', f);
    const say = (t, at, good) => { err.textContent = t; err.classList.toggle('good', !!good); if (at) f.elements[at].focus(); };
    if (!old) return say('지금 비밀번호를 적어 주세요.', 'old');
    if (a.length < 8) return say('새 비밀번호는 여덟 글자 이상이어야 합니다.', 'new1');
    if (/^\d+$/.test(a)) return say('숫자만으로는 쉽게 맞힐 수 있습니다. 글자를 섞어 주세요.', 'new1');
    if (a !== b) return say('새 비밀번호 두 칸이 서로 다릅니다.', 'new2');
    if (a === old) return say('지금 비밀번호와 같습니다.', 'new1');
    say(''); go.disabled = true; go.textContent = '확인 중…';
    try {
      const why = await Master.unlock(old);
      if (why) return say(`지금 ${why}`, 'old');
      const lock = await Master.newLock(a), moved = await passOn(old, a, lock);
      f.reset();
      send('마스터 비밀번호 바꾸기', [[{ op: 'password', ...lock }, '새 비밀번호의 확인용 값(비밀번호 자체는 들어 있지 않습니다)']], false)
        .then((got) => {
          if (!got || !got.ok) return;
          Master.allow(lock); S.lock = { ...lock, first: false }; draw();
          if (moved) passOn(a, a, lock);                       // 끝났다고 알리면 스크립트가 예전 것을 지우고 메일로 알려 준다
          else if (S.post && S.post.pw) keepPassword(a, '새 비밀번호로 적으려면').catch(() => mailSay('keep', LOST));
        });
      say('아래 칸의 [GitHub 창 열기]를 눌러 마무리해 주세요. 사이트에는 1~2분 뒤부터 새 비밀번호가 쓰입니다.', '', true);
    } catch (e) { say(e.message); } finally { go.disabled = false; go.textContent = '바꾸기'; }
  }

  // ── 알림 메일 ────────────────────────────────────────────
  /* 메일은 관리자의 구글 계정에 올려 둔 스크립트(mail.gs)가 Gmail 로 보낸다. 받을 주소는 그 안에만 있고, 공개되는 설정에는 스크립트의
     번호(alert)만 넣는다. 주소를 더하고 빼는 일은 스크립트에 바로 시키며, 그 Gmail 로 온 여섯 자리 숫자를 넣어야 된다. */
  const NEW = 'https://script.google.com/home/projects/create', HOME = 'https://script.google.com/home', SPOT = 'const FIRST = [];';
  const LOST = '구글 스크립트에 닿지 못했습니다. 인터넷 연결을 확인하고 다시 해 주세요.';
  const key = /Mac/.test(navigator.userAgent) ? '⌘' : 'Ctrl', PASTE = `<span>글이 있는 곳을 한 번 누른 뒤 <kbd>${key} A</kbd> <kbd>${key} V</kbd> <kbd>${key} S</kbd> 를 차례로 누르면 지우고, 넣고, 저장까지 됩니다.</span>`;
  const NOW = 3;                // 지금 mail.gs 의 판(답의 v)
  const mask = (a) => { const i = a.lastIndexOf('@'), who = a.slice(0, i); return `${who.slice(0, who.length > 3 ? 2 : 1)}•••${who.length > 5 ? who.slice(-2) : ''}${a.slice(i)}`; };      // mail.gs 의 mask_ 와 같게
  const WHY = {                 // 스크립트가 준 까닭 → 화면에 보일 말
    shape: '메일 주소의 모양이 아닙니다. 예) name@naver.com', have: '이미 알림을 받는 주소입니다.', full: `받을 주소는 ${LIMIT.mails}곳까지입니다.`,
    last: '한 곳은 남아 있어야 합니다. 그만 받으려면 [알림 끄기]를 누르세요.', gone: '그사이 목록이 바뀌었습니다. 새로고침해 주세요.',
    wrong: '숫자가 맞지 않습니다. 메일을 다시 봐 주세요.', late: '이 숫자는 이제 쓸 수 없습니다. 처음부터 다시 해 주세요.',
    perm: '메일을 보내도 된다는 허락을 받지 못했습니다. [새 배포]를 다시 하고, 권한을 묻는 화면의 네모 칸을 모두 골라 주세요.',
    bad: '이 비밀번호는 맡길 수 없습니다. 백 글자가 넘지 않게 바꿔 주세요.', soon: '방금 보냈습니다. 잠시 뒤 다시 해 주세요.', quota: '이 구글 계정이 오늘 보낼 수 있는 메일을 다 썼습니다. 내일 다시 해 주세요.',
  };
  const said = (got) => WHY[got.why] || '구글 스크립트가 메일을 보내지 못했습니다. 잠시 뒤 다시 해 주세요.';
  const mailSay = (at, text, good) => { S.mail = text ? { at, text, good } : null; drawMail(); };
  const mailNote = (at) => (S.mail && S.mail.at === at ? `<p class="a-err ${S.mail.good ? 'good' : ''}" role="status">${esc(S.mail.text)}</p>` : '');

  const mailBody = () => (S.draft.alert ? mailList() : mailGuide());
  /* 메일 칸만 다시 그린다 — 구글이 답하는 사이에 위의 비밀번호 칸에서 하던 일과 안내 글이 지워지지 않게 */
  function drawMail() { const el = $('#mail'); if (el) redraw(el, mailBody()); }
  function mailBox() {
    return box('3번 틀리면 메일로 알리기', `<div id="mail">${mailBody()}</div>`,
      '마스터 비밀번호를 잇달아 3번 틀리면 지금 비밀번호와 함께 언제, 어느 화면에서, 어떤 기기로 틀렸는지 메일로 알립니다.');
  }
  const copyForm = (hint) => `<form class="a-add" id="mail-copy" novalidate><input name="addr" type="email" inputmode="email" autocomplete="email" placeholder="${esc(hint)}" aria-label="알림 받을 메일 주소" /><button class="btn solid">코드 복사</button></form>${mailNote('copy')}`;
  function mailGuide() {
    return `<p class="a-off"><b>지금은 꺼져 있습니다.</b> 내 구글 계정(Gmail)이 메일을 보내도록 한 번만 이어 두면 켜집니다. PC에서 3분쯤 걸립니다. 새로 가입할 것도, 내는 돈도 없습니다.</p>
      <ol class="a-guide">
        <li><b>알림 받을 메일을 적고 코드를 복사하세요.</b>
          ${copyForm('name@naver.com')}</li>
        <li><b>구글 스크립트를 열고, 메일을 보낼 구글 계정으로 로그인하세요.</b>
          <a class="btn" href="${NEW}" target="_blank" rel="noopener">구글 스크립트 열기</a></li>
        <li><b>들어 있던 글을 모두 지우고, 복사한 코드를 붙여 넣으세요.</b>
          ${PASTE}</li>
        <li><b>오른쪽 위 <kbd>배포</kbd> 를 누르고 <kbd>새 배포</kbd> 를 고르세요.</b>
          <span>톱니바퀴를 눌러 <kbd>웹 앱</kbd> 을 고릅니다. ‘액세스 권한이 있는 사용자’를 <kbd>모든 사용자</kbd> 로 바꾸고 <kbd>배포</kbd> 를 누릅니다. 이름이 비슷한 ‘Google 계정이 있는 모든 사용자’를 고르면 알림이 가지 않습니다.</span></li>
        <li><b><kbd>액세스 승인</kbd> 을 누르고 내 계정을 고르세요.</b>
          <span>‘Google에서 확인하지 않은 앱’이 나오면 왼쪽 아래 <kbd>고급</kbd> 을 누르고, 그 아래 <kbd>제목 없는 프로젝트(으)로 이동</kbd> 을 누릅니다. 방금 직접 붙여 넣은 코드라서 나오는 안내입니다. 다음 화면에 네모 칸이 있으면 모두 고르고 <kbd>계속</kbd> 이나 <kbd>허용</kbd> 을 누릅니다.</span></li>
        <li><b>마지막에 나온 웹 앱 URL 을 복사해 여기에 붙여 넣으세요.</b>
          <span>바로 시험 메일이 갑니다. 메일이 오면 화면 아래에 나오는 <kbd>저장</kbd> 을 누르세요. 그래야 켜집니다.</span>
          <form class="a-add" id="mail-link" novalidate><input name="link" type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://script.google.com/macros/s/…/exec" aria-label="웹 앱 URL" /><button class="btn solid">잇기</button></form>${mailNote('link')}</li>
      </ol>
      <p class="a-note">메일 주소는 내 구글 계정 안에만 남습니다. 누구나 볼 수 있는 이 사이트에는 스크립트의 번호만 적습니다. 그 번호를 알아도 정해 둔 알림 글만 나가고, 주소는 알 수 없습니다.</p>`;
  }
  function mailList() {
    const on = S.base.alert === S.draft.alert, p = S.post && S.post.id === S.draft.alert ? S.post : { state: 'wait' }, join = keep.get(JOIN);
    const acts = `<div class="a-acts">${p.state ? '' : '<button type="button" class="btn" data-mail="test">시험 메일 보내기</button>'}<button type="button" class="a-text" data-mail="off">알림 끄기</button></div>`;
    if (p.state === 'wait') return `<p class="a-note">구글 스크립트에 물어보는 중입니다…</p>${acts}`;
    if (p.state) return `<p class="a-err" role="status">구글 스크립트가 답하지 않습니다. 배포를 지웠거나 잠시 연결이 끊긴 것일 수 있습니다. <button type="button" class="a-text" data-mail="again">다시 물어보기</button></p>${acts}${mailNote('list')}`;
    const rows = p.to.map((a, i) => `<li><div><b>${esc(a)}</b></div><button type="button" class="a-text" data-mail="drop" data-at="${i}">빼기</button></li>`);
    const asked = (at) => (join && join.on === p.id && join.at === at ? `<form class="a-add" id="mail-code" novalidate><input name="num" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="8" placeholder="여섯 자리 숫자" aria-label="메일로 받은 확인 숫자" /><button class="btn solid">확인</button><button type="button" class="btn" data-mail="stop">그만두기</button></form>
          <p class="a-note">${esc(join.what)} ${esc(p.from)} 메일함에 온 여섯 자리 숫자를 넣어 주세요. 30분 동안 쓸 수 있습니다.</p>` : '');
    return `<p class="${on ? 'a-off on' : 'a-off'}"><b>${on ? '켜져 있습니다.' : '아래 [저장]을 눌러야 켜집니다.'}</b> ${esc(p.from)} 계정이 아래 주소로 알립니다.</p>
      <ul class="a-list">${rows.join('')}</ul>${asked('list')
        || (p.to.length < LIMIT.mails ? '<form class="a-add" id="mail-add" novalidate><input name="who" type="email" inputmode="email" autocomplete="off" placeholder="더할 메일 주소" aria-label="더할 메일 주소" /><button class="btn solid">주소 더하기</button></form>' : '')}${mailNote('list')}${acts}
      <h3 class="a-h3">메일에 지금 비밀번호 적기</h3>${p.v > 1 ? mailPassword(p, asked('keep')) : ''}${mailNote('keep')}${p.v < NOW ? mailUpdate(p) : ''}`;
  }
  /* 맡겨 둔 비밀번호가 지금 것인지는 사이트 자물쇠의 앞부분(mark)으로 견준다 — 비밀번호 자체는 스크립트가 돌려주지 않는다 */
  function mailPassword(p, asked) {
    if (asked) return asked;
    const many = p.to.length > 1 ? ` 위의 ${p.to.length}곳 모두에 비밀번호가 갑니다.` : '';
    if (p.pw && S.lock && [p.pw, p.next].includes(Master.mark(S.lock))) return `<p class="a-off on"><b>지금 비밀번호를 적어 보냅니다.</b>${many}${p.v < 3 ? '' : ' 비밀번호를 바꾸면 메일에도 저절로 새 비밀번호가 적힙니다.'}</p><div class="a-acts"><button type="button" class="a-text" data-mail="forget">적지 않기</button></div>`;
    return `<p class="a-off">${p.pw ? '<b>바꾸기 전의 비밀번호를 맡겨 두었습니다.</b> 지금 비밀번호를 다시 맡겨 주세요.' : '<b>아직 적지 않습니다.</b> 사이트는 비밀번호를 되돌릴 수 없는 값으로만 갖고 있어서, 내 구글 스크립트에 한 번 맡겨 두어야 적어 보낼 수 있습니다.'}${many}</p>
      <form class="a-add" id="mail-keep" novalidate><input type="text" name="user" value="master" autocomplete="username" hidden /><input name="mine" type="password" autocomplete="current-password" placeholder="지금 비밀번호" aria-label="지금 마스터 비밀번호" /><button class="btn solid">맡기기</button></form>`;
  }
  function mailUpdate(p) {
    const old = p.v < 2;          // 첫 판은 처음 적은 주소를 저장해 두지 않아, 새 코드에 주소를 다시 적어 넣어야 한다
    return `<div class="a-more"><p class="a-off">${old ? '<b>구글 스크립트의 코드를 새것으로 바꾸면 쓸 수 있습니다.</b>' : '<b>코드를 새것으로 바꾸면, 비밀번호를 바꿀 때 메일도 저절로 따라갑니다.</b> 지금은 바꿀 때마다 Gmail 로 온 숫자를 넣어야 합니다.'} 1~2분 걸립니다. 권한을 다시 묻지 않고, ${old ? '웹 앱 URL 도' : '받는 주소와 맡긴 비밀번호도'} 그대로입니다.</p>
      <ol class="a-guide">
        ${old ? `<li><b>알림 받는 주소를 한 번 더 적고 코드를 복사하세요.</b>
          ${copyForm(p.to[0])}</li>` : `<li><b>새 코드를 복사하세요.</b>
          <button type="button" class="btn solid" data-mail="copy">새 코드 복사</button>${mailNote('copy')}</li>`}
        <li><b>구글 스크립트를 열고 ‘제목 없는 프로젝트’를 누르세요.</b>
          <a class="btn" href="${HOME}" target="_blank" rel="noopener">구글 스크립트 열기</a></li>
        <li><b>들어 있던 글을 모두 지우고, 복사한 코드를 붙여 넣으세요.</b>
          ${PASTE}</li>
        <li><b>오른쪽 위 <kbd>배포</kbd> 를 누르고 <kbd>배포 관리</kbd> 를 고르세요.</b>
          <span>연필 모양을 누르고, ‘버전’을 <kbd>새 버전</kbd> 으로 바꾼 뒤 <kbd>배포</kbd> 를 누릅니다. ‘새 배포’가 아닙니다.</span></li>
        <li><b>이 화면으로 돌아와 아래 단추를 누르세요.</b>
          <button type="button" class="btn solid" data-mail="updated">코드를 바꿨습니다</button>${mailNote('updated')}</li>
      </ol></div>`;
  }
  /* 이 탭을 열 때 — 아직 잇지 않았으면 붙여 넣을 코드를, 이었으면 받는 곳 목록을 받아 둔다 */
  async function loadCode() {
    if (S.gs !== undefined) return;
    S.gs = '';
    try { const res = await fetch('mail.gs', { cache: 'no-cache' }); S.gs = res.ok ? await res.text() : undefined; } catch { S.gs = undefined; }
  }
  async function loadMail() {
    const id = S.draft.alert;
    if (!id) return loadCode();
    if (S.post && S.post.id === id) return;
    S.post = { id, state: 'wait' };
    let got = null;
    try { got = await Master.mailer(id, { do: 'list' }); } catch { /* 아래에서 알린다 */ }
    if (S.draft.alert !== id) return;
    S.post = got && got.ok ? { id, ...got } : { id, state: 'bad' };
    if (S.post.v < NOW) loadCode();
    drawMail();
  }
  async function mailCopy(addr) {
    if (!/^[^\s@<>,;:"'()\\]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(addr)) return mailSay('copy', WHY.shape);
    if (S.draft.alert && S.post.to && !S.post.to.includes(mask(addr))) return mailSay('copy', `지금 알림을 받는 주소(${S.post.to.join(', ')})와 다릅니다. 그 주소를 적어 주세요.`);
    return copyCode((gs) => gs.replace(SPOT, () => `const FIRST = ${JSON.stringify([addr])};`), `${addr} 로 알리는 코드를`);
  }
  async function copyCode(fill, what) {
    if (!S.gs || !S.gs.includes(SPOT)) { S.gs = undefined; loadCode(); return mailSay('copy', '코드를 받는 중입니다. 잠시 뒤 다시 눌러 주세요.'); }
    const code = fill(S.gs);
    try { await navigator.clipboard.writeText(code); }
    catch {                     // 복사를 막아 둔 브라우저 — 직접 고르게 한다
      setTimeout(() => { const t = $('.a-code'); if (t) { t.focus(); t.select(); } }, 0);
      await sure({ title: '아래 글을 모두 복사하세요', html: `<textarea class="a-code" readonly>${esc(code)}</textarea>`, yes: '복사했습니다', only: true });
    }
    return mailSay('copy', `${what} 복사했습니다. 이제 구글 스크립트를 여세요.`, true);
  }
  /* 코드를 새것으로 바꿨는지 다시 물어본다. 배포에서 버전을 새로 고르지 않으면 예전 코드가 그대로 돈다 */
  async function mailUpdated() {
    const got = await Master.mailer(S.draft.alert, { do: 'list' });
    if (!got.ok) return mailSay('updated', said(got));
    S.post = { ...S.post, ...got };
    if (got.v < NOW) return mailSay('updated', '아직 예전 코드가 돌고 있습니다. [배포 관리]에서 연필을 누르고 버전을 [새 버전]으로 바꿔 [배포]했는지 봐 주세요.');
    return mailSay('keep', `새 코드로 바뀌었습니다. ${got.pw ? '이제 비밀번호를 바꾸면 메일에도 저절로 새 비밀번호가 적힙니다.' : '이제 지금 비밀번호를 맡겨 주세요.'}`, true);
  }
  /* 비밀번호를 바꿀 때 알림에 맡겨 둔 것도 저절로 — 지금 비밀번호(old)를 아는 사람만 되므로 숫자를 묻지 않는다. 새것을 먼저 맡겨 두고
     요청이 끝나면 한 번 더 부른다. 그사이에 창을 닫아도 스크립트가 사이트의 자물쇠를 보고 맞는 것을 고른다. 되면 true. */
  async function passOn(old, pw, lock) {
    if (!S.base.alert) return false;
    let got = {};
    try { got = await Master.mailer(S.base.alert, { do: 'next', old, pw, mark: Master.mark(lock) }); } catch { /* 아래에서 숫자로 맡기는 길이 남아 있다 */ }
    if (!got.ok) return false;
    if (S.post) S.post = { ...S.post, ...(got.done ? { pw: Master.mark(lock), next: '' } : { next: Master.mark(lock) }) };
    if (got.done) mailSay('keep', `이제 알림 메일에 새 비밀번호가 적힙니다.${got.sent ? ' 바꾼 것을 메일로도 알려 드렸습니다.' : ''}`, true);
    return true;
  }
  /* 지금 비밀번호를 내 구글 스크립트에 맡긴다. GitHub 에는 보내지 않는다. 맞는 비밀번호인지는 먼저 여기서 확인한다 */
  function keepPassword(pw, what) { return mailChange({ do: 'keep', pw, mark: Master.mark(S.lock) }, what, 'keep'); }
  async function mailKeep(pw) {
    if (!pw) return mailSay('keep', '지금 비밀번호를 적어 주세요.');
    let why;
    try { why = await Master.unlock(pw); } catch (e) { return mailSay('keep', e.message); }
    if (why) return mailSay('keep', why);
    S.lock = await Master.readLock();
    return keepPassword(pw, '메일에 비밀번호를 적으려면');
  }
  async function mailLink(text) {
    const id = (/\/s\/(AKfycb[\w-]+)\/exec/.exec(text) || /^\s*(AKfycb[\w-]+)\s*$/.exec(text) || [])[1];
    if (!id || !Master.MAILER.test(id)) return mailSay('link', /\/dev\b/.test(text) ? '시험용 주소(/dev)입니다. [새 배포]를 마치면 나오는 /exec 주소를 넣어 주세요.'
      : /script\.google/.test(text) ? '편집 화면의 주소로 보입니다. [새 배포]를 마치면 나오는 웹 앱 URL 을 넣어 주세요. /exec 로 끝납니다.' : '웹 앱 URL 이 아닙니다. https://script.google.com/macros/s/ 로 시작하고 /exec 로 끝납니다.');
    let got = null;
    try { got = await Master.mailer(id, { do: 'list' }); } catch { /* 구글 로그인 화면이나 오류 화면이 돌아온 때 */ }
    if (got && WHY[got.why]) return mailSay('link', WHY[got.why]);
    if (!got || !got.ok) return mailSay('link', '구글 스크립트가 답하지 않습니다. 4번에서 ‘액세스 권한이 있는 사용자’를 [모든 사용자]로 했는지(‘Google 계정이 있는 모든 사용자’가 아닙니다), 5번을 끝까지 했는지 봐 주세요.');
    const sent = await Master.mailer(id, { do: 'test' }).catch(() => ({}));
    S.post = { id, ...got };
    S.mail = sent.ok ? { at: 'list', good: true, text: '이어졌습니다. 방금 시험 메일을 보냈습니다. 도착하면 화면 아래의 [저장]을 눌러 주세요.' } : { at: 'list', text: `이어졌지만 시험 메일은 보내지 못했습니다. ${said(sent)}` };
    return edit((d) => { d.alert = id; });
  }
  async function mailChange(fields, what, at = 'list') {
    const got = await Master.mailer(S.draft.alert, fields);
    if (!got.ok) return mailSay(at, said(got));
    keep.set(JOIN, { on: S.draft.alert, id: got.id, what, at });
    return mailSay(at, '');
  }
  async function mailCode(num) {
    const join = keep.get(JOIN), got = await Master.mailer(S.draft.alert, { do: 'code', id: join.id, code: num });
    if (!got.ok) { if (got.why === 'late') keep.set(JOIN, null); return mailSay(join.at, said(got)); }
    keep.set(JOIN, null);
    S.post = { ...S.post, to: got.to, pw: got.pw, ...(join.at === 'keep' ? { next: '' } : {}) };
    return mailSay(join.at, join.at === 'list' ? '바꿨습니다. 이것은 [저장]을 누르지 않아도 바로 쓰입니다.' : got.pw ? '맡겼습니다. 이제 3번 틀리면 메일에 비밀번호가 적혀 옵니다.' : '맡겨 둔 비밀번호를 지웠습니다.', true);
  }
  async function mailTest() {
    const got = await Master.mailer(S.draft.alert, { do: 'test' });
    mailSay('list', got.ok ? `시험 메일을 ${got.sent}곳에 보냈습니다. 1분 안에 보이지 않으면 스팸함을 봐 주세요.` : said(got), got.ok);
  }
  /* 답을 기다리는 동안 단추를 잠그고, 연결이 끊기면 그렇게 말한다 */
  async function mailRun(btn, at, job) {
    const text = btn.textContent;
    btn.disabled = true; btn.textContent = '잠시만요…';
    try { await job(); } catch { mailSay(at, LOST); }
    btn.disabled = false; btn.textContent = text;
  }

  // ── 화면 ────────────────────────────────────────────────
  const TABS = { now: ['현황', tabNow], channels: ['채널', tabChannels], settings: ['설정', tabSettings], run: ['실행', tabRun], posts: ['글', tabPosts], password: ['비밀번호', tabPassword] };
  const where = () => (location.hash.slice(1) in TABS ? location.hash.slice(1) : 'now');
  let shown = '';
  /* 안을 새로 채운다. 적던 글과 자리는 지킨다(fresh 면 비운다) */
  function redraw(el, html, fresh) {
    const here = document.activeElement, typed = fresh ? [] : $$('input:not([type=checkbox]):not([type=date])', el).map((x) => [x.id || x.name, x.value, x === here]);
    const folds = fresh ? [] : $$('details[id]', el).map((x) => [x.id, x.open]);        // 펼치거나 접어 둔 칸도 그대로
    el.innerHTML = html;
    for (const [k, open] of folds) { const x = $(`#${k}`, el); if (x) x.open = open; }
    for (const [k, v, on] of typed) { const x = $(`#${k}, [name=${k}]`, el); if (x) { x.value = v; if (on) x.focus(); } }
  }
  function draw() {
    if (!S.base) return;
    const tab = where(), fresh = tab !== shown;
    shown = tab;
    $('#tabs nav').innerHTML = Object.entries(TABS).map(([k, [t]]) => `<a href="#${k}" ${k === tab ? 'aria-current="page"' : ''}>${t}</a>`).join('');
    redraw($('#app'), (S.lock && S.lock.first && tab !== 'password' ? '<p class="a-warn"><span><b>처음 비밀번호를 그대로 쓰고 있습니다.</b> 예전에 사이트 코드에 적혀 있던 값이라 누구나 알 수 있습니다.</span><a class="btn solid" href="#password">비밀번호 바꾸기</a></p>' : '')
      + (tab === 'now' && !S.base.alert ? '<p class="a-warn soft"><span><b>비밀번호 오류 알림이 꺼져 있습니다.</b> 한 번 이어 두면 누가 비밀번호를 3번 틀렸을 때 메일이 옵니다.</span><a class="btn" href="#password">알림 켜기</a></p>' : '') + TABS[tab][1](), fresh);
    drawBar(tab);
    if (tab === 'run') loadRare();
    if (tab === 'password') loadMail();
  }
  /* 아래 줄 — 글 탭에서는 고른 글, 그 밖에는 아직 저장하지 않은 것 */
  function drawBar(tab = where()) {
    const bar = $('#bar'), rows = changes();
    let html = '';
    if (tab === 'posts' && S.picked.size) html = `<p><b>글 ${S.picked.size}편을 골랐습니다</b></p><button type="button" class="btn" data-bar="none">선택 풀기</button>${S.picked.size === 1 ? '<button type="button" class="btn" data-bar="tell">텔레그램으로 보내기</button>' : ''}<button type="button" class="btn danger" data-bar="drop">지우기</button>`;
    else if (rows.length && !S.sending) html = `<p><b>저장하지 않은 것 ${rows.length}가지</b><span>${rows.map(([, t]) => esc(t)).join(' · ')}</span></p><button type="button" class="btn" data-bar="undo">되돌리기</button><button type="button" class="btn solid" data-bar="save">저장</button>`;
    bar.hidden = !html;
    if (html) bar.innerHTML = `<div class="wrap">${html}</div>`;
    document.body.classList.toggle('has-bar', !!html);
  }

  function click(e) {
    const t = e.target.closest('button, input[type=checkbox]');
    if (!t) return;
    const d = t.dataset;
    if (d.sw === 'past') edit((x) => { x.past.on = !x.past.on; });
    else if (d.sw === 'telegram') edit((x) => { x.telegram = !x.telegram; });
    else if (d.sw) {
      const c = S.draft.channels.find((x) => x.id === d.sw);
      if (c.on && S.draft.channels.filter((x) => x.on).length === 1) { tell('하나는 켜 두어야 합니다', '모두 끄면 새 글이 올라오지 않습니다.'); return; }
      edit(() => { c.on = !c.on; });
    } else if (d.drop) {
      if (S.draft.channels.filter((x) => x.on && x.id !== d.drop).length) edit((x) => { x.channels = x.channels.filter((c) => c.id !== d.drop); });
      else tell('하나는 켜 두어야 합니다', '켜 둔 채널이 이것뿐이라 뺄 수 없습니다.');
    } else if (d.back) edit((x) => { x.channels = S.base.channels.filter((c) => c.id === d.back || x.channels.some((y) => y.id === c.id)).map((c) => x.channels.find((y) => y.id === c.id) || copy(c)); });
    else if (d.undo) edit((x) => x.add.splice(+d.undo, 1));
    else if (d.mail === 'test') mailRun(t, 'list', mailTest);
    else if (d.mail === 'drop') mailRun(t, 'list', () => mailChange({ do: 'drop', at: d.at, who: S.post.to[+d.at] }, `${S.post.to[+d.at]} 로 그만 보내려면`));
    else if (d.mail === 'again') { S.post = null; loadMail(); drawMail(); }
    else if (d.mail === 'copy') copyCode((gs) => gs, '새 코드를');
    else if (d.mail === 'updated') mailRun(t, 'updated', mailUpdated);
    else if (d.mail === 'forget') mailRun(t, 'keep', () => mailChange({ do: 'keep', pw: '' }, '비밀번호를 그만 적으려면', 'keep'));
    else if (d.mail === 'stop') { keep.set(JOIN, null); mailSay('list', ''); }
    else if (d.mail === 'off') { keep.set(JOIN, null); S.mail = null; edit((x) => { x.alert = ''; }); }
    else if (d.word) edit((x) => x.skip_words.splice(+d.word, 1));
    else if (d.run) runNow(d.run);
    else if (d.pick) {
      if (t.checked && S.picked.size >= LIMIT.posts) { t.checked = false; tell(`한 번에 ${LIMIT.posts}편까지 고를 수 있습니다`, '먼저 고른 글부터 처리해 주세요.'); return; }
      if (t.checked) S.picked.add(d.pick); else S.picked.delete(d.pick);
      drawBar();
    } else if (d.bar === 'undo') { S.draft = { ...copy(S.base), add: [] }; keep.set(DRAFT, null); draw(); }
    else if (d.bar === 'save') save();
    else if (d.bar === 'none') { S.picked.clear(); draw(); }
    else if (d.bar === 'drop') dropPosts();
    else if (d.bar === 'tell') tellPost();
    else if (t.id === 'again') { S.runs = null; draw(); loadRuns(); }
    else if (t.id === 'more') { S.show += 60; $('#rows').innerHTML = postRows(); }
    else if (t.id === 'show') $$('#pw input[name]:not([name=user])').forEach((x) => { x.type = t.checked ? 'text' : 'password'; });
  }
  function submit(e) {
    e.preventDefault();
    const f = e.target;
    if (f.id === 'pw') { changePassword(f); return; }
    const box = f.elements[0], text = box.value;
    if (f.id === 'add-ch' || f.id === 'add-word') {
      box.value = '';                   // 되면 비우고, 안 되면 적은 것을 돌려놓는다
      const why = f.id === 'add-ch' ? addChannel(text) : addWord(text);
      if (why) { box.value = text; $(f.id === 'add-ch' ? '#ch-err' : '#w-err').textContent = why; }
    }
    if (f.id === 'mail-copy') mailCopy(text.trim());                 // 단추를 잠그고 기다리면 브라우저가 복사를 막을 수 있다
    if (f.id === 'mail-link') mailRun($('button', f), 'link', () => mailLink(text));
    if (f.id === 'mail-add') mailRun($('button', f), 'list', () => mailChange({ do: 'add', who: text.trim() }, `${text.trim()} 로도 알리려면`));
    if (f.id === 'mail-code') mailRun($('button', f), (keep.get(JOIN) || {}).at || 'list', () => mailCode(text.trim()));
    if (f.id === 'mail-keep') mailRun($('button', f), 'keep', () => mailKeep(f.elements.mine.value.trim()));
    if (f.id === 'make') {
      const m = /(?:youtube\.com\/(?:watch\?(?:[^#\s]*&)?v=|shorts\/|embed\/|live\/)|youtu\.be\/)([\w-]{11})(?![\w-])/.exec(text);
      const has = m && S.posts.find((r) => r.video_id === m[1]);
      $('#mk-err').innerHTML = !m ? '유튜브 영상 주소가 아닙니다. 예) https://www.youtube.com/watch?v=…' : has ? `이미 있는 글입니다: <a href="../news/${esc(encodeURIComponent(has.url))}" target="_blank" rel="noopener">${esc(has.title)}</a>` : '';
      const url = m && `https://www.youtube.com/watch?v=${m[1]}`;
      if (m && !has) Master.request({ name: '유튜브 주소로 글 만들기', title: `[요약] ${url}`, body: `아래 유튜브 영상을 이차전지 리포트로 요약해 주세요.\n\n${url}\n` }).then((got) => { if (got && got.ok) f.reset(); });
    }
  }
  function input(e) {
    if (e.target.id === 'q') { S.q = e.target.value.trim(); S.show = 30; $('#rows').innerHTML = postRows(); }
    if (e.target.id === 'since' && e.type === 'change') {
      const v = e.target.value;
      if (v >= LIMIT.since && v <= today()) edit((d) => { d.past.since = v; }); else e.target.value = S.draft.past.since;
    }
  }

  // ── 열고 잠그기 ───────────────────────────────────────────
  function locked() {
    S.base = null;
    ['#tabs', '#bar', '#off'].forEach((s) => { $(s).hidden = true; });
    document.body.classList.remove('has-bar');
    $('#app').innerHTML = '<section class="a-lock"><h2>마스터 모드에서만 열립니다</h2><p>마스터 비밀번호를 넣으면 채널과 발행을 관리할 수 있습니다.</p><button type="button" class="btn solid">비밀번호 넣기</button></section>';
    $('.a-lock button').onclick = async () => { if (await Master.ask()) open(); };
  }
  async function open() {
    ['#tabs', '#off'].forEach((s) => { $(s).hidden = false; });
    $('#app').innerHTML = wait;
    try {
      const [settings, lock] = await Promise.all([file('settings'), Master.readLock()]);
      const fresh = keep.get(FRESH), draft = keep.get(DRAFT);
      S.lock = lock;
      settle(fresh && fresh.changed > settings.changed ? fresh : settings);       // 방금 저장한 것이 아직 배포되지 않았을 때
      if (draft && draft.on === S.base.changed) { S.draft = { alert: '', ...draft.draft }; keep.set(DRAFT, draft); }
    } catch { $('#app').innerHTML = '<p class="a-wait">설정을 받지 못했습니다. 새로고침해 주세요.</p>'; return; }
    draw();
    const going = Master.resume();
    if (going) adopt(going);
    loadRuns();
    try {
      const [posts, back, used] = await Promise.all([file('reports'), file('backlog'), file('video_budget')]);
      S.posts = posts.reports.map((r, i) => [r, i]).sort(([a, i], [b, j]) => { const x = a.at || a.date, y = b.at || b.date; return x === y ? i - j : x < y ? 1 : -1; }).map(([r]) => r);
      S.back = back; S.used = used;
      count(); draw();
    } catch { if (['now', 'posts'].includes(where())) $('#app').innerHTML = '<p class="a-wait">글 목록을 받지 못했습니다. 새로고침해 주세요.</p>'; }
  }

  document.addEventListener('click', click);
  document.addEventListener('submit', (e) => { if (!e.target.closest('dialog')) submit(e); });
  document.addEventListener('input', input);
  document.addEventListener('change', input);
  window.addEventListener('hashchange', () => { draw(); window.scrollTo(0, 0); });
  $('#off').onclick = () => { Master.off(); locked(); };
  Master.recheck().then((on) => (on ? open() : locked()));
})();
