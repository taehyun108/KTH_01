"""통상현황 만화 글감에 나오는 글자만 추려 site/trade/jua.woff2 를 만든다(글씨체: 배달의민족 주아체, SIL OFL 1.1 — site/glossary/jua-LICENSE.txt).
새 글자가 생기면 회귀 검사(check_trade_comic)가 알려 준다:  pip install fonttools brotli && python art/trade/font.py"""
import re, sys
from pathlib import Path
from fontTools import subset
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent
spare = "".join(chr(c) for c in range(0x20, 0x7f)) + "‘’“”…·—–−→×%₂"
# 매주 숫자와 날짜, 짧은 말이 바뀐다 — 통상현황 본문의 글자를 모두 넣어 두면 대사를 고쳐도 글씨체가 섞이지 않는다
text = (ROOT / "content/trade/comic.txt").read_text(encoding="utf-8") + re.sub(r"<[^>]+>", "", (ROOT / "site/trade/index.html").read_text(encoding="utf-8"))
ch = "".join(sorted({c for c in text if "가" <= c <= "힣"} | set(spare)))
(HERE / "chars.txt").write_text(ch, encoding="utf-8"); out = ROOT / "site/trade/jua.woff2"
subset.main([str(ROOT / "art/glossary/jua/jua-korean-400-normal.woff2"), f"--text-file={HERE / 'chars.txt'}", "--flavor=woff2", "--layout-features=*", f"--output-file={out}"])
print(len(ch), "글자", out.stat().st_size // 1024, "KB")
