"""제목·짧은 설명만으로 <무엇부터 볼지>를 한 번에 정한다 — 후보 수십 건에 호출 한 번.

왜 필요한가 (2026-12-22 실측, 12/14~22 실행 로그)
  예전에는 설명글이 200자만 넘으면 후보 <한 건마다> 1만 2천 자짜리 리포트 프롬프트를 보냈다.
  8일 동안 255번 불러 리포트가 된 것은 11건이다. 나머지는 '무관'이거나 근거부족이었는데,
  그 '무관'은 <내용을 모르겠다>는 뜻이라 영상을 보면 거의 다 뒤집혔다(57건 중 56건).
  돈은 돈대로 쓰고, 틀린 판정이 7일짜리 차단으로 남아 멀쩡한 영상을 묻었다.

  그래서 질문을 바꾼다. "이 영상이 무슨 내용인가"가 아니라 "제목만 봐도 산업·경제와 <명백히>
  무관한가, 아니면 얼마나 가까운가". 이 정도는 한 줄씩 묶어 한 번에 물을 수 있다.

점수
  3  배터리·전기차·ESS·전력·핵심광물·통상을 직접 다룸
  2  그 밖의 산업·기업·증시·금리·환율·부동산·정책 등 경제 이야기
  1  제목만으로는 모르겠음 (인물 인터뷰, 날짜만 적힌 방송 등)
  0  명백히 무관 (요리·종교·연예·스포츠·여행·예술·순수 과학·개인 신변)

누가 매기나 (2026-12-24)
  한도가 따로인 3.1 Lite(generate_report.PAST_MODEL)에게 먼저 묻고, 막히면 주력 모델이 받는다. 이미 점수가 있는 80편을 둘에게
  다시 물었더니 74편이 같았고, 주력 모델이 제 점수와 다시 맞은 것은 67편이었다 — 모델 차이가 평소 흔들림보다 작다.

0 만 뒤로 미룬다. 확신이 없으면 1 이므로 영상을 열어 보고 판단한다.
호출이 실패하면 빈 결과를 돌려주고, 파이프라인은 점수 없이 예전 순서대로 돈다.
"""
from __future__ import annotations

import json
import re
import sys

CHUNK = 80              # 한 번에 물을 후보 수
DESC_CHARS = 90         # 후보마다 붙일 설명글 길이(홍보 문구를 걷어 낸 뒤)
UNKNOWN = 1

RULES = """너는 경제·산업 브리핑 사이트의 편집자다. 유튜브 영상 목록을 보고, 배터리 업계 사람이
볼 만한 순서를 정한다. 각 줄의 번호마다 점수 하나를 매겨라.

3 = 배터리·전기차·ESS·전력망·데이터센터 전력·핵심광물·관세/통상을 직접 다룬다
2 = 그 밖의 경제 이야기다 (기업·산업·반도체·증시·금리·환율·유가·부동산·가상자산·정책·국제 정세)
1 = 제목만으로는 알 수 없다 (출연자 이름만 있음, 날짜만 있는 방송, 모호한 제목)
0 = 제목만 봐도 경제·산업과 <명백히> 무관하다 (요리·종교·연예·스포츠·여행·미술·문학·건강·우주·개인 이야기)

조금이라도 애매하면 0 이 아니라 1 이다. 경제 채널의 종합 방송(예: "[26.12.21 전체보기]")은 2 다.
JSON 객체 하나만 출력하라. 예: {"1": 2, "2": 0, "3": 3}"""

# 마지막 실행 결과 한 줄 — 실행 끝 요약에 싣는다.
LAST = "미실행"


def _line(i: int, c: dict) -> str:
    from generate_report import _meaningful
    desc = _meaningful(c.get("description"))[:DESC_CHARS]
    return f"{i}. [{c.get('channel', '')}] {(c.get('title') or '')[:110]}" + (f" — {desc}" if desc else "")


def build_prompt(cands: list[dict]) -> str:
    return RULES + "\n\n--- 목록 ---\n" + "\n".join(_line(i, c) for i, c in enumerate(cands, 1))


def parse(text: str, n: int) -> dict[int, int]:
    """모델 응답 → {번호: 점수}. 형식이 조금 달라도 건질 수 있는 만큼 건진다."""
    out: dict[int, int] = {}
    for k, v in re.findall(r'"?(\d{1,3})"?\s*:\s*"?([0-3])"?(?!\d)', text or ""):
        i = int(k)
        if 1 <= i <= n:
            out[i] = int(v)
    return out


def rank(cands: list[dict]) -> dict[str, int]:
    """{video_id: 점수}. 못 매긴 후보는 빠져 있다(호출자는 UNKNOWN 으로 본다)."""
    global LAST
    from google.genai import types
    import generate_report as g

    scores: dict[str, int] = {}
    calls = chars = 0
    for s in range(0, len(cands), CHUNK):
        part = cands[s:s + CHUNK]
        prompt = build_prompt(part)
        try:
            client = g._get_client()
            resp = g._generate(client, g.past_model() or g._resolve_model(client), types, prompt, max_retries=3)
        except Exception as exc:  # noqa: BLE001 — 선별은 거들 뿐이다. 실패해도 수집은 계속한다.
            print(f"  [선별] 실패 — {exc.__class__.__name__}: 점수 없이 진행합니다", file=sys.stderr)
            break
        calls += 1
        chars += len(prompt)
        got = parse(resp.text or "", len(part))
        for i, c in enumerate(part, 1):
            if i in got:
                scores[c["video_id"]] = got[i]
    dist = {k: sum(1 for v in scores.values() if v == k) for k in (3, 2, 1, 0)}
    LAST = (f"{len(scores)}/{len(cands)}건 · 호출 {calls}회 {chars:,}자 "
            f"(직접 {dist[3]} · 경제 {dist[2]} · 모름 {dist[1]} · 무관 {dist[0]})")
    print(f"  [선별] {LAST}")
    return scores


if __name__ == "__main__":      # 형식 확인용(호출 없음)
    demo = [{"video_id": "a", "channel": "삼프로TV", "title": "2차전지 반등의 조건", "description": ""}]
    print(build_prompt(demo))
    print(json.dumps(parse('{"1": 3}', 1)))
