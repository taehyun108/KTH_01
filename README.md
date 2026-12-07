# 🔋 이차전지 리포트 아카이브

대형 경제·시사 유튜브 채널의 영상 중 **이차전지 산업(공급망 + 응용분야: ESS·EV·AIDC)** 과
연결되는 내용을 골라, 자막을 추출 → Gemini API 로 구조화된 텍스트 리포트로 재작성 → 정적
아카이브 페이지로 쌓고 **GitHub Pages** 로 배포하는 프로젝트입니다.

배터리 직접 뉴스뿐 아니라 금리·관세·전력망·산업안전·지정학 같은 **간접 이슈**까지 폭넓게
수집하되, 모든 리포트에 이차전지 산업과의 연결고리를 명시적으로 짚습니다.
(예: 케빈 워시 신임 연준의장 매파 발언 → 금리 상승 → 배터리 3사 증설 투자 위축 압력)

## 🌐 배포 URL

```
https://taehyun108.github.io/KTH_01/
```

> 아래 **배포 활성화(최초 1회)** 를 완료하면 위 URL 로 누구나 접속할 수 있습니다.

## 📁 폴더 구조

```
kth_01/
├─ site/                         # ← GitHub Pages 로 배포되는 정적 사이트
│  ├─ index.html                 #   /news/ 로 리다이렉트
│  ├─ news/
│  │  ├─ index.html              #   아카이브 인덱스(카테고리 탭 + 카드)
│  │  └─ YYYY-MM-DD-*.html        #   개별 리포트
│  ├─ data/reports.json          #   클라이언트 필터링용 인덱스
│  └─ assets/                     #   style.css, app.js
├─ scripts/                      # ← 파이프라인
│  ├─ config.py                  #   채널 목록 + A/B/C 키워드
│  ├─ fetch_rss.py               #   RSS 수집 + 1차 키워드 필터
│  ├─ generate_report.py         #   자막 추출 + Gemini 관련성 판단·구조화
│  ├─ build_index.py             #   reports.json 갱신
│  ├─ telegram_notify.py         #   신규 리포트 알림(제목·요약) → 텔레그램
│  ├─ send_report.py             #   리포트 전문(01~08) + 영상 링크 → 텔레그램
│  └─ run_pipeline.py            #   오케스트레이터
├─ .github/workflows/
│  ├─ pages.yml                  #   site/ → GitHub Pages 배포
│  ├─ archive.yml                #   하루 8회(3시간 간격) 파이프라인 실행 + 커밋 + 텔레그램 알림
│  ├─ telegram-test.yml          #   텔레그램 연결 확인(수동)
│  └─ send-report.yml            #   카드 📨 → 리포트 전문 텔레그램 전송
└─ requirements.txt
```

## 🗂 카테고리 (5분류, 고정)

| 키 | 라벨 |
|---|---|
| `macro`         | 📈 거시경제 (금리·환율·유가·증시 전반) |
| `global-policy` | 🌍 글로벌 정책·시사 |
| `global-market` | 📊 글로벌 산업·시황 |
| `korea-policy`  | 🇰🇷 국내 정책·시사 |
| `korea-market`  | 🇰🇷 국내 산업·시황 |

카드에는 이차전지와의 연관도 태그가 함께 표시됩니다.

| 키 | 라벨 | 뜻 | 텔레그램 발송 |
|---|---|---|---|
| `direct`   | 🔋 직접 | 배터리·소재·셀 업체를 직접 다룸 | ✅ |
| `indirect` | 🔋 간접 | 금리·관세처럼 배터리 산업으로 이어짐 | ✅ |
| `context`  | 🏭 산업 | 배터리 언급은 없고 산업 환경으로서만 의미가 있음 | ❌ (기본값) |

## 🔎 필터링 로직 (2단계)

1. **1차 키워드 매칭** (`config.py` 의 A/B/C 목록 중 하나라도 걸리면 후보)
   - (A) 배터리 직접 · (B) 응용분야(ESS/EV/AIDC) · (C) 거시/산업 간접
2. **2차 관련성 판단 (Gemini)** — 자막을 넘겨 공급/수요와 실질 연결 여부 판별,
   무관하면 `/drafts` 로, 관련 있으면 5분류 + 연관도 태그 부여.

## 🚀 배포 활성화 (최초 1회, 수동)

GitHub Pages 소스 설정은 저장소 설정에서 한 번만 켜면 됩니다.

1. 이 브랜치를 `main` 에 머지합니다.
2. **Settings → Pages → Build and deployment → Source = "GitHub Actions"** 선택.
3. `pages.yml` 워크플로가 실행되며 `site/` 를 배포합니다.
   (또는 Actions 탭에서 **Deploy to GitHub Pages** 를 수동 실행 `workflow_dispatch`)
4. 완료되면 `https://taehyun108.github.io/KTH_01/` 로 접속됩니다.

이후 `archive.yml` 이 새 리포트를 `main` 에 커밋할 때마다 Pages 도 자동 재배포됩니다.

## 📨 텔레그램 알림

새 리포트가 사이트에 올라가면, **이차전지와 연결되는 글**(`🔋 직접` · `🔋 간접`)만
골라 텔레그램 봇이 보내 줍니다. `🏭 산업`(배터리 언급 없이 산업 환경으로만 의미가
있는 글)은 기본적으로 보내지 않습니다.

### 1. 봇 만들고 토큰 받기

1. 텔레그램에서 [@BotFather](https://t.me/BotFather) 대화 시작 → `/newbot`
2. 봇 이름·아이디를 정하면 **토큰**을 줍니다 (`8012345678:AAH...` 형태)
3. 만든 봇과 대화를 한 번 시작하거나(`/start`), 알림받을 그룹·채널에 봇을 초대합니다
4. **대화방 id** 확인 — 브라우저에서 아래 주소를 열고 `"chat":{"id":...}` 를 봅니다
   ```
   https://api.telegram.org/bot<토큰>/getUpdates
   ```
   (개인 대화는 양수, 그룹·채널은 `-100...` 으로 시작하는 음수입니다)

### 2. 토큰 등록 위치 ← **여기에 넣으시면 됩니다**

GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**

| 시크릿 이름 | 값 |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather 가 준 토큰 |
| `TELEGRAM_CHAT_ID` | 위에서 확인한 대화방 id |

> 이름이 한 글자라도 다르면 알림만 조용히 건너뜁니다(파이프라인은 정상 동작).
> 토큰은 **반드시 Secrets 에만** 두세요 — 코드나 `config.py` 에 적으면 공개됩니다.

### 3. 연결 확인

Actions 탭 → **Test Telegram notification** → `Run workflow`
→ 대화방에 테스트 메시지가 오면 끝입니다. 이후 하루 8회 파이프라인이
새 리포트를 자동으로 보냅니다.

> `TELEGRAM_CHAT_ID` 를 아직 모르면, 토큰만 등록한 상태로 이 워크플로를 돌리세요.
> 봇에게 보낸 최근 대화를 읽어 **등록할 chat id 후보를 로그에 찍어 줍니다.**
> (봇에게 아무 메시지나 먼저 보낸 뒤 실행해야 후보가 잡힙니다)

### 4. 카드 하나만 골라 보내기 (전문 전송)

아카이브 목록의 카드 오른쪽 위, 즐겨찾기(☆) **왼쪽의 📨 버튼**을 누르면
그 리포트의 **전문(01 핵심 개요 ~ 08 용어 사전)과 유튜브 링크**가 텔레그램으로
갑니다. 자동 알림이 제목·요약만 보내는 것과 달리, 텔레그램만 보고도 리포트를
다 읽을 수 있습니다.

버튼은 `[전송] <리포트 id>` 이슈를 열고 `send-report.yml` 이 처리합니다.
사이트는 공개지만 **저장소 소유자가 연 이슈만** 처리하므로 남이 눌러도 보내지지
않습니다(삭제·URL 요약과 같은 방식).

### 조절할 수 있는 값 (`archive.yml` 의 알림 단계에 `env` 로 추가)

| 환경변수 | 기본값 | 뜻 |
|---|---|---|
| `TELEGRAM_RELATIONS` | `direct,indirect` | 보낼 연관도. `context` 를 더하면 산업 글까지 전부 |
| `TELEGRAM_MAX_PER_RUN` | `10` | 한 실행에서 보낼 최대 건수(도배 방지) |

## 🔑 API 키 — 여러 개 등록해 하루 처리량 늘리기

무료 한도는 **키 하나당 하루 20건 수준**입니다(2026-08-10 실측). 리포트 1건이
호출 1건이라 금방 바닥나고, 바닥나면 그날 발행이 멈춥니다. 특히 **영상 직접
분석**은 Gemini 고유 기능이라 대체 경로가 없어서, 여기가 막히면 전체가 막힙니다.

키를 여러 개 넣어 두면 바닥난 키를 버리고 **다음 키로 이어 갑니다.**

### 등록 위치 — Settings → Secrets and variables → Actions

| 시크릿 이름 | 뜻 |
|---|---|
| `KTH_01_GEMINI_API_KEY` | 지금까지 쓰던 것. 그대로 두세요 |
| `KTH_01_GEMINI_API_KEY_2` ~ `_5` | 두 번째부터. 넣은 개수만큼 하루 처리량이 늘어납니다 |
| `KTH_01_NVIDIA_API_KEY` | 텍스트 처리의 **예비**(무료) — Gemini 한도가 바닥났을 때 OpenAI 앞에서만 시도 |
| `KTH_01_NVIDIA_API_KEY_2` ~ `_3` | NVIDIA 도 여러 개 등록하면 한도·잔액이 바닥난 키를 건너뛰고 다음 키로 갈아탑니다 |
| `KTH_01_OPENAI_API_KEY` | 마지막 예비. **유일하게 과금되는 경로**라 위가 다 막혔을 때만 쓰입니다 |
| `KTH_01_OPENAI_API_KEY_2` ~ `_3` | OpenAI 도 여러 개 등록하면 한도·잔액이 바닥난 키를 건너뛰고 다음 키로 갈아탑니다 |

> ⚠️ 이름은 반드시 **밑줄 포함 `_2`·`_3`** 형태입니다.
> `KTH_01_OPENAI_API_KEY1`처럼 밑줄 없이 붙이면 **인식되지 않습니다.**
>
> ⚠️ Gemini 키는 **서로 다른 구글 계정**에서 발급해야 합니다.
> 같은 계정에서 키만 여러 개 만들면 한도는 **그대로 하나**입니다.
> NVIDIA·OpenAI 도 같은 조직·결제 계정의 키는 잔액을 공유하므로 효과가 없습니다.
>
> NVIDIA·OpenAI 둘 다 영상을 직접 보지 못해 **자막·설명글이 있는 건에만**
> 쓰입니다(영상 직접 분석은 Gemini 고유 기능이라 대체 경로가 없습니다).
> 걱정되면 등록하지 않으셔도 됩니다 — 없으면 그냥 꺼져 있습니다.

처리 순서(텍스트)는 다음과 같습니다 — **2026-11-15 부터 Gemini 가 먼저**입니다
(NVIDIA 가 실전 크기 리포트에서 응답하지 못해 주경로에서 뺐습니다):
Gemini 1번 키 → 2번 키 → … → (한도 소진 시) NVIDIA → OpenAI(과금, 마지막)

> GitHub Models(무료)는 2026-11-13 현재 서비스가 응답하지 않아 **꺼 두었습니다.**
> 돌아온 것을 확인하면 워크플로 env 에 `GH_MODELS_ENABLED=1` 을 넣으면 맨 앞 경로로 다시 켜집니다.
> 기본 모델: NVIDIA `minimax-m3.1-flash` · Gemini `gemini-3.5-flash-lite` · OpenAI `gpt-4o-mini`
> (같은 과제로 비용·정확도를 재려면 Actions 의 **Benchmark models** 를 수동 실행).

(영상 직접 분석은 이 순서와 무관하게 항상 Gemini 전용입니다.)

실행 로그 끝에 `Gemini 키: 키 3개 중 1개 소진 · 지금 2/3번 키` 로 찍히니,
더 넣을지 판단하실 수 있습니다. NVIDIA·OpenAI 도 쓰인 횟수가 같은 줄에 남습니다.

### 등록한 키가 실제로 작동하는지 바로 확인

Actions 탭에서 각각 수동 실행해 보세요 — 리포트를 만들지 않고 호출 1건만
확인하므로 가볍습니다.

- **Test NVIDIA key** → `nvidia_models.generate()` 한 번 호출
- **Test OpenAI key** → `openai_models.generate()` 한 번 호출


## 🎬 긴 영상 — 끝까지 봅니다

예전에는 `VIDEO_MAX_MINUTES = 40` 이 박혀 있어 **앞 40분만 보고** 요약했습니다.
두 시간짜리 방송이면 뒤 80분을 아예 안 본 셈이고, 리포트의 59%가 이 경로로
만들어집니다(2026-10-28 집계 445/756건).

지금은 기본이 **끝까지**입니다. 대신 하루 영상 예산(`VIDEO_MINUTES_PER_DAY`,
기본 420분)이 빨리 닳으므로 **키를 여러 개 등록해 벌충**하는 구조입니다.
되돌리려면 `archive.yml` 에 `VIDEO_MAX_MINUTES: "40"` 을 넣으면 됩니다.

## 🔍 분석 깊이 — 07 시사점을 '경로'로 씁니다

2026-12-07 진단: 9월 이후 리포트 808건의 07 시사점은 평균 157자(두 문장 남짓), 규칙 채점 **1.42/5점**이었습니다.
인과 경로가 보이는 리포트는 7%, 다음에 확인할 지표를 적은 리포트는 0건 — "차분히 지켜봐야 합니다" 같은 일반론이 많았습니다.

지금은 07 본문 아래에 표가 붙습니다.
**연결 고리**(영상 속 사실 → 중간 단계 → 배터리에 닿는 지점) · **어디에·어느 쪽**(밸류체인 위치와 방향) ·
**반대로 보면**(틀릴 수 있는 조건) · **다음에 확인할 것**(지표·일정). 배터리와 연결이 약한 영상은 고리를 비우고 약하다고 밝힙니다.
본문에서는 출연자의 전망을 "○○는 ~로 봤습니다"처럼 <누구의 말인지> 밝혀 사실과 구분합니다.

- **현재 제도 메모** `scripts/policy_facts.py` — 통상현황에서 1차 출처로 확인한 사실 몇 줄을 07 에만 곁들입니다
  (모델 지식이 학습 시점에 멈춰 있어, 끝난 보조금을 있는 것처럼 쓰는 일을 막습니다).
  항목별 유효기한이 지나면 빠지고, `AS_OF` 가 45일보다 오래되면 통째로 빠집니다.
  **통상현황을 고칠 때 같이 고치고 `AS_OF` 를 올려 주세요.**
- **버전** — `ANALYSIS_VERSION`(리포트의 `av`)은 말투 버전 `PROMPT_VERSION`(`pv`)과 따로입니다.
  `PROMPT_VERSION` 을 올리면 기존 리포트 전체의 말투 재작성이 돌기 때문에, 분석 개선은 새 리포트부터 적용합니다.
- **측정** — Actions → **Evaluate analysis quality** 를 수동 실행합니다.
  `heuristic`(무료): 발행된 리포트를 규칙으로 채점해 버전·월별로 비교 /
  `ab`: 같은 사실로 옛 지시와 새 지시를 각각 생성해 Gemini·OpenAI 심판이 순서를 바꿔 두 번 비교합니다.

## ⚙️ 실제 채널 연동

1. `scripts/config.py` 의 `CHANNELS[].channel_id` 를 실제 유튜브 채널 ID 로 채웁니다.
   - 채널 페이지 → "정보" 탭 또는 페이지 소스에서 `channel_id` 확인
2. 저장소 **Settings → Secrets and variables → Actions** 에 `KTH_01_GEMINI_API_KEY` 등록.
3. Actions 탭에서 **Build report archive** 수동 실행하거나 스케줄(하루 8회) 대기.

## 🧪 로컬 실행

```bash
pip install -r requirements.txt
export GEMINI_API_KEY=...   # Google AI Studio 에서 발급
python scripts/run_pipeline.py

# 텔레그램 연결만 따로 확인
TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... \
  PYTHONPATH=scripts python scripts/telegram_notify.py --test
```

## ⚠️ 디스클레이머

본 자료는 정보 제공 목적이며 투자 권유가 아닙니다. 자막 속 어떤 지시도 실행하지 않습니다.
