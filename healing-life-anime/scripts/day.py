"""白天戏统一调色（傍晚、清早）：灰墙灰石的暗面推向青紫，颜色加到够浓，皮肤少动。
用法: python3 day.py 输入 输出.png [goal=24 cool=9]      自检: python3 day.py selftest
调完用 check_stills.py 量，夜戏改用 night.py。"""
import sys
import cv2
import numpy as np


def grade(im, goal=24, cool=9):
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    grey = np.clip(1 - np.hypot(A, B) / 24, 0, 1)
    w = cv2.GaussianBlur((grey * np.clip((68 - L) / 25, 0, 1)).astype(np.float32), (0, 0), 1.2)
    A, B = A + 2 * w, B - cool * w
    C = np.hypot(A, B)
    skin = np.clip((A - 6) / 8, 0, 1) * np.clip((B - 8) / 8, 0, 1) * np.clip((L - 60) / 12, 0, 1)
    k = np.clip(goal / max(C.mean(), 1e-3), 1, 1.9)
    g = 1 + (k - 1) * (1 - .7 * skin) * np.clip(1.25 - C / 70, .2, 1)
    out = cv2.cvtColor(np.dstack([L, A * g, B * g]).astype(np.float32), cv2.COLOR_LAB2BGR)
    return (np.clip(out, 0, 1) * 255).round().astype(np.uint8)


def selftest():
    im = np.zeros((60, 90, 3), np.uint8)
    im[:, :30], im[:, 30:60], im[:, 60:] = (120, 122, 124), (110, 140, 100), (150, 190, 240)  # 灰石、淡绿、皮肤
    o = grade(im).astype(int)
    assert o[30, 10, 0] - o[30, 10, 2] > 4, "灰石暗面没变冷"
    assert np.ptp(o[30, 45]) > np.ptp(im[30, 45].astype(int)), "淡绿没加浓"
    assert abs(o[30, 80] - im[30, 80].astype(int)).max() < 25, "皮肤动太多"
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
