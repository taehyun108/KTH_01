"""투자 거장의 경제 뉴스 토론 검사 — 근거 있는 말만, 실존 인물의 진짜 의견처럼 보이지 않게, 날마다 새로.

2026-12-23 사용자 요청('주식 말고도 매일 현재 경제 뉴스를 기반으로 투자 거장들의 생각도 정리')으로 만들었다.
"""
from __future__ import annotations

import datetime as dt


def _news(i: int, title: str, **kw) -> dict:
    return {"kind": "news", "title": title, "url": f"https://news.google.com/rss/articles/{i}", "source": "연합뉴스", "date": "2026-12-22",
            "n": 5, "text": "", **kw}


ITEMS = [_news(1, "뉴욕유가 중동 충돌 격화에 급등…WTI 3.27%↑"), _news(2, "한은 가계대출 증가세 다시 확대…수도권 집값 상승 기대 여전"),
         _news(3, "US consumer confidence slumps to 92.2 in December", source="Reuters"), _news(4, "통상본부장, 15% 관세 상한 사수 총력"),
         _news(5, "대통령, 반도체 수출 대책 발표"), _news(6, "삼성전자 새 공장 착공")]


def _v(who: str, text: str = "기름값이 올라도 값을 올려 받을 수 있는 사업인지 물을 겁니다.", stance: str = "지켜봄") -> dict:
    return {"who": who, "stance": stance, "text": text}


def _item(src=(1,), topic="에너지·원자재", title="국제유가 급등", what="중동 충돌로 뉴욕 유가가 3.27% 올랐습니다.", views=None, **kw) -> dict:
    return {"topic": topic, "title": title, "what": what, "src": list(src),
            "views": views if views is not None else [_v("buffett"), _v("dalio"), _v("soros")], **kw}


def check_news_collect() -> list[str]:
    """머리기사 순서를 지키고, 어제·오늘 것만, 겹친 제목은 한 번만, 받지 못한 곳이 있어도 이어 간다."""
    import contextlib
    import io
    import news_debate as N
    out = []
    today = dt.date(2026, 12, 23)

    def heads(lang):
        if lang == "en":
            raise OSError("막힘")
        return [_news(1, "유가 급등"), _news(2, "유가  급등!"), _news(3, "오래된 소식", date="2026-12-20"), _news(4, "환율 하락", date="2026-12-23"),
                _news(5, "주소 이상", url="javascript:alert(1)")]
    reports = [{"title": "금리 이야기", "summary": "금리 요약", "url": "a.html", "date": "2026-12-22"}, {"title": "옛 글", "url": "b.html", "date": "2026-12-01"}]
    with contextlib.redirect_stderr(io.StringIO()):
        got, stat = N.collect(today, reports, heads, lambda q, lang: [_news(9, f"{q} 소식", date="2026-12-22")])
    titles = [x["title"] for x in got]
    # 어제·오늘 것이 모자라 사흘까지 넓힌 날 — 순서는 들어온 그대로, 겹친 제목과 https 가 아닌 것은 뺀다
    if titles[:3] != ["유가 급등", "오래된 소식", "환율 하락"] or "주소 이상" in titles:
        out.append(f"  [모으기] 머리기사 순서·중복·https 를 지켜야 합니다: {titles[:4]}")
    if got[-1]["kind"] != "report" or got[-1]["url"] != "../news/a.html" or stat["reports"] != 1 or stat["fail"] != 1:
        out.append(f"  [모으기] 최근 리포트만 뒤에 붙이고, 실패한 곳을 세야 합니다: {got[-1]} {stat}")
    with contextlib.redirect_stderr(io.StringIO()):
        many, _ = N.collect(today, None, lambda lang: [_news(i, f"소식 {i}{lang}") for i in range(30)] + [_news(99, "사흘 전 소식", date="2026-12-20")], lambda q, lang: [])
    if len(many) != sum(cap for _, cap in N.FEEDS) or any(x["title"] == "사흘 전 소식" for x in many):
        out.append(f"  [모으기] 넉넉한 날에는 어제·오늘 것만, 정해 둔 수까지만 써야 합니다: {len(many)}건")
    return out


def check_news_validation() -> list[str]:
    """근거에 없는 숫자·회사, 매매 지시, 정치인 평가, 따옴표 인용은 싣지 않는다."""
    import news_debate as N
    out = []

    def views(*texts, src=(1,), companies=None, facts=""):
        """둘은 늘 통과하는 사람(버핏·달리오), 나머지는 시험할 문장."""
        who = ["soros", "marks"][:len(texts)]
        got = N.validate({"items": [_item(src, views=[_v("buffett"), _v("dalio")] + [_v(w, t) for w, t in zip(who, texts)])]}, ITEMS, facts, companies)
        return [v["text"] for it in got["items"] for v in it["views"]][2:]
    good = "소로스라면 유가가 물가 기대를 바꾸고, 바뀐 기대가 다시 유가를 밀어 올리는지 볼 겁니다."
    if views(good) != [good.replace("소로스라면 ", "")]:
        out.append(f"  [생각] 이름표와 겹치는 이름은 떼고 실어야 합니다: {views(good)}")
    for what, text in (("없는 숫자", "유가가 90달러를 넘을지 볼 겁니다."), ("매매 지시", "에너지 주식을 사십시오."), ("정치인", "트럼프의 정책이 문제라고 여길 겁니다."),
                       ("정당", "민주당 탓이라고 할 겁니다."), ("인용", "“시장은 늘 틀린다는 것을 기억하라”고 말할 겁니다."), ("너무 긺", "유가" * 90)):
        if views(text):
            out.append(f"  [생각] {what}: 실으면 안 됩니다 — {text[:30]}")
    if not views("급하게 팔아야 하는 사람이 나올 때까지 기다릴 겁니다."):
        out.append("  [생각] '팔아야 하는 사람'은 매매 지시가 아닙니다")
    if views("삼성전자 같은 회사를 떠올릴 겁니다.", companies={"삼성전자"}) or not views("삼성전자 공장의 전기료를 볼 겁니다.", src=(1, 6), companies={"삼성전자"}):
        out.append("  [생각] 회사 이름은 근거 기사에 있을 때만 쓸 수 있습니다")
    if not views("10년물 금리 5.01%와 견줄 겁니다.", facts="미 10년물 금리 5.01%"):
        out.append("  [생각] 함께 넘긴 지표의 숫자는 쓸 수 있어야 합니다")

    def titles(*its):
        return [x["title"] for x in N.validate({"items": list(its)}, ITEMS)["items"]]
    for what, it in (("근거 번호 없음", _item(src=())), ("없는 번호", _item(src=(99,))), ("기사에 없는 숫자", _item(what="유가가 5% 올랐습니다.")),
                     ("기사와 무관", _item(title="비트코인 폭락", what="가상자산 거래소가 문을 닫았습니다.")), ("분류 밖", _item(topic="연예")),
                     ("한 학파뿐", _item(views=[_v("buffett"), _v("graham")])), ("한 명뿐", _item(views=[_v("buffett")]))):
        if titles(it):
            out.append(f"  [뉴스] {what}: 실으면 안 됩니다")
    if titles(_item(), _item()) != ["국제유가 급등"]:
        out.append("  [뉴스] 같은 기사를 두 번 다루면 안 됩니다")
    if not titles(_item((3,), "경기·고용", "미국 소비자 신뢰 하락", "12월 소비자 신뢰지수가 92.2로 내려갔습니다.")):
        out.append("  [뉴스] 영어 기사만 근거여도 숫자가 맞으면 실어야 합니다")
    if not titles(_item((5,), "정책·재정", "대통령, 반도체 수출 대책 발표", "대통령이 반도체 수출 대책을 발표했습니다.")):
        out.append("  [뉴스] 무슨 일인지 적는 칸에는 기사에 나온 직함을 쓸 수 있습니다")
    three = [_item((i,), views=[_v("buffett"), _v("soros"), _v("bogle")], title=t, what=w) for i, t, w in
             ((1, "국제유가 급등", "뉴욕 유가가 올랐습니다."), (2, "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다."), (4, "관세 상한 협상", "통상본부장이 관세 상한을 지키려 합니다."))]
    if N.validate({"items": three}, ITEMS)["items"][2:]:
        out.append("  [뉴스] 한 사람이 세 번 나오면 안 됩니다")
    w = N.validate({"items": [_item()], "wrap": {"same": "모두 값부터 봅니다.", "differ": "유가는 120달러로 갈 겁니다.", "ask": "내 살림은 괜찮을까요?"}}, ITEMS)["wrap"]
    if set(w) != {"same", "ask"}:
        out.append(f"  [정리] 근거 없는 숫자가 든 정리는 빼야 합니다: {w}")
    for junk in (None, [], {"items": "x"}, {"items": [1, {"src": "a"}]}, {"items": [_item(views=["x", {"who": None}])]}):
        try:
            if N.validate(junk, ITEMS)["items"]:
                out.append(f"  [깨진 응답] {junk}")
        except Exception as exc:  # noqa: BLE001
            out.append(f"  [깨진 응답] 멈췄습니다 — {type(exc).__name__}: {junk}")
    return out


def check_news_build() -> list[str]:
    """13명이 모두 나오고, AI 를 못 쓴 날에는 오늘 만든 것 → 원칙으로 만든 기본 문장 순으로 물러난다."""
    import contextlib
    import io
    import investor_rules as R
    import news_debate as N
    out = []
    everyone = {p["id"] for p in R.INVESTORS}
    if set(N.LENS) != everyone or {w for _, _, vs in N.FALLBACK.values() for w, _, _ in vs} != everyone:
        out.append("  [원칙] 13명 모두 뉴스를 읽는 눈과 기본 문장이 있어야 합니다")
    for text in [b for _, b in N.LENS.values()] + [t for _, _, vs in N.FALLBACK.values() for _, _, t in vs]:
        if (why := N._wrong(text, 150, {"10"})):
            out.append(f"  [기본 문장] {why}: {text}")
    now = dt.datetime(2026, 12, 23, 9, 20, tzinfo=N.KST)
    sig = {"rates": {"view": "up", "text": "금리가 오를 거라는 예상이 많습니다.", "src": [{"title": "금리", "url": "https://a", "source": "뉴시스", "date": "2026-12-22"}]},
           "growth": {"view": "slowing", "text": "소비가 식고 있습니다.", "src": [{"title": "소비", "url": "https://b", "source": "YTN", "date": "2026-12-22"}]}}
    asked: list = []

    def build(answer, prev=None, macro=None, n=6):
        with contextlib.redirect_stdout(io.StringIO()):
            return N.build(now.date(), None, macro, prev, None, now, lambda *a: (ITEMS, {"news": n, "reports": 0, "fail": 0}),
                           lambda p: asked.append(p) or answer)
    two = {"items": [_item(), _item((2,), "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다.")], "wrap": {}}
    got = build(two, macro={"facts": {"y10": 5.01, "date": "2026-12-22"}})
    if got.get("mode") != "ai" or {v["who"] for it in got["items"] for v in it["views"]} != everyone or got["at"] != "2026-12-23 09:20 KST":
        out.append(f"  [AI 정리] 13명이 모두 한 번은 나와야 합니다: {got.get('mode')} {[len(i['views']) for i in got.get('items', [])]}")
    for need in ("정치인·정당 이름과 평가는 쓰지 않는다", "실제로 한 말이 아니다", "13명이 모두 한 번 이상", "미 10년물 금리 5.01% (12/22 기준)", N.LENS["simons"][0]):
        if need not in asked[0]:
            out.append(f"  [물음] '{need}' 가 빠졌습니다")
    rule = build(None, macro={"signals": sig})
    if rule.get("mode") != "rule" or {v["who"] for it in rule["items"] for v in it["views"]} != everyone:
        out.append(f"  [기본 문장] AI 를 못 쓰면 거시 요약에 원칙을 붙여야 합니다: {rule.get('mode')}")
    if build(None, prev=got, macro={"signals": sig}) != got:
        out.append("  [오늘 것 지키기] 저녁에 AI 가 막혀도 아침에 만든 정리를 지우면 안 됩니다")
    if build(None, prev=dict(got, date="2026-12-22"), macro={"signals": sig}).get("mode") != "rule" or build(None):
        out.append("  [어제 것] 어제 정리를 오늘 것처럼 두면 안 되고, 쓸 것이 없으면 비워야 합니다")
    asked.clear()
    build(two, n=3)
    if asked:
        out.append("  [기사 부족] 기사가 다섯 건도 안 되면 AI 에게 묻지 않아야 합니다")
    return out


def check_news_page() -> list[str]:
    """화면 — '버핏이라면'·'실제 인물의 의견이 아닙니다'·출처 링크, 종목 토론보다 앞. 뉴스가 없으면 예전 모습 그대로."""
    import investors as I
    import news_debate as N
    out = []
    evil = _news(7, '<img src=x onerror=alert(1)>', source="<b>x</b> - y")
    news = {"at": "2026-12-23 09:20 KST", "mode": "ai", "wrap": {"same": "값부터 봅니다."}, "items": [
        {"topic": "에너지·원자재", "title": "유가 <급등>", "what": "올랐습니다.", "split": "", "easy": "쉽게",
         "src": [evil, {"kind": "report", "title": "글", "url": "../news/2026-12-22-글.html", "date": "2026-12-22", "source": "이 사이트 리포트"},
                 {"kind": "news", "title": "나쁜 주소", "url": "javascript:alert(1)", "source": "z", "date": ""}],
         "views": [_v("buffett"), _v("soros", stance="경계"), _v("templeton", stance="기회")]}]}
    lines = [{"round": 1, "who": "host", "to": None, "text": "시작", "easy": ""}]
    page = I.render_debate(lines, "ai", news)
    for need in ("버핏이라면", "소로스라면", "템플턴이라면", "실제 인물의 의견이 아닙니다", "가상 대화 — 실제 인물의 발언이 아닙니다", 'href="#talk-news"', 'href="#talk-stock"',
                 "12월 23일 09:20 기준", "우리 리포트 12/22", "기회로 볼 사람", "조심할 사람", "생각이 모이는 점", 'class="nt-st bad"'):
        if need not in page:
            out.append(f"  [화면] '{need}' 가 없습니다")
    if "<img src=x" in page or "javascript:" in page or "<급등>" in page:
        out.append("  [화면] 기사 제목·주소를 그대로 끼워 넣으면 안 됩니다")
    if page.index('id="talk-news"') > page.index('id="talk-stock"'):
        out.append("  [화면] 경제 뉴스가 종목 토론보다 앞에 와야 합니다")
    plain = I.render_debate(lines, "ai")
    if "talk-news" in plain or "talk-nav" in plain or 'id="talk-stock"' not in plain:
        out.append("  [화면] 뉴스가 없는 날에는 뉴스 칸과 이동 단추가 없어야 합니다")
    if N._source("ABC News - Breaking News, Latest News and Videos") != "ABC News":
        out.append("  [화면] 언론사 이름 뒤의 홍보 문구를 떼야 합니다")
    return out


def check_news_refresh_only() -> list[str]:
    """아침·주말 갱신은 경제 뉴스만 바꾼다 — 종목·지표와 '생성' 시각은 그대로(전체를 다시 만들 때를 놓치지 않게)."""
    import contextlib
    import io
    import json
    import tempfile
    from pathlib import Path
    import investors as I
    import news_debate as N
    out = []
    saved = (I.OUT_JSON, I.OUT_HTML, N.build, I.render_page)
    before = {"generated_at": "2026-12-22 18:10 KST", "debate": [{"who": "host"}], "macro": {"facts": {}}, "picks": {"KR": {"buffett": [{"name": "기아차"}]}}}
    fresh = {"at": "2026-12-23 09:20 KST", "date": "2026-12-23", "mode": "ai", "items": [1]}
    seen: list = []
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            I.OUT_JSON, I.OUT_HTML = Path(tmp) / "a.json", Path(tmp) / "p" / "index.html"
            I.render_page = lambda res: "화면"
            N.build = lambda *a: seen.append(a) or fresh
            if I.refresh_news() != 0 or I.OUT_JSON.exists():
                out.append("  [뉴스만] 저장된 페이지가 없으면 아무것도 만들지 않아야 합니다")
            I.OUT_JSON.write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
            I.refresh_news()
            after = json.loads(I.OUT_JSON.read_text(encoding="utf-8"))
            if after != {**before, "news": fresh} or I.OUT_HTML.read_text(encoding="utf-8") != "화면":
                out.append(f"  [뉴스만] 뉴스 말고는 그대로 두고 페이지를 다시 그려야 합니다: {after}")
            if "기아차" not in seen[0][4]:
                out.append("  [뉴스만] 기사에 없는 회사를 거를 이름을 넘겨야 합니다")
            I.OUT_HTML.unlink()
            I.refresh_news()
            if I.OUT_HTML.exists():
                out.append("  [뉴스만] 바뀐 것이 없으면 다시 쓰지 않아야 합니다")
    finally:
        I.OUT_JSON, I.OUT_HTML, N.build, I.render_page = saved
    return out


def check_news_schedule() -> list[str]:
    """경제 뉴스는 주말까지 매일 — 아침 6시 뒤 첫 깨움에서 한 번. AI 가 막힌 날은 다음 깨움에서 다시."""
    from pathlib import Path
    import investors_due as D
    out = []
    K = D.KST
    sat = dt.datetime(2026, 12, 26, 9, 30, tzinfo=K)         # 토요일 아침
    fri = {"at": "2026-12-25 18:20 KST", "mode": "ai"}
    for what, now, news, want in (("토요일 아침", sat, fri, True), ("새벽", sat.replace(hour=5), fri, False), ("오늘 이미 만듦", sat, {"at": "2026-12-26 06:40 KST", "mode": "ai"}, False),
                                  ("오늘 기본 문장뿐", sat, {"at": "2026-12-26 06:40 KST", "mode": "rule"}, True), ("처음", sat, {}, True)):
        if D.news_due(now, news) != want:
            out.append(f"  [{what}] {'만들어야' if want else '건너뛰어야'} 합니다")
    wf = (Path(__file__).resolve().parent.parent / ".github/workflows/investors.yml").read_text(encoding="utf-8")
    for need in ("scripts/investors.py --news", "news_only:", "steps.again.outputs.mode", 'echo "mode=full"', "workflow_run:"):
        if need not in wf:
            out.append(f"  [워크플로] {need} 가 없습니다")
    return out
