/* 검사용 — site/admin/mail.gs 를 구글 없이 돌린다. 메일은 보내지 않고 sent 에 쌓고, 시간은 pass(초) 로 흐르게 한다. */
const fs = require('fs'), path = require('path'), vm = require('vm');

module.exports = function google({ first = [], owner = 'owner1234@gmail.com', broken = () => '', pasted } = {}) {      // pasted: 화면에서 실제로 복사된 글
  const sent = [], cache = new Map(), props = new Map();
  let now = Date.now(), id = 0;
  const code = pasted || fs.readFileSync(path.join(__dirname, '../site/admin/mail.gs'), 'utf8');
  if (!pasted && code.split('const FIRST = [];').length !== 2) throw new Error("mail.gs 에 'const FIRST = [];' 가 꼭 한 번 있어야 화면이 주소를 채웁니다");
  const text = (t) => ({ t, mime: 'text', setMimeType(m) { this.mime = m; return this; } });
  const tools = () => ({
    ContentService: { createTextOutput: text, MimeType: { JSON: 'json' } },
    CacheService: { getScriptCache: () => ({
      get: (k) => { const v = cache.get(k); return v && v.until > now ? v.v : null; },
      put: (k, v, sec) => { if (typeof v !== 'string' || sec > 21600 || k.length > 250) throw new Error('캐시에 넣을 수 없는 값'); cache.set(k, { v, until: now + sec * 1000 }); },
      remove: (k) => { cache.delete(k); } }) },
    PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => (props.has(k) ? props.get(k) : null), setProperty: (k, v) => { if (typeof v !== 'string') throw new Error('글자만 넣을 수 있다'); props.set(k, v); } }) },
    Session: { getEffectiveUser: () => ({ getEmail: () => owner }) },
    Utilities: { getUuid: () => require('crypto').randomUUID(), formatDate: (d, zone, how) => { if (!(d instanceof Date) && Object.prototype.toString.call(d) !== '[object Date]') throw new Error('날짜가 아니다'); return `${zone}|${how}`; } },
    MailApp: { sendEmail: (m) => { const why = broken(m.to); if (why) throw new Error(why); for (const k of ['to', 'subject', 'body', 'htmlBody', 'name']) if (typeof m[k] !== 'string' || !m[k]) throw new Error('빈 칸 ' + k); id += 1; sent.push({ id, ...m }); } },
  });
  let box;
  const paste = (text) => { box = vm.createContext(tools()); vm.runInContext(text, box); };      // 글을 새것으로 바꿔 배포한 것과 같다 — 저장해 둔 것은 남는다
  paste(code.replace('const FIRST = [];', `const FIRST = ${JSON.stringify(first)};`));
  return {
    sent, paste, code,
    get: () => box.doGet({ parameter: {} }).t,
    /* 화면이 보내는 것과 같이 — 값은 모두 글자로 바뀌어 온다 */
    post: (fields) => { const out = box.doPost({ parameter: Object.fromEntries(new URLSearchParams(fields)) }); if (out.mime !== 'json') throw new Error('JSON 이 아니다'); return JSON.parse(out.t); },
    pass: (sec) => { now += sec * 1000; },
    kept: () => JSON.parse(props.get('to') || 'null'),
  };
};
