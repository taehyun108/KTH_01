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
         _news(5, "대통령, 반도체 수출 대책 발표"), _news(6, "유가 급등에 삼성전자 공장 전기료 걱정"),
         _news(7, "유가 급등에 한전 요금 인상…한국 경제 부담")]


def _v(who: str, text: str = "기름값이 올라도 값을 올려 받을 수 있는 사업인지 물을 겁니다.", stance: str = "지켜봄") -> dict:
    return {"who": who, "stance": stance, "text": text}


def _item(src=(1,), topic="에너지·원자재", title="국제유가 급등", what="중동 충돌로 뉴욕 유가가 3.27% 올랐습니다.", views=None, **kw) -> dict:
    return {"topic": topic, "title": title, "what": what, "src": list(src),
            "views": views if views is not None else [_v("buffett"), _v("dalio"), _v("soros")], **kw}


def _raw(title: str, at: str = "2026-12-23 08:00", source: str = "연합뉴스", lang: str = "ko", n: int = 1, text: str = "", url: str = "") -> dict:
    return {"title": title, "url": url or f"https://x/{title}{source}", "source": source, "at": at, "lang": lang, "n": n, "text": text}


def check_news_collect() -> list[str]:
    """몇 곳이 막혀도 이어 가고, 같은 일은 한 번만, 여러 매체가 다룬 것부터, 어제·오늘 것만 쓴다."""
    import contextlib
    import io
    import news_debate as N
    out = []
    today = dt.date(2026, 12, 23)
    long = "국제유가가 중동 충돌 소식에 하루 만에 3.27% 올라 배럴당 81달러를 넘었다고 밝혔다. 물가 걱정도 커졌다."
    feeds = {
        "연합뉴스": [_raw("뉴욕유가 중동 충돌에 급등…WTI 3.27%↑"), _raw("반도체 회사 새 그래픽카드 출시"), _raw("어느 회사의 소식"), _raw("환율 하락 마감", "2026-12-23 23:59", url="javascript:alert(1)"),
                 _raw("국고채 금리 상승", "2026-12-22 09:00"), _raw("한 달 전 물가 소식", "2026-11-23 09:00")],
        "매일경제": [_raw("뉴욕유가 급등…중동 충돌에 WTI 3.27% 올라", "2026-12-22 07:00", "매일경제", text=long)],
        "BBC": [_raw("Oil price jumps", "2026-12-22 23:00", "BBC", "en")]}

    def fetch(src):
        if src[0] == "":
            raise OSError("HTTP 429")
        return feeds.get(src[0], [])
    reports = [{"title": "금리 이야기", "summary": "금리 요약", "url": "a.html", "date": "2026-12-22"}, {"title": "옛 글", "url": "b.html", "date": "2026-12-01"}]
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        got, stat = N.collect(today, reports, fetch)
    first = got[0]
    if (first["source"], first["n"], first["text"], first["date"]) != ("매일경제", 2, long, "2026-12-22"):
        out.append(f"  [묶기] 같은 일은 하나로 묶고, 요약문이 있는 기사를 그 기사의 주소와 함께 앞에 둬야 합니다: {first}")
    titles = [x["title"] for x in got]
    if titles[1:] != ["국고채 금리 상승", "Oil price jumps", "금리 이야기"]:
        out.append(f"  [고르기] 홍보·주제 모를 소식·오래된 것·https 가 아닌 것은 빼고, 최근 리포트를 뒤에 붙여야 합니다: {titles}")
    if stat != {"news": 3, "reports": 1, "fail": 2} or err.getvalue().count("구글 뉴스") != 2 or "429" not in err.getvalue():
        out.append(f"  [막힌 곳] 막힌 곳을 세고 까닭을 남겨야 합니다: {stat} {err.getvalue()[:80]}")
    lots = [_raw(f"금리 {k}번째 이야기 {k * 7919}", f"2026-12-23 0{k % 9}:00") for k in range(30)]
    if len(N.pick(lots, 28)) != 5:
        out.append(f"  [고르기] 한 주제가 목록을 다 차지하면 안 됩니다: {len(N.pick(lots, 28))}건")
    if len(N.same_story([_raw("한은 기준금리 동결 결정"), _raw("한은 기준금리 동결에 환율 하락"), _raw("한은 노조 총파업 투표")])) != 2 \
            or len(N.same_story([_raw("정부 내년 예산 발표 뒤 반도체 공장 투자 확대 방침"), _raw("정부 내년 예산 줄여 지방 도로 철도 사업 중단 검토")])) != 2:
        out.append("  [묶기] 낱말 셋 이상, 짧은 제목의 절반 넘게 겹칠 때만 같은 일로 봐야 합니다")
    return out


def check_news_feed_parse() -> list[str]:
    """피드 읽기 — 한국 시각으로 바꾸고, 기자 이름·잘린 낱말·방문 꼬리표를 뗀다. 날짜 없는 기사는 뺀다."""
    import news_debate as N
    out = []
    for raw, want in (("(서울=연합뉴스) 홍길동 기자 = 금리가 0.75%p 오르면 집값이 11.3% 내린다.", "금리가 0.75%p 오르면 집값이 11.3% 내린다."),
                      ("벌금은 5만원부터 크게는 50...", "벌금은 5만원부터 크게는"), ("&#9650; 단지 전경은행이 금리를 0.75%포인트 올리면 …", "단지 전경은행이 금리를 0.75%포인트"),
                      ("<p>미래기금&amp;apos;이 커진다</p>", "미래기금'이 커진다")):
        if N._summary(raw) != want:
            out.append(f"  [요약문] {raw[:30]} → {N._summary(raw)!r}")
    for raw, want in (("https://a.kr/v?id=3&utm_source=rss&utm_medium=rss", "https://a.kr/v?id=3"), ("https://b.uk/x?at_medium=RSS&at_campaign=rss", "https://b.uk/x"),
                      ("https://s.kr/e.do?news_id=N1&plink=RSSLINK&cooper=RSS", "https://s.kr/e.do?news_id=N1")):
        if N._plain_url(raw) != want:
            out.append(f"  [주소] {raw} → {N._plain_url(raw)}")
    item = "<item><title>{}</title><link>https://a.kr/1</link>{}<description>{}</description>{}</item>"
    rss = "<?xml version='1.0' encoding='UTF-8'?><rss version='2.0'><channel><title>t</title>{}</channel></rss>".format
    press = rss(item.format("환율 하락", "<pubDate>Tue, 22 Dec 2026 23:30:00 GMT</pubDate>", "환율이 내렸다.", "") + item.format("날짜 없는 소식", "", "x", ""))
    google = rss(item.format("유가 급등 - 연합뉴스", "<pubDate>Wed, 23 Dec 2026 01:00:00 GMT</pubDate>", "&lt;ol&gt;&lt;li&gt;a&lt;/li&gt;&lt;li&gt;b&lt;/li&gt;&lt;/ol&gt;",
                             "<source url='https://y'>연합뉴스</source>"))
    got = N._parse(press.encode(), "SBS", "ko")
    if [(x["title"], x["at"], x["source"], x["text"], x["n"]) for x in got] != [("환율 하락", "2026-12-23 08:30", "SBS", "환율이 내렸다.", 1)]:
        out.append(f"  [언론사 피드] 한국 시각·요약문을 담고 날짜 없는 것은 빼야 합니다: {got}")
    got = N._parse(google.encode(), "", "ko")
    if [(x["title"], x["at"], x["source"], x["text"], x["n"]) for x in got] != [("유가 급등", "2026-12-23 10:00", "연합뉴스", "", 2)]:
        out.append(f"  [구글 뉴스] 제목에서 매체 이름을 떼고 묶인 기사 수를 세야 합니다: {got}")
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
    for head in ("소로스라면 ", "이라면 ", "라면, "):
        if views(good.replace("소로스라면 ", head)) != [good.replace("소로스라면 ", "")]:
            out.append(f"  [생각] 이름표와 겹치는 말머리는 떼고 실어야 합니다: {views(good.replace('소로스라면 ', head))}")
    for what, text in (("없는 숫자", "유가가 90달러를 넘을지 볼 겁니다."), ("매매 지시", "에너지 주식을 사십시오."), ("정치인", "트럼프의 정책이 문제라고 여길 겁니다."),
                       ("정당", "민주당 탓이라고 할 겁니다."), ("인용", "“시장은 늘 틀린다는 것을 기억하라”고 말할 겁니다."), ("너무 긺", "유가" * 90)):
        if views(text):
            out.append(f"  [생각] {what}: 실으면 안 됩니다 — {text[:30]}")
    if not views("급하게 팔아야 하는 사람이 나올 때까지 기다릴 겁니다."):
        out.append("  [생각] '팔아야 하는 사람'은 매매 지시가 아닙니다")
    firms = {"삼성전자", "한국전력", "한국가스공사"}
    if views("삼성전자 같은 회사를 떠올릴 겁니다.", companies=firms) or not views("삼성전자 공장의 전기료를 볼 겁니다.", src=(1, 6), companies=firms):
        out.append("  [생각] 회사 이름은 근거 기사에 있을 때만 쓸 수 있습니다")
    if not views("한국전력이 버틸 수 있을지 볼 겁니다.", src=(1, 7), companies=firms) or views("한국가스공사가 버틸 수 있을지 볼 겁니다.", src=(1, 7), companies=firms):
        out.append("  [생각] 기사가 줄여 쓴 이름(한전)은 같은 회사로, '한국'만 겹치는 회사는 다른 회사로 봐야 합니다")
    if not views("10년물 금리 5.01%와 견줄 겁니다.", facts="미 10년물 금리 5.01%"):
        out.append("  [생각] 함께 넘긴 지표의 숫자는 쓸 수 있어야 합니다")

    def titles(*its):
        return [x["title"] for x in N.validate({"items": list(its)}, ITEMS)["items"]]
    for what, it in (("근거 번호 없음", _item(src=())), ("없는 번호", _item(src=(99,))), ("기사에 없는 숫자", _item(what="유가가 5% 올랐습니다.")),
                     ("기사와 무관", _item(title="비트코인 폭락", what="가상자산 거래소가 문을 닫았습니다.")), ("한 낱말만 겹침", _item(title="비트코인 급등", what="가상자산 거래소가 문을 닫았습니다.")), ("분류 밖", _item(topic="연예")),
                     ("한 학파뿐", _item(views=[_v("buffett"), _v("graham")])), ("한 명뿐", _item(views=[_v("buffett")]))):
        if titles(it):
            out.append(f"  [뉴스] {what}: 실으면 안 됩니다")
    if titles(_item(), _item()) != ["국제유가 급등"]:
        out.append("  [뉴스] 같은 기사를 두 번 다루면 안 됩니다")
    if N.validate({"items": [_item(what="중동 충돌로 유가가 급등해 삼성전자가 공장을 멈췄습니다.")]}, ITEMS, "", {"삼성전자"})["items"]:
        out.append("  [뉴스] 기사에 없는 회사의 일을 사실처럼 적으면 안 됩니다")
    for order in ((1, 2, 3), (2, 1, 3)):
        side = [x["title"] for it in N.validate({"items": [_item(order)]}, ITEMS)["items"] for x in it["src"]]
        if side != [ITEMS[0]["title"], ITEMS[2]["title"]]:
            out.append(f"  [근거] 그 뉴스와 겹치는 말이 없는 한국어 기사는 근거에서 빼야 합니다: {side}")
    plain = N.validate({"items": [_item(what="중동 충돌로 유가가 3.27% 급등했다. 물가 걱정이 커진다.", views=[_v("buffett", "값을 올려 받을 수 있는지 본다."), _v("dalio"), _v("soros")])]}, ITEMS)["items"][0]
    if plain["what"] != "중동 충돌로 유가가 3.27% 급등했습니다. 물가 걱정이 커집니다." or plain["views"][0]["text"] != "값을 올려 받을 수 있는지 봅니다.":
        out.append(f"  [말투] 섞어 쓴 반말체를 합니다체로 맞춰야 합니다: {plain['what']} / {plain['views'][0]['text']}")
    two = N.validate({"items": [_item((1, 4), what="중동 충돌로 유가가 3.27% 급등했고 통상본부장은 15% 관세 상한을 지키려 합니다.")]}, ITEMS)
    if two["items"] or "따로 일어난 일" not in two["dropped"][0]:
        out.append(f"  [근거] 제목끼리 겹치는 말이 없는 두 기사를 한 뉴스로 묶으면 안 됩니다: {two['dropped']}")
    kept = N.validate({"items": [_item()]}, [_news(1, ITEMS[0]["title"], text="기사 요약문")])["items"][0]["src"][0]
    if set(kept) != {"kind", "title", "url", "source", "date"}:
        out.append(f"  [근거] 남기는 자료에는 기사 요약문 없이 제목·주소만 있어야 합니다: {sorted(kept)}")
    if not titles(_item((3,), "경기·고용", "미국 소비자 신뢰 하락", "12월 소비자 신뢰지수가 92.2로 내려갔습니다.")):
        out.append("  [뉴스] 영어 기사만 근거여도 숫자가 맞으면 실어야 합니다")
    if not titles(_item((5,), "정책·재정", "대통령, 반도체 수출 대책 발표", "대통령이 반도체 수출 대책을 발표했습니다.")):
        out.append("  [뉴스] 무슨 일인지 적는 칸에는 기사에 나온 직함을 쓸 수 있습니다")
    three = [_item((i,), views=[_v("buffett"), _v("soros"), _v("bogle")], title=t, what=w) for i, t, w in
             ((1, "국제유가 급등", "뉴욕 유가가 올랐습니다."), (2, "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다."), (4, "관세 상한 협상", "통상본부장이 관세 상한을 지키려 합니다."))]
    if N.validate({"items": three}, ITEMS)["items"][2:]:
        out.append("  [뉴스] 한 사람이 세 번 나오면 안 됩니다")
    w = N.validate({"items": [_item()], "wrap": {"same": "모두 값부터 봅니다.", "differ": "유가는 120달러로 갈 겁니다.", "ask": "내 살림은 괜찮을까요?"}}, ITEMS)["wrap"]
    if set(w) != {"same", "ask"} or N.validate({"items": [_item()], "wrap": {"ask": "내 살림을 점검해야 합니다."}}, ITEMS)["wrap"]:
        out.append(f"  [정리] 근거 없는 숫자가 든 정리와 질문이 아닌 '물어볼 것'은 빼야 합니다: {w}")
    for junk in (None, [], {"items": "x"}, {"items": [1, {"src": "a"}]}, {"items": [_item(views=["x", {"who": None}])]}):
        try:
            if N.validate(junk, ITEMS)["items"]:
                out.append(f"  [깨진 응답] {junk}")
        except Exception as exc:  # noqa: BLE001
            out.append(f"  [깨진 응답] 멈췄습니다 — {type(exc).__name__}: {junk}")
    return out


def check_news_numbers() -> list[str]:
    """숫자는 적는 법이 아니라 값으로 견준다 — '6천690억'='6,690억', '7조 2142억'→'7조 2천억'은 되고 '7조 3천억'은 안 된다."""
    import news_debate as N
    out = []
    for a, b in (("6천690억달러", "6,690억 달러"), ("24만3천명", "24만 3000명"), ("4조6천943억", "4조 6943억"), ("1.5조", "1조 5천억"), ("$8.7bn", "87억"), ("0.750%", "0.75%p"), ("1천747만", "1747만")):
        if N._nums(a) != N._nums(b) or len(N._nums(a)) != 1:
            out.append(f"  [같은 값] {a} {N._nums(a)} ≠ {b} {N._nums(b)}")
    for text, want in (("2027년 1월 5일", {"2027", "1", "5"}), ("5만∼500만원", {"50000", "5000000"}), ("3년 만기, 2 조건, 7년 만에", {"3", "2", "7"}), ("5만 1천명, 3만명", {"51000", "30000"})):
        if N._nums(text) != want:
            out.append(f"  [읽기] {text} → {N._nums(text)}")
    if not N._wrong("1분기 실적을 볼 겁니다.", 99, {"1"}) or N._wrong("3분기 실적을 볼 겁니다.", 99, N._evidence([{"title": "Profit rose in Q3", "text": ""}])[1]):
        out.append("  [분기] '1분기'는 기사에 있을 때만 쓸 수 있고, 영어 기사의 Q3 는 3분기로 읽어야 합니다")
    seen = N._nums("체납액 7조2142억원, 1만1640명, 1만2500원, 2027년")
    for text, ok in (("7조 2천억 원", True), ("1만 1600여 명", True), ("7조 3천억 원", False), ("12,400원", False), ("2026년", False), ("70조 원", False), ("7조 원", False)):
        if bool(N._wrong(text, 99, seen, True)) == ok:
            out.append(f"  [줄여 적기] {text}: {'써도 되는 숫자입니다' if ok else '기사와 다른 숫자입니다'}")
    return out


def check_news_build() -> list[str]:
    """13명이 모두 나오고, AI 를 못 쓴 날에는 오늘 만든 것 → 원칙으로 만든 기본 문장 순으로 물러난다."""
    import collections
    import contextlib
    import io
    import investor_rules as R
    import news_debate as N
    out = []
    everyone = {p["id"] for p in R.INVESTORS}
    spots = N.fill_masters([dict(_item(), topic=t, views=[_v(w) for w in who.split()]) for t, who in (
        ("정책·재정", "buffett graham"), ("AI·반도체", "munger lynch dalio"), ("환율·금융", "soros druckenmiller simons bogle klarman"))])
    # 피셔는 어울리는 AI·반도체에, 막스는 환율·금융이 다 차서 다음으로 어울리는 AI·반도체에, 템플턴은 어울리는 주제가 없어 사람이 적은 곳에
    if [{v["who"] for v in x["views"] if v.get("basic")} for x in spots] != [{"templeton"}, {"fisher", "marks"}, set()] or set(N.FIT) != everyone or not {t for f in N.FIT.values() for t in f} <= set(N.TOPICS):
        out.append(f"  [빈자리] 기본 문장은 어울리는 주제에 붙이되 한 뉴스에 몰리지 않아야 합니다: {[len(x['views']) for x in spots]}")
    if set(N.LENS) != everyone or {w for _, _, vs in N.FALLBACK.values() for w, _, _ in vs} != everyone:
        out.append("  [원칙] 13명 모두 뉴스를 읽는 눈과 기본 문장이 있어야 합니다")
    for text in [b for _, b in N.LENS.values()] + [t for _, _, vs in N.FALLBACK.values() for _, _, t in vs]:
        if (why := N._wrong(text, 150, {"10"})):
            out.append(f"  [기본 문장] {why}: {text}")
    now = dt.datetime(2026, 12, 23, 9, 20, tzinfo=N.KST)
    sig = {"rates": {"view": "up", "text": "금리가 오를 거라는 예상이 많습니다.", "src": [{"title": "금리", "url": "https://a", "source": "뉴시스", "date": "2026-12-22"}]},
           "growth": {"view": "slowing", "text": "소비가 식고 있습니다.", "src": [{"title": "소비", "url": "https://b", "source": "YTN", "date": "2026-12-22"}]}}
    asked: list = []            # 글을 써 달라고 물은 것
    checked: list = []          # 기사와 맞대어 달라고 물은 것

    def build(answer, prev=None, macro=None, n=6, marks=()):
        """answer: 답 하나(늘 같은 답) 또는 차례대로 줄 답 목록. marks: 대조 답을 차례대로(없으면 모두 맞음)."""
        left, verdicts = (list(answer) if isinstance(answer, list) else None), list(marks)

        def ask(p):
            if p.startswith("너는 기사 대조"):
                checked.append(p)
                return verdicts.pop(0) if verdicts else {"items": []}
            asked.append(p)
            return left.pop(0) if left is not None else answer
        with contextlib.redirect_stdout(io.StringIO()):
            return N.build(now.date(), None, macro, prev, None, now, lambda *a: (ITEMS, {"news": n, "reports": 0, "fail": 0}), ask)
    two = {"items": [_item(), _item((2,), "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다.")], "wrap": {}}
    got = build(two, macro={"facts": {"y10": 5.01, "date": "2026-12-22"}})
    if "확인된 값이라 거장의 문장에 나와도 된다: 미 10년물 금리 5.01%" not in checked[0]:
        out.append("  [대조] 글을 쓸 때 준 지표를 대조할 때도 알려 줘야 합니다 — 기준금리를 말한 문장이 '근거에 없다'고 빠졌습니다(12-23)")
    if got.get("mode") != "ai" or {v["who"] for it in got["items"] for v in it["views"]} != everyone or got["at"] != "2026-12-23 09:20 KST":
        out.append(f"  [AI 정리] 13명이 모두 한 번은 나와야 합니다: {got.get('mode')} {[len(i['views']) for i in got.get('items', [])]}")
    for need in ("정치인·정당 이름과 평가는 쓰지 않는다", "실제로 한 말이 아니다", "13명이 모두 한 번 이상", "한 가지 일만", "미 10년물 금리 5.01% (12/22 기준)", N.LENS["simons"][0]):
        if need not in asked[0]:
            out.append(f"  [물음] '{need}' 가 빠졌습니다")
    full = {"items": [dict(_item((i,), t, n, w), views=[_v(p["id"]) for p in R.INVESTORS[k::4]]) for k, (i, t, n, w) in enumerate((
        (1, "에너지·원자재", "국제유가 급등", "중동 충돌로 뉴욕유가가 급등했습니다."), (2, "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다."),
        (3, "경기·고용", "미국 소비 심리 하락", "소비자 신뢰지수가 92.2로 내려갔습니다."), (4, "통상·관세", "관세 상한 협상", "통상본부장이 관세 상한을 지키려 합니다.")))]}
    if len(asked) != 2 or len(checked) != 1 or "뉴스 2개만 더" not in asked[1] or "이미 씀: 국제유가 급등" not in asked[1] or "graham" not in asked[1].split("아직 나오지 않은 거장")[-1]:
        out.append(f"  [더 묻기] 뉴스가 모자라면 이미 쓴 것과 아직 안 나온 거장을 알려 주고 모자란 것만 한 번 더 물어야 합니다: {len(asked)}번 · 대조 {len(checked)}번")
    for answers, want in (([two, full], 4), ([full, two], 4), ([two, None], 2)):
        asked.clear()
        res = build(answers)
        if len(res["items"]) != want or len(asked) != (1 if answers[0] is full else 2):
            out.append(f"  [더 묻기] 쓴 것에 모자란 것을 보태고, 다 찼으면 더 묻지 않아야 합니다: 뉴스 {len(res['items'])}개 · {len(asked)}번")
        if len({x["src"][0]["url"] for x in res["items"]}) != want or max(collections.Counter(v["who"] for x in res["items"] for v in x["views"]).values()) > 2:
            out.append("  [더 묻기] 보탠 뉴스가 이미 쓴 기사를 되풀이하거나 한 사람이 세 번 나오면 안 됩니다")
    # 기사와 맞대어 보기 — 틀렸다는 뉴스는 빼고, 까닭을 적어 다시 묻고, 다시 쓴 것도 맞대어 본다
    asked.clear()
    checked.clear()
    wrong = {"items": [{"n": 1, "ok": False, "why": "일본이 앞섰는데 한국이 앞섰다고 적음"}, {"n": 2, "ok": True, "bad": ["buffett"]}]}
    res = build([full, full], marks=[wrong])
    if len(asked) != 2 or "일본이 앞섰는데" not in asked[1] or len(checked) != 2 or len(res["items"]) != 4:
        out.append(f"  [대조] 기사와 어긋난 뉴스는 까닭을 적어 다시 쓰게 해야 합니다: 물음 {len(asked)}번 · 대조 {len(checked)}번 · 뉴스 {len(res['items'])}개")
    # 2026-12-24 아침: '당장 공격 계획은 없다'는 기사를 '공격 연기'·'철회'·'유예'로 옮겨 적었다
    if any("'당장 계획 없다'를" not in p for p in (asked[0], checked[0])):
        out.append("  [말의 세기] 근거보다 세게 말하지 말라는 지시가 글쓰기와 대조에 모두 있어야 합니다")
    if ITEMS[0]["title"] not in checked[0] or "중동 충돌로 뉴욕유가가 급등했습니다." not in checked[0]:
        out.append("  [대조] 정리한 글과 근거 기사를 나란히 보여 줘야 합니다")
    res = build([full, None], marks=[wrong])
    if [x["title"] for x in res["items"]] != ["가계대출 다시 증가", "미국 소비 심리 하락", "관세 상한 협상"] or "buffett" in [v["who"] for v in res["items"][0]["views"] if not v.get("basic")]:
        out.append(f"  [대조] 다시 쓰지 못한 날에도 틀린 뉴스와 문장은 싣지 않아야 합니다: {[x['title'] for x in res['items']]}")
    if len(build(full, marks=[{"items": [1, {"n": "a"}, {"n": 9, "ok": False}, {"n": 1, "ok": "false", "bad": "x"}]}])["items"]) != 4:
        out.append("  [대조] 대조 답에 엉뚱한 줄이 섞여도 멀쩡한 글은 그대로 둬야 합니다")
    # 2026-12-23 저녁: 구글이 붐벼 대조를 두 번 다 못 했는데 그대로 실어, 입찰을 여는 한수원이 '수주전에 돌입했다'고 나갔다
    for junk in (None, [], {"items": "x"}):
        if build(full, marks=[junk, junk], macro={"signals": sig}).get("mode") != "rule" or build(full, prev=got, marks=[junk, junk]) != got:
            out.append(f"  [대조] 기사와 맞대어 보지 못한 글은 싣지 말고, 오늘 만든 글이 있으면 그것을 둬야 합니다: {junk}")
    easy = "기름값이 오르면 배달비도 따라 오르는 것과 같습니다."
    res = build({"items": [dict(x, easy=easy) for x in full["items"]]}, marks=[{"items": [{"n": 1, "ok": True, "bad": ["easy"]}]}])["items"]
    if [x["easy"] for x in res] != ["", easy, easy, easy] or f"easy: {easy}" not in checked[-1]:
        out.append(f"  [대조] 뉴스와 다른 '쉽게 말하면'은 그 줄만 빼야 합니다: {[x['easy'] for x in res]}")
    rule = build(None, macro={"signals": sig})
    if rule.get("mode") != "rule" or {v["who"] for it in rule["items"] for v in it["views"]} != everyone:
        out.append(f"  [기본 문장] AI 를 못 쓰면 거시 요약에 원칙을 붙여야 합니다: {rule.get('mode')}")
    if build(None, prev=got, macro={"signals": sig}) != got:
        out.append("  [오늘 것 지키기] 저녁에 AI 가 막혀도 아침에 만든 정리를 지우면 안 됩니다")
    best, lite = build(full), dict(full, by="gemini-3.5-flash-lite")
    for what, new, prev, keep in (("평소 모델이 쓴 저녁 글", lite, best, True), ("덜 채운 저녁 글", [two, None], best, True), ("꼼꼼한 모델이 다시 쓴 글", dict(full, by=N.MODELS[0]), best, False),
                                  ("아침도 평소 모델", lite, build(lite), False), ("어제 글뿐", lite, dict(best, date="2026-12-22"), False), ("오늘은 기본 문장뿐", lite, dict(rule, date=best["date"]), False)):
        mark = dict(prev, at="앞선 글")
        if (build(new, prev=mark) == mark) != keep:
            out.append(f"  [오늘 것 지키기] {what}: {'앞선 글을 그대로 둬야' if keep else '새 글로 바꿔야'} 합니다")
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
    dive = {"date": "2026-12-23", "m": "KR", "t": "A", "code": "1", "name": "가", "by": "ai", "title": "쟁점", "lead": "이야기", "stances": [], "table": [],
            "rounds": [{"q": "물음", "lines": [{"who": "buffett", "to": None, "text": "말"}]}]}
    page = I.render_debate({"news": news, "dive": dive})
    for need in ("버핏이라면", "소로스라면", "템플턴이라면", "실제 인물의 의견이 아닙니다", "가상 대화 — 실제 인물의 발언이 아닙니다", 'href="#talk-news"', 'href="#talk-stock"',
                 "12월 23일 09:20 기준", "우리 리포트 12/22", "기회로 볼 사람", "조심할 사람", "생각이 모이는 점", 'class="nt-st bad"'):
        if need not in page:
            out.append(f"  [화면] '{need}' 가 없습니다")
    if "<img src=x" in page or "javascript:" in page or "<급등>" in page:
        out.append("  [화면] 기사 제목·주소를 그대로 끼워 넣으면 안 됩니다")
    if page.index('id="talk-news"') > page.index('id="talk-stock"'):
        out.append("  [화면] 경제 뉴스가 종목 토론보다 앞에 와야 합니다")
    plain = I.render_debate({"dive": dive})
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


def check_refresh_ends_in_time() -> list[str]:
    """과부하가 이어져도 작업 제한에 걸리기 전에 묻기를 멈춘다 — 페이지는 맨 끝에 저장하므로, 걸리면 받아 둔 지표까지 사라진다(2026-12-23)."""
    import inspect
    import os
    import re
    import types
    from pathlib import Path
    import generate_report as G
    import investors as I
    out, now, asked = [], [1000.0], []

    def busy(**_k):
        asked.append(now[0])
        raise RuntimeError("503 UNAVAILABLE. The model is overloaded.")
    client = types.SimpleNamespace(models=types.SimpleNamespace(generate_content=busy))
    kinds = types.SimpleNamespace(GenerateContentConfig=lambda **_k: None)
    clock = types.SimpleNamespace(time=lambda: now[0], monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    saved, env = {k: getattr(G, k) for k in ("time", "note_request", "TEXT_BACKEND", "_last_call_at")}, os.environ.get("TEXT_UNTIL")
    try:
        G.time, G.note_request, G.TEXT_BACKEND = clock, (lambda _m: None), "gemini"
        for what, until, most, why in (("정한 시각 없음", None, 6, "503"), ("20초 남음", 1020.0, 3, "시간이 다"), ("이미 지남", 999.0, 0, "시간이 다")):
            now[0], G._last_call_at = 1000.0, 0.0
            asked.clear()
            os.environ.pop("TEXT_UNTIL", None)
            if until:
                os.environ["TEXT_UNTIL"] = str(until)
            try:
                G._generate(client, "m", kinds, "물음")
                got = "답을 받음"
            except Exception as exc:  # noqa: BLE001
                got = str(exc)
            if why not in got or len(asked) > most or (until is None and len(asked) != most) or (until and now[0] > max(until, 1000.0)):
                out.append(f"  [{what}] {len(asked)}번 묻고 {now[0] - 1000:.0f}초 뒤 끝남 — {got[:60]}")
    finally:
        for k, v in saved.items():
            setattr(G, k, v)
        os.environ.pop("TEXT_UNTIL", None)
        if env is not None:
            os.environ["TEXT_UNTIL"] = env
    if "TEXT_UNTIL" not in inspect.getsource(I.main):
        out.append("  [투자 거장] main 이 묻기를 멈출 시각을 정하지 않습니다")
    wf = (Path(__file__).resolve().parent.parent / ".github/workflows/investors.yml").read_text(encoding="utf-8")
    limit = int(re.search(r"\n  build:[\s\S]*?timeout-minutes: (\d+)", wf)[1])
    if limit < I.TEXT_MIN + G.REQUEST_TIMEOUT_SEC / 60 + 10:      # 마지막 물음의 응답 대기 + 저장·커밋
        out.append(f"  [작업 제한] {limit}분 — 묻기를 멈추는 {I.TEXT_MIN}분 뒤에 저장할 시간이 모자랍니다")
    return out


def check_slow_model_is_swapped() -> list[str]:
    """꼼꼼한 모델이 붐벼 답이 끝없이 늦으면, 정해 둔 만큼만 기다리고 평소 모델에게 묻는다(2026-12-23 저녁: 5분씩 세 번 기다리고 세 번 다 못 받음)."""
    import types
    import generate_report as G
    import news_debate as N
    out, asked = [], []

    def talk(slow, error):
        def reply(model, contents, config):
            asked.append((model, (config or {}).get("wait")))
            if model in slow:
                raise error
            return types.SimpleNamespace(text='{"items": []}', usage_metadata=None)
        return types.SimpleNamespace(models=types.SimpleNamespace(generate_content=reply))
    kinds = types.SimpleNamespace(HttpOptions=lambda timeout: timeout, GenerateContentConfig=lambda **k: {"wait": k.get("http_options")})
    names = ("_pace", "note_request", "note_usage", "TEXT_BACKEND", "_MODEL_BLOCKED", "_MODEL_SPENT", "ANSWERED_BY", "_spend_model", "time")
    saved, (a, a2), (b, c) = {k: getattr(G, k) for k in names}, N.MODELS, G.LITE_MODELS[:2]

    class ReadTimeout(Exception):
        """httpx 의 대기 한도 — 글귀가 비어 오기도 한다."""
    try:
        G._pace, G.note_request, G.note_usage, G.TEXT_BACKEND, G._MODEL_BLOCKED, G._MODEL_SPENT = (lambda: None), (lambda _m: None), (lambda _r: None), "gemini", set(), set()
        late = RuntimeError("504 DEADLINE_EXCEEDED. Deadline expired before operation could complete.")
        for what, slow, error, patience, want, by in (("한산할 때", (), late, 100, [a], a), ("504", (a,), late, 100, [a, b], b), ("대기 한도", (a,), ReadTimeout(""), 100, [a, b], b),
                                                      ("평소 모델도 늦음", (a, b), late, 100, [a, b, c], c), ("모두 늦음", (a, b, c), late, 100, [a, b, c], ""), ("기다림을 안 정함", (a,), late, 0, [a], "")):
            asked.clear()
            try:
                G._generate(talk(slow, error), a, kinds, "물음", patience=patience)
            except Exception:  # noqa: BLE001 — 끝내 못 받으면 부른 쪽이 처리한다
                pass
            if [m for m, _ in asked] != want or G.ANSWERED_BY != by or {w for _, w in asked} != {patience * 1000 or None}:
                out.append(f"  [{what}] {asked} · 답한 모델 {G.ANSWERED_BY or '없음'} (기대 {want} · {by or '없음'})")
        # 꼼꼼한 모델이 하나 막히면 평소 모델로 내려가기 전에 다른 꼼꼼한 모델부터(12-23 저녁: 하루 20회가 끝나자 곧장 평소 모델로 갔다)
        G._spend_model = lambda m, _why: G._MODEL_SPENT.add(m) or G._other_lite(m)
        G.time = types.SimpleNamespace(time=lambda: 0.0, monotonic=lambda: 0.0, sleep=lambda _s: None)
        full, busy = RuntimeError("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier"), RuntimeError("503 UNAVAILABLE")
        for what, slow, error, want, by in (("하루 한도 끝", (a,), full, [a, a2], a2), ("둘 다 한도 끝", (a, a2), full, [a, a2, b], b), ("늦음", (a,), late, [a, a2], a2), ("둘 다 늦음", (a, a2), late, [a, a2, b], b),
                                            ("붐빔", (a,), busy, [a, a, a2], a2), ("둘 다 붐빔", (a, a2), busy, [a, a, a2, b], b)):
            asked.clear()
            G._MODEL_SPENT = set()
            try:
                G._generate(talk(slow, error), a, kinds, "물음", patience=100, prefer=N.MODELS)
            except Exception:  # noqa: BLE001
                pass
            if [m for m, _ in asked] != want or G.ANSWERED_BY != by:
                out.append(f"  [다음 꼼꼼한 모델] {what}: {[m for m, _ in asked]} · 답한 모델 {G.ANSWERED_BY or '없음'} (기대 {want})")
    finally:
        for k, v in saved.items():
            setattr(G, k, v)
    if not 40 <= N.PATIENCE <= 150:
        out.append(f"  [기다림] {N.PATIENCE}초 — 한산할 때 걸리는 20초보다 넉넉하되 몇 분씩 끌면 안 됩니다")
    return out


def check_news_model_choice() -> list[str]:
    """경제 뉴스는 꼼꼼한 모델에게 먼저 — 오늘 한도가 끝났으면 평소 모델로. 영상 분석이 그 몫까지 쓰지 않게 떼어 둔다."""
    import types
    import news_debate as N
    import video_budget as V
    out = []

    def pick(sent=None, spent=(), blocked=(), pin=""):
        g = types.SimpleNamespace(day_budget=lambda: {"requests": sent or {}}, _MODEL_SPENT=set(spent), _MODEL_BLOCKED=set(blocked), GEMINI_MODEL_PIN=pin, _resolve_model=lambda c: "평소")
        return N.careful_model(g, None)
    a, b = N.MODELS
    for what, got, want in (("처음", pick(), a), ("앞 모델 한도 끝", pick({a: V.OTHER_DAILY}), b), ("이번 실행에서 막힘", pick(spent=[a]), b), ("없는 모델", pick(blocked=[a]), b),
                            ("둘 다 끝", pick({a: 29, b: 28}), "평소"), ("지정한 모델", pick(pin="x"), "평소")):
        if got != want:
            out.append(f"  [모델] {what}: {got} (기대 {want})")
    if V.RESERVED.get(a, 0) < 4 or V.share({"requests": {a: V.OTHER_DAILY - V.RESERVED[a]}}, a) != 0:
        out.append("  [모델] 영상 분석이 다 써도 경제 뉴스 한 번(많아야 네 번)의 몫은 남겨야 합니다")
    return out
