"""그린 PNG 를 site/trade/img 의 WebP 로 옮긴다: KIT_OUT=그린폴더 python art/trade/web.py [이름 앞부분 …]"""
import os, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent; O = HERE.parent.parent / "site/trade/img"; O.mkdir(parents=True, exist_ok=True); tot = 0
for p in sorted(Path(os.environ.get("KIT_OUT", HERE / "out")).glob("tc*.png")):
    if sys.argv[1:] and not any(p.stem.startswith(a) for a in sys.argv[1:]): continue
    Image.open(p).convert("RGB").save(O / f"{p.stem}.webp", quality=80, method=6); tot += (O / f"{p.stem}.webp").stat().st_size
print("옮긴 그림 합계", tot // 1024, "KB")
