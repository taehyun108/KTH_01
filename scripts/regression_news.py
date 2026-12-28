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


def _deck() -> list[dict]:
    """시험용 계기판 — 거장마다 하나, 버핏·소로스는 둘. 숫자는 이 시험에서만 쓰는 값이다."""
    import econ_facts as F
    import investor_rules as R
    every = tuple(F.SIGNAL_ALL)
    made = [F.fact(p["id"], "one", every, f"{p['short']}의 숫자", f"{40 + i}곳", f"한 해 전에는 {60 + i}곳이었습니다.", "낮을수록 조심할 때로 봅니다.", ("기회", "지켜봄", "경계")[i % 3],
                   f"{p['short']}의 셈으로는 {40 + i}곳이라 서두르지 않을 겁니다.", "이 수가 바뀌면", [3, 2, 1], "12/22", "시험", f"s{i}") for i, p in enumerate(R.INVESTORS)]
    return made + [F.fact(w, "two", every, "두 번째 숫자", "7곳", "견줄 값입니다.", "읽는 법입니다.", "기회", "두 번째 셈입니다.", same=f"t_{w}") for w in ("buffett", "soros")]


def _k(who: str, key: str = "one") -> str:
    return f"K{[f['id'] for f in _deck()].index(f'{who}.{key}') + 1}"


# 사람마다 다른 문장 — 같은 말을 되풀이하면 버려지므로 시험에서도 달라야 한다
_SAY = {"buffett": "기름값이 올라 원가가 뛰어도 손님이 떠나지 않는 가게인지, 값표를 바꾼 날의 매출부터 들여다볼 겁니다.", "dalio": "기름값이 물가를 밀어 올리는 동안 빚 많은 나라의 채권은 덜 담고, 원유와 금을 섞어 버티는 쪽을 택할 만합니다.",
        "soros": "유가가 오른다는 믿음이 선물 주문을 부르고 그 주문이 다시 유가를 밀지만, 끊기는 날에는 가장 먼저 내릴 듯합니다.", "bogle": "기름값 소식에 사고팔았다면 수수료만 남았을 겁니다. 통째로 든 사람은 이번에도 자리를 지킬 만합니다.",
        "graham": "유가가 올라 이익이 반으로 줄어도 재산이 빚보다 많은 회사만 남기고, 나머지는 목록에서 지울 겁니다.", "munger": "기름값이 오르면 누가 먼저 망하는지부터 적어 볼 겁니다. 항공사와 화학 회사가 그 종이의 맨 위에 있을 듯합니다."}


def _v(who: str, text: str = "", stance: str = "", key: str = "one") -> dict:
    import investor_rules as R
    order = [p["id"] for p in R.INVESTORS]
    say = text or _SAY.get(who) or f"유가가 오른 날 {R.BY_ID[who]['name']}의 장부에서는 {'운송비 전기료 포장재 난방비 물류비 임대료 인건비'.split()[order.index(who) % 7]}부터 살피고, {who * 3} 쪽 셈을 다시 해 볼 겁니다."
    return {"k": _k(who, key), "stance": stance or ("경계" if order.index(who) % 2 else "지켜봄"), "text": say}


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


def _check(raw, items=None, facts="", companies=None, have=None, log=None):
    import news_debate as N
    return N.validate(raw, ITEMS if items is None else items, facts, companies, have, _deck(), log)


def check_news_validation() -> list[str]:
    """근거에 없는 숫자·회사, 매매 지시, 정치인 평가, 따옴표 인용은 싣지 않는다."""
    out = []

    def views(*texts, src=(1,), companies=None, facts=""):
        """둘은 늘 통과하는 사람(버핏·달리오), 나머지는 시험할 문장."""
        who = ["soros", "marks"][:len(texts)]
        got = _check({"items": [_item(src, views=[_v("buffett"), _v("dalio")] + [_v(w, t) for w, t in zip(who, texts)])]}, None, facts, companies)
        return [v["text"] for it in got["items"] for v in it["views"]][2:]
    good = "소로스라면 유가가 물가에 대한 기대를 바꾸고, 바뀐 기대가 다시 유가를 밀어 올리는지 며칠의 거래를 더 볼 겁니다."
    for head in ("소로스라면 ", "이라면 ", "라면, "):
        if views(good.replace("소로스라면 ", head)) != [good.replace("소로스라면 ", "")]:
            out.append(f"  [생각] 이름표와 겹치는 말머리는 떼고 실어야 합니다: {views(good.replace('소로스라면 ', head))}")
    pad = " 유가가 오르면 운송비가 따라 오르는 회사부터 하나씩 짚어 볼 겁니다."
    for what, text in (("없는 숫자", "유가가 90달러를 넘을지 볼 겁니다." + pad), ("매매 지시", "에너지 주식을 사십시오." + pad), ("정치인", "트럼프의 정책이 문제라고 여길 겁니다." + pad),
                       ("정당", "민주당 탓이라고 할 겁니다." + pad), ("인용", "“시장은 늘 틀린다는 것을 기억하라”고 말할 겁니다." + pad), ("너무 긺", "유가" * 120), ("너무 짧음", "유가를 볼 겁니다.")):
        if views(text):
            out.append(f"  [생각] {what}: 실으면 안 됩니다 — {text[:30]}")
    if not views("급하게 팔아야 하는 사람이 나올 때까지 기다릴 겁니다." + pad):
        out.append("  [생각] '팔아야 하는 사람'은 매매 지시가 아닙니다")
    if not views("이미 " + _deck()[[f["id"] for f in _deck()].index("soros.one")]["value"] + "으로 줄어든 자리라 더 볼 겁니다." + pad):
        out.append("  [생각] 자기 계기판에 적힌 숫자는 쓸 수 있어야 합니다")
    firms = {"삼성전자", "한국전력", "한국가스공사"}
    if views("삼성전자 같은 회사를 떠올릴 겁니다." + pad, companies=firms) or not views("삼성전자 공장의 전기료를 볼 겁니다." + pad, src=(1, 6), companies=firms):
        out.append("  [생각] 회사 이름은 근거 기사에 있을 때만 쓸 수 있습니다")
    if not views("한국전력이 버틸 수 있을지 볼 겁니다." + pad, src=(1, 7), companies=firms) or views("한국가스공사가 버틸 수 있을지 볼 겁니다." + pad, src=(1, 7), companies=firms):
        out.append("  [생각] 기사가 줄여 쓴 이름(한전)은 같은 회사로, '한국'만 겹치는 회사는 다른 회사로 봐야 합니다")
    if not views("10년물 금리 5.01%와 견줄 겁니다." + pad, facts="미 10년물 금리 5.01%"):
        out.append("  [생각] 함께 넘긴 지표의 숫자는 쓸 수 있어야 합니다")

    def titles(*its):
        return [x["title"] for x in _check({"items": list(its)})["items"]]
    pair = lambda a, b: [_v("buffett", stance=a), _v("graham", stance=b)]                    # noqa: E731
    for what, it in (("근거 번호 없음", _item(src=())), ("없는 번호", _item(src=(99,))), ("기사에 없는 숫자", _item(what="유가가 5% 올랐습니다.")),
                     ("기사와 무관", _item(title="비트코인 폭락", what="가상자산 거래소가 문을 닫았습니다.")), ("한 낱말만 겹침", _item(title="비트코인 급등", what="가상자산 거래소가 문을 닫았습니다.")), ("분류 밖", _item(topic="연예")),
                     ("학파도 결론도 같은 둘", _item(views=pair("경계", "경계"))), ("한 명뿐", _item(views=[_v("buffett")])), ("없는 계기판", _item(views=[_v("buffett"), {"k": "K99", "stance": "경계", "text": _SAY["dalio"]}]))):
        if titles(it):
            out.append(f"  [뉴스] {what}: 실으면 안 됩니다")
    if not titles(_item(views=pair("경계", "기회"))):
        out.append("  [뉴스] 같은 학파라도 결론이 갈리면 견줄 만합니다")
    if titles(_item(), _item(views=[_v("munger"), _v("bogle")])) != ["국제유가 급등"]:
        out.append("  [뉴스] 같은 기사를 두 번 다루면 안 됩니다")
    if _check({"items": [_item(what="중동 충돌로 유가가 급등해 삼성전자가 공장을 멈췄습니다.")]}, companies={"삼성전자"})["items"]:
        out.append("  [뉴스] 기사에 없는 회사의 일을 사실처럼 적으면 안 됩니다")
    for order in ((1, 2, 3), (2, 1, 3)):
        side = [x["title"] for it in _check({"items": [_item(order)]})["items"] for x in it["src"]]
        if side != [ITEMS[0]["title"], ITEMS[2]["title"]]:
            out.append(f"  [근거] 그 뉴스와 겹치는 말이 없는 한국어 기사는 근거에서 빼야 합니다: {side}")
    plain = _check({"items": [_item(what="중동 충돌로 유가가 3.27% 급등했다. 물가 걱정이 커진다.", views=[_v("buffett", _SAY["buffett"].replace("볼 겁니다", "본다")), _v("dalio"), _v("soros")])]})["items"][0]
    if plain["what"] != "중동 충돌로 유가가 3.27% 급등했습니다. 물가 걱정이 커집니다." or not plain["views"][0]["text"].endswith("들여다봅니다."):
        out.append(f"  [말투] 섞어 쓴 반말체를 합니다체로 맞춰야 합니다: {plain['what']} / {plain['views'][0]['text']}")
    two = _check({"items": [_item((1, 4), what="중동 충돌로 유가가 3.27% 급등했고 통상본부장은 15% 관세 상한을 지키려 합니다.")]})
    if two["items"] or "따로 일어난 일" not in two["dropped"][0]:
        out.append(f"  [근거] 제목끼리 겹치는 말이 없는 두 기사를 한 뉴스로 묶으면 안 됩니다: {two['dropped']}")
    kept = _check({"items": [_item()]}, [_news(1, ITEMS[0]["title"], text="기사 요약문")])["items"][0]["src"][0]
    if set(kept) != {"kind", "title", "url", "source", "date"}:
        out.append(f"  [근거] 남기는 자료에는 기사 요약문 없이 제목·주소만 있어야 합니다: {sorted(kept)}")
    if not titles(_item((3,), "경기·고용", "미국 소비자 신뢰 하락", "12월 소비자 신뢰지수가 92.2로 내려갔습니다.")):
        out.append("  [뉴스] 영어 기사만 근거여도 숫자가 맞으면 실어야 합니다")
    if not titles(_item((5,), "정책·재정", "대통령, 반도체 수출 대책 발표", "대통령이 반도체 수출 대책을 발표했습니다.", views=[_v("buffett", "수출 대책으로 반도체 공장이 늘면 전기와 물을 대는 쪽이 먼저 바빠집니다. 그 값부터 살필 겁니다."),
                                                                                             _v("soros", "대책 소식에 반도체 주문이 몰리면 값이 뛰고, 뛴 값이 다시 주문을 부르는지 며칠 두고 볼 듯합니다.")])):
        out.append("  [뉴스] 무슨 일인지 적는 칸에는 기사에 나온 직함을 쓸 수 있습니다")
    w = _check({"items": [_item()], "wrap": {"one": "모두 값부터 봅니다.", "ask": "유가가 120달러가 돼도 괜찮을까요?"}})["wrap"]
    if set(w) != {"one"} or _check({"items": [_item()], "wrap": {"ask": "내 살림을 점검해야 합니다."}})["wrap"]:
        out.append(f"  [정리] 근거 없는 숫자가 든 정리와 질문이 아닌 '물어볼 것'은 빼야 합니다: {w}")
    for junk in (None, [], {"items": "x"}, {"items": [1, {"src": "a"}]}, {"items": [_item(views=["x", {"k": None}, {"k": "아무거나"}])]}, {"items": [_item(chain="x")]}):
        try:
            if _check(junk)["items"] and junk["items"][0].get("chain") != "x":
                out.append(f"  [깨진 응답] {junk}")
        except Exception as exc:  # noqa: BLE001
            out.append(f"  [깨진 응답] 멈췄습니다 — {type(exc).__name__}: {junk}")
    return out


def check_news_says_something_new() -> list[str]:
    """날마다 같은 말을 하지 않는다 — 며칠 전에 한 말, 어느 뉴스에나 붙는 간판 문구, 같은 계기판, 세 번째 등장은 버린다.
    2026-12-27 사용자: '같은 내용을 복붙하는 느낌이야'. 열사흘 치 글 145문장 가운데 68문장이 이 검사에 걸렸다."""
    import econ_facts as F
    import news_debate as N
    out = []
    names = lambda got: [[v["who"] for v in it["views"]] for it in got["items"]]              # noqa: E731
    log = [{"who": "soros", "text": _SAY["soros"].replace("듯합니다", "것입니다"), "fact": "soros.two", "at": "2026-12-21 07:00 KST"}]
    if names(_check({"items": [_item()]})) != [["buffett", "dalio", "soros"]] or names(_check({"items": [_item()]}, log=log)) != [["buffett", "dalio"]]:
        out.append("  [며칠 전] 그 사람이 최근에 한 말과 거의 같은 문장은 버려야 합니다")
    if names(_check({"items": [_item()]}, log=[dict(log[0], who="marks")])) != [["buffett", "dalio", "soros"]]:
        out.append("  [며칠 전] 다른 사람이 며칠 전에 한 말까지 막으면 쓸 말이 없습니다")
    sign = "유가가 오르는 동안에는 안전마진이 넉넉한지부터 확인하고, 기름을 많이 쓰는 회사는 뒤로 미룰 겁니다."
    again = [_v("buffett", sign), _v("dalio", "원유 소식에도 안전마진을 챙기며 여러 나라의 채권과 금에 고루 나눠 담는 쪽을 택할 만합니다."), _v("soros"), _v("bogle")]
    if names(_check({"items": [_item(views=again)]})) != [["buffett", "soros", "bogle"]]:
        out.append(f"  [간판 문구] '안전마진' 같은 말은 한 페이지에 한 번만 봐줍니다: {names(_check({'items': [_item(views=again)]}))}")
    if names(_check({"items": [_item(views=again)]}, log=[{"who": "buffett", "text": "언제나 안전마진을 본다."}])) != [["dalio", "soros", "bogle"]]:
        out.append("  [간판 문구] 며칠 전에 그 말을 한 사람은 또 쓰지 못합니다")
    for text in ("시장 소음에 흔들리지 않고", "바겐헌팅 기회를 찾아", "재귀성에 주목해", "10년 뒤를 내다보며", "현금을 쥐고 기다리며", "통계적 규칙만 세며", "이번엔 다르다는 말을 경계하며"):
        if not N.SIGNS.search(text):
            out.append(f"  [간판 문구] '{text}' 를 알아보지 못합니다")
    three = [_item((i,), t2, t, w, views=vs) for i, t2, t, w, vs in (
        (1, "에너지·원자재", "국제유가 급등", "뉴욕 유가가 올랐습니다.", [_v("buffett"), _v("dalio")]),
        (2, "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다.", [_v("buffett", "가계대출이 다시 불어나면 이자를 내느라 외식과 여행부터 줄이니, 꼭 사야 하는 물건을 파는 가게를 볼 겁니다.", key="two"), _v("soros", "대출이 집값을 올리고 오른 집값이 다시 대출을 부르는 고리가 이어지는 동안에는 끊길 날짜부터 짚어 볼 겁니다.")]),
        (4, "통상·관세", "관세 상한 협상", "통상본부장이 관세 상한을 지키려 합니다.", [_v("buffett", "관세가 붙어도 값을 올려 받는 물건인지, 통상 협상이 끝난 뒤에도 그 손님이 남을지를 장부로 확인할 겁니다."), _v("munger")]))]
    got = names(_check({"items": three}))
    if len(got) != 2 or sum(x.count("buffett") for x in got) != 2:
        out.append(f"  [되풀이] 한 사람은 두 번까지, 한 계기판은 한 번만 나와야 합니다: {got}")
    if names(_check({"items": [_item(views=[_v("buffett"), {**_v("buffett", "유가가 오른 날의 전기료 고지서를 모아 어느 공장이 먼저 멈출지 순서를 매겨 볼 겁니다.", key="two")}, _v("dalio")])]})) != [["buffett", "dalio"]]:
        out.append("  [되풀이] 한 뉴스에 같은 사람이 두 번 나오면 안 됩니다")
    copy = [_v("buffett"), _v("dalio", _SAY["buffett"]), _v("soros")]
    if names(_check({"items": [_item(views=copy)]})) != [["buffett", "soros"]]:
        out.append("  [되풀이] 앞에서 한 말을 다른 사람 이름으로 또 실으면 안 됩니다")
    # 계기판은 돌아가며 연다 — 사람마다 가진 것의 절반까지, 최근에 연 것부터 덮는다
    deck = [F.fact("marks", k, (F.RATE,), k, "1", "2", "3", "경계", "4") for k in "abcd"] + [F.fact("dalio", "x", (F.RATE,), "x", "1", "2", "3", "경계", "4")]
    for seen, want in (("", "abcd"), ("a", "bcd"), ("ab", "cd"), ("abc", "ad"), ("abca", "bd"), ("aaab", "cd")):
        left = "".join(f["name"] for f in F.menu(deck, [{"who": "marks", "fact": f"marks.{k}"} for k in seen]) if f["who"] == "marks")
        if left != want:
            out.append(f"  [계기판] {seen or '처음'} 다음에는 {want} 가 남아야 합니다: {left}")
    if not [f for f in F.menu(deck, [{"who": "dalio", "fact": "dalio.x"}] * 3) if f["who"] == "dalio"]:
        out.append("  [계기판] 계기판이 하나뿐인 사람은 덮지 않아야 합니다")
    # 번지는 길 — 세 칸 이상, 첫 칸은 뉴스의 일
    way = ["뉴욕 유가가 3.27% 올랐습니다", "2. 운송비가 따라 오르기 쉽다", "배달비와 난방비가 늘 수 있습니다"]
    chain = lambda c: _check({"items": [_item(chain=c)]})["items"][0]["chain"]                # noqa: E731
    if chain(way) != ["뉴욕 유가가 3.27% 올랐습니다", "운송비가 따라 오르기 쉽습니다", "배달비와 난방비가 늘 수 있습니다"]:
        out.append(f"  [번지는 길] 번호를 떼고 말투를 맞춰 실어야 합니다: {chain(way)}")
    for what, c in (("두 칸뿐", way[:2]), ("첫 칸이 다른 일", ["비트코인이 폭락했습니다"] + way[1:]), ("없는 숫자", way[:2] + ["물가가 9% 오릅니다"]), ("글이 아님", "유가")):
        if chain(c):
            out.append(f"  [번지는 길] {what}: 싣지 않아야 합니다 — {chain(c)}")
    return out


def check_news_plain_words() -> list[str]:
    """딱딱한 말은 쉬운 말로(조사까지), 뜻 없는 맺음은 떼고, 잘못 적은 지표 이름은 근거에 있는 이름으로 고친다."""
    import news_debate as N
    out = []
    for a, b in (("차주의 부담이 커집니다.", "빚낸 사람의 부담이 커집니다."), ("변동성이 커지고 리스크가 늘어납니다.", "출렁임이 커지고 위험이 늘어납니다."), ("한계 차주부터 채무 불이행 위험에 놓입니다.", "빚이 버거운 사람부터 빚을 못 갚을 위험에 놓입니다."),
                 ("하방 압력으로 이어집니다.", "내려가는 힘으로 이어집니다."), ("기차주의보와 변동성지수는 그대로 둡니다.", "기차주의보와 변동성지수는 그대로 둡니다."), ("밸류에이션과 펀더멘털", "몸값과 기초 체력")):
        if N._plain(a) != b:
            out.append(f"  [쉬운 말] {a} → {N._plain(a)} (기대 {b})")
    body = "빚을 갚지 못하는 가구가 늘면 은행이 문턱을 높입니다. 그러면 새로 빌려 집을 사려던 사람부터 물러나고, 매물이 쌓입니다."
    for end, cut in (("실제 유불리를 엄격하게 확인할 듯합니다.", True), ("신중한 접근이 필요합니다.", True), ("연체율이 꺾일 때까지는 신중을 기할 듯합니다.", False), ("0.6%를 넘는지 면밀히 볼 겁니다.", False), ("외식비를 줄인 집이 늘었는지부터 볼 겁니다.", False)):
        if (N._tight(f"{body} {end}") == body) != cut:
            out.append(f"  [맺음] '{end}' 는 {'떼어 내야' if cut else '그대로 두어야'} 합니다")
    if N._tight("짧은 글입니다. 신중한 접근이 필요합니다.") != "짧은 글입니다. 신중한 접근이 필요합니다.":
        out.append("  [맺음] 떼고 나면 너무 짧아지는 글은 그대로 둬야 합니다")
    near = "가계 연체율이 0.45%로 높아졌고 기준금리는 그대로입니다"
    for a, b in (("가계 연무율 상승 때문인지", "가계 연체율 상승 때문인지"), ("소비자동향지수가 내렸습니다", "소비자동향지수가 내렸습니다"), ("기춘금리는 그대로", "기준금리는 그대로"), ("이용률이 낮습니다", "이용률이 낮습니다")):
        if N._fix_name(a, near) != b:
            out.append(f"  [지표 이름] {a} → {N._fix_name(a, near)} (기대 {b})")
    p = N.prompt_for([_news(1, "국제유가 급등")], "", _deck(), [])
    if N.GOOD not in p or N.EASY_WORDS not in p or "서로 다른 거장 3명" not in p:
        out.append("  [물음] 좋은 글의 짜임·쉬운 말·세 사람을 세우라는 말이 있어야 합니다")
    got = _check({"items": [_item(views=[_v("buffett"), _v("dalio", N.GOOD), _v("soros")])]})
    if [v["who"] for v in got["items"][0]["views"]] != ["buffett", "soros"] or not any("예문을 베낌" in x for x in got["dropped"]):
        out.append(f"  [예문] 물음에 보여 준 예문을 그대로 쓰면 버려야 합니다: {got['dropped']}")
    lone = N.more_note({"items": [], "dropped": ["뉴스 견줄 사람 부족: 외식 줄이는 집"]}, _deck())
    if "새로 세워 다시 써도 된다" not in lone or "새로 세워" in N.more_note({"items": [], "dropped": ["분류 밖: x"]}, _deck()):
        out.append("  [다시 쓰기] 한 사람만 남아 버린 뉴스는 다른 사람을 세워 살릴 수 있게 알려야 합니다")
    return out


def check_news_keeps_conditions() -> list[str]:
    """조건을 뒤집지 않는다 — 2026-12-27: '실질가치 이하로 떨어질 때까지는 개입하지 않을 것'이라는 발표를 '이하로 떨어질 때는 개입하지 않겠다'로 실어 반대말이 됐다."""
    import news_debate as N
    out = []
    src = "집값이 연착륙하길 바라지만 경착륙을 하는 경우라도 실질가치 이하로 떨어질 때까지는 정부는 시장에 개입하지 않을 것"
    for text, want in (("경착륙을 하더라도 실질가치 이하로 떨어질 때는 시장에 개입하지 않겠다고 밝혔습니다.", "이하로 떨어질 때까지는 시장에"), ("가격이 실질가치 이하로 떨어질 때 정부가 나서지 않는 기조", "이하로 떨어질 때까지는 정부가"),
                       ("집값이 떨어질 때는 거래부터 줄어듭니다.", "집값이 떨어질 때는"), ("실질가치 이하로 떨어질 때까지는 개입하지 않습니다.", "떨어질 때까지는 개입")):
        if want not in N._keep_until(text, src) or "까지는까지" in N._keep_until(text, src):
            out.append(f"  [까지] {text} → {N._keep_until(text, src)}")
    for text, body, bad in (("연소득 7,000만 원 이하 가구", "연 소득 7,000만 원 이상 가구가 대상", True), ("3% 이상", "물가 3% 이하, 성장률 3% 이상", False), ("100 이하면 나쁨", "100 이상이면 좋음, 100 이하면 나쁨", False), ("2% 미만", "2% 이하", False), ("5% 이상", "7% 이하", False)):
        if N._flipped(text, body) != bad:
            out.append(f"  [이상·이하] '{text}' ← '{body}' 판정이 {not bad}입니다")
    # 앞으로 할 일을 끝난 일로 — '서명 주목'인 법안을 '서명하며 규제를 강화했다'고 실은 날
    zd = "[ZD브리핑] 트럼프 반도체 수출통제법 서명 주목…포스코 차기 회장 인선 촉각"
    for text, body, bad in (("미국 정부가 반도체 수출 통제 법안에 서명하며 규제를 강화했습니다.", zd, True), ("미국 대중국 반도체 수출 통제 법안 서명", zd, True), ("미국 대통령이 법안에 서명할 뜻을 밝혔습니다.", zd, False), ("법안 서명을 앞두고 중국이 보복을 예고했습니다.", zd, False),
                            ("한은이 기준금리를 인하했습니다.", "한은 기준금리 인하 전망 우세", True), ("한은이 기준금리를 인하했습니다.", "한은, 기준금리 인하했다…추가 인하 전망도", False), ("정부가 관세를 부과하기로 했습니다.", "반도체 관세 부과 검토", False), ("유가가 올랐습니다.", "감산 합의 여부 주목", False)):
        if N._done_early(text, body) != bad:
            out.append(f"  [때] '{text}' ← '{body[:26]}' 판정이 {not bad}입니다")
    one = _check({"items": [_item()]})
    late = N.drop_wrong(one, {"items": [{"n": 1, "ok": True, "when": {"src": "예정", "text": "끝남"}, "bad": []}]})
    fine = N.drop_wrong(one, {"items": [{"n": 1, "ok": True, "when": {"src": "끝남", "text": "끝남"}, "bad": []}]})
    if late["items"] or not fine["items"] or not N.drop_wrong(one, {"items": [{"n": 1, "ok": True, "when": "예정", "bad": []}]})["items"]:
        out.append("  [때] 대조에서 '근거는 예정, 글은 끝남'이라고 한 뉴스만 빼야 합니다")
    items = [{**x} for x in ITEMS]
    items[0] = {**items[0], "text": f"{items[0]['text']} 정부는 유가가 100달러 이하로 내려올 때까지는 유류세를 되돌리지 않기로 했다."}
    got = N.validate({"items": [_item(what="국제 원유 선물이 크게 뛰어 정부는 유가가 100달러 이하로 내려올 때는 유류세를 되돌리지 않기로 했습니다.")]}, items, deck=_deck())
    if not got["items"] or "내려올 때까지는" not in got["items"][0]["what"]:
        out.append(f"  [싣는 글] 뒤집힌 조건을 바로잡아 실어야 합니다: {[x['what'] for x in got['items']] or got['dropped']}")
    ask, look = N.prompt_for(items, deck=_deck()), N.fact_prompt(got["items"], items)
    if "제목에 없는 말을 보태지 않는다" not in ask or "억지로 만들지 않는다" not in ask or "앞뒤가 맞지 않는 비유" not in look:
        out.append("  [물음] 제목뿐인 기사에 말을 보태거나 억지 비유를 쓰지 말라고 해야 합니다")
    if "'~할 때까지'" not in ask or "'~할 때까지'" not in look or "'뿐'이라고" not in look:
        out.append("  [물음] 쓸 때와 대조할 때 모두 조건을 맞대어 보라고 해야 합니다")
    if not N._FILLER.search("OO클라우드 해킹에 공공기관 영향… 해커 형사고소") or N._FILLER.search("한미, 구속력 있는 합의문 서명") or N._FILLER.search("전기소재 수출 역대 최대"):
        out.append("  [거르기] 한 회사의 사고·수사 기사는 빼되 '구속력'·'전기소재'는 남겨야 합니다")
    return out


def check_news_gauge_fits() -> list[str]:
    """계기판이 그 뉴스의 것인가 — 2026-12-27: 국내 집값 뉴스에 '대출 문턱을 높인 은행(미국)'을, 국내 카드 소비 뉴스에 미국 소비재 회사의 매출을 댔다."""
    import news_debate as N
    out = []
    home, card, chip = "집값 실질가치 이하로 떨어질 때까지 정부 개입 안 해 서울 아파트값", "12월 숙박·음식점 카드 이용액 급감", "미국 대중국 반도체 수출 통제 법안 서명"
    for name, said, topic, want in (("대출 문턱을 높인 은행(미국)", home, "부동산·가계", True), ("손님을 직접 상대하는 회사의 매출(미국)", card, "경기·고용", True), ("손님을 직접 상대하는 회사의 매출(한국)", card, "경기·고용", False),
                                    ("반도체 회사가 매출에서 연구에 쓰는 몫(미국)", chip, "AI·반도체", False), ("외식비를 늘리겠다는 사람(한국)", "미국 소비심리 다섯 달 만에 최저", "경기·고용", True),
                                    ("외식비를 늘리겠다는 사람(한국)", "미국 소비 둔화에 한국 수출도 흔들", "경기·고용", False), ("금값", home, "부동산·가계", False)):
        if N._elsewhere(name, said, topic) != want:
            out.append(f"  [나라] '{name}' ← '{said[:24]}' 판정이 {not want}입니다")
    # 바로 위에 적힌 숫자를 되읽기만 한 첫 문장은 떼고, 뉴스와 이은 문장은 둔다
    f = {"name": "한국에 풀린 돈(M2)이 느는 속도", "value": "1년 새 +5.7%", "note": "석 달 전에는 +6.1%였습니다."}
    rest = "금리를 내리지 않고 버티는 동안에도 새로 풀린 돈은 은행을 거쳐 집과 주식으로 흘러갑니다. 이자를 감당하는 회사부터 그 돈을 먼저 만지니 그쪽을 고를 만합니다."
    said = N._words("한국은행 기준금리 동결, 가계대출 다시 증가")
    if N._unrecite(f"한국에 풀린 돈이 1년 전보다 5.7% 늘어나는 속도는 시중에 돈이 돌고 있음을 보여 줍니다. {rest}", f, said) != rest:
        out.append("  [되읽기] 계기판을 다시 읽기만 한 첫 문장은 떼어야 합니다")
    for keep in (f"가계대출이 다시 느는데 한국에 풀린 돈까지 1년 새 5.7% 불어나면 집값부터 들썩입니다. {rest}", f"한국에 풀린 돈이 1년 전보다 5.7% 늘었습니다. 이 돈은 은행을 거쳐 갑니다. {rest}", "한국에 풀린 돈이 1년 전보다 5.7% 늘었습니다. 돈이 돕니다. 짧습니다."):
        if N._unrecite(keep, f, said) != keep:
            out.append(f"  [되읽기] 뉴스와 이은 문장이나 떼면 말이 끊기는 문장은 두어야 합니다: {keep[:40]}")
    if not N._only("현금이 남는 회사가 59곳뿐이라는 점은 위험 신호입니다.", "한국 125곳 가운데 59곳") or N._only("이자도 못 내는 회사는 14곳뿐입니다.", "한국 125곳 가운데 14곳"):
        out.append("  [뿐] 절반 가까이를 '뿐'이라고 읽은 글은 걸러야 합니다")
    # 실제로 거르고, 한 사람을 더 세울 때도 같은 잣대를 쓴다
    deck = [{**f, "name": f["name"] + "(미국)"} if f["who"] == "buffett" else f for f in _deck()]
    items = [_news(1, "서울 아파트값 석 달째 내려…거래도 절반으로"), *ITEMS[1:]]
    got = N.validate({"items": [_item(topic="에너지·원자재", title="서울 아파트값 석 달째 하락", what="서울 아파트값이 석 달째 내리고 거래도 절반으로 줄었습니다.", views=[_v("buffett"), _v("dalio"), _v("soros")])]}, items, deck=deck)
    if not any(x.startswith("다른 나라 계기판") for x in got["dropped"]):
        out.append(f"  [나라] 다른 나라 계기판을 댄 글은 버려야 합니다: {got['dropped']}")
    if "나라를 맞춘다" not in N.prompt_for(items, deck=deck):
        out.append("  [나라] 물음에도 나라를 맞추라고 적어야 합니다")
    # 숫자가 어느 쪽을 가리키는지(풀이)를 쓸 때와 대조할 때 함께 주고, 그 문장을 그대로 옮기면 버린다
    ok_, first = _check({"items": [_item()]}), _deck()[0]
    look = N.fact_prompt(ok_["items"], ITEMS)
    if f"풀이: {first['say']}" not in N.board_lines(_deck()) or look.count("풀이: ") != len(ok_["items"][0]["views"]) or "풀이: 없음" in look or "까닭을 지어낸" not in look:
        out.append("  [풀이] 쓸 때와 대조할 때 계기판의 풀이를 함께 주어야 합니다")
    deck2 = _deck()
    deck2[0] = {**deck2[0], "say": "기름값이 뛰면 비용을 넘기지 못하는 회사부터 이익이 줄어드니, 값을 올려도 손님이 남는 회사만 천천히 골라 볼 겁니다."}
    copy = N.validate({"items": [_item(views=[_v(deck2[0]["who"], deck2[0]["say"]), _v("dalio"), _v("soros")])]}, ITEMS, deck=deck2)
    if not any(x.startswith("풀이를 베낌") for x in copy["dropped"]):
        out.append(f"  [풀이] 풀이를 그대로 옮긴 글은 버려야 합니다: {copy['dropped']}")
    return out


def check_news_is_rescued() -> list[str]:
    """멀쩡한 글을 통째로 버리지 않는다 — 간판 문구가 든 문장만 떼고, 한 사람만 남은 뉴스에는 계기판으로 한 사람을 더 세우고, 낱말은 고쳐 싣는다.
    2026-12-27: 여섯 뉴스를 썼는데 문장 하나씩 때문에 하나만 남아, 그날 저녁 새 글이 실리지 못했다."""
    import news_debate as N
    out = []
    body = "유가가 오르면 기름을 많이 쓰는 항공사와 화학 회사의 비용이 먼저 늡니다. 그 비용을 손님에게 넘기지 못하는 회사부터 이익이 줄어듭니다."
    log = [{"who": "buffett", "text": "안전마진이 넉넉한지 먼저 본다."}]
    got = _check({"items": [_item(views=[_v("buffett", f"{body} 그래서 안전마진이 넉넉한 곳만 볼 겁니다."), _v("dalio"), _v("soros")])]}, log=log)
    first = got["items"][0]["views"][0]
    if first["who"] != "buffett" or first["text"] != body:
        out.append(f"  [간판 문구] 그 문장만 떼고 나머지는 살려야 합니다: {first}")
    short = _check({"items": [_item(views=[_v("buffett", "원유 소식에도 안전마진이 넉넉한지부터 볼 겁니다. 값이 오른 회사는 뒤로 미룰 겁니다."), _v("dalio"), _v("soros")])]}, log=log)
    if [v["who"] for v in short["items"][0]["views"]] != ["dalio", "soros"]:
        out.append("  [간판 문구] 떼고 나면 너무 짧아지는 글은 버려야 합니다")
    # 한 사람만 남은 뉴스
    one = _check({"items": [_item(views=[_v("buffett")]), _item((2,), "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다.", views=[_v("buffett", "가계대출이 불어나면 이자를 내느라 외식과 여행부터 줄이니, 꼭 사야 하는 물건을 파는 가게부터 볼 겁니다.", key="two")])]})
    if one["items"] or len(one["half"]) != 2 or sum("견줄 사람 부족" in x for x in one["dropped"]) != 2:
        out.append(f"  [한 사람] 한 사람만 남은 뉴스는 따로 모아 두어야 합니다: {len(one['items'])} · {len(one['half'])}")
    full = N.lend([], one["half"], _deck())
    if len(full) != 2 or any(len(it["views"]) != 2 or it["split"] or not N._can_compare(it["views"]) for it in full) or sum(bool(v.get("basic")) for it in full for v in it["views"]) != 2:
        out.append(f"  [한 사람] 같은 주제의 계기판을 가진 다른 사람을 한 명 더 세워야 합니다: {[[v['who'] for v in it['views']] for it in full]}")
    gauges = [v["fact"]["same"] for it in full for v in it["views"]]
    if len(set(gauges)) != len(gauges):
        out.append(f"  [한 사람] 이미 연 계기판을 또 열면 안 됩니다: {gauges}")
    done = _check({"items": [_item(views=[_v("dalio"), _v("soros")])]})["items"]
    if len(N.lend(done, one["half"][:1], _deck())) != 1 or len(N.lend(done * 4, one["half"], _deck())) != 4 or N.lend([], [], _deck()):
        out.append("  [한 사람] 이미 실은 뉴스를 되살리거나 네 개를 넘기면 안 됩니다")
    # 대조에서 한 사람이 빠져도 뉴스는 남는다. 낱말은 고쳐 준 대로, 숫자나 뜻을 바꾼 것은 받지 않는다
    two = _check({"items": [_item(views=[_v("buffett"), _v("dalio")])]})
    said = two["items"][0]["views"][0]["text"]
    left = N.drop_wrong(two, {"items": [{"n": 1, "ok": True, "bad": ["dalio"]}]})
    if left["items"] or [v["who"] for v in left["half"][0]["views"]] != ["buffett"] or N.drop_wrong(two, None)["half"]:
        out.append("  [대조] 한 사람이 빠진 뉴스는 남겨 두고, 대조를 못 했으면 모두 빼야 합니다")
    word = said.split()[0]
    mend = N.drop_wrong(two, {"items": [{"n": 1, "ok": True, "bad": [], "fix": {"buffett": said.replace(word, word + "도", 1), "dalio": "전혀 다른 말로 바꾼 문장이라 받으면 안 됩니다."}}]})["items"][0]["views"]
    if mend[0]["text"] == said or mend[1]["text"] != two["items"][0]["views"][1]["text"] or N._mended("이익이 21%에서 66%로 올라 이 번식력이 정당화됩니다.", "이익이 21%에서 66%로 올라 이 수익력이 정당화됩니다.") != "이익이 21%에서 66%로 올라 이 수익력이 정당화됩니다.":
        out.append(f"  [낱말] 낱말만 바로잡은 문장은 받고, 딴 문장은 받지 않아야 합니다: {[v['text'][:30] for v in mend]}")
    if N._mended("이익이 21% 늘었습니다. 값이 싸다고 볼 겁니다.", "이익이 31% 늘었습니다. 값이 싸다고 볼 겁니다.") != "이익이 21% 늘었습니다. 값이 싸다고 볼 겁니다." or N._POLITICS.search("값이 정당화됩니다") or not N._POLITICS.search("정당 지지율"):
        out.append("  [낱말] 숫자를 바꾼 문장은 받지 않고, '정당화'를 정당 이야기로 보지 않아야 합니다")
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
    """모자라면 한 번만 더 묻고, 기사와 맞대어 본 것만 싣고, AI 를 못 쓴 날에는 오늘 만든 것 → 계기판의 계산으로 물러난다."""
    import collections
    import contextlib
    import io
    import investor_rules as R
    import news_debate as N
    out = []
    now = dt.datetime(2026, 12, 23, 9, 20, tzinfo=N.KST)
    sig = {"rates": {"view": "up", "text": "금리가 오를 거라는 예상이 많습니다.", "src": [{"title": "금리", "url": "https://a", "source": "뉴시스", "date": "2026-12-22"}]},
           "growth": {"view": "slowing", "text": "소비가 식고 있습니다.", "src": [{"title": "소비", "url": "https://b", "source": "YTN", "date": "2026-12-22"}]}}
    asked: list = []            # 글을 써 달라고 물은 것
    checked: list = []          # 기사와 맞대어 달라고 물은 것

    def build(answer, prev=None, macro=None, n=6, marks=(), board=None):
        """answer: 답 하나(늘 같은 답) 또는 차례대로 줄 답 목록. marks: 대조 답을 차례대로(없으면 모두 맞음)."""
        left, verdicts = (list(answer) if isinstance(answer, list) else None), list(marks)

        def ask(p):
            if p.startswith("너는 기사 대조"):
                checked.append(p)
                return verdicts.pop(0) if verdicts else {"items": []}
            asked.append(p)
            return left.pop(0) if left is not None else answer
        with contextlib.redirect_stdout(io.StringIO()):
            return N.build(now.date(), None, macro, prev, None, now, lambda *a: (ITEMS, {"news": n, "reports": 0, "fail": 0}), ask, board=_deck() if board is None else board)
    news = ((1, "에너지·원자재", "국제유가 급등", "중동 충돌로 뉴욕유가가 급등했습니다.", "buffett dalio soros"), (2, "부동산·가계", "가계대출 다시 증가", "가계대출 증가세가 다시 커졌습니다.", "graham munger bogle"),
            (3, "경기·고용", "미국 소비 심리 하락", "소비자 신뢰지수가 92.2로 내려갔습니다.", "lynch fisher simons"), (4, "통상·관세", "관세 상한 협상", "통상본부장이 관세 상한을 지키려 합니다.", "templeton klarman druckenmiller"))
    order = [p["id"] for p in R.INVESTORS]
    things = ("쌀값과 보리값 콩기름 밀가루 두부집 떡방앗간", "버스요금과 택시비 자전거 주차장 고속도로 휴게소", "전세금과 월세 도배지 이삿짐 중개료 관리비", "배추밭과 과수원 비료값 농약통 경운기 품앗이", "학원비와 교복 급식비 참고서 실내화 책가방",
              "병원비와 약국 보험료 안경점 치과 물리치료", "조선소와 제철소 용접봉 크레인 부두 컨테이너", "커피콩과 우유팩 종이컵 진열대 영수증 쿠폰", "휴대전화와 충전기 요금제 대리점 약정서 중고폰", "면세점과 여행사 비행기표 환전소 기념품 여권",
              "정육점과 냉동고 삼겹살 도축장 사료값 축사", "신문지와 인쇄소 잉크통 배달원 구독료 폐지", "목욕탕과 이발소 수건장 온수기 비누갑 거울")

    def one(i, t, n, w, who):
        """사람마다 낱말이 다른 글 — 틀은 같고 이름만 바꾼 문장은 되풀이로 걸러지므로, 뒤집은 낱말까지 붙여 겹치지 않게 한다."""
        say = lambda p: things[order.index(p)] + " 차례로 짚고 " + " ".join(x[::-1] for x in things[order.index(p)].split()) + " 봅니다."       # noqa: E731
        return dict(_item((i,), t, n, w), views=[_v(p, say(p)) for p in who.split()])
    full = {"items": [one(*x) for x in news], "wrap": {}}
    two = {"items": full["items"][:2], "wrap": {}}
    got = build(two, macro={"facts": {"y10": 5.01, "date": "2026-12-22"}})
    if "확인된 값이라 거장의 문장에 나와도 된다: 미 10년물 금리 5.01%" not in checked[0]:
        out.append("  [대조] 글을 쓸 때 준 지표를 대조할 때도 알려 줘야 합니다 — 기준금리를 말한 문장이 '근거에 없다'고 빠졌습니다(12-23)")
    if got.get("mode") != "ai" or [len(it["views"]) for it in got["items"]] != [3, 3] or got["at"] != "2026-12-23 09:20 KST" or any(not v["fact"]["value"] or v.get("basic") for it in got["items"] for v in it["views"]):
        out.append(f"  [AI 정리] 고른 거장만 자기 계기판과 함께 나와야 합니다: {got.get('mode')} {[len(i['views']) for i in got.get('items', [])]}")
    if [x["fact"] for x in got["log"]] != [v["fact"]["id"] for it in got["items"] for v in it["views"]] or got["log"][0]["at"] != got["at"]:
        out.append("  [기록] 오늘 실은 말과 계기판을 남겨야 다음 날 되풀이를 막습니다")
    for need in ("정치인·정당 이름과 평가는 쓰지 않는다", "실제로 한 말이 아니다", "한 가지 일만", "미 10년물 금리 5.01% (12/22 기준)", "어느 뉴스에나 붙는", "번지는 길", "[K1] 그레이엄", "그레이엄의 숫자: 40곳 — 한 해 전에는 60곳이었습니다."):
        if need not in asked[0]:
            out.append(f"  [물음] '{need}' 가 빠졌습니다")
    if "13명이 모두" in asked[0] or "최근에 한 말 —" in asked[0]:
        out.append("  [물음] 13명을 다 세우라고 하거나, 기록이 없는데 최근에 한 말을 적으면 안 됩니다")
    if len(asked) != 2 or len(checked) != 1 or "뉴스 2개만 더" not in asked[1] or "이미 씀: 국제유가 급등" not in asked[1] or f"이미 연 계기판(또 쓰지 않는다): {_k('graham')}, {_k('buffett')}" not in asked[1]:
        out.append(f"  [더 묻기] 뉴스가 모자라면 이미 쓴 뉴스와 계기판을 알려 주고 모자란 것만 한 번 더 물어야 합니다: {len(asked)}번 · 대조 {len(checked)}번")
    for answers, want in (([two, full], 4), ([full, two], 4), ([two, None], 2)):
        asked.clear()
        res = build(answers)
        if len(res["items"]) != want or len(asked) != (1 if answers[0] is full else 2):
            out.append(f"  [더 묻기] 쓴 것에 모자란 것을 보태고, 다 찼으면 더 묻지 않아야 합니다: 뉴스 {len(res['items'])}개 · {len(asked)}번")
        if len({x["src"][0]["url"] for x in res["items"]}) != want or max(collections.Counter(v["who"] for x in res["items"] for v in x["views"]).values()) > 2:
            out.append("  [더 묻기] 보탠 뉴스가 이미 쓴 기사를 되풀이하거나 한 사람이 세 번 나오면 안 됩니다")
    # 다음 실행 — 최근에 한 말을 보여 주고, 연 계기판은 덮고, 기록은 이어 붙인다
    asked.clear()
    build(None, prev=dict(got, date="2026-12-22"), macro={"signals": sig})
    if "최근에 한 말 —" not in asked[0] or got["log"][0]["text"][:40] not in asked[0]:
        out.append("  [기록] 최근에 한 말을 물음에 담아야 합니다")
    if "] 버핏 · 주제" not in asked[0] or "버핏의 숫자" in asked[0].split("[최근에 한 말")[0].split("[계기판]")[1]:
        out.append("  [기록] 어제 연 계기판은 덮고 그 사람의 다른 계기판을 보여 줘야 합니다")
    # 기사와 맞대어 보기 — 틀렸다는 뉴스는 빼고, 까닭을 적어 다시 묻고, 다시 쓴 것도 맞대어 본다
    asked.clear()
    checked.clear()
    wrong = {"items": [{"n": 1, "ok": False, "why": "일본이 앞섰는데 한국이 앞섰다고 적음"}, {"n": 2, "ok": True, "bad": ["graham"]}]}
    res = build([full, full], marks=[wrong])
    if len(asked) != 2 or "일본이 앞섰는데" not in asked[1] or len(checked) != 2 or len(res["items"]) != 4:
        out.append(f"  [대조] 기사와 어긋난 뉴스는 까닭을 적어 다시 쓰게 해야 합니다: 물음 {len(asked)}번 · 대조 {len(checked)}번 · 뉴스 {len(res['items'])}개")
    # 2026-12-24 아침: '당장 공격 계획은 없다'는 기사를 '공격 연기'·'철회'·'유예'로 옮겨 적었다
    if any("'당장 계획 없다'를" not in p for p in (asked[0], checked[0])):
        out.append("  [말의 세기] 근거보다 세게 말하지 말라는 지시가 글쓰기와 대조에 모두 있어야 합니다")
    if "어느 뉴스에 붙여도 말이 되는" not in checked[0]:
        out.append("  [대조] 어느 뉴스에나 붙는 뻔한 문장도 골라내게 해야 합니다")
    if ITEMS[0]["title"] not in checked[0] or "중동 충돌로 뉴욕유가가 급등했습니다." not in checked[0] or "이 사람의 계기판 — 버핏의 숫자: 41곳" not in checked[0]:
        out.append("  [대조] 정리한 글과 근거 기사·계기판을 나란히 보여 줘야 합니다")
    res = build([full, None], marks=[wrong])
    if [x["title"] for x in res["items"]] != ["가계대출 다시 증가", "미국 소비 심리 하락", "관세 상한 협상"] or "graham" in [v["who"] for v in res["items"][0]["views"]]:
        out.append(f"  [대조] 다시 쓰지 못한 날에도 틀린 뉴스와 문장은 싣지 않아야 합니다: {[x['title'] for x in res['items']]}")
    if len(build(full, marks=[{"items": [1, {"n": "a"}, {"n": 9, "ok": False}, {"n": 1, "ok": "false", "bad": "x"}]}])["items"]) != 4:
        out.append("  [대조] 대조 답에 엉뚱한 줄이 섞여도 멀쩡한 글은 그대로 둬야 합니다")
    # 2026-12-23 저녁: 구글이 붐벼 대조를 두 번 다 못 했는데 그대로 실어, 입찰을 여는 한수원이 '수주전에 돌입했다'고 나갔다
    for junk in (None, [], {"items": "x"}):
        if build(full, marks=[junk, junk], macro={"signals": sig}).get("mode") != "rule" or build(full, prev=got, marks=[junk, junk]) != got:
            out.append(f"  [대조] 기사와 맞대어 보지 못한 글은 싣지 말고, 오늘 만든 글이 있으면 그것을 둬야 합니다: {junk}")
    easy = "기름값이 오르면 배달비도 따라 오르는 것과 같습니다."
    way = ["뉴욕 유가가 올랐습니다", "운송비가 오르기 쉽습니다", "배달비가 오를 수 있습니다"]
    res = build({"items": [dict(full["items"][0], easy=easy, chain=way)] + full["items"][1:]}, marks=[{"items": [{"n": 1, "ok": True, "bad": ["easy", "chain"]}]}])["items"]
    if res[0]["easy"] or res[0]["chain"] or f"easy: {easy}" not in checked[-1] or "chain: 뉴욕 유가가 올랐습니다 → 운송비가" not in checked[-1]:
        out.append(f"  [대조] 뉴스와 다른 '쉽게 말하면'과 방향이 거꾸로인 '번지는 길'은 그 줄만 빼야 합니다: {res[0]['easy']} {res[0]['chain']}")
    rule = build(None, macro={"signals": sig})
    said = [v["text"] for it in rule.get("items", []) for v in it["views"]]
    if rule.get("mode") != "rule" or [len(it["views"]) for it in rule["items"]] != [3, 3] or len(set(said)) != 6 or any(len({v["stance"] for v in it["views"]}) < 2 for it in rule["items"]):
        out.append(f"  [계산만으로] AI 를 못 쓰면 거시 요약에 결론이 다른 거장 셋의 계산을 붙여야 합니다: {rule.get('mode')} {said}")
    if build(None, prev=got, macro={"signals": sig}) != got:
        out.append("  [오늘 것 지키기] 저녁에 AI 가 막혀도 아침에 만든 정리를 지우면 안 됩니다")
    best, lite = build(full), dict(full, by="gemini-3.5-flash-lite")
    fresh = {k: v for k, v in best.items() if k != "log"}                       # 되풀이 검사가 끼어들지 않게 기록은 비운다
    for what, new, prev, keep in (("평소 모델이 쓴 저녁 글", lite, fresh, True), ("덜 채운 저녁 글", [two, None], fresh, True), ("꼼꼼한 모델이 다시 쓴 글", dict(full, by=N.MODELS[0]), fresh, False),
                                  ("아침도 평소 모델", lite, dict(fresh, careful=False), False), ("어제 글뿐", lite, dict(fresh, date="2026-12-22"), False), ("오늘은 계산만으로", lite, dict(fresh, mode="rule"), False)):
        mark = dict(prev, at="앞선 글")
        if (build(new, prev=mark) == mark) != keep:
            out.append(f"  [오늘 것 지키기] {what}: {'앞선 글을 그대로 둬야' if keep else '새 글로 바꿔야'} 합니다")
    if build(None, prev=dict(got, date="2026-12-22"), macro={"signals": sig}).get("mode") != "rule" or build(None):
        out.append("  [어제 것] 어제 정리를 오늘 것처럼 두면 안 되고, 쓸 것이 없으면 비워야 합니다")
    for what, kw in (("기사 부족", {"n": 3}), ("계기판 없음", {"board": []})):
        asked.clear()
        build(two, **kw)
        if asked:
            out.append(f"  [{what}] 기사가 다섯 건도 안 되거나 계기판이 비었으면 AI 에게 묻지 않아야 합니다")
    return out


def check_news_page() -> list[str]:
    """화면 — '버핏이라면'·'실제 인물의 의견이 아닙니다'·계기판·출처 링크, 종목 토론보다 앞. 뉴스가 없으면 예전 모습 그대로."""
    import investors as I
    import news_debate as N
    out = []
    evil = _news(7, '<img src=x onerror=alert(1)>', source="<b>x</b> - y")
    card = {f["id"]: f for f in _deck()}

    def view(who: str, stance: str, key: str = "one") -> dict:
        return {"who": who, "stance": stance, "text": _SAY.get(who, "기름값을 볼 겁니다."), "fact": card[f"{who}.{key}"]}
    news = {"at": "2026-12-23 09:20 KST", "mode": "ai", "wrap": {"one": "값부터 봅니다.", "ask": "괜찮을까요?"}, "items": [
        {"topic": "에너지·원자재", "title": "유가 <급등>", "what": "올랐습니다.", "split": "", "easy": "쉽게", "chain": ["유가가 <올랐습니다>", "운송비가 오르기 쉽습니다", "배달비가 오를 수 있습니다"],
         "src": [evil, {"kind": "report", "title": "글", "url": "../news/2026-12-22-글.html", "date": "2026-12-22", "source": "이 사이트 리포트"},
                 {"kind": "news", "title": "나쁜 주소", "url": "javascript:alert(1)", "source": "z", "date": ""}],
         "views": [view("buffett", "지켜봄"), view("soros", "경계"), dict(view("templeton", "기회"), fact={**card["templeton.one"], "value": "<b>9</b>곳", "line": [1, 2]})]}]}
    dive = {"date": "2026-12-23", "m": "KR", "t": "A", "code": "1", "name": "가", "by": "ai", "title": "쟁점", "lead": "이야기", "stances": [], "table": [],
            "rounds": [{"q": "물음", "lines": [{"who": "buffett", "to": None, "text": "말"}]}]}
    page = I.render_debate({"news": news, "dive": dive})
    for need in ("버핏이라면", "소로스라면", "템플턴이라면", "실제 인물의 의견이 아닙니다", "가상 대화 — 실제 인물의 발언이 아닙니다", 'href="#talk-news"', 'href="#talk-stock"',
                 "12월 23일 09:20 기준", "우리 리포트 12/22", "이 일이 번지는 길", "버핏의 숫자", "41곳", "낮을수록 조심할 때로 봅니다.", "다시 볼 때", "이 수가 바뀌면", "오늘을 한 줄로", "스스로 물어볼 것", 'class="nt-st bad"'):
        if need not in page:
            out.append(f"  [화면] '{need}' 가 없습니다")
    if page.count('class="nt-spark"') != 2:
        out.append(f"  [화면] 점이 셋 이상인 계기판에만 작은 선 그림을 그려야 합니다: {page.count('class=' + chr(34) + 'nt-spark')}개")
    if "<img src=x" in page or "javascript:" in page or "<급등>" in page or "<올랐습니다>" in page or "<b>9</b>" in page:
        out.append("  [화면] 기사 제목·주소와 모델이 쓴 글을 그대로 끼워 넣으면 안 됩니다")
    if page.index('id="talk-news"') > page.index('id="talk-stock"'):
        out.append("  [화면] 경제 뉴스가 종목 토론보다 앞에 와야 합니다")
    old = I.render_debate({"news": {**news, "wrap": {}, "items": [{k: v for k, v in dict(it, views=[{k: v for k, v in x.items() if k != "fact"} for x in it["views"]]).items() if k != "chain"} for it in news["items"]]}, "dive": dive})
    if "버핏이라면" not in old or "nt-way" in old or 'class="nt-g"' in old:
        out.append("  [화면] 계기판이 없던 예전 글도 그대로 보여 줘야 합니다")
    plain = I.render_debate({"dive": dive})
    if "talk-news" in plain or "talk-nav" in plain or 'id="talk-stock"' not in plain:
        out.append("  [화면] 뉴스가 없는 날에는 뉴스 칸과 이동 단추가 없어야 합니다")
    if N._source("ABC News - Breaking News, Latest News and Videos") != "ABC News":
        out.append("  [화면] 언론사 이름 뒤의 홍보 문구를 떼야 합니다")
    flat = N.spark([5.0, 5.0, 5.0])
    if "NaN" in flat or "<svg" not in flat or N.spark([1.0, 2.0]):
        out.append("  [화면] 값이 그대로여도 선 그림이 깨지지 않아야 합니다")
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
    saved = (I.OUT_JSON, I.OUT_HTML, N.build, I.render_page, I.news_board)
    before = {"generated_at": "2026-12-22 18:10 KST", "debate": [{"who": "host"}], "macro": {"facts": {}}, "picks": {"KR": {"buffett": [{"name": "기아차"}]}}}
    fresh = {"at": "2026-12-23 09:20 KST", "date": "2026-12-23", "mode": "ai", "items": [1]}
    seen: list = []
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            I.OUT_JSON, I.OUT_HTML = Path(tmp) / "a.json", Path(tmp) / "p" / "index.html"
            I.render_page = lambda res: "화면"
            N.build = lambda *a, **k: seen.append((a, k)) or fresh
            I.news_board = lambda res, today: ["계기판"]
            if I.refresh_news() != 0 or I.OUT_JSON.exists():
                out.append("  [뉴스만] 저장된 페이지가 없으면 아무것도 만들지 않아야 합니다")
            I.OUT_JSON.write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
            I.refresh_news()
            after = json.loads(I.OUT_JSON.read_text(encoding="utf-8"))
            if after != {**before, "news": fresh} or I.OUT_HTML.read_text(encoding="utf-8") != "화면":
                out.append(f"  [뉴스만] 뉴스 말고는 그대로 두고 페이지를 다시 그려야 합니다: {after}")
            if "기아차" not in seen[0][0][4] or seen[0][1].get("board") != ["계기판"]:
                out.append("  [뉴스만] 기사에 없는 회사를 거를 이름과 계기판을 넘겨야 합니다")

            def broken(*_a):
                raise OSError("막힘")
            I.news_board = broken
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                I.refresh_news()
            if seen[-1][1].get("board") != [] or "계기판 실패" not in err.getvalue():
                out.append("  [뉴스만] 계기판을 못 만들어도 멈추지 않아야 합니다")
            I.OUT_HTML.unlink()
            I.refresh_news()
            if I.OUT_HTML.exists():
                out.append("  [뉴스만] 바뀐 것이 없으면 다시 쓰지 않아야 합니다")
    finally:
        I.OUT_JSON, I.OUT_HTML, N.build, I.render_page, I.news_board = saved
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
