#!/usr/bin/env python3
"""Animated ADME film renderer for Dhanvantari.

Deterministic frame-by-frame animation composited over the 3D medical scene
renders: camera moves, travelling pill, dissolving particle clouds, blood-flow
fields, receptor docking ripples, rising bladder pool, animated title cards,
callout words and subtitle cues. Frames are piped raw into the bundled static
ffmpeg; narration audio is assembled and muxed in the same run.

Usage:  python3 scripts/render_film.py [--probe]
Output: video/adme-journey.mp4  (+ video/_build scratch, video/timing.json)
"""
import json
import math
import os
import random
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = os.path.join(ROOT, "tools", "ffmpeg")
FFPROBE = os.path.join(ROOT, "tools", "ffprobe")
VIDEO = os.path.join(ROOT, "video")
AUDIO = os.path.join(ROOT, "audio")
BUILD = os.path.join(VIDEO, "_build")

W, H, FPS = 1280, 720, 24
GAP = 0.7          # breathing room after each narration
INTRO, OUTRO = 4.2, 5.5
FADE = 0.8         # crossfade at scene boundaries
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

SCENES = [
    dict(n=1, img="scene-1-swallow.jpg", title="1 · The Swallow",
         callout="PERISTALSIS", accent=(255, 180, 80),
         cam=(1.02, 1.14, 0.55, 0.40, 0.50, 0.56),
         text="It all begins with one simple action: swallowing. As the tablet passes your tongue, the epiglottis seals your airway, and rhythmic waves of muscle, called peristalsis, push it down the oesophagus. Within seconds, the tablet arrives safely in the stomach."),
    dict(n=2, img="scene-2-dissolve.jpg", title="2 · Dissolution",
         callout="DISSOLUTION", accent=(190, 230, 90),
         cam=(1.10, 1.02, 0.50, 0.56, 0.52, 0.50),
         text="Inside the stomach, powerful gastric acid and constant churning break the tablet apart. Its coating dissolves, and the compressed powder crumbles into thousands of microscopic drug particles. Only now, dissolved and free, can the body begin to absorb the medicine."),
    dict(n=3, img="scene-3-villi.jpg", title="3 · Absorption — The Villi",
         callout="ABSORPTION", accent=(90, 220, 200),
         cam=(1.02, 1.12, 0.45, 0.50, 0.55, 0.50),
         text="The real absorption happens in the small intestine. Its walls are lined with millions of tiny, finger-like villi, creating a huge surface area rich in blood supply. Drug particles slip through the thin epithelial layer and enter the bloodstream."),
    dict(n=4, img="scene-4-albumin.jpg", title="4 · Albumin Binding",
         callout="ALBUMIN CARRIER", accent=(170, 140, 255),
         cam=(1.00, 1.10, 0.50, 0.50, 0.45, 0.52),
         text="Once in the blood, many drug molecules bind to a carrier protein called albumin. Only the free, unbound fraction is pharmacologically active, while the bound pool acts as a slow-release reservoir, gently sustaining the drug's effect over time."),
    dict(n=5, img="scene-5-liver.jpg", title="5 · First-Pass Metabolism",
         callout="FIRST-PASS", accent=(255, 150, 70),
         cam=(1.12, 1.00, 0.50, 0.50, 0.52, 0.48),
         text="Blood from the intestine carries the drug through the hepatic portal vein into the liver, the body's great filter. Here, first-pass metabolism begins. Phase one modifies the molecule; phase two attaches a large polar group, making it water-soluble and ready for excretion. Much of the dose is removed before it ever reaches the rest of the body — a fraction called oral bioavailability."),
    dict(n=6, img="scene-6-action.jpg", title="6 · The Site of Action",
         callout="COX BLOCKADE", accent=(255, 110, 110),
         cam=(1.00, 1.13, 0.50, 0.50, 0.48, 0.52),
         text="The surviving free drug travels on to its target. At the site of pain, it blocks the production of prostaglandins, the messengers of inflammation. The swelling eases, the pain signals to the nerves fade, and relief begins."),
    dict(n=7, img="scene-7-excrete.jpg", title="7 · Excretion",
         callout="ELIMINATION", accent=(110, 190, 255),
         cam=(1.05, 1.15, 0.50, 0.45, 0.52, 0.60),
         text="Finally, the blood sweeps the drug past the liver again and again until it is cleared. The kidneys filter the drug and its metabolites into the urine, which collects in the bladder and leaves the body — completing the journey of the medicine."),
]

# ---------------------------------------------------------------- helpers

def media_dur(path):
    out = subprocess.check_output(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path]).decode().strip()
    return float(out)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, x):
    return a + (b - a) * x


class Bank:
    """Pre-rendered radial glow sprites + vignette."""

    def __init__(self):
        self.cache = {}
        self.vignette = self._vignette()

    @staticmethod
    def _glow(radius, color):
        r = int(radius)
        size = 2 * r
        yy, xx = np.mgrid[0:size, 0:size]
        d = np.sqrt((xx - r + 0.5) ** 2 + (yy - r + 0.5) ** 2) / max(r, 1)
        a = (np.clip(1 - d, 0, 1) ** 2 * 255).astype(np.uint8)
        img = np.zeros((size, size, 4), np.uint8)
        img[..., 0], img[..., 1], img[..., 2] = color
        img[..., 3] = a
        return Image.fromarray(img, "RGBA")

    @staticmethod
    def _vignette():
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        a = (np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6 * 165).astype(np.uint8)
        img = np.zeros((H, W, 4), np.uint8)
        img[..., 3] = a
        return Image.fromarray(img, "RGBA")

    def glow(self, radius, color):
        key = (int(radius), color)
        if key not in self.cache:
            self.cache[key] = self._glow(max(2, int(radius)), color)
        return self.cache[key]


BANK = Bank()


def blit_glow(frame, x, y, radius, color, alpha):
    if alpha <= 0.02:
        return
    sp = BANK.glow(radius, color)
    if alpha < 0.985:
        sp = sp.copy()
        a = int(255 * alpha)
        sp.putalpha(sp.getchannel("A").point(lambda v: v * a // 255))
    frame.paste(sp, (int(x - sp.width / 2), int(y - sp.height / 2)), sp)


def blit_ring(frame, x, y, radius, width, color, alpha):
    if alpha <= 0.02 or radius < 2:
        return
    r = int(radius) + width + 2
    tile = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.ellipse([r - radius, r - radius, r + radius, r + radius],
              outline=tuple(color) + (int(255 * alpha),), width=width)
    frame.paste(tile, (int(x - r), int(y - r)), tile)


def blit_text(frame, xy, text, font, fill, anchor="la", stroke=0, sfill=(0, 0, 0),
              alpha=1.0):
    tile = Image.new("RGBA", (int(W * 0.9), 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.text((8, 8), text, font=font, fill=tuple(fill) + (int(255 * alpha),),
           stroke_width=stroke, stroke_fill=tuple(sfill) + (int(255 * alpha),))
    bbox = tile.getbbox()
    if not bbox:
        return
    tile = tile.crop(bbox)
    x, y = xy
    if anchor == "ma":      # middle-ascender (horizontal centre at x)
        x -= tile.width // 2
    frame.paste(tile, (int(x), int(y)), tile)


def draw_chip(frame, text, font, color):
    d = ImageDraw.Draw(frame)
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = int(W * 0.045), int(H * 0.075)
    d.rectangle([x - 16, y - 10, x + tw + 16, y + th + 12], fill=(0, 0, 0))
    d.text((x, y), text, font=font, fill=color)


def camera(base, cam, t, T):
    z0, z1, cx0, cy0, cx1, cy1 = cam
    e = ease(t / T) if T else 1.0
    z = lerp(z0, z1, e)
    cx, cy = lerp(cx0, cx1, e), lerp(cy0, cy1, e)
    bw, bh = base.size
    wh = bh / z
    ww = wh * (W / H)
    if ww > bw:
        ww, wh = bw, bw / (W / H)
    x0 = clamp(cx * bw - ww / 2, 0, bw - ww)
    y0 = clamp(cy * bh - wh / 2, 0, bh - wh)
    crop = base.crop((int(x0), int(y0), int(x0 + ww), int(y0 + wh)))
    return crop.resize((W, H), Image.BILINEAR)


# ---------------------------------------------------------------- effects

def fx_swallow(frame, t, T, P):
    te = ease(t / T)
    px = (0.56 + 0.035 * math.sin(t * 1.05)) * W
    py = (0.10 + 0.78 * te) * H
    for k in range(12, 0, -1):
        tt = t - k * 0.06
        tx = (0.56 + 0.035 * math.sin(tt * 1.05)) * W
        ty = (0.10 + 0.78 * ease(tt / T)) * H
        blit_glow(frame, tx, ty, 26 - k, (255, 180, 80), 0.30 * (1 - k / 13))
    blit_glow(frame, px, py, 52, (255, 180, 80), 0.55)
    blit_glow(frame, px, py, 22, (255, 240, 210), 0.95)
    blit_ring(frame, px, py, 34 + 6 * math.sin(t * 3), 2, (255, 220, 160), 0.5)
    for p in P:
        x = (p["x"] + 0.02 * math.sin(t * p["w"] + p["ph"])) % 1.0
        y = (p["y"] - 0.018 * t * p["sp"]) % 1.0
        blit_glow(frame, x * W, y * H, p["r"], (255, 200, 130), 0.28 * p["a"])


def fx_dissolve(frame, t, T, P):
    cx, cy = 0.50 * W, 0.56 * H
    te = ease(clamp(t / (T * 0.9)))
    for p in P:
        r = p["v"] * te * 520
        wob = 16 * math.sin(t * p["w"] + p["ph"])
        x = cx + math.cos(p["dir"]) * (r + wob) * 1.25
        y = cy + math.sin(p["dir"]) * (r + wob) * 0.85
        a = p["a"] * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * p["w"] * 1.7 + p["ph"])))
        a *= clamp(1.25 - te)
        blit_glow(frame, x, y, p["r"], p["c"], a)
    blit_glow(frame, cx, cy, 90, (190, 230, 90), 0.30 * clamp(1.3 - t / T))
    for k in range(3):
        tt = (t - 1.1 - k * 1.9) % 6.0
        if tt < 2.4:
            blit_ring(frame, cx, cy, 40 + tt * 300, 3, (200, 235, 120),
                      0.42 * (1 - tt / 2.4))


def fx_villi(frame, t, T, P):
    for p in P:
        x = 1.10 - ((t * p["sp"] + p["off"]) % 1.30)
        y = p["y"] + 0.022 * math.sin(t * p["w"] + p["ph"])
        a = p["a"] * clamp((x - 0.30) / 0.12) * clamp((1.10 - x) / 0.12)
        blit_glow(frame, x * W, y * H, p["r"], (120, 235, 215), a)
    for i, yy in enumerate((0.30, 0.52, 0.74)):
        a = 0.22 + 0.16 * math.sin(t * 2.1 + i * 1.4)
        blit_glow(frame, 0.32 * W, yy * H, 95, (80, 220, 200), a)
    blit_ring(frame, 0.36 * W, 0.52 * H, 120 + 30 * math.sin(t * 1.4), 2,
              (120, 235, 215), 0.30)


def fx_albumin(frame, t, T, P):
    orbs = P["orbs"]
    for i, o in enumerate(orbs):
        x = (o["x"] + 0.035 * math.sin(t * o["w"] + o["ph"])) * W
        y = (o["y"] + 0.045 * math.cos(t * o["w"] * 0.8 + o["ph"])) * H
        o["_x"], o["_y"] = x, y
        blit_glow(frame, x, y, o["r"], (150, 120, 245), 0.40)
        blit_glow(frame, x, y, o["r"] * 0.55, (185, 165, 255), 0.50)
        for k in range(o["dots"]):
            ang = t * o["spin"] + k * 2.4 + o["ph"]
            dx, dy = x + math.cos(ang) * (o["r"] * 0.95), y + math.sin(ang) * (o["r"] * 0.75)
            blit_glow(frame, dx, dy, 11, (255, 220, 140), 0.85)
    for p in P["free"]:
        x = ((p["x"] + t * p["sp"]) % 1.15 - 0.07) * W
        y = (p["y"] + 0.02 * math.sin(t * p["w"] + p["ph"])) * H
        blit_glow(frame, x, y, p["r"], (255, 220, 140), 0.65)


def fx_liver(frame, t, T, P):
    for p in P:
        u = (t * p["sp"] + p["off"]) % 1.25
        x = (-0.1 + u * 1.2) * W
        y = (p["y"] + u * 0.30 + 0.012 * math.sin(t * p["w"] + p["ph"])) * H
        c = (int(lerp(255, 90, u)), int(lerp(160, 225, u)), int(lerp(70, 160, u)))
        a = p["a"] * clamp(u * 6) * clamp((1.25 - u) * 4)
        blit_glow(frame, x, y, p["r"], c, a)
    for k in range(3):
        tt = (t - k * 0.75) % 2.25
        blit_ring(frame, 0.52 * W, 0.48 * H, 60 + tt * 320, 3, (255, 170, 90),
                  0.38 * (1 - tt / 2.25))
    blit_glow(frame, 0.52 * W, 0.48 * H, 130, (255, 150, 70),
              0.16 + 0.10 * math.sin(t * 2.4))


def fx_action(frame, t, T, P):
    anchors = P["anchors"]
    for i, p in enumerate(P["parts"]):
        ax, ay = anchors[p["a"]]
        ax, ay = ax * W, ay * H
        arr = p["arr"]
        if t < arr:
            e = ease(t / arr)
            x = lerp(p["x"] * W, ax, e) + 10 * math.sin(t * p["w"] + p["ph"]) * (1 - e)
            y = lerp(p["y"] * H, ay, e) + 8 * math.cos(t * p["w"] + p["ph"]) * (1 - e)
            blit_glow(frame, x, y, p["r"], (255, 130, 130), 0.75)
        else:
            blit_glow(frame, ax, ay, 14, (255, 200, 160), 0.9)
            tt = t - arr
            for k in range(2):
                r = 18 + ((tt + k * 0.55) % 1.6) * 170
                blit_ring(frame, ax, ay, r, 3, (255, 150, 150),
                          0.45 * (1 - ((tt + k * 0.55) % 1.6) / 1.6))
    for j, (ax, ay) in enumerate(anchors):
        blit_glow(frame, ax * W, ay * H, 60, (255, 110, 110),
                  0.14 + 0.08 * math.sin(t * 2 + j))


def fx_excrete(frame, t, T, P):
    level = (0.76 + 0.10 * (t / T)) * H
    for p in P:
        y = (-0.08 + ((t * p["sp"] + p["off"]) % 1.18)) * H
        x = (p["x"] + 0.015 * math.sin(y * 0.02 + p["ph"])) * W
        a = p["a"] * clamp(y / (0.25 * H)) * clamp((level + 20 - y) / 60 + 0.25)
        blit_glow(frame, x, y, p["r"], (130, 205, 255), a)
        if abs(y - level) < 8 and ((t + p["off"] * 7) % 1.9) < 0.5:
            blit_ring(frame, x, level, 12 + ((t + p["off"] * 7) % 1.9) * 90, 2,
                      (150, 215, 255), 0.5)
    surf = [(x, level + 7 * math.sin(x * 0.02 + t * 2.6)) for x in range(0, W + 24, 24)]
    poly = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(poly)
    d.polygon(surf + [(W, H), (0, H)], fill=(40, 110, 190, 110))
    d.line(surf, fill=(150, 215, 255, 200), width=3)
    frame.paste(poly, (0, 0), poly)


FX = {1: fx_swallow, 2: fx_dissolve, 3: fx_villi, 4: fx_albumin,
      5: fx_liver, 6: fx_action, 7: fx_excrete}


def scene_params(n):
    rng = random.Random(7919 * n)
    if n == 1:
        return [dict(x=rng.random(), y=rng.random(), r=rng.uniform(5, 13),
                     w=rng.uniform(0.6, 1.8), ph=rng.uniform(0, 6.3),
                     sp=rng.uniform(0.5, 1.4), a=rng.uniform(0.5, 1.0))
                for _ in range(26)]
    if n == 2:
        cols = [(190, 230, 90), (220, 245, 140), (150, 210, 80)]
        return [dict(dir=rng.uniform(0, 6.28), v=rng.uniform(0.15, 1.0),
                     r=rng.uniform(6, 18), w=rng.uniform(0.8, 2.4),
                     ph=rng.uniform(0, 6.3), a=rng.uniform(0.45, 1.0),
                     c=cols[rng.randrange(3)]) for _ in range(70)]
    if n == 3:
        return [dict(y=rng.uniform(0.12, 0.9), sp=rng.uniform(0.06, 0.16),
                     off=rng.uniform(0, 1.3), r=rng.uniform(5, 14),
                     w=rng.uniform(0.7, 2.0), ph=rng.uniform(0, 6.3),
                     a=rng.uniform(0.5, 1.0)) for _ in range(46)]
    if n == 4:
        orbs = [dict(x=rng.uniform(0.15, 0.85), y=rng.uniform(0.2, 0.8),
                     r=rng.uniform(55, 105), w=rng.uniform(0.12, 0.35),
                     ph=rng.uniform(0, 6.3), spin=rng.uniform(0.35, 0.8),
                     dots=rng.randrange(2, 4)) for _ in range(7)]
        free = [dict(x=rng.random(), y=rng.uniform(0.1, 0.9),
                     sp=rng.uniform(0.03, 0.09), r=rng.uniform(7, 13),
                     w=rng.uniform(0.8, 2.0), ph=rng.uniform(0, 6.3))
                for _ in range(6)]
        return dict(orbs=orbs, free=free)
    if n == 5:
        return [dict(y=rng.uniform(-0.15, 0.75), sp=rng.uniform(0.10, 0.28),
                     off=rng.uniform(0, 1.25), r=rng.uniform(5, 15),
                     w=rng.uniform(0.8, 2.2), ph=rng.uniform(0, 6.3),
                     a=rng.uniform(0.5, 1.0)) for _ in range(60)]
    if n == 6:
        anchors = [(0.36, 0.40), (0.63, 0.55), (0.50, 0.70)]
        parts = [dict(x=rng.uniform(0.05, 0.95), y=rng.uniform(0.05, 0.95),
                      a=rng.randrange(3), arr=rng.uniform(1.2, T_MIN),
                      r=rng.uniform(6, 13), w=rng.uniform(1, 3),
                      ph=rng.uniform(0, 6.3)) for _ in range(24)]
        return dict(anchors=anchors, parts=parts)
    return [dict(x=rng.random(), sp=rng.uniform(0.16, 0.34),
                 off=rng.uniform(0, 1.18), r=rng.uniform(5, 13),
                 w=rng.uniform(0.8, 2.2), ph=rng.uniform(0, 6.3),
                 a=rng.uniform(0.5, 1.0)) for _ in range(40)]


# ---------------------------------------------------------------- cards

def gradient_bg(c_top, c_bot, glow_c):
    yy = np.linspace(0, 1, H)[:, None]
    img = (np.array(c_top)[None, None, :] * (1 - yy[..., None])
           + np.array(c_bot)[None, None, :] * yy[..., None]).astype(np.uint8)
    img = np.repeat(img, W, axis=1)
    gx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((gx[1] - W / 2) / (W * 0.6)) ** 2 + ((gx[0] - H / 2) / (H * 0.7)) ** 2)
    g = np.clip(1 - d, 0, 1)[..., None] ** 2
    img = (img * (1 - g * 0.45) + np.array(glow_c)[None, None, :] * g * 0.45).astype(np.uint8)
    return Image.fromarray(img, "RGB")


INTRO_BG = gradient_bg((8, 14, 32), (16, 28, 58), (40, 80, 140))
OUTRO_BG = gradient_bg((12, 10, 28), (26, 18, 52), (90, 60, 140))


def fx_drift(frame, t, seed, count=36, down=False):
    rng = random.Random(seed)
    for i in range(count):
        sp = rng.uniform(0.01, 0.05) * (-1 if down else 1)
        y = (rng.random() + sp * t) % 1.0
        x = (rng.random() + 0.01 * math.sin(t * 0.5 + i)) % 1.0
        blit_glow(frame, x * W, y * H, rng.uniform(4, 12),
                  (140, 170, 255), rng.uniform(0.10, 0.32))


def card_intro(t):
    frame = INTRO_BG.copy()
    fx_drift(frame, t, 11)
    f_big = ImageFont.truetype(FONT_B, 58)
    f_small = ImageFont.truetype(FONT_R, 26)
    words = ["THE", "JOURNEY", "OF", "A", "TABLET"]
    x = W // 2 - 430
    for i, wd in enumerate(words):
        a = clamp((t - 0.55 - i * 0.32) / 0.55)
        dy = int(26 * (1 - a))
        blit_text(frame, (x, 280 + dy), wd, f_big, (255, 209, 102),
                  stroke=2, sfill=(0, 0, 0), alpha=a)
        x += 24 + len(wd) * 35
    lw = 520 * ease(clamp((t - 2.1) / 0.9))
    if lw > 4:
        d = ImageDraw.Draw(frame)
        d.line([W // 2 - lw / 2, 386, W // 2 + lw / 2, 386],
               fill=(255, 209, 102), width=3)
    a2 = clamp((t - 2.5) / 0.8)
    blit_text(frame, (W // 2, 412), "an animated film on how medicine travels through you",
              f_small, (210, 225, 255), anchor="ma", alpha=a2)
    return frame


def card_outro(t):
    frame = OUTRO_BG.copy()
    fx_drift(frame, t, 23, down=True)
    f_big = ImageFont.truetype(FONT_B, 64)
    f_small = ImageFont.truetype(FONT_R, 28)
    f_fin = ImageFont.truetype(FONT_R, 30)
    a = clamp((t - 0.5) / 0.9)
    blit_text(frame, (W // 2, 268), "DHANVANTARI", f_big, (255, 209, 102),
              anchor="ma", stroke=2, alpha=a)
    a2 = clamp((t - 1.5) / 0.9)
    blit_text(frame, (W // 2, 372), "Complete Drug Intelligence — for students, researchers, everyone",
              f_small, (215, 228, 255), anchor="ma", alpha=a2)
    a3 = clamp((t - 2.9) / 0.9)
    blit_text(frame, (W // 2, 470), "fin.", f_fin, (170, 185, 220),
              anchor="ma", alpha=a3)
    return frame


# ---------------------------------------------------------------- rendering

def wrap_cues(text, dur):
    import re
    parts = [p.strip() for p in re.split(r"(?<=[.:;])\s+", text) if p.strip()]
    if not parts:
        parts = [text]
    import textwrap
    wrapped = []
    for p in parts:
        lines = textwrap.wrap(p, 54)
        wrapped.append(lines)
    tot = sum(len(p) for p in parts)
    t0, out = 0.0, []
    for p, lines in zip(parts, wrapped):
        span = dur * len(p) / tot
        out.append((t0, min(dur, t0 + span), lines))
        t0 += span
    return out


def render_scene(idx, t, base, params, cue_tiles, fonts):
    sc = SCENES[idx]
    T = sc["_len"] - GAP
    frame = camera(base, sc["cam"], min(t, T), T)
    frame.paste(BANK.vignette, (0, 0), BANK.vignette)
    FX[sc["n"]](frame, min(t, T), T, params)
    draw_chip(frame, sc["title"], fonts["chip"], (255, 209, 102))
    ca = clamp((t - T * 0.30) / 0.6) * clamp((T * 0.92 - t) / 0.6)
    if ca > 0:
        blit_text(frame, (W // 2, int(H * 0.16)), sc["callout"], fonts["callout"],
                  sc["accent"], anchor="ma", stroke=3, sfill=(0, 0, 0), alpha=ca)
    for (c0, c1, lines) in cue_tiles:
        if c0 - 0.15 <= t <= c1 + 0.15 and t <= T:
            y = H - 40 - len(lines) * 40
            for li, ln in enumerate(lines):
                blit_text(frame, (W // 2, y + li * 40), ln, fonts["sub"],
                          (255, 255, 255), anchor="ma", stroke=3,
                          sfill=(10, 10, 10), alpha=1.0)
    return frame


def main():
    probe = "--probe" in sys.argv
    os.makedirs(BUILD, exist_ok=True)
    fonts = dict(
        chip=ImageFont.truetype(FONT_B, 30),
        callout=ImageFont.truetype(FONT_B, 60),
        sub=ImageFont.truetype(FONT_B, 27),
    )
    bases, params, cues = [], [], []
    print("loading scenes…", flush=True)
    for sc in SCENES:
        bases.append(Image.open(os.path.join(VIDEO, sc["img"])).convert("RGB"))
        params.append(scene_params(sc["n"]))
        dur = media_dur(os.path.join(AUDIO, "scene-%d.mp3" % sc["n"]))
        sc["_audio"] = dur
        sc["_len"] = dur + GAP
        cues.append(wrap_cues(sc["text"], dur))

    starts = [INTRO]
    for sc in SCENES:
        starts.append(starts[-1] + sc["_len"])
    total = starts[-1] + OUTRO
    timing = dict(fps=FPS, intro=INTRO, outro=OUTRO, gap=GAP, total=total,
                  scenes=[dict(n=sc["n"], start=starts[i], len=sc["_len"],
                               audio=sc["_audio"],
                               audio_file="audio/scene-%d.mp3" % sc["n"])
                          for i, sc in enumerate(SCENES)])
    with open(os.path.join(VIDEO, "timing.json"), "w") as f:
        json.dump(timing, f, indent=1)
    print("total duration: %.1fs (%.2f min)" % (total, total / 60), flush=True)

    def frame_at(gi):
        t = gi / FPS
        if t < INTRO:
            return card_intro(t), -1
        for i in range(len(SCENES)):
            s, e = starts[i], starts[i] + SCENES[i]["_len"]
            if s <= t < e:
                img = render_scene(i, t - s, bases[i], params[i], cues[i], fonts)
                if t - s < FADE and i == 0:
                    img = Image.blend(card_intro(INTRO - 0.02), img,
                                      ease((t - s) / FADE))
                elif t - s < FADE:
                    prev = render_scene(i - 1, SCENES[i - 1]["_len"] - 0.02,
                                        bases[i - 1], params[i - 1],
                                        cues[i - 1], fonts)
                    img = Image.blend(prev, img, ease((t - s) / FADE))
                return img, i
        tt = t - starts[-1]
        img = card_outro(tt)
        if tt < FADE:
            prev = render_scene(len(SCENES) - 1, SCENES[-1]["_len"] - 0.02,
                                bases[-1], params[-1], cues[-1], fonts)
            img = Image.blend(prev, img, ease(tt / FADE))
        return img, 7

    if probe:
        os.makedirs(os.path.join(VIDEO, "probe"), exist_ok=True)
        for i, sc in enumerate(SCENES):
            t0 = time.time()
            img, _ = frame_at(int((starts[i] + sc["_len"] * 0.45) * FPS))
            img.save(os.path.join(VIDEO, "probe", "scene-%d.jpg" % sc["n"]), quality=88)
            print("probe scene %d: %.0fms" % (sc["n"], (time.time() - t0) * 1000),
                  flush=True)
        card_intro(2.2).save(os.path.join(VIDEO, "probe", "intro.jpg"), quality=88)
        card_outro(1.8).save(os.path.join(VIDEO, "probe", "outro.jpg"), quality=88)
        print("probe frames written to video/probe/", flush=True)
        return

    n_frames = int(round(total * FPS))
    out_mp4 = os.path.join(VIDEO, "_film_video.mp4")
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for gi in range(n_frames):
        img, _ = frame_at(gi)
        proc.stdin.write(img.convert("RGB").tobytes())
        if gi % 120 == 0:
            el = time.time() - t0
            print("frame %d/%d  (%.1f%%)  %.1fs elapsed" %
                  (gi, n_frames, 100 * gi / n_frames, el), flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit("ffmpeg frame encode failed")
    print("video rendered in %.1fs" % (time.time() - t0), flush=True)

    # ---- audio track: intro silence + narration + gaps + outro silence
    def silence(sec, name):
        p = os.path.join(BUILD, name)
        subprocess.check_call([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
                               "-i", "anullsrc=r=44100:cl=stereo", "-t",
                               "%.3f" % sec, p])
        return p

    def to_wav(src, name):
        p = os.path.join(BUILD, name)
        subprocess.check_call([FFMPEG, "-y", "-loglevel", "error", "-i", src,
                               "-ar", "44100", "-ac", "2", p])
        return p

    segs = [silence(INTRO, "s0.wav")]
    for i, sc in enumerate(SCENES):
        segs.append(to_wav(os.path.join(AUDIO, "scene-%d.mp3" % sc["n"]),
                           "n%d.wav" % (i + 1)))
        segs.append(silence(GAP, "g%d.wav" % (i + 1)))
    segs.append(silence(OUTRO, "s1.wav"))
    lst = os.path.join(BUILD, "concat.txt")
    with open(lst, "w") as f:
        for p in segs:
            f.write("file '%s'\n" % p)
    narr = os.path.join(BUILD, "narration.wav")
    subprocess.check_call([FFMPEG, "-y", "-loglevel", "error", "-f", "concat",
                           "-safe", "0", "-i", lst, "-c", "copy", narr])
    out = os.path.join(VIDEO, "adme-journey.mp4")
    subprocess.check_call([FFMPEG, "-y", "-loglevel", "error", "-i", out_mp4,
                           "-i", narr, "-c:v", "copy", "-c:a", "aac",
                           "-b:a", "192k", "-movflags", "+faststart",
                           "-shortest", out])
    print("wrote %s  (%.1f MB)" % (out, os.path.getsize(out) / 1e6), flush=True)


T_MIN = 8.0    # scene-6 particle arrival upper bound placeholder

if __name__ == "__main__":
    main()
