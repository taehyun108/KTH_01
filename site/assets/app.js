/* 이차전지 리포트 아카이브 — 카드 뉴스 인덱스
   /data/reports.json 기반: 헤더 통계 + 검색 + 카테고리 필터 + 즐겨찾기/숨김 */

const CATEGORIES = {
  'macro':        { label: '거시경제',         short: '거시경제',   emoji: '📈' },
  'global-policy':{ label: '글로벌 정책·시사', short: '글로벌정책', emoji: '🌍' },
  'global-market':{ label: '글로벌 산업·시황', short: '글로벌산업', emoji: '📊' },
  'korea-policy': { label: '국내 정책·시사',   short: '국내정책',   emoji: '🇰🇷' },
  'korea-market': { label: '국내 산업·시황',   short: '국내산업',   emoji: '🇰🇷' },
};
const REL = {
  direct:   { label: '🔋 직접', cls: 'badge-rel-direct' },
  indirect: { label: '🔋 간접', cls: 'badge-rel-indirect' },
  // 배터리 언급은 없지만 산업 환경으로서 의미가 있는 글.
  // 억지로 배터리를 갖다 붙이는 대신 '산업'이라고 정직하게 표시한다.
  context:  { label: '🏭 산업', cls: 'badge-rel-context' },
};
// 채널 태그 색상 팔레트 (이름 해시로 배정)
const TAG_COLORS = ['#0ea5e9','#6366f1','#0891b2','#7c3aed','#ea8a0b','#e11d48','#0d9488','#2563eb'];

const LS_FAV = 'bra_fav', LS_HIDE = 'bra_hidden';

// 한 페이지에 보여 줄 카드 수. 예전에는 걸러진 리포트를 전부 한 번에 그렸는데,
// 건수가 250개를 넘어가면서 목록이 끝없이 늘어졌다. 페이지로 끊어서 보여 준다.
const PER_PAGE = 15;
let page = 1;

let ALL = [];
// 전체 목록이 오기 전에 첫 쪽만 먼저 그릴 때 쓰는 자료(배포할 때 HTML 에 넣어 둔다 — scripts/first_look.py). 전체가 오면 비운다.
let EARLY = null;
let CHANNEL_ROSTER = [];    // 설정된 전체 채널명(0건 채널도 칩으로 표시)
// 카테고리는 여러 개를 동시에 켤 수 있는 다중 선택 필터 (비어 있으면 '전체')
let activeCats = new Set();
// 즐겨찾기·숨김은 카테고리 필터와 별개로 동작하는 단독 보기
let activeView = 'all';     // all | fav | hidden
let activeChannel = 'all';  // all | <channel name>
let searchTerm = '';
// 지난 영상을 새로 분석한 글은 영상 날짜가 옛날이라 뒤쪽 페이지에 묻힌다. '최근 추가순'으로 바꾸면 맨 앞에서 볼 수 있다.
let sortBy = 'date';        // date(영상 날짜순) | added(사이트에 올린 순)
const addedAt = (r) => r.at || r.date || '';
function addedNote(r) {
  const day = (r.at || '').slice(0, 10);
  const late = day && r.date && (new Date(day) - new Date(r.date)) > 3 * 864e5;
  return late ? ` <span class="added">${esc(day.slice(5).replace('-', '/'))} 추가</span>` : '';
}

const load = (k) => { try { return new Set(JSON.parse(localStorage.getItem(k) || '[]')); } catch { return new Set(); } };
const save = (k, s) => localStorage.setItem(k, JSON.stringify([...s]));
let favs = load(LS_FAV);
let hidden = load(LS_HIDE);

/* 즐겨찾기·숨김은 리포트 id 를 브라우저에 저장한다. 그런데 리포트가 영구 삭제되거나
   재생성되며 id(슬러그)가 바뀌면, 저장된 id 는 남고 대응하는 리포트는 사라진다.
   그러면 "숨김 1건"이라고 뜨는데 목록은 비어 있는 상태가 된다.
   → 데이터를 읽은 직후 실제로 존재하지 않는 id 를 걷어내고 저장까지 갱신한다. */
function pruneStaleIds() {
  const live = new Set(ALL.map(r => r.id));
  for (const [key, set] of [[LS_FAV, favs], [LS_HIDE, hidden]]) {
    const stale = [...set].filter(id => !live.has(id));
    if (!stale.length) continue;
    stale.forEach(id => set.delete(id));
    save(key, set);
    console.info(`[정리] 사라진 리포트 ${stale.length}건을 ${key} 에서 제거했습니다.`, stale);
  }
}

/* 화면에 실제로 보여줄 수 있는 건수만 센다(저장된 id 개수가 아니라).
   pruneStaleIds 가 이미 정리하지만, 계산 자체도 데이터 기준으로 두어 두 번 막는다. */
const countLive = (set) => ALL.reduce((n, r) => n + (set.has(r.id) ? 1 : 0), 0);

/* 카테고리 색은 CSS 변수에서 읽는데, getComputedStyle 은 브라우저에 스타일 계산을
   강제한다. 카드마다 두 번씩 부르고 있었다(15장이면 30번). 값이 바뀌지 않으니 한 번만 읽는다. */
const _catVarCache = new Map();
function catVar(cat) {
  let v = _catVarCache.get(cat);
  if (v === undefined) {
    v = getComputedStyle(document.documentElement).getPropertyValue('--c-' + cat).trim() || '#64748b';
    _catVarCache.set(cat, v);
  }
  return v;
}
function tagColor(name) {
  let h = 0; for (const ch of String(name)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TAG_COLORS[h % TAG_COLORS.length];
}
function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* 카테고리·채널마다 몇 편인가(숨긴 글은 빼고). 첫 쪽만 먼저 그리는 동안에는 배포할 때 세어 둔 수를 쓴다. */
function tally(key) {
  if (EARLY) return { counts: EARLY[key] || {}, total: EARLY.total };
  const counts = {};
  let total = 0;
  for (const r of ALL) if (!hidden.has(r.id)) { counts[r[key]] = (counts[r[key]] || 0) + 1; total++; }
  return { counts, total };
}

function renderStats() {
  const { counts, total } = tally('category');
  const el = document.getElementById('stats');
  const parts = Object.entries(CATEGORIES).map(([k, m]) =>
    `<div class="stat"><b>${counts[k] || 0}</b><span>${m.short}</span></div>`);
  parts.push(`<div class="stat"><b>${total}</b><span>전체</span></div>`);
  el.innerHTML = parts.join('');
}

function renderPills() {
  const { counts, total } = tally('category');

  const items = [['all', `전체`, total]];
  for (const [k, m] of Object.entries(CATEGORIES)) items.push([k, `${m.emoji} ${m.label}`, counts[k] || 0]);
  // 숨긴 리포트는 즐겨찾기 목록에서도 빠지므로(아래 필터와 동일 기준) 그만큼 빼고 센다
  const favVisible = ALL.reduce((n, r) => n + (favs.has(r.id) && !hidden.has(r.id) ? 1 : 0), 0);
  items.push(['fav', `⭐ 즐겨찾기`, favVisible]);
  items.push(['hidden', `🗑 숨김`, countLive(hidden)]);

  const el = document.getElementById('pills');
  el.innerHTML = '';
  for (const [key, label, n] of items) {
    const b = document.createElement('button');
    let on;
    if (key === 'all') on = activeView === 'all' && activeCats.size === 0;
    else if (key === 'fav' || key === 'hidden') on = activeView === key;
    else on = activeView === 'all' && activeCats.has(key);   // 카테고리: 다중 선택

    b.className = 'pill' + (on ? ' active' : '');
    b.innerHTML = `${label}<span class="n">${n}</span>`;
    b.onclick = () => {
      if (key === 'all') {                    // 전체: 카테고리 선택 모두 해제
        activeCats.clear();
        activeView = 'all';
      } else if (key === 'fav' || key === 'hidden') {
        // 즐겨찾기·숨김은 카테고리 필터와 별개(단독 보기) — 다시 누르면 해제
        activeView = activeView === key ? 'all' : key;
        activeCats.clear();
      } else {                                // 카테고리: 켜고 끄기(중복 선택 가능)
        activeView = 'all';
        if (activeCats.has(key)) activeCats.delete(key); else activeCats.add(key);
      }
      resetPage();
      render();
    };
    el.appendChild(b);
  }
}

function currentItems() {
  let items = ALL.slice();
  if (activeView === 'hidden') {
    items = items.filter(r => hidden.has(r.id));
  } else if (activeView === 'fav') {
    items = items.filter(r => favs.has(r.id) && !hidden.has(r.id));
  } else {
    items = items.filter(r => !hidden.has(r.id));
    // 선택된 카테고리가 하나라도 있으면 그 카테고리들만 (없으면 전체)
    if (activeCats.size) items = items.filter(r => activeCats.has(r.category));
  }
  if (activeChannel !== 'all') items = items.filter(r => r.channel === activeChannel);
  if (searchTerm) {
    const q = searchTerm.toLowerCase();
    items = items.filter(r =>
      (r.title + ' ' + r.summary + ' ' + r.channel).toLowerCase().includes(q));
  }
  // 영상 날짜순 정렬은 불러올 때 한 번만 한다 (아래 reload 참고)
  if (sortBy === 'added') items.sort((a, b) => addedAt(b).localeCompare(addedAt(a)));
  return items;
}

function renderChannels() {
  const el = document.getElementById('channels');
  if (!el) return;
  const { counts, total } = tally('channel');

  // 설정된 전체 채널(로스터) + 데이터에 존재하는 채널의 합집합 → 0건도 표시
  const names = [];
  for (const n of CHANNEL_ROSTER) if (!names.includes(n)) names.push(n);
  for (const n of Object.keys(counts)) if (!names.includes(n)) names.push(n);
  const items = [['all', '전체 채널', total], ...names.map(n => [n, n, counts[n] || 0])];

  el.innerHTML = '';
  for (const [key, label, n] of items) {
    const b = document.createElement('button');
    b.className = 'chip' + (key === activeChannel ? ' active' : '') + (n === 0 && key !== 'all' ? ' empty' : '');
    b.style.setProperty('--tag', key === 'all' ? 'var(--accent-strong)' : tagColor(key));
    b.innerHTML = `${esc(label)}<span class="n">${n}</span>`;
    b.onclick = () => { activeChannel = key; resetPage(); render(); };
    el.appendChild(b);
  }

  // 토글 버튼 라벨: 선택된 채널을 표시
  const toggle = document.getElementById('chan-toggle');
  if (toggle) {
    const sel = activeChannel !== 'all'
      ? ` · <span class="sel">${esc(activeChannel)}</span>` : '';
    toggle.innerHTML = `📺 채널 필터${sel} <span class="caret">▾</span>`;
  }
}

function sectionLabel() {
  let base;
  if (activeView === 'fav') base = '⭐ 즐겨찾기';
  else if (activeView === 'hidden') base = '🗑 숨긴 리포트';
  else if (activeCats.size === 0) base = '전체 리포트';
  else {
    // 선택된 카테고리를 모두 표기 (3개 이상이면 축약)
    const picked = Object.keys(CATEGORIES).filter(k => activeCats.has(k));
    base = picked.length <= 2
      ? picked.map(k => `${CATEGORIES[k].emoji} ${CATEGORIES[k].label}`).join(' · ')
      : `${picked.map(k => CATEGORIES[k].short).slice(0, 2).join(' · ')} 외 ${picked.length - 2}개`;
  }
  if (activeChannel !== 'all') base += ` · ${activeChannel}`;
  return base;
}

/* 페이지 번호 목록을 만든다. 페이지가 많아지면 가운데만 보여 주고 나머지는 '…' 로 접는다.
   예) 현재 7쪽 / 전체 20쪽 → 1 … 5 6 7 8 9 … 20 */
function pageWindow(cur, total) {
  const out = [];
  const push = (v) => { if (out[out.length - 1] !== v) out.push(v); };
  push(1);
  if (cur - 2 > 2) push('…');
  for (let i = Math.max(2, cur - 2); i <= Math.min(total - 1, cur + 2); i++) push(i);
  if (cur + 2 < total - 1) push('…');
  if (total > 1) push(total);
  return out;
}

function gotoPage(p, total) {
  page = Math.min(Math.max(1, p), Math.max(1, total));
  syncPageParam();
  renderCards();
  // 새 페이지의 첫 카드가 보이도록 목록 머리로 올린다(헤더에 가리지 않게 여유를 둔다)
  const head = document.getElementById('section-head');
  if (head) {
    const y = head.getBoundingClientRect().top + window.scrollY - 12;
    window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
  }
}

function renderPager(totalItems) {
  const el = document.getElementById('pager');
  if (!el) return;
  const total = Math.max(1, Math.ceil(totalItems / PER_PAGE));
  if (total <= 1) { el.innerHTML = ''; el.setAttribute('hidden', ''); return; }
  el.removeAttribute('hidden');
  el.innerHTML = '';

  const btn = (label, opts = {}) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'page-btn' + (opts.active ? ' active' : '') + (opts.gap ? ' gap' : '');
    b.textContent = label;
    if (opts.gap) { b.disabled = true; b.setAttribute('aria-hidden', 'true'); }
    if (opts.disabled) b.disabled = true;
    if (opts.label) b.setAttribute('aria-label', opts.label);
    if (opts.active) b.setAttribute('aria-current', 'page');
    if (opts.go != null) b.onclick = () => gotoPage(opts.go, total);
    return b;
  };

  el.appendChild(btn('‹', { go: page - 1, disabled: page === 1, label: '이전 페이지' }));
  for (const v of pageWindow(page, total)) {
    if (v === '…') { el.appendChild(btn('…', { gap: true })); continue; }
    el.appendChild(btn(String(v), { go: v, active: v === page, label: `${v}페이지` }));
  }
  el.appendChild(btn('›', { go: page + 1, disabled: page === total, label: '다음 페이지' }));

  const info = document.createElement('span');
  info.className = 'page-info';
  info.textContent = `${page} / ${total} 페이지`;
  el.appendChild(info);
}

function renderCards() {
  const items = currentItems();
  const head = document.getElementById('section-head');
  // 첫 쪽만 있는 동안 거르기·다른 쪽을 고르면 잠깐 기다린다 — 전체 목록이 오면 render() 가 고른 대로 다시 그린다
  if (EARLY && (page > 1 || activeView !== 'all' || activeCats.size || activeChannel !== 'all' || searchTerm || sortBy !== 'date')) {
    head.innerHTML = `<span>${sectionLabel()}</span>`;
    document.getElementById('cards').innerHTML = `<div class="empty">${EARLY.failed
      ? '전체 목록을 받지 못했습니다. 새로고침해 주세요.' : '전체 목록을 불러오는 중입니다…'}</div>`;
    renderPager(0);
    return;
  }
  const count = EARLY ? EARLY.total : items.length;
  const total = Math.max(1, Math.ceil(count / PER_PAGE));
  // 필터·숨김으로 항목이 줄어 현재 페이지가 사라졌으면 마지막 페이지로 당겨 온다
  if (page > total) { page = total; syncPageParam(); }
  if (page < 1) page = 1;

  const from = count ? (page - 1) * PER_PAGE + 1 : 0;
  const to = Math.min(page * PER_PAGE, count);
  head.innerHTML = `<span>${sectionLabel()}</span><span class="n">${count}</span>` +
    (count > PER_PAGE ? `<span class="range">${from}–${to}번째</span>` : '') +
    (count > 1 && (EARLY || ALL.some(r => r.at))
      ? `<button type="button" class="sort-btn" title="정렬 바꾸기">⇅ ${sortBy === 'added' ? '최근 추가순' : '영상 날짜순'}</button>` : '');
  const sortBtn = head.querySelector('.sort-btn');
  if (sortBtn) sortBtn.onclick = () => { sortBy = sortBy === 'added' ? 'date' : 'added'; resetPage(); renderCards(); };

  const list = document.getElementById('cards');
  if (!items.length) {
    list.innerHTML = '<div class="empty">해당 조건의 리포트가 없습니다.</div>';
    renderPager(0);
    return;
  }
  list.innerHTML = '';
  for (const r of items.slice((page - 1) * PER_PAGE, page * PER_PAGE)) {
    const cat = CATEGORIES[r.category] || { label: r.category, emoji: '' };
    const rel = REL[r.relation] || REL.indirect;
    const isFav = favs.has(r.id);
    const isHidden = hidden.has(r.id);

    const card = document.createElement('article');
    card.className = 'card';
    card.style.setProperty('--cat', catVar(r.category));
    card.innerHTML = `
      <div class="card-top">
        <span class="card-date">${esc(r.date)}${addedNote(r)}</span>
        <div class="card-actions">
          <span class="tag-channel" style="--tag:${tagColor(r.channel)}">${esc(r.channel)}</span>
          ${isMaster() ? '<button class="icon-btn tg" title="텔레그램으로 전문 보내기 (마스터)">📨</button>' : ''}
          <button class="icon-btn fav${isFav ? ' on' : ''}" title="즐겨찾기">${isFav ? '★' : '☆'}</button>
          <button class="icon-btn hide" title="${isHidden ? '숨김 해제' : '숨기기'}">${isHidden ? '↩' : '✕'}</button>
          ${isMaster() ? '<button class="icon-btn del" title="영구 삭제 (마스터)">🗑</button>' : ''}
        </div>
      </div>
      <a class="card-body" href="${esc(r.url)}">
        <div class="card-title">${esc(r.title)}</div>
        <p class="card-summary">${esc(r.summary)}</p>
      </a>
      <div class="card-tags">
        <span class="badge badge-cat" style="--cat:${catVar(r.category)}">${cat.emoji ? cat.emoji + ' ' : ''}${cat.label}</span>
        <span class="badge ${rel.cls}">${rel.label}</span>
      </div>`;

    // 📨 는 마스터 모드에서만 그려진다 — 없을 때 onclick 을 걸면 목록이 통째로 깨진다
    const tgBtn = card.querySelector('.tg');
    if (tgBtn) tgBtn.onclick = (e) => { e.preventDefault(); requestSend(r); };
    card.querySelector('.fav').onclick = (e) => {
      e.preventDefault();
      if (favs.has(r.id)) favs.delete(r.id); else favs.add(r.id);
      save(LS_FAV, favs); render();
    };
    card.querySelector('.hide').onclick = (e) => {
      e.preventDefault();
      if (hidden.has(r.id)) hidden.delete(r.id); else hidden.add(r.id);
      save(LS_HIDE, hidden); render();
    };
    const delBtn = card.querySelector('.del');
    if (delBtn) delBtn.onclick = (e) => { e.preventDefault(); requestDelete(r); };
    list.appendChild(card);
  }
  renderPager(count);
}

/* 새로고침·뒤로가기에도 보던 페이지가 유지되도록 주소에 ?p= 로 남긴다.
   1쪽이면 지저분하니 아예 뺀다. */
function syncPageParam() {
  const url = new URL(window.location.href);
  if (page > 1) url.searchParams.set('p', String(page));
  else url.searchParams.delete('p');
  history.replaceState(null, '', url);
}

// 필터·검색이 바뀌면 보던 페이지 번호는 의미가 없어진다 — 1쪽부터 다시 본다
function resetPage() { page = 1; syncPageParam(); }

// 즐겨찾기 탭에서만 'URL 직접 요약' 도구를 노출
function renderFavTools() {
  const el = document.getElementById('fav-tools');
  if (!el) return;
  if (activeView === 'fav') el.removeAttribute('hidden');
  else el.setAttribute('hidden', '');
}

// ── 마스터 모드 ─────────────────────────────────────────────
// 비밀번호 확인과 GitHub 요청은 master.js 가 맡는다. 여기서는 켜고 끄기, 그리고 카드의 단추만 다룬다.
// 실제 권한은 GitHub 워크플로가 '저장소 소유자가 연 이슈'만 처리하는 것으로 지켜진다.
const isMaster = () => Master.isOn();

async function toggleMaster() {
  if (isMaster()) Master.off();
  else if (!(await Master.ask())) return;
  render(); renderMasterBtn();
}

function renderMasterBtn() {
  const on = isMaster();
  const b = document.getElementById('master-btn');
  if (b) {
    b.textContent = on ? '🔓 마스터 해제' : '🔒 마스터';
    b.classList.toggle('on', on);
    b.title = on ? '마스터 모드 켜짐 — 카드에서 🗑로 영구 삭제' : '마스터 모드 켜기';
  }
  const a = document.getElementById('admin-btn');
  if (a) a.title = on ? '채널·발행·글을 관리하는 페이지로' : '마스터 비밀번호를 넣어야 들어갈 수 있습니다';
}

/* 관리자 탭 — 마스터 모드가 켜져 있을 때만 들어간다. 꺼져 있으면 비밀번호부터 묻는다. */
async function openAdmin(e) {
  if (isMaster() || e.metaKey || e.ctrlKey || e.button) return;       // 새 탭으로 열어도 그쪽 화면이 다시 묻는다
  e.preventDefault();
  const href = e.currentTarget.href;
  if (!(await Master.ask('관리자 페이지는 마스터 모드에서만 열립니다.'))) return;
  render(); renderMasterBtn();
  window.location.href = href;
}

// ── GitHub 로 보내는 요청 ────────────────────────────────────
// 봇 토큰·API 키는 저장소 시크릿에만 있어 브라우저가 직접 할 수 없다. 새 이슈를 열면 워크플로가 처리하고,
// 화면 아래 칸이 끝날 때까지 따라가며 결과를 보여 준다(master.js).
function requestSend(r) {
  if (!window.confirm(`이 리포트 전문을 텔레그램으로 보낼까요?\n\n${r.title}\n\n확인을 누르면 GitHub 창이 열립니다.`)) return;
  Master.request({
    name: '텔레그램으로 보내기', title: '[전송] ' + r.id,
    body: '아래 리포트의 전문(01 핵심 개요 ~ 08 용어 사전)과 영상 링크를 텔레그램으로 보내 주세요.\n\n' +
      `- id: ${r.id}\n- 제목: ${r.title}\n- 영상: ${r.video || ''}\n`,
  });
}

// 영구 삭제 — 워크플로가 실제로 파일을 지운다
function requestDelete(r) {
  if (!isMaster()) return;
  if (!window.confirm(`이 리포트를 아카이브에서 영구 삭제할까요?\n\n${r.title}\n\n확인을 누르면 GitHub 창이 열립니다.`)) return;
  Master.request({
    name: '글 지우기', title: '[삭제] ' + r.id,
    body: '아래 리포트를 아카이브에서 삭제해 주세요.\n\n' +
      `- id: ${r.id}\n- 제목: ${r.title}\n- 영상: ${r.video || ''}\n\n사유: 내용과 무관한 요약\n`,
  });
}
// live/ 는 라이브 다시보기 링크(공유 버튼이 주는 형식, ?si=... 가 붙고 v= 파라미터가 없다)다.
// run_pipeline.py 의 _extract_video_id() 는 이미 지원하는데 여기 검증만 빠져 있어서,
// 서버까지 가지도 못하고 "올바른 유튜브 주소가 아닙니다"로 화면에서 막히고 있었다.
const YT_RE = /^(https?:\/\/)?(www\.)?(youtube\.com\/(watch\?v=|shorts\/|embed\/|live\/)|youtu\.be\/)[\w-]{6,}/i;

// 유튜브 주소 → GitHub 새 이슈 → 워크플로가 요약해 목록에 더한다
function requestSummary() {
  const input = document.getElementById('yt-url');
  const hint = document.getElementById('yt-hint');
  let url = (input.value || '').trim();
  if (!url) { input.focus(); return; }
  if (!/^https?:\/\//i.test(url)) url = 'https://' + url;
  const bad = !YT_RE.test(url);
  hint.classList.toggle('err', bad);
  if (bad) {
    hint.textContent = '⚠️ 올바른 유튜브 주소가 아닙니다. 예) https://www.youtube.com/watch?v=...';
    return;
  }
  hint.textContent = '↗️ GitHub 창에서 초록 버튼(Create)을 눌러 주세요. 1~3분 뒤 이 목록에 글이 더해집니다.';
  Master.request({ name: '유튜브 영상으로 글 만들기', title: '[요약] ' + url, body: '아래 유튜브 영상을 이차전지 리포트로 요약해 주세요.\n\n' + url + '\n' })
    .then((got) => { if (got && got.ok) input.value = ''; });
}

function render() { renderStats(); renderPills(); renderChannels(); renderFavTools(); renderCards(); }

/* 배포할 때 만든 가벼운 목록(scripts/first_look.py 의 pack)을 원래 모양으로 되살린다. plainId 는 그쪽 plain_id 와 같아야 한다. */
const plainId = (day, title) => `${day}-${title.replace(/[A-Z]/g, (c) => c.toLowerCase()).replace(/[^0-9a-z가-힣]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60)}`;
function unpack(d) {
  const reports = d.title.map((title, i) => {
    const id = d.id[i] || plainId(d.date[i], title);
    const v = d.video[i];
    return { id, title, date: d.date[i], channel: d.channel[i], summary: d.summary[i] || '', category: d.category[i], relation: d.relation[i] || '',
      at: d.at[i] || '', url: `${id}.html`, video: v && !v.includes('/') ? `https://www.youtube.com/watch?v=${v}` : v };
  });
  if (reports.length !== d.n) throw new Error('목록이 잘렸습니다');
  return { generated_at: d.generated_at, channels: d.channels, reports };
}

/* 가벼운 목록부터 받고, 없거나 깨졌으면 전체 자료를 받는다. */
async function getList() {
  try {
    const res = await fetch('../data/list.json', { cache: 'no-cache' });
    if (res.ok) return unpack(await res.json());
  } catch (e) { console.warn('가벼운 목록을 쓰지 못해 전체 자료를 받습니다', e); }
  return (await fetch('../data/reports.json', { cache: 'no-cache' })).json();
}

/* 목록 자료를 다시 받아 화면을 갱신한다. init() 의 최초 로드와,
   GitHub 요청이 끝난 뒤의 '방금 반영됐을 수 있으니 새로고침'에서 함께 쓴다. 실패해도 기존 ALL 을 비우지 않는다 — 성공 뒤의 일시적 네트워크
   오류로 화면이 통째로 빈 목록이 되면 안 된다. */
async function reload() {
  try {
    const data = await getList();
    // 최신순 정렬은 여기서 한 번만. 예전에는 검색어를 한 글자 칠 때마다
    // 367건을 다시 정렬했는데, 순서가 바뀔 일이 없으니 헛일이었다.
    ALL = newestFirst(Array.isArray(data.reports) ? data.reports : []);
    EARLY = null;
    CHANNEL_ROSTER = Array.isArray(data.channels) ? data.channels : [];
    pruneStaleIds();
    const stamp = document.getElementById('generated');
    if (stamp && data.generated_at) stamp.textContent = '최근 갱신: ' + data.generated_at.replace('T', ' ').slice(0, 16);
  } catch (e) {
    console.error('목록 자료 로드 실패', e);
    if (EARLY) EARLY.failed = true;
  }
  render();
}

/* 영상 날짜순. 같은 날은 자료의 뒤쪽(나중에 올린 글)부터 — 순서를 끝까지 정해 두지 않으면 브라우저마다 다르게 나온다.
   scripts/first_look.py 의 newest_first 와 같아야 첫 쪽이 전체 목록이 온 뒤에도 바뀌지 않는다. */
function newestFirst(rows) {
  return rows.map((r, i) => [r, i])
    .sort(([a, i], [b, j]) => (a.date === b.date ? j - i : a.date < b.date ? 1 : -1))
    .map(([r]) => r);
}

/* 전체 목록을 기다리지 않고 첫 쪽부터 그린다. HTML 에 넣어 둔 자료가 없으면(저장소를 그대로 열었을 때) 예전처럼 기다린다. */
function firstLook() {
  try {
    const data = JSON.parse(document.getElementById('first-look').textContent);
    if (!Array.isArray(data.reports) || !data.reports.length) return;
    EARLY = data;
    ALL = data.reports;
    CHANNEL_ROSTER = data.channels || [];
    render();
  } catch (e) { EARLY = null; }
}

async function init() {
  // 주소에 ?p=3 이 있으면 그 페이지부터 — 새로고침·뒤로가기·링크 공유에 쓰인다.
  // 그리기 전에 정해야 한다: 그린 뒤에 정하던 동안에는 주소만 3쪽이고 화면은 늘 1쪽이었다(2026-12-23).
  const wanted = parseInt(new URL(window.location.href).searchParams.get('p') || '1', 10);
  page = Number.isFinite(wanted) && wanted > 0 ? wanted : 1;
  firstLook();
  const loaded = reload();

  const search = document.getElementById('search');
  search.addEventListener('input', () => { searchTerm = search.value.trim(); resetPage(); renderCards(); });

  // 마스터 모드 켜고 끄기 · 관리자 탭
  const mb = document.getElementById('master-btn');
  if (mb) mb.addEventListener('click', toggleMaster);
  const ab = document.getElementById('admin-btn');
  if (ab) ab.addEventListener('click', openAdmin);
  renderMasterBtn();
  Master.recheck().then((on) => { if (!on && document.querySelector('.icon-btn.del')) render(); renderMasterBtn(); });      // 비밀번호가 바뀌었으면 꺼진다
  // 요청이 끝나면 방금 바뀐 목록을 다시 받는다. 배포가 1~2분 늦으므로 조금 뒤에 한 번 더
  document.addEventListener('master:done', (e) => { if (e.detail.ok) { reload(); setTimeout(reload, 90e3); } });
  Master.resume();

  // 홈 버튼: 목록 최상단(홈) 상태로 되돌리며 새로고침
  const homeBtn = document.getElementById('home-btn');
  if (homeBtn) {
    homeBtn.addEventListener('click', (e) => {
      e.preventDefault();
      // 홈은 '처음 상태' — 페이지 번호도 떼고 최신 데이터로 새로 받는다
      const url = new URL(window.location.href);
      url.searchParams.delete('p');
      window.location.replace(url);
    });
  }

  // 즐겨찾기 탭: URL 직접 요약 요청
  const ytBtn = document.getElementById('yt-submit');
  const ytUrl = document.getElementById('yt-url');
  if (ytBtn) ytBtn.addEventListener('click', requestSummary);
  if (ytUrl) ytUrl.addEventListener('keydown', (e) => { if (e.key === 'Enter') requestSummary(); });

  // 채널 필터 접기/펼치기 토글
  const toggle = document.getElementById('chan-toggle');
  const list = document.getElementById('channels');
  if (toggle && list) {
    toggle.addEventListener('click', () => {
      const nowHidden = list.hasAttribute('hidden');
      if (nowHidden) { list.removeAttribute('hidden'); toggle.classList.add('open'); toggle.setAttribute('aria-expanded', 'true'); }
      else { list.setAttribute('hidden', ''); toggle.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); }
    });
  }
  await loaded;
}
document.addEventListener('DOMContentLoaded', init);
