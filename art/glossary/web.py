"""그린 PNG 를 사이트용 WebP 와 이름표 자리(json)로 옮긴다: python web.py [이름 앞부분 …]"""
import json, os, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent
F, O, K = Path(os.environ.get("KIT_OUT", HERE / "out")), ROOT / "site/glossary/img", ROOT / "content/glossary/marks"
tot = 0
for p in sorted(F.glob("*.png")):
    if sys.argv[1:] and not any(p.stem.startswith(a) for a in sys.argv[1:]): continue
    im = Image.open(p)
    if p.stem.startswith(("sp_", "who_")): im.save(O / f"{p.stem}.webp", quality=88, method=6)      # 캐릭터·알갱이는 바탕을 비워 둔다
    else:
        if im.mode == "RGBA": b = Image.new("RGBA", im.size, "#ffffff"); b.alpha_composite(im); im = b
        im.convert("RGB").save(O / f"{p.stem}.webp", quality=84 if p.stem.startswith("f") else 80, method=6)
    j = p.with_suffix(".json")
    if j.exists(): (K / j.name).write_text(json.dumps(json.loads(j.read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    tot += (O / f"{p.stem}.webp").stat().st_size
print("옮긴 그림 합계", tot // 1024, "KB")
