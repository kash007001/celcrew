#!/usr/bin/env python3
"""夜戏统一调色：把出图压成同一个晚上。python 要带 numpy、cv2。
用法: python night.py 输入图 输出.png [lo=20 chroma=1.45 cool=13]
      python night.py selftest
压暗部、把发灰的墙和石头推向月光蓝、提一点浓度；皮肤和灯火少动。
只救"差一点"的图。画错的（人像白天、月亮换边）要重画，不要靠它。"""
import sys
import cv2
import numpy as np


def grade(im, lo=20, chroma=1.45, cool=13):
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    # 每张图先看自己：远景太暗就提亮，颜色已经够浓就不再加浓
    p90 = np.percentile(L, 90)
    if p90 < 45:
        L = 100 * (L / 100) ** max(.6, np.log(.45) / np.log(p90 / 100))
    chroma = min(chroma, max(.8, 27 / np.hypot(A, B).mean()))
    p0, p50 = np.percentile(L, 3), np.percentile(L, 50)
    t = np.clip((L - p0) / (max(p50, p0 + 1) - p0), 0, 1)
    L2 = L - max(0, p0 - lo * 100 / 255) * (1 - t)
    grey = np.clip(1 - np.hypot(A, B) / 22, 0, 1) * np.clip((88 - L) / 12, 0, 1)
    warm = cv2.GaussianBlur(np.clip((B - 14) / 20, 0, 1), (0, 0), 18)
    w = cv2.GaussianBlur((grey * (1 - np.clip(warm * 1.6, 0, 1))).astype(np.float32), (0, 0), 1.2)
    # 皮肤和暖色少提，不然脸会发橙
    B2 = B * (1 + (chroma - 1) * (1 - .65 * np.clip((B - 5) / 15, 0, 1))) - cool * w
    A2 = A * (1 + (chroma - 1) * np.clip(1 - np.maximum(A, 0) / 40, 0, 1)) + 1.5 * w
    out = cv2.cvtColor(np.dstack([L2, A2, B2]).astype(np.float32), cv2.COLOR_LAB2BGR)
    return (np.clip(out, 0, 1) * 255).round().astype(np.uint8)


def selftest():
    im = np.zeros((60, 90, 3), np.uint8)
    im[:, :30], im[:, 30:60], im[:, 60:] = (90, 60, 50), (130, 128, 126), (150, 190, 240)  # 深蓝、灰墙、皮肤
    o = grade(im).astype(int)
    assert o[30, 5].sum() < im[30, 5].astype(int).sum(), "暗部没压下去"
    assert o[30, 40, 0] - o[30, 40, 2] > 8, "灰墙没变蓝"
    assert abs(o[30, 80] - im[30, 80].astype(int)).max() < 25, "皮肤动太多"
    dark = np.full((60, 90, 3), (70, 40, 25), np.uint8)
    dark[:, 40:55] = (100, 80, 60)
    assert grade(dark)[30, 47].sum() > dark[30, 47].astype(int).sum(), "太暗的远景没提亮"
    print("自检通过")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        im = cv2.imdecode(np.fromfile(sys.argv[1], np.uint8), 1)
        kw = {k: float(v) for k, v in (x.split("=") for x in sys.argv[3:])}
        cv2.imencode(".png", grade(im, **kw))[1].tofile(sys.argv[2])
