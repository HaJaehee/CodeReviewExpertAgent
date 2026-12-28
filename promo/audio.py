"""홍보영상의 배경음악과 효과음을 합성해 영상에 얹는다. 외부 음원을 쓰지 않는다.

    python promo/audio.py            # dist/crex-promo-sound.mp4 + 음악·효과음 트랙 wav

시각은 전부 dist/crex-promo-cues.csv 에서 읽는다. 장면을 고치면 render.js 가 큐시트를
다시 만들고 소리도 따라간다. 소리를 정하지 않은 큐가 있으면 조용히 넘기지 않고 멈춘다.
필요한 것은 numpy 와 ffmpeg 뿐이다.
"""
import csv
import json
import re
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

SR = 48000
BEAT = 0.5  # 120BPM
DIST = Path(__file__).resolve().parent.parent / "dist"
rng = np.random.default_rng(142)
hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)
T = lambda d: np.arange(int(d * SR)) / SR


# ── 바탕 소리 ─────────────────────────────────────────────────────────
class Track:
    def __init__(self, dur):
        self.x = np.zeros((int((dur + 6) * SR), 2))

    def add(self, t, s, g=1.0, pan=0.0):
        """pan: -1 왼쪽 ~ 1 오른쪽. 에너지가 일정하도록 배분한다."""
        i = int(round(t * SR))
        if s.ndim == 1:
            a = (pan + 1) * np.pi / 4
            s = np.stack([s * np.cos(a), s * np.sin(a)], 1) * 1.2
        if i < 0:
            s, i = s[-i:], 0
        n = min(len(s), len(self.x) - i)
        self.x[i:i + n] += s[:n] * g


def band(x, lo=0, hi=24000, order=2):
    """주파수 영역의 완만한 대역 필터."""
    n = 1 << int(np.ceil(np.log2(len(x) + 2048)))
    f = np.fft.rfftfreq(n, 1 / SR) + 1e-6
    h = 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        h = h / np.sqrt(1 + (lo / f) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * (h if x.ndim == 1 else h[:, None]), n, axis=0)[:len(x)]


def fades(s, a=.002, r=.01):
    s = s.copy()
    na, nr = (max(1, min(len(s), int(k * SR))) for k in (a, r))
    s[:na] *= np.linspace(0, 1, na) if s.ndim == 1 else np.linspace(0, 1, na)[:, None]
    s[-nr:] *= np.linspace(1, 0, nr) if s.ndim == 1 else np.linspace(1, 0, nr)[:, None]
    return s


def reverb(x, sec, lo=250, hi=7000):
    t = T(sec)
    ir = np.stack([band(rng.standard_normal(len(t)) * np.exp(-6.2 * t / sec), lo, hi) for _ in range(2)], 1)
    ir /= np.sqrt((ir ** 2).sum(0))
    n = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * np.fft.rfft(ir, n, axis=0), n, axis=0)[:len(x)]


def swept(dur, f, amp, width=.45):
    """중심 주파수가 움직이는 바람 소리. f, amp 는 0~1 진행률의 함수."""
    N, H = 2048, 512
    n = int(dur * SR)
    out, win = np.zeros(n + N), np.hanning(N)
    fr = np.fft.rfftfreq(N, 1 / SR) + 1
    for i in range(0, n, H):
        u = i / n
        g = np.exp(-.5 * (np.log(fr / f(u)) / width) ** 2) * amp(u) / np.sqrt(f(u) / 1000)
        out[i:i + N] += np.fft.irfft(np.fft.rfft(rng.standard_normal(N)) * g) * win
    out = out[:n]
    k = SR // 20
    peak = np.sqrt(np.convolve(out ** 2, np.ones(k) / k, 'same').max())
    return fades(out / peak * .3, .01, .02)  # 가장 센 50ms 의 크기를 늘 같게


@lru_cache(None)
def saw(m, dur, cut, det=0.0):
    """배음을 더해 만든 톱니파. cut 위의 배음은 깎아 둔다."""
    t, f = T(dur), hz(m + det)
    s = np.zeros(len(t))
    for k in range(1, int(min(28, 12000 / f)) + 1):
        s += np.sin(2 * np.pi * f * k * t + k * k * 1.3) / k / (1 + (f * k / cut) ** 4) ** .5
    return s


def bell(m, d=1.2, bright=1.0):
    t, f = T(d), hz(m)
    s = np.exp(-4.5 * t / d) * np.sin(2 * np.pi * f * t)
    s += bright * (.35 * np.exp(-9 * t / d) * np.sin(2 * np.pi * f * 2.0 * t) + .16 * np.exp(-16 * t / d) * np.sin(2 * np.pi * f * 5.02 * t))
    return fades(s, .001, .03)


def thump(f0, f1, d, k=22):
    t = T(d)
    f = f1 + (f0 - f1) * np.exp(-k * t)
    return fades(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-5 * t / d), .001, .03)


def click(lo=1800, hi=7000, d=.03):
    t = T(d + .01)
    return fades(band(rng.standard_normal(len(t)), lo, hi) * np.exp(-t / d * 5), .0005, .004)


def key():
    return click(1500 + rng.random() * 900, 6500) * .9 + thump(260, 150, .04) * .5


def impact(size=1.0):
    n = len(T(2.2))
    s = thump(120, 34, 2.2, 14) * 1.1 * size
    s[:len(T(.25))] += band(rng.standard_normal(len(T(.25))), 100, 2600) * np.exp(-T(.25) * 22) * .5
    return s[:n] * .55


# ── 음악 ──────────────────────────────────────────────────────────────
# A 단조. 화음은 장면마다 으뜸화음에서 다시 시작해 컷이 곧 악구의 첫머리가 되게 한다.
CH = {"Am": (45, [57, 60, 64, 71]), "F": (41, [57, 60, 65, 67]), "C": (48, [55, 60, 64, 67]), "G": (43, [55, 59, 62, 69]),
      "Dm": (38, [57, 62, 65, 69]), "Em": (40, [55, 59, 64, 71]), "E": (40, [56, 59, 64, 71])}


def make_music(sc, dur):
    m, pad, plk = Track(dur), Track(dur), Track(dur)
    duck = np.ones(len(m.x))
    S = [s["t"] for s in sc]
    A, B, C, D, E_, F, G, H, I, J, K, L, M = S

    def kick(t, g=.62):
        m.add(t, thump(135, 46, .34, 30), g)
        i, d = int(t * SR), T(.30)
        duck[i:i + len(d)] = np.minimum(duck[i:i + len(d)], 1 - .55 * (1 - d / .30) ** 1.6)

    def hat(t, g=.05, d=.035):
        m.add(t, click(7000, 16000, d), g, .25)

    def snare(t, g=.16):
        s = band(rng.standard_normal(len(T(.2))), 900, 7500) * np.exp(-T(.2) * 26)
        m.add(t, s, g, -.08)

    def chord(t, name, d, g=.05, cut=900):
        for i, n in enumerate(CH[name][1]):
            for det, side in ((-.07, -.8), (.06, .8), (.0, 0)):
                s = saw(n, d + .7, cut * 1.8, det) * np.minimum(1, T(d + .7) / .35) * np.clip((d + .7 - T(d + .7)) / .7, 0, 1)
                pad.add(t, s, g * (.8 if i else 1), side * (.5 + .15 * i))

    def bass(t, name, g=.2, steps=8, d=.21):
        r = CH[name][0] - 12
        r = r + 12 if r < 29 else r
        for i in range(steps):
            x = T(d)
            s = (np.sin(2 * np.pi * hz(r) * x) + .5 * saw(r + 12, d, 900)) * np.exp(-x * 5)
            m.add(t + i * .25, fades(s, .004, .02), g * (.62 if i % 2 else .45))

    def arp(t, name, g=.06, pat=(0, 2, 1, 3, 2, 1, 3, 2), step=.125, n=16, up=12, cut=2600):
        for i in range(n):
            note = CH[name][1][pat[i % len(pat)]] + up + (12 if i % 16 in (6, 14) else 0)
            s = saw(note, .28, cut * 1.7) * np.exp(-T(.28) * 15)
            plk.add(t + i * step, fades(s, .002, .02), g * 1.35 * (1 if i % 4 == 0 else .7), .55 * np.sin(i * 1.9))

    def groove(t, bars, sn=True, hats=True, soft=1.0):
        for b in range(bars * 4):
            kick(t + b * BEAT, .46 * soft)
            if sn and b % 2:
                snare(t + b * BEAT, .24 * soft)
            if hats:
                for q in range(4):
                    hat(t + b * BEAT + q * .125, (.075, .05, .14, .05)[q] * soft)

    def riser(t, d, g=.35):
        m.add(t, swept(d, lambda u: 300 * 2 ** (4.6 * u), lambda u: u ** 2.2), g)

    def crash(t, g=.09):
        x = T(1.6)
        m.add(t, np.stack([band(rng.standard_normal(len(x)), 3500, 14000) * np.exp(-x * 3.2) for _ in range(2)], 1), g)

    def fill(t):  # 장면이 바뀌기 직전 한 박
        for i, g in enumerate((.12, .15, .19, .24)):
            snare(t + i * .125, g)

    def lead(t, notes, g=.075):
        for at, n in notes:
            plk.add(t + at, bell(n, 1.1, .8), g, .15 * np.sin(at * 3))

    # A: 낮은 지속음과 초침. 스크롤이 멈추는 순간 음악도 끊긴다.
    x = T(4.8)
    dr = (saw(33, 4.8, 260) + saw(33, 4.8, 260, .08)) * np.minimum(1, x / 1.2) * (.7 + .3 * np.sin(2 * np.pi * .5 * x))
    m.add(A, fades(dr, .01, .015), .13)
    for i in range(6):
        m.add(A + i * .5, click(3000, 9000, .02), .10, .4 if i % 2 else -.4)
    riser(A + 2.8, 2.0, .3)
    x = T(2.0)
    m.add(A + 6, fades(saw(33, 2.0, 200) * np.minimum(1, x / .1) * np.exp(-x * .7), .01, .2), .16)
    # B: 심장 박동이 빨라진다.
    b = B
    for g, st in ((.42, .5), (.42, .5), (.46, .5), (.46, .5), (.48, .25), (.48, .25), (.5, .25), (.5, .25), (.52, .125), (.52, .125), (.52, .125), (.52, .125)):
        kick(b, g); b += st
    x = T(3.5)
    m.add(B, fades((saw(34, 3.5, 420) + saw(33, 3.5, 420)) * (x / 3.5) ** 1.3, .02, .01), .12)
    riser(B + 1.5, 2.0, .34)
    # C: 이름. 화음이 처음 열린다.
    for i, c in enumerate(("Am", "F", "G")):
        chord(C + i * 2, c, 2, .05, 1100 + i * 200)
        if i:
            arp(C + i * 2, c, .04 + .01 * i, n=16)
    m.add(C, thump(60, 41, 3.0, 8), .30)
    riser(C + 4, 2, .16)
    # D, E: 박자가 들어온다.
    for t0, prog in ((D, ("Am", "F", "G")), (E_, ("Am", "C", "F"))):
        groove(t0, 3, sn=t0 == E_)
        for i, c in enumerate(prog):
            chord(t0 + i * 2, c, 2, .034, 1000); bass(t0 + i * 2, c, .19); arp(t0 + i * 2, c, .05)
    riser(E_ + 4, 2, .22)
    # F: 핵심 장면. 박자를 빼고 조이다가, 번호가 닫힌 뒤 한 박 비우고 푼다.
    x = T(3.8)
    m.add(F, fades((saw(33, 3.8, 380) + saw(45, 3.8, 700, .05) * .5) * (.45 + .55 * x / 3.8), .02, .01), .13)
    for i in range(15):
        plk.add(F + i * .25, fades(saw(69 + (i % 4 == 3), .2, 1500) * np.exp(-T(.2) * 20), .002, .02), .03 + .035 * i / 15, .6 * (-1) ** i)
    riser(F + 1.8, 2.0, .34)
    chord(F + 5.5, "F", 2.1, .042, 800)
    chord(F + 7.6, "C", 2.4, .055, 1500)
    arp(F + 7.6, "C", .04, n=16)
    riser(F + 8.6, 1.4, .2)
    # G, H: 본 박자. H 는 조금 어둡게.
    for i, c in enumerate(("Am", "F", "C", "G", "Am")):
        chord(G + i * 2, c, 2, .036, 1100); bass(G + i * 2, c, .2); arp(G + i * 2, c, .05)
    groove(G, 5)
    for i, c in enumerate(("Dm", "Am", "F", "E")):
        chord(H + i * 2, c, 2, .038, 900); bass(H + i * 2, c, .2); arp(H + i * 2, c, .042, pat=(0, 1, 2, 3, 2, 1, 0, 2), cut=1700)
    groove(H, 4)
    # I: 잔뜩 쌓았다가 덜어낸다. 칸이 떨어지는 순간부터 악기도 준다.
    groove(I, 1)
    chord(I, "Am", 2, .045, 1600); bass(I, "Am", .22); arp(I, "Am", .06)
    for i, c in enumerate(("F", "C", "G")):
        chord(I + 2 + i * 2, c, 2, .036, 900 + 200 * i); arp(I + 2 + i * 2, c, .045)
        if i:
            bass(I + 2 + i * 2, c, .17)
    groove(I + 4, 2, sn=False, soft=.85)
    # J, K, L: 밝게 열고 끝까지 민다.
    for t0, prog, cut in ((J, ("Am", "F", "C"), 1200), (K, ("F", "G", "Am"), 1500), (L, ("F", "C", "G", "E"), 1900)):
        for i, c in enumerate(prog):
            chord(t0 + i * 2, c, 2, .038, cut); bass(t0 + i * 2, c, .2); arp(t0 + i * 2, c, .052, cut=2600 + cut)
        groove(t0, len(prog), soft=.88 if t0 == K else 1)
    riser(L + 5.5, 2.5, .34)
    # 로고의 네 음(라 도 미 라)이 뒤로 갈수록 선율로 자란다
    lead(H + 4, ((0, 69), (.75, 72), (1.5, 76), (2, 74), (3, 71)), .05)
    lead(J, ((0, 69), (.75, 72), (1.5, 76), (2, 77), (2.75, 76), (3.5, 72), (4, 76), (5, 79)), .07)
    lead(K, ((0, 72), (.75, 76), (1.5, 81), (2, 79), (2.75, 74), (4, 76), (5, 72)), .055)
    lead(L, ((0, 69), (.5, 72), (1, 76), (1.5, 81), (2, 79), (3, 76), (4, 79), (4.5, 83), (5, 86), (5.5, 83), (6, 80), (6.5, 83), (7, 88)), .085)
    for t0 in (D, G, H, J, L):
        crash(t0)
    for t0 in (E_, H, J, K, L):
        fill(t0 - .5)
    # M: "침묵합니다" 에서는 정말로 침묵한다. 로고와 함께 마지막 화음만 남긴다.
    end = M + 2.6
    for n in (45, 57, 60, 64, 67, 71, 76):
        for det, side in ((-.06, -.7), (.06, .7)):
            x = T(3.6)
            pad.add(end, fades(saw(n, 3.6, 1500, det) * np.minimum(1, x / .05) * np.exp(-x * .75), .01, .5), .045, side)
    m.add(end, thump(60, 41, 3.0, 8), .34)

    # 침묵 구간은 잔향까지 재빨리 닫는다
    delay = np.zeros_like(plk.x)
    for i, g in ((1, .42), (2, .22), (3, .11)):
        k = int(.375 * i * SR)
        delay[k:] += plk.x[:-k, ::(-1 if i % 2 else 1)] * g
    wet = reverb(pad.x * .5 + (plk.x + delay) * .55, 2.6) * .55
    y = m.x + (pad.x + plk.x + delay + wet) * duck[:, None]
    t = np.arange(len(y)) / SR
    for a, z, rel in ((A + 4.8, A + 6, .02), (F + 4.95, F + 5.5, .12), (M, end, .22)):  # (닫는 시각, 다시 여는 시각, 닫는 시간)
        y *= np.where((t >= a) & (t < z), np.exp(-(t - a) / rel), 1)[:, None]
    return y


# ── 효과음 ────────────────────────────────────────────────────────────
# 음높이가 있는 소리는 모두 A 단조 음으로 골라 음악과 부딪히지 않게 한다.
def js_rnd(i):  # lib.js 의 rnd 와 같은 값. 화면의 카드와 소리의 시각을 맞춘다
    x = np.sin(i * 127.1 + 311.7) * 43758.5453
    return x - np.floor(x)


def make_sfx(cues, dur):
    d, w = Track(dur), Track(dur)  # w 는 잔향으로 보내는 몫

    def put(t, s, g=1.0, pan=0.0, wet=.0):
        d.add(t, s, g, pan)
        if wet:
            w.add(t, s, g * wet, pan)

    def whoosh(t, sec, f0, f1, g=.5, peak=.5, pan=0.0, wet=.25):
        put(t, swept(sec, lambda u: f0 * (f1 / f0) ** u, lambda u: np.interp(u, [0, peak, 1], [0, 1, 0]) ** 1.5), g, pan, wet)

    def typing(t, n, cps, g=.3, skip=()):
        for i in range(n):
            if i not in skip:
                put(t + (i + 1) / cps, key(), g * (.75 + .35 * rng.random()), .15, .05)

    def card(t):
        whoosh(t - .08, .4, 500, 2200, .3, .4, .35)
        put(t + .12, bell(76, .5, .6), .16, .35, .4); put(t + .24, bell(75, .7, .6), .16, .35, .4)  # 반음 어긋난 알림음 — 이 지적은 틀렸다

    def scroll(t):
        whoosh(t, 1.8, 350, 1500, .55, .5, -.2, .1)
        for i in range(214):  # 스크롤 위치 곡선의 역함수로 줄마다 하나씩
            u = (i + .5) / 214
            v = (u / 16) ** .2 if u < .5 else 1 - ((1 - u) / 16) ** .2
            if i % 3 == 0:
                put(t + v * 1.8, click(2500, 8000, .012), .10, -.35)

    def slam(t):
        put(t, impact(), .85, 0, .3); put(t, click(600, 5000, .08), .5, 0, .3)

    def nope(t):
        for n in (33, 39, 45):  # 감5도
            put(t, fades(saw(n, 1.3, 700) * np.exp(-T(1.3) * 3), .004, .1), .13, 0, .3)
        put(t, impact(.8), .5, 0, .2); whoosh(t + .05, .9, 1800, 220, .3, .7, .4)

    def cascade(t):
        for i in range(70):
            at = t + (0 if i == 11 else .02 + js_rnd(i) * 1.5)
            put(at, click(700 + 900 * js_rnd(i + 9), 5200, .03), .17, (i % 7 - 3) / 3.4, .12)
            if i % 5 == 0:
                put(at, thump(190, 95, .07), .16, (i % 7 - 3) / 3.4)
        put(t, bell(81, 1.0), .16, .35, .5)

    def suck(t):
        whoosh(t - .1, .5, 300, 5200, .75, .93, 0, .15)

    def logo(t):
        put(t, impact(1.1), .8, 0, .45); put(t, click(400, 9000, .12), .32, 0, .6)

    logo_n = iter((69, 72, 76, 81))  # 글자 넷 = 음 넷. 마지막 로고에서 다시 쓴다

    def letter(t):
        n = next(logo_n)
        put(t, bell(n, 1.6), .27, 0, .6); put(t, key(), .35)

    def stage(t, k):
        put(t, bell((69, 72, 76, 79, 81)[k - 1], .9), .22, (k - 3) / 3.2, .4); put(t, click(1200, 6000, .02), .22, (k - 3) / 3.2)

    def tag(t, n):
        add = 141 <= n <= 143
        put(t + .06, click(1400, 8000, .03), .5, -.4, .12)
        if add:
            put(t + .06, bell({141: 76, 142: 81, 143: 84}[n], .8), .20, -.3, .4)

    def spread(t):
        for i in range(90):
            put(t + (i / 90) ** .8 * .95, bell(rng.choice([69, 72, 76, 79, 81, 84]) + 12, .12, .3), .035, rng.random() * 1.8 - .9, .3)
        whoosh(t - .1, 1.1, 700, 3500, .2, .5)

    def alarm(t):
        for i in (0, .16):
            put(t + i, fades(saw(63, .12, 1800) + saw(57, .12, 1800), .003, .03), .10, 0, .25)

    def shutter(t):
        whoosh(t - .05, .8, 4500, 500, .4, .35, 0, .2)
        for i in range(46):
            put(t + i / 46 * .75, click(1600 - 18 * i, 6000 - 70 * i, .018), .15, rng.random() * 1.6 - .8, .1)
        put(t + .78, impact(1.1), .8, 0, .35)
        put(t + 1.3, thump(520, 130, .12, 30), .4, -.1, .3)  # 387 이 마지막으로 꺼지는 소리

    def gather(t):
        whoosh(t - .1, 1.1, 500, 2600, .3, .75, .2)
        for i, n in enumerate((76, 81, 84)):
            put(t + .72 + i * .08, bell(n, 1.0), .22, (i - 1) * .45, .4); put(t + .72 + i * .08, click(1500, 6000, .02), .2, (i - 1) * .45)

    def choose(t):
        for i, n in enumerate((72, 76, 79, 84)):
            put(t + i * .035, bell(n, 1.8), .17, (i - 1.5) * .25, .5)
        put(t, thump(180, 90, .12), .4)

    def stamp(t):
        put(t + .04, thump(210, 62, .2, 26), .85, -.1, .2); put(t + .04, click(500, 4200, .05), .55, -.1, .2)

    def no(t):
        for i, n in ((0, 64), (.11, 58)):
            put(t + i, fades(saw(n, .22, 1300) * np.exp(-T(.22) * 7), .003, .03), .20, .35, .25)

    def yes(t):
        for i, n in ((0, 76), (.1, 84)):
            put(t + i, bell(n, 1.1), .27, .35, .45)

    def trace(t, f0, f1, g=.3, p0=-.5, p1=.5):
        x = T(.8)
        f = f0 * (f1 / f0) ** (x / .8)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * x / .8) ** .7
        a = (p0 + (p1 - p0) * x / .8 + 1) * np.pi / 4
        put(t, np.stack([s * np.cos(a), s * np.sin(a)], 1), g * .42, 0, .4); whoosh(t, .8, f0 * 3, f1 * 3, g * .6)

    def hazard(t):
        for i in (0, .18, .36):
            put(t + i, fades(saw(69, .13, 2200) + saw(75, .13, 2200) * .6, .003, .03), .11, 0, .3)
        put(t, impact(.7), .5, 0, .2)

    def fill(t):
        for i in range(32):
            put(t + i * .02, bell(69 + i * .75, .12, .5), .13, -.9 + 1.8 * i / 31, .15)

    def collapse(t):
        for i in range(1, 32):
            at = t + (31 - i) * .018
            put(at + .25, thump(330 - 5 * (31 - i), 90, .1, 25), .14, -.9 + 1.8 * i / 31, .15)
        whoosh(t, 1.15, 2600, 160, .5, .45, 0, .2); put(t + .95, impact(), .6, 0, .3)

    def unfold(t):
        whoosh(t, .75, 500, 2800, .32, .6)
        for i, n in enumerate((69, 72, 76, 79, 81)):
            put(t + .62 + i * .1, bell(n, .8), .16, -.6 + i * .3, .4)

    def lock(t):
        put(t - .1, thump(240, 70, .22, 26), .7, 0, .25); put(t + .03, click(900, 6000, .06), .8, 0, .3); put(t + .15, click(1800, 7000, .03), .25, 0, .3)

    def zero(t):
        put(t, impact(), .75, .4, .35); put(t, bell(69, 1.8), .2, .5, .5); put(t, bell(76, 1.8), .16, .5, .5)

    def call(t):
        put(t, bell(88, .35), .2, .3, .3); put(t + .09, bell(83, .45), .18, .3, .3)

    def result(t):
        put(t - .1, bell(76, .5), .10, .3, .3); put(t, bell(72, 1.4), .2, .3, .45); put(t + .08, bell(79, 1.4), .2, .3, .45); put(t + .6, click(1500, 6000, .025), .25, .3, .1)

    def popup(t):
        put(t, thump(420, 210, .09, 30), .35, 0, .25); put(t + .05, bell(88, .5), .17, 0, .35); whoosh(t - .05, .35, 900, 2600, .22)

    def outro(t):
        put(t, impact(1.1), .8, 0, .5)
        for i, n in enumerate((69, 72, 76, 81)):
            put(t + i * .15, bell(n, 2.4), .25, 0, .6)

    table = [(r"리뷰 카드 등장", card), (r"타이핑 1\.4초", lambda t: typing(t, 22, 17, skip=(8,))), (r"빠른 스크롤", scroll), (r"214줄에서 멈춤", slam),
             (r"387번째 줄은 없습니다", nope), (r"쏟아짐", cascade), (r"빨려듦", suck), (r"로고 등장", logo), (r"글자 하나씩", letter),
             (r"단계 (\d) 켜짐", stage), (r"번호표 (\d+)", tag), (r"숫자판", spread), (r"387 경고", alarm), (r"셔터", shutter), (r"enum", gather), (r"142 선택", choose),
             (r"중복 도장", stamp), (r"카드 낙하", lambda t: whoosh(t, .8, 1500, 180, .45, .55, -.4)), (r"판정 No", no), (r"판정 Yes", yes),
             (r"옆 파일로", lambda t: trace(t - .2, 330, 880)), (r"nullptr 강조", lambda t: (put(t, bell(75, .9), .24, .5, .4), put(t, click(900, 5000, .03), .3, .5))),
             (r"돌아옴", lambda t: trace(t, 880, 262, .34, .5, -.5)), (r"위험 신호", hazard), (r"차오름", fill), (r"떨어짐", collapse), (r"펼쳐짐", unfold),
             (r"경계가 닫힘", lock), (r"외부 패키지 0", zero), (r"타이핑 0\.7초", lambda t: typing(t, 9, 13, .55)), (r"도구 호출", call), (r"결과 도착", result),
             (r"화면 등장", lambda t: whoosh(t - .15, .9, 300, 1600, .45, .4)), (r"로 확대", lambda t: whoosh(t + .05, 1.0, 400, 2400, .42, .5)), (r"창 열림", popup),
             (r"침묵합니다", lambda t: None), (r"로고 재등장", outro), (r"명령어 타이핑", lambda t: typing(t, 29, 26, .27))]
    for c in cues:
        for pat, fn in table:
            hit = re.search(pat, c["what"])
            if hit:
                fn(c["t"], *map(int, hit.groups()))
                break
        else:
            sys.exit(f"소리를 정하지 않은 큐입니다: {c['t']}초 {c['what']}")
    return d.x + reverb(w.x, 1.8, 300, 8000)


# ── 섞기 ──────────────────────────────────────────────────────────────
def rms_env(x, win=.05):
    k = int(win * SR)
    c = np.cumsum(np.pad((x ** 2).mean(1), (k, 0)))
    return np.sqrt(np.maximum(c[k:] - c[:-k], 0) / k)


def smooth(g, a=.02, r=.25, hop=240):
    """덕킹 이득을 부드럽게. 빨리 내려가고 천천히 돌아온다."""
    v, out = 1.0, []
    for x in g[::hop]:
        v += (x - v) * (1 - np.exp(-hop / SR / (a if x < v else r)))
        out.append(v)
    return np.interp(np.arange(len(g)), np.arange(len(out)) * hop, out)


def save(path, x):
    pcm = (np.clip(x, -1, 1) * 32767 + rng.random(x.shape) - .5).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(pcm.tobytes())


def loudness(path):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(e[e.rindex("{"):e.rindex("}") + 1])
    return float(j["input_i"]), float(j["input_tp"])


def limit(x, ceil):
    """앞을 내다보는 피크 리미터. 소리를 찌그러뜨리지 않고 순간 이득만 낮춘다."""
    pk, hop = np.abs(x).max(1), 48
    n = -(-len(pk) // hop)
    need = np.minimum(1, ceil / np.maximum(np.pad(pk, (0, n * hop - len(pk))).reshape(n, hop).max(1), 1e-9))
    look = 5  # 5ms
    need = np.min([np.roll(need, k) for k in range(-look, look + 1)], 0)
    v = np.ones(n)
    for i in range(1, n):
        v[i] = min(need[i], v[i - 1] + (1 - v[i - 1]) * .012)
    v = np.convolve(np.pad(v, 2, mode="edge"), np.ones(5) / 5, "valid")
    return x * np.interp(np.arange(len(pk)), np.arange(n) * hop + hop / 2, v)[:, None]


def main():
    rows = list(csv.DictReader((DIST / "crex-promo-cues.csv").open(encoding="utf-8-sig")))
    ev = [dict(t=float(r["시각(초)"]), scene=r["장면"], kind=r["종류"], what=r["내용"]) for r in rows]
    sc = [e for e in ev if e["kind"] == "장면"]
    cues = [e for e in ev if e["kind"] != "장면"]
    if len(sc) != 13:
        sys.exit(f"장면이 {len(sc)}개입니다. 음악은 13장면에 맞춰 짜여 있으니 make_music 을 함께 고치십시오.")
    dur = sc[-1]["t"] + float(sc[-1]["what"].rstrip("초"))
    n = int(dur * SR)
    music, sfx = make_music(sc, dur)[:n], make_sfx(cues, dur)[:n]
    music = band(music, 28, 17000) * .9
    # 효과음이 나는 동안 음악을 최대 5dB 물린다
    music = music * smooth(1 - .44 * np.clip(rms_env(sfx) / .07, 0, 1))[:, None]
    fade = np.interp(np.arange(n) / SR, [0, .05, dur - .8, dur - .02], [0, 1, 1, 0])[:, None]
    music, sfx = music * fade, sfx * fade
    # 온라인 영상의 통상 기준: -14 LUFS, 트루피크 -1dB 아래
    tmp = DIST / "_mix.wav"
    g = .5
    for _ in range(4):
        save(tmp, limit((music + sfx) * g, 10 ** (-2.6 / 20)))
        i, tp = loudness(tmp)
        if abs(i + 14) < .15:
            break
        g *= 10 ** ((-14 - i) / 20)
    print(f"음량 {i:.1f} LUFS, 트루피크 {tp:.1f} dBTP")
    save(DIST / "crex-promo-music.wav", music * g * .7)
    save(DIST / "crex-promo-sfx.wav", sfx * g * .7)
    out = DIST / "crex-promo-sound.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(DIST / "crex-promo.mp4"), "-i", str(tmp), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)], check=True)
    i, tp = loudness(out)
    print(f"영상에 넣은 뒤 {i:.1f} LUFS, 트루피크 {tp:.1f} dBTP")
    tmp.unlink()
    print(out)


if __name__ == "__main__":
    main()
