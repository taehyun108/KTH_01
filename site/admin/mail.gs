/* 이차전지 리포트 — 비밀번호 오류 알림 메일

   마스터 비밀번호를 잇달아 3번 틀리면, 이 글을 붙여 넣은 구글 계정의 Gmail 이 정해 둔 주소로 알려 줍니다.
   받을 주소를 더하고 빼는 일은 관리자 페이지에서 합니다. 이 글은 고치지 않아도 됩니다.

   배포하면 나오는 '웹 앱 URL'은 공개된 사이트에 적힙니다. 그래서 누가 그 주소를 부르더라도
   · 여기 정해 둔 글만 나갑니다. 밖에서 받는 것은 짧은 낱말뿐이고, 링크나 기호는 지웁니다.
   · 받을 주소는 가린 모양(ab•••@naver.com)으로만 보입니다.
   · 주소를 바꾸려면 이 계정의 Gmail 로 보낸 여섯 자리 숫자가 있어야 합니다.
   · 보내는 횟수가 정해져 있습니다. */

const FIRST = [];                 // 처음 받을 주소 — 관리자 페이지가 채워서 복사해 줍니다
const MOST = 5;                   // 받을 주소는 다섯 곳까지
const PACE = { alarm: [60, 12], test: [15, 12], ask: [15, 12] };      // [다시 보내기까지 쉬는 초, 여섯 시간에 몇 번까지]
const ADMIN = 'https://taehyun108.github.io/KTH_01/admin/#password';
const RESET = 'https://github.com/taehyun108/KTH_01/actions/workflows/admin.yml';

function doGet() {
  return ContentService.createTextOutput('알림 메일이 준비됐습니다. 배포할 때 나온 웹 앱 URL 을 관리자 페이지에 붙여 넣으세요.');
}

function doPost(e) {
  let out;
  try {
    out = answer_((e && e.parameter) || {});
  } catch (err) {               // 까닭은 글자 그대로 내보내지 않는다 — 메일 주소가 섞여 있을 수 있다
    const why = String(err && err.message);
    out = { ok: false, why: /too many|quota|limit|횟수|한도/i.test(why) ? 'quota' : /permission|authoriz|권한|승인/i.test(why) ? 'perm' : 'error' };
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

function answer_(p) {
  const to = people_();
  switch (p.do) {
    case 'list':
      return { ok: true, v: 1, from: mask_(owner_()), to: to.map(mask_) };

    case 'alarm': {
      if (!may_('alarm')) return { ok: false, why: 'soon' };
      const n = Math.min(99, Math.max(3, parseInt(p.n, 10) || 3));
      return sent_(send_(to, '마스터 비밀번호를 ' + n + '번 틀렸습니다', [
        ['무슨 일', '마스터 비밀번호를 잇달아 ' + n + '번 잘못 넣었습니다.'],
        ['언제', Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy년 M월 d일 HH:mm') + ' (한국 시각)'],
        ['어디서', word_(p.where)],
        ['어떤 기기', word_(p.device)],
        ['본인이 아니라면', '비밀번호만으로는 글이나 채널을 바꿀 수 없습니다. GitHub 로그인이 따로 필요합니다. 그래도 걱정되면 새 비밀번호로 바꾸세요. ' + ADMIN],
        ['비밀번호를 잊었다면', '이 페이지에서 Run workflow 를 누르고 칸에 reset 이라고 적어 실행하면 처음 비밀번호로 돌아갑니다. ' + RESET],
      ]));
    }

    case 'test':
      if (!may_('test')) return { ok: false, why: 'soon' };
      return sent_(send_(to, '시험 메일', [['', '이 메일이 보이면 알림이 잘 이어진 것입니다. 마스터 비밀번호를 잇달아 3번 틀리면 이 주소로 알려 드립니다.']]));

    case 'add': {
      const who = String(p.who || '').trim();
      if (who.length > 80 || !/^[^\s@<>,;:"'()\\]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(who)) return { ok: false, why: 'shape' };
      if (!may_('ask')) return { ok: false, why: 'soon' };        // 이미 있는 주소인지 여러 번 떠보지 못하게 먼저 센다
      if (to.some((a) => a.toLowerCase() === who.toLowerCase())) return { ok: false, why: 'have' };
      if (to.length >= MOST) return { ok: false, why: 'full' };
      return ask_({ add: who }, who + ' 로도 알림을 보내려면');
    }

    case 'drop': {
      const who = to[parseInt(p.at, 10)];
      if (!who || mask_(who) !== p.who) return { ok: false, why: 'gone' };
      if (to.length === 1) return { ok: false, why: 'last' };
      if (!may_('ask')) return { ok: false, why: 'soon' };
      return ask_({ drop: who }, who + ' 로 알림을 보내지 않으려면');
    }

    case 'code': {
      const box = CacheService.getScriptCache(), key = 'ask-' + String(p.id).slice(0, 40);
      const was = JSON.parse(box.get(key) || 'null');
      if (!was) return { ok: false, why: 'late' };
      if (String(p.code || '').trim() !== was.code) {
        was.left -= 1;
        if (was.left > 0) box.put(key, JSON.stringify(was), 1800); else box.remove(key);
        return { ok: false, why: was.left > 0 ? 'wrong' : 'late' };
      }
      box.remove(key);
      const rest = to.filter((a) => a !== was.job.drop && a !== was.job.add), now = was.job.add ? rest.concat(was.job.add) : rest;
      PropertiesService.getScriptProperties().setProperty('to', JSON.stringify(now.slice(0, MOST)));
      if (was.job.add) {
        try { send_([was.job.add], '알림 받을 주소로 넣었습니다', [['', '마스터 비밀번호를 잇달아 3번 틀리면 이 주소로도 알려 드립니다.'], ['그만 받으려면', '관리자 페이지에서 빼면 됩니다. ' + ADMIN]]); } catch (err) { /* 주소는 넣었다 — 메일은 [시험 메일]로 다시 볼 수 있다 */ }
      }
      return { ok: true, to: now.map(mask_) };
    }
  }
  return { ok: false, why: 'unknown' };
}

/* 웹 앱 URL 은 누구나 알 수 있으므로, 받을 주소를 바꾸는 일은 이 계정의 메일함을 볼 수 있는 사람만 하게 한다. */
function ask_(job, what) {
  const id = Utilities.getUuid(), code = String(parseInt(Utilities.getUuid().slice(0, 8), 16) % 900000 + 100000);
  CacheService.getScriptCache().put('ask-' + id, JSON.stringify({ job: job, code: code, left: 5 }), 1800);
  send_([owner_()], '확인 숫자 ' + code, [
    ['', what + ' 관리자 페이지에 이 숫자를 넣으세요. 30분 동안 쓸 수 있습니다.'],
    ['확인 숫자', code],
    ['', '내가 한 일이 아니라면 그대로 두세요. 아무것도 바뀌지 않습니다.'],
  ]);
  return { ok: true, id: id, from: mask_(owner_()) };
}

function people_() {
  const saved = PropertiesService.getScriptProperties().getProperty('to');
  return saved ? JSON.parse(saved) : FIRST.length ? FIRST : [owner_()];
}

function owner_() {
  return Session.getEffectiveUser().getEmail();
}

function mask_(addr) {
  const cut = addr.lastIndexOf('@'), who = addr.slice(0, cut);
  return who.slice(0, who.length > 3 ? 2 : 1) + '•••' + (who.length > 5 ? who.slice(-2) : '') + addr.slice(cut);
}

function word_(s) {
  return String(s || '').replace(/[^가-힣A-Za-z0-9 ·]/g, '').slice(0, 30) || '알 수 없음';
}

function may_(what) {
  const box = CacheService.getScriptCache(), rest = PACE[what][0], most = PACE[what][1], n = Number(box.get('n-' + what) || 0);
  if (n >= most || box.get('rest-' + what)) return false;
  box.put('rest-' + what, '1', rest);
  box.put('n-' + what, String(n + 1), 21600);
  return true;
}

function sent_(n) {
  return { ok: n > 0, sent: n };
}

/* 받는 사람끼리 주소가 보이지 않게 한 통씩 따로 보낸다. 한 곳이 안 돼도 나머지는 보낸다. */
function send_(to, subject, rows) {
  const text = rows.map((r) => (r[0] ? r[0] + '\n' : '') + r[1]).join('\n\n');
  const link = (s) => s.replace(/https:\/\/\S+/g, (u) => '<a href="' + u + '">' + u + '</a>');
  const html = '<div style="max-width:560px;font-size:15px;line-height:1.7">' + rows.map((r) => '<p>' + (r[0] ? '<b>' + r[0] + '</b><br>' : '') + link(r[1]) + '</p>').join('') + '</div>';
  let n = 0, last = null;
  to.forEach((a) => {
    try {
      MailApp.sendEmail({ to: a, subject: '[이차전지 리포트] ' + subject, body: text, htmlBody: html, name: '이차전지 리포트 알림' });
      n += 1;
    } catch (err) { last = err; }
  });
  if (!n && last) throw last;
  return n;
}
