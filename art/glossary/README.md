# 용어집 그림 그리는 도구

만화 컷과 논문식 그림은 블렌더(파이썬 모듈 `bpy`)로 그립니다. 그림을 고칠 때만 필요하고, 사이트를 짓거나 배포할 때는 쓰지 않습니다.

```bash
python3.13 -m venv .venv && .venv/bin/pip install bpy==5.3.1 numpy Pillow fonttools brotli
KIT_Q=0.36 .venv/bin/python art/glossary/ep01.py ep01_3        # 초안(몇 초)
.venv/bin/python art/glossary/ep01.py ep01_3                   # 마지막 품질(한 장 30~60초)
.venv/bin/python art/glossary/sheet.py 3 560 모음 ep01_1 ep01_2  # 여러 장을 모아 보기
.venv/bin/python art/glossary/web.py ep01                      # site/glossary/img 와 marks 로 옮기기
python scripts/build_glossary.py
```

| 파일 | 내용 |
|---|---|
| `kit.py` | 재질·도형·조명·카메라·렌더링. `KIT_OUT`(저장 폴더) `KIT_Q`(크기·품질) |
| `cast.py` `props.py` `sets.py` | 등장인물, 소품, 배경 |
| `crystal.py` `parts.py` `cells.py` `plant.py` | 결정 구조, 셀 부품, 전지 단면, 공장 설비 |
| `epNN.py` | NN화의 만화 컷(`ep18.py` 는 부록 통상 말의 컷과 AMPC 단계 그림) |
| `figNN.py` | NN화의 논문식 그림. `mark(이름, 자리)` 로 이름표가 가리킬 곳을 남깁니다 |
| `jua/` `font.py` | 만화 글씨체(배달의민족 주아체, SIL OFL 1.1)와 글자 추리기 |

결정 구조는 논문에 실린 값으로 그렸습니다: 층상 산화물(R-3m), LiFePO₄(Pnma), LiMn₂O₄(Fd-3m), 흑연과 LiC₆, LaNi₅(P6/mmm). NFPP와 하드카본은 모식도입니다.
