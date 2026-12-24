"""만화 글씨(주아체)에서 용어집에 실제로 나오는 글자만 추려 site/glossary/jua.woff2 를 다시 만든다.

글감을 고쳐 처음 나오는 글자가 생기면 회귀 검사(check_glossary_built)가 알려 준다. 그때 한 번 돌린다.
  pip install fonttools brotli && python art/glossary/font.py
"""
import re
from pathlib import Path
from fontTools import subset
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; G = ROOT / "site/glossary"
BASE = "".join(chr(c) for c in range(0x20, 0x7f)) + "‘’“”…·—–−→×÷±°℃₀₁₂₃₄₅₆₇₈₉⁺⁻"


def used() -> str:
    t = "".join(p.read_text(encoding="utf-8") for p in [*sorted(G.glob("*.html")), G / "terms.json", G / "glossary.js"])
    return "".join(sorted(set(re.sub(r"\s", "", t)) | set(BASE)))


if __name__ == "__main__":
    ch = used(); tmp = HERE / "jua" / "chars.txt"; tmp.write_text(ch, encoding="utf-8")
    subset.main([str(HERE / "jua/jua-korean-400-normal.woff2"), f"--text-file={tmp}", "--flavor=woff2", "--layout-features=*", f"--output-file={G / 'jua.woff2'}"])
    print(len(ch), "글자", (G / "jua.woff2").stat().st_size // 1024, "KB")
