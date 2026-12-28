/* 알림 메일(site/admin/mail.gs) 검사 — 가짜 구글 위에서 실제로 돌려 본다. 틀린 것만 한 줄씩 찍는다(regression_admin.py 가 부른다). */
const google = require('./fake_google.js');
const bad = [], ok = (c, t) => { if (!c) bad.push(t); };
const A = 'someone1234@naver.com', B = 'other@example.com', C = 'abc@daum.net';
const codeOf = (g) => /확인 숫자 (\d{6})$/.exec(g.sent.at(-1).subject)[1];

{ // 처음 이은 때
  const g = google({ first: [A] }), l = g.post({ do: 'list' });
  ok(l.ok && l.to.join() === 'so•••34@naver.com' && l.from === 'ow•••34@gmail.com' && !JSON.stringify(l).includes('someone'), '[목록] 가린 주소만 알려 줘야 합니다: ' + JSON.stringify(l));
  ok(/붙여 넣으세요/.test(g.get()), '[열어 본 때] 웹 앱 URL 을 그냥 열면 무엇인지 알려 줘야 합니다');
  ok(google().post({ do: 'list' }).to.join() === 'ow•••34@gmail.com', '[주소를 안 적은 때] 보내는 계정으로라도 알려야 합니다');
}
{ // 3번 틀린 때
  const g = google({ first: [A, B] }), r = g.post({ do: 'alarm', n: 3, where: '리포트 목록 화면', device: '윈도우 · 크롬' });
  ok(r.ok && r.sent === 2 && g.sent.map((m) => m.to).join() === `${A},${B}`, '[알림] 정해 둔 곳 모두에 따로 보내야 합니다: ' + JSON.stringify(r));
  const m = g.sent[0] || { subject: '', body: '', htmlBody: '' };
  ok(/3번 틀렸습니다/.test(m.subject) && /리포트 목록 화면/.test(m.body) && /윈도우 · 크롬/.test(m.body) && /Asia\/Seoul/.test(m.body) && !m.body.includes(B), '[알림] 언제·어디서·어떤 기기인지 적고, 다른 사람 주소는 적지 않습니다');
  ok(g.post({ do: 'alarm', n: 4 }).why === 'soon' && g.sent.length === 2, '[간격] 바로 또 보내지 않아야 합니다');
  g.pass(61);
  g.post({ do: 'alarm', n: '<b>7', where: '<a href="https://evil.example">눌러</a>', device: 'x'.repeat(500) });
  const e = g.sent.at(-1);
  ok(g.sent.length === 4 && !/evil\.example|<a href="https:\/\/evil/.test(e.htmlBody) && e.body.length < 900, '[밖에서 온 글] 링크나 긴 글을 실어 보내면 안 됩니다: ' + e.body.slice(0, 160));
  for (let i = 0; i < 40; i++) { g.pass(61); g.post({ do: 'alarm', n: 3 }); }
  ok(g.sent.length === 24, `[한도] 여섯 시간에 열두 번까지여야 합니다(지금 ${g.sent.length / 2}번)`);
  g.pass(21601);
  ok(g.post({ do: 'alarm', n: 3 }).ok, '[한도] 여섯 시간이 지나면 다시 보내야 합니다');
}
{ // 주소 더하기 — Gmail 로 온 숫자가 있어야 한다
  const g = google({ first: [A] }), ask = g.post({ do: 'add', who: ` ${B} ` });
  ok(ask.ok && g.sent.length === 1 && g.sent[0].to === 'owner1234@gmail.com' && !JSON.stringify(ask).includes(codeOf(g)), '[더하기] 숫자는 보내는 계정으로만 가야 합니다: ' + JSON.stringify(ask));
  ok(g.post({ do: 'list' }).to.length === 1, '[더하기] 숫자를 넣기 전에는 그대로여야 합니다');
  ok(g.post({ do: 'code', id: ask.id, code: '000000' }).why === 'wrong' && g.post({ do: 'code', id: 'x', code: codeOf(g) }).why === 'late', '[숫자] 틀린 숫자나 모르는 요청은 받지 않습니다');
  const done = g.post({ do: 'code', id: ask.id, code: ` ${codeOf(g)} ` });
  ok(done.ok && done.to.join() === 'so•••34@naver.com,ot•••@example.com' && g.kept().join() === `${A},${B}` && g.sent.at(-1).to === B, '[더하기] 넣고 나면 그 주소로 알려 줘야 합니다: ' + JSON.stringify(done));
  ok(g.post({ do: 'code', id: ask.id, code: '1' }).why === 'late', '[숫자] 한 번 쓴 요청은 다시 쓰지 못합니다');
  g.pass(20); ok(g.post({ do: 'add', who: B.toUpperCase() }).why === 'have', '[더하기] 같은 주소는 두 번 넣지 않습니다');
  for (const who of ['', '주소', 'a@b', 'a b@c.com', '<x>@y.com', 'a@b.com,c@d.com', `${'a'.repeat(90)}@b.com`]) ok(g.post({ do: 'add', who }).why === 'shape', '[더하기] 주소 모양이 아닌 것: ' + who.slice(0, 30));
}
{ // 비밀번호 맡기기 — 맡긴 것은 정해 둔 주소로 가는 알림 메일에만 나와야 한다
  const g = google({ first: [A, B] }), PW = 'Zq<7>&"벨트 x', M = '0123456789ab', heard = [], say = (f) => { const r = g.post(f); heard.push(JSON.stringify(r)); return r; };
  ok(say({ do: 'list' }).pw === '' && say({ do: 'list' }).v === 2, '[맡기기 전] 맡긴 것이 없다고 알려야 합니다');
  say({ do: 'alarm', n: 3, mark: M }); ok(/맡겨 둔 비밀번호가 없어/.test(g.sent[0].body) && /reset/.test(g.sent[0].body), '[맡기기 전] 왜 못 적는지 알려야 합니다'); g.sent.length = 0;
  const a = say({ do: 'keep', pw: PW, mark: M }); ok(a.ok && g.sent.length === 1 && g.sent[0].to === 'owner1234@gmail.com' && !g.sent[0].body.includes(PW), '[맡기기] 숫자는 보내는 계정으로만 가고, 비밀번호는 적지 않습니다');
  g.pass(61); say({ do: 'alarm', n: 3, mark: M }); ok(!JSON.stringify(g.sent).includes('Zq'), '[맡기기] 숫자를 넣기 전에는 쓰지 않습니다');
  ok(say({ do: 'code', id: a.id, code: 'x' }).why === 'wrong' && say({ do: 'code', id: a.id, code: /(\d{6})$/.exec(g.sent[0].subject)[1] }).pw === M && say({ do: 'list' }).pw === M, '[맡기기] 숫자를 넣으면 맡겨져야 합니다');
  g.pass(61); g.sent.length = 0; say({ do: 'alarm', n: 3, mark: M, where: '관리자 페이지', device: '맥 · 사파리' }); const m = g.sent[0] || { body: '', htmlBody: '' };
  ok(g.sent.map((x) => x.to).join() === `${A},${B}` && m.body.startsWith('지금 비밀번호\n' + PW) && m.htmlBody.includes('Zq&lt;7&gt;&amp;&quot;벨트 x') && !/reset|맞지 않을 수/.test(m.body) && !m.subject.includes('Zq'), '[알림] 지금 비밀번호를 맨 위에, 글자 그대로 적어야 합니다: ' + m.body.slice(0, 90));
  g.pass(61); say({ do: 'alarm', n: 3, mark: 'ffffffffffff' }); ok(/^맡겨 둔 비밀번호/.test(g.sent.at(-1).body) && /맞지 않을 수 있습니다/.test(g.sent.at(-1).body), '[바꾼 뒤] 예전 것일 수 있다고 적어야 합니다');
  g.pass(61); g.sent.length = 0; say({ do: 'test' }); const c = say({ do: 'add', who: C }); say({ do: 'code', id: c.id, code: codeOf(g) }); ok(!JSON.stringify(g.sent).includes('Zq'), '[다른 메일] 시험 메일·숫자 메일·안내 메일에는 비밀번호를 적지 않습니다');
  for (const f of [{ do: 'keep', pw: PW }, { do: 'keep', pw: PW, mark: '<x>' }, { do: 'keep', pw: 'x'.repeat(101), mark: M }]) ok(say(f).why === 'bad', '[맡기기] 모양이 틀린 것: ' + JSON.stringify(f).slice(0, 60));
  g.pass(20); const z = say({ do: 'keep', pw: '' }); say({ do: 'code', id: z.id, code: codeOf(g) }); g.pass(61); say({ do: 'alarm', n: 3, mark: M }); ok(say({ do: 'list' }).pw === '' && !g.sent.at(-1).body.includes('Zq'), '[적지 않기] 지우면 다시 적지 않습니다');
  ok(!heard.join().includes('Zq'), '[답] 부른 쪽에 비밀번호를 알려 주면 안 됩니다');
}
{ // 글을 새것으로 바꿔 붙여도 이어진다
  const g = google({ first: [A] }); g.post({ do: 'list' }); g.paste(g.code); ok(g.post({ do: 'list' }).to.join() === 'so•••34@naver.com', '[새 글] 주소를 적지 않고 붙여도 받던 주소가 남아야 합니다');
  g.paste(g.code.replace('const FIRST = [];', `const FIRST = ${JSON.stringify([A, B])};`)); ok(g.post({ do: 'list' }).to.length === 2 && g.post({ do: 'list' }).to.length === 2, '[새 글] 다른 주소를 적어 붙이면 더해야 합니다');
}
{ // 숫자를 마구 넣는 때 · 오래 둔 때
  const g = google({ first: [A] }), a = g.post({ do: 'add', who: B }), code = codeOf(g);
  for (let i = 0; i < 5; i++) g.post({ do: 'code', id: a.id, code: 'x' });
  ok(g.post({ do: 'code', id: a.id, code }).why === 'late', '[숫자] 다섯 번 틀리면 못 쓰게 해야 합니다');
  g.pass(20); const b = g.post({ do: 'add', who: C }), late = codeOf(g); g.pass(1801);
  ok(g.post({ do: 'code', id: b.id, code: late }).why === 'late', '[숫자] 30분이 지나면 못 씁니다');
  let n = 0; for (let i = 0; i < 60; i++) { g.pass(16); if (g.post({ do: 'add', who: `u${i}@example.com` }).ok) n++; }
  ok(n <= 12, `[한도] 숫자 메일을 끝없이 보내게 하면 안 됩니다(${n}번)`);
}
{ // 빼기
  const g = google({ first: [A, B] });
  ok(g.post({ do: 'drop', at: 1, who: 'so•••34@naver.com' }).why === 'gone', '[빼기] 자리와 가린 주소가 맞아야 합니다');
  const a = g.post({ do: 'drop', at: 0, who: 'so•••34@naver.com' });
  ok(g.post({ do: 'code', id: a.id, code: codeOf(g) }).to.join() === 'ot•••@example.com', '[빼기] 숫자를 넣으면 빠져야 합니다');
  g.pass(20); ok(g.post({ do: 'drop', at: 0, who: 'ot•••@example.com' }).why === 'last', '[빼기] 마지막 한 곳은 남겨야 합니다');
}
{ // 다섯 곳까지 · 한 곳이 안 될 때 · 한도를 다 쓴 때 · 엉뚱한 부름
  const g = google({ first: [1, 2, 3, 4, 5].map((i) => `a${i}@example.com`) }); ok(g.post({ do: 'add', who: B }).why === 'full', '[더하기] 다섯 곳까지입니다');
  const h = google({ first: [A, B], broken: (t) => (t === A ? 'Invalid email: ' + A : '') }), r = h.post({ do: 'test' }); ok(r.ok && r.sent === 1, '[한 곳이 안 될 때] 나머지는 보내야 합니다: ' + JSON.stringify(r));
  const q = google({ first: [A], broken: () => 'Service invoked too many times for one day: email.' }).post({ do: 'test' }); ok(!q.ok && q.why === 'quota', '[하루 한도] 까닭을 알려 줘야 합니다: ' + JSON.stringify(q));
  const y = google({ first: [A], broken: () => '지정된 권한으로는 MailApp.sendEmail을(를) 호출할 수 없습니다.' }).post({ do: 'test' }); ok(y.why === 'perm', '[허락을 덜 받은 때] 까닭을 알려 줘야 합니다: ' + JSON.stringify(y));
  const x = google({ first: [A], broken: () => 'Invalid email: ' + A }).post({ do: 'test' }); ok(!x.ok && x.why === 'error' && !JSON.stringify(x).includes('someone'), '[안 될 때] 답에 주소가 새면 안 됩니다: ' + JSON.stringify(x));
  for (const f of [{}, { do: 'constructor' }, { do: 'code' }, { do: 'drop' }, { do: 'drop', at: 'x' }]) ok(google({ first: [A] }).post(f).ok === false, '[엉뚱한 부름] ' + JSON.stringify(f));
}
{ // 화면이 주소를 가리는 법이 스크립트와 같은가 — 다르면 코드를 바꿀 때 맞는 주소도 틀리다고 한다
  const js = require('fs').readFileSync(require('path').join(__dirname, '../site/assets/admin.js'), 'utf8'), mask = (0, eval)(/const mask = (\(a\) => \{.*?\});/.exec(js)[1]);
  for (const a of ['a@b.co', 'abc@daum.net', 'abcd@x.kr', 'abcde@naver.com', 'abcdef@naver.com', 'long.name+tag@sub.example.com']) ok(google({ first: [a] }).post({ do: 'list' }).to[0] === mask(a), '[가린 주소] 화면과 스크립트가 다르게 가립니다: ' + a.length + '자');
}
if (bad.length) console.log(bad.join('\n'));
