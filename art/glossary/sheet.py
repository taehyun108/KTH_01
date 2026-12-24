"""그린 그림을 한 장에 모아 본다: python sheet.py 칸수 폭 모음이름 그림이름…  (KIT_OUT 폴더에서 읽고 거기에 쓴다)"""
import os, sys
from PIL import Image, ImageDraw
OUT = os.environ.get("KIT_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")) + "/"


def sheet(names, cols, w, out):
    ims = []
    for n in names:
        i = Image.open(OUT + n + ".png").convert("RGBA"); b = Image.new("RGBA", i.size, "#ffffff"); b.alpha_composite(i); i = b.convert("RGB")
        i = i.resize((w, round(i.height * w / i.width)), Image.LANCZOS); ImageDraw.Draw(i).text((6, 4), n, fill="#d00"); ims.append(i)
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]; S = Image.new("RGB", (cols * (w + 8), sum(max(i.height for i in r) + 8 for r in rows)), "#888"); y = 0
    for r in rows:
        for j, i in enumerate(r): S.paste(i, (j * (w + 8), y))
        y += max(i.height for i in r) + 8
    S.save(OUT + out + ".png"); print(OUT + out + ".png", S.size)


if __name__ == "__main__": sheet(sys.argv[4:], int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
