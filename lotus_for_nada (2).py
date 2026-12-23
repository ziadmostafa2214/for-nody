"""
ASCII Lotus Bloom  -  braille dot-art edition
=============================================
A closed pink lotus bud stands above dark water and you look at it from the
front. A drop of water falls from the top of the window and hits the tip of
the bud: a crown of water beads splashes out, glints flash and a thin ring of
water spreads through the air. The bud shivers, then opens layer by layer,
outer petals first. While it opens the camera rises, until you look down at
the flower at a slant: you still see the side of the cup, and now also the
golden seed pod and the fringe of stamens inside. Then the flower turns
slowly. Streams of water beads circle it along scalloped paths shaped like the
outline of a lotus; they shed glints and drip into the pond. Every few
seconds another drop falls on a petal, on a leaf or into the water.

The pond: round lotus leaves float on the water (one stands on its stalk),
beads of water roll on them, rings spread where drops land and the flower
throws a shimmering reflection.

Everything is drawn like Unicode braille art: each text cell holds 2 x 4
dots. The dots are drawn directly, so you need no special font. The flower
is a real 3D model (four rings of cupped petals, a seed pod and stamens), so
the light, the outlines and the overlaps change as it turns.

Run:      python lotus_bloom.py
          python lotus_bloom.py --size 800x500      (start with another size)
Window:   drag the window edge to resize, or press + / -
Controls: SPACE = restart   D = let a drop fall   F = fullscreen on/off
          S = save screenshot (PNG)   T = save the frame as braille text (.txt)
          ESC / Q = quit
"""

import math
import os
import random
import sys
import time
import urllib.request

import numpy as np
import pygame

# ============================== SETTINGS ==============================
WINDOW_SIZE = (960, 600)         # starting window size in pixels
MIN_WINDOW = (480, 300)          # the window can't be made smaller than this
MAX_SCREEN_FRACTION = 0.85       # the window never starts bigger than this part of the screen
FPS = 40
MAX_RENDER_PIXELS = 700_000      # big windows / fullscreen are drawn at most this many pixels and
                                 # then scaled up, so a sharp laptop screen stays smooth
AUTO_QUALITY = True              # if your laptop can't keep up, the reflection goes first,
                                 # then the glow, then the picture is drawn a little smaller

# Dot art: every shape is made of dots in braille cells (2 dots wide, 4 tall)
DOT_SIZE = 2                     # size of one dot in pixels
DOT_GAP = 1                      # space between dots
CELL_GAP = 1                     # extra space between braille cells (0 = even grid)
DITHER = True                    # shade by leaving dots out, like braille art
DITHER_CURVE = 0.72              # < 1 keeps more dots on mid-tones (fewer stripes on big petals)

# The lotus. Sizes are in "petal lengths": the outer petals are 1.0 long.
LOTUS_SIZE = 290                 # one petal length in pixels, for a 1280 x 800 window
# One line per ring of petals, from the outside in:
#   petals, length, half width, base radius, base height,
#   angle from upright at the base and at the tip when open (degrees), start delay (0-1)
RINGS = [
    (9, 1.00, 0.31, 0.21, -0.05, 92, 68, 0.00),
    (9, 0.93, 0.29, 0.18, -0.01, 74, 42, 0.11),
    (8, 0.80, 0.26, 0.15, 0.03, 56, 26, 0.22),
    (7, 0.60, 0.22, 0.13, 0.06, 48, 22, 0.33),
]
PETAL_VEINS = 9                  # fine pink veins on each petal
STAMENS = 46                     # golden threads around the seed pod
WATER_LEVEL = -0.42              # the water surface, below the base of the flower
# Lotus leaves: x, z from the flower (z = toward you), radius, height above the
# water (0 = floating), tilt (degrees), which way it tilts (degrees)
PADS = [
    (-1.55, -0.55, 0.62, 0.0, 3, 20),
    (1.45, 0.30, 0.50, 0.0, 4, 140),
    (-1.00, 1.05, 0.40, 0.24, 16, 250),
    (0.80, -1.40, 0.45, 0.0, 2, 300),
]
PAD_BEADS = 3                    # water beads rolling on each leaf
REFLECTION = True                # shimmering reflection of the flower in the water

# The story
FADE_IN = 1.0                    # seconds
DROP_AT = 1.6                    # seconds until the first drop starts to fall
DROP_GRAVITY = 2.2               # how fast drops fall (petal lengths / s^2)
BLOOM_DELAY = 0.45               # seconds from the drop's hit until the petals move
BLOOM_TIME = 6.5                 # seconds for all four rings to open
CAMERA_DELAY = 0.8               # seconds from the hit until the camera starts to rise
CAMERA_TIME = 7.5                # seconds for the camera to rise
VIEW_START = 8                   # camera height at the start: degrees above the water
VIEW_END = 36                    # ... and when the flower is open (90 would be straight down)
START_TURN = 18                  # degrees: how the scene is turned at the start
SPIN_SPEED = 9                   # degrees per second the flower turns once it is open
ZOOM_END = 0.9                   # the camera backs off a little while the flower opens
HOLD_TIME = 26.0                 # seconds to enjoy the open flower
FADE_TIME = 2.5                  # seconds to fade out before the next cycle
RAIN_EVERY = 5.5                 # a new drop every N seconds once the flower is open (0 = off)
MAX_DEWS = 8                     # drops that stay on the petals

# Water sparks
SPLASH_BEADS = 12                # big beads in the crown when the first drop hits
SPLASH_SPRAY = 34                # small droplets
SPLASH_GLINTS = 18               # four-point glints
# Streams of beads circling the flower:
#   radius, height, degrees per second (- = the other way), tilt (degrees),
#   color ("water", "pink" or "gold"), length of the stream (degrees)
ORBITS = [
    (1.36, 0.30, 32, 9, "water", 230),
    (1.18, 0.80, -40, -7, "pink", 150),
    (1.62, 0.04, 20, 5, "gold", 120),
]
ORBIT_SCALLOPS = 9               # the orbits wave in and out like the edge of a lotus
WATER_GLINTS = 150               # tiny flashes of light on the water
MOTES = 70                       # floating specks in the air
MAX_RIPPLES = 9                  # rings on the water at the same time

SWAY = 1.0                       # how much the flower sways on its stem
FLUTTER = 1.0                    # how much each petal moves (0 = still)
OUTLINE = True                   # thin dark line where petals / things overlap
GLOW = True
GLOW_PASSES = 1
BACKGROUND = (0, 0, 0)

PALETTE = {
    "white": (255, 247, 250),    # cream white petal bases
    "pink": (255, 118, 176),     # petals
    "rose": (226, 50, 128),      # deep pink petal tips
    "gold": (255, 200, 70),      # seed pod and stamens
    "orange": (255, 136, 40),    # seed holes, sparks
    "green": (86, 184, 120),     # leaves and stem
    "aqua": (110, 226, 255),     # water
    "deep": (46, 128, 222),      # the dark body of a water bead
}
GREEN_BRIGHTNESS = 0.56          # leaves and stem are a little darker than the flower
MIX_STEPS = 6                    # steps between white and a color
TITLE = "ASCII lotus bloom by @lumeirene"
SHOW_HINT = True
FONT_NAMES = "consolas,menlo,dejavusansmono,couriernew,monospace"

# The letter that appears after the flower disappears
LETTER_TITLE = "for Nada"
LETTER = [
    "Dear Nada,",
    "I made this little flower just for you.",
    "It may fade away from the screen,",
    "but what it means is here to stay.",
    "You have a way of making ordinary days brighter,",
    "and a smile that is very hard to forget.",
    "You are kind in ways you may not even notice,",
    "and the world feels softer with you in it.",
    "So if today feels heavy, I hope this makes it lighter.",
    "I hope life gives you every beautiful thing you wish for,",
    "because you truly deserve them all.",
    "Just never forget how special you are, Nada.",
]
TITLE_FONTS = "segoescript,gabriola,snellroundhand,applechancery,georgia"
LETTER_FONTS = "georgia,timesnewroman,dejavuserif"
TITLE_SLANT = 0.25               # lean of "for Nada"
# The handwriting font of the preview. It is downloaded once, next to this file.
FONT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "GreatVibes-Regular.ttf")
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/greatvibes/GreatVibes-Regular.ttf"
TITLE_COLOR = (237, 147, 177)
TEXT_COLOR = (255, 247, 250)
STARS = 90


def title_font_for(size):
    """Great Vibes if we have it or can download it, otherwise a system script font."""
    if not os.path.exists(FONT_FILE):
        try:
            with urllib.request.urlopen(FONT_URL, timeout=5) as reply:
                data = reply.read()
            with open(FONT_FILE, "wb") as f:
                f.write(data)
        except OSError as err:
            print("Could not download the Great Vibes font:", err)
    if os.path.exists(FONT_FILE):
        return pygame.font.Font(FONT_FILE, int(size * 3.6))
    return pygame.font.SysFont(TITLE_FONTS, int(size * 2.6), italic=True)
# ======================================================================

COLORS = list(PALETTE)
CID = {name: i for i, name in enumerate(COLORS)}
WHITE, PINK, ROSE, GOLD = CID["white"], CID["pink"], CID["rose"], CID["gold"]
ORANGE, GREEN, AQUA, DEEP = CID["orange"], CID["green"], CID["aqua"], CID["deep"]
NCODES = len(COLORS) * MIX_STEPS
FULL = MIX_STEPS - 1
LIGHT = np.array([-0.45, 0.55, 0.70])
LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0.0, 0.0, 1.0])          # for the shine on petals and beads
HALF /= np.linalg.norm(HALF)
YV = np.array([0.0, 1.0, 0.0])
DESIGN_W, DESIGN_H = 1280, 800
SCENE_W = 1000                   # width the scene needs (design pixels), for narrow windows
PERSPECTIVE = 8.0                # camera distance in petal lengths (bigger = flatter)
DEPTH_K = 8.0                    # world depth -> z-buffer units
PIVOT = np.array([0.0, WATER_LEVEL - 0.4, 0.0])   # the stem bends around this point
BUD_A, BUD_P = 0.86, 0.62        # bud shape: petal angle at the base, how early it turns in
BUD_R0 = 0.07                    # radius of the bud's base


def _bud_turn():
    """How far a bud petal turns in (BUD_B), so that its tip ends on the middle line."""
    u = np.linspace(0, 1, 400)
    lo, hi = 0.5, 4.0
    for _ in range(60):
        b = 0.5 * (lo + hi)
        reach = np.trapezoid(np.sin(BUD_A - b * u ** BUD_P), u) if hasattr(np, "trapezoid") else \
            np.trapz(np.sin(BUD_A - b * u ** BUD_P), u)
        lo, hi = (b, hi) if reach > -BUD_R0 * 0.95 else (lo, b)
    return 0.5 * (lo + hi)


BUD_B = _bud_turn()
BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16

# Owner of every dot = group * 100 + part. Groups below G_DROP are solid
# things: holes in them are filled and they get thin dark outlines.
G_FLOWER, G_STEM, G_PAD = 1, 2, 10
G_DROP, G_FX, G_REFL = 50, 60, 70
P_POD, P_STAMEN, P_ANY = 95, 96, 99
D_BACK = -60.0                   # depth of the floating specks (far behind everything)


def color_code(color, mix):
    """Pack a color id and a white->color mix level into one integer."""
    return color * MIX_STEPS + mix


def _base_colors():
    white = np.array(PALETTE["white"], dtype=float)
    table = np.zeros((NCODES, 3))
    for c, name in enumerate(COLORS):
        tint = np.array(PALETTE[name], dtype=float)
        for m in range(MIX_STEPS):
            col = tint if c == WHITE else white + (tint - white) * m / FULL
            if c == GREEN:
                col = col * GREEN_BRIGHTNESS
            table[c * MIX_STEPS + m] = col
    return table


BASE_RGB = _base_colors()


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def smoothstep(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def smootherstep(x):
    x = clamp01(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_out_back(x, c=1.0):
    """Goes a little past 1 and settles back: petals open with a soft bounce."""
    x = clamp01(x)
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def odd(x, lo, hi):
    return int(min(max(2 * round((x - 1) / 2) + 1, lo), hi))


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def cross3(a, b):
    a0, a1, a2 = a[..., 0], a[..., 1], a[..., 2]
    b0, b1, b2 = b[..., 0], b[..., 1], b[..., 2]
    return np.stack([a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0], axis=-1)


def cum0(x):
    """Running sum along the last axis that starts at 0 (trapezoid rule)."""
    mid = 0.5 * (x[..., 1:] + x[..., :-1])
    return np.concatenate([np.zeros(x.shape[:-1] + (1,)), np.cumsum(mid, axis=-1)], axis=-1)


def rodrigues(axis, angle):
    """Rotation matrices (n, 3, 3) around unit axes (n, 3) by angles (n,)."""
    n = len(angle)
    K = np.zeros((n, 3, 3))
    K[:, 0, 1], K[:, 0, 2] = -axis[:, 2], axis[:, 1]
    K[:, 1, 0], K[:, 1, 2] = axis[:, 2], -axis[:, 0]
    K[:, 2, 0], K[:, 2, 1] = -axis[:, 1], axis[:, 0]
    s, c = np.sin(angle)[:, None, None], np.cos(angle)[:, None, None]
    return np.eye(3)[None] + s * K + (1 - c) * (K @ K)


class Spring:
    """A damped spring: follows a moving target with lag and a little overshoot."""

    def __init__(self, freq, damping):
        self.x = 0.0
        self.v = 0.0
        self.k = (2 * math.pi * freq) ** 2
        self.c = 2 * damping * math.sqrt(self.k)

    def step(self, target, dt):
        dt = min(dt, 0.05)
        self.v += (self.k * (target - self.x) - self.c * self.v) * dt
        self.x += self.v * dt
        return self.x


class Points:
    """The dots of one frame: position, depth, color, brightness,
    kind (0 = shaded surface, 1 = solid line or speck), owner and tone."""

    def __init__(self):
        self.cols = [[] for _ in range(8)]

    def add(self, x, y, depth, code, bright, kind, owner, tone=1.0):
        n = len(x)
        if n == 0:
            return
        for lst, v in zip(self.cols, (x, y, depth, code, bright, kind, owner, tone)):
            lst.append(v if isinstance(v, np.ndarray) and v.shape == (n,) else np.full(n, v))

    def arrays(self):
        if not self.cols[0]:
            return None
        return [np.concatenate(c) for c in self.cols]


# ---------------------------------------------------------------------------
# Camera: orbits the flower. yaw turns around the stem, elev lifts the camera
# above the water. Mild perspective, so near things are a little bigger.
# ---------------------------------------------------------------------------
class Camera:
    def set(self, yaw, elev, scale, cx, cy, look_y):
        cy_, sy_ = math.cos(yaw), math.sin(yaw)
        ce, se = math.cos(elev), math.sin(elev)
        right = (cy_, 0.0, -sy_)
        up = (-sy_ * se, ce, -cy_ * se)
        fwd = (sy_ * ce, se, cy_ * ce)                 # from the flower toward the camera
        self.M = np.array([right, up, fwd])
        self.fwd = np.array(fwd)
        self.scale, self.cx, self.cy = scale, cx, cy
        self.look = np.array([0.0, look_y, 0.0])

    def project(self, P):
        """World points (n, 3) -> screen x, y, view depth (bigger = nearer), size factor."""
        Q = (P - self.look) @ self.M.T
        k = PERSPECTIVE / (PERSPECTIVE - Q[:, 2])
        return self.cx + Q[:, 0] * self.scale * k, self.cy - Q[:, 1] * self.scale * k, Q[:, 2], k

    def view(self, N):
        return N @ self.M.T

    def top_y(self, x, z, margin):
        """Height at which a point above (x, z) sits just over the top edge of the window."""
        up = self.M[1]
        need = (self.cy + margin) / self.scale
        return self.look[1] + (need - up[0] * x - up[2] * z) / max(up[1], 0.2)


# ---------------------------------------------------------------------------
# Lotus geometry. The flower stands on +y. Every petal is a grid of points
# along a curved spine: a bud petal leans out, then turns in to meet the
# others at a point; an open petal leans far out and curls up into a boat
# shape. Opening blends the two. The petals of a bud wrap around it like a
# sleeve, so the bud looks closed from every side.
# ---------------------------------------------------------------------------
class RingGrid:
    """Sample grid of one ring's petals at one resolution, with its colors."""

    def __init__(self, nu, nv):
        self.nu, self.nv = nu, nv
        U = np.linspace(0, 1, nu)
        V = np.linspace(-1, 1, nv)
        UU, VV = np.meshgrid(U, V, indexing="ij")
        self.U, self.V = U, V
        self.th_bud = BUD_A - BUD_B * U ** BUD_P
        self.r_bud = cum0(np.sin(self.th_bud)) / (nu - 1)                 # how far a bud petal reaches out
        # a lotus petal: narrow claw, broad belly, pointed tip
        shape = np.sin(np.pi * U ** 0.82) ** 0.6 + 0.2 * (1 - U) ** 3
        self.shape = shape / shape.max()
        aV = np.abs(VV)
        vein = ((0.5 + 0.5 * np.cos(VV * math.pi * PETAL_VEINS)) ** 6
                * np.clip(UU / 0.08, 0, 1) * (1 - 0.55 * UU))
        # inner face: cream at the base, pink toward the tip and the edges
        mix_in = np.clip(0.03 + 1.05 * UU ** 2.2 + 0.4 * aV ** 3 * UU + 0.2 * vein, 0, 1)
        # outer face: pink all over, deeper at the tip
        mix_out = np.clip(0.32 + 0.8 * UU ** 1.4 + 0.2 * aV ** 3 + 0.15 * vein, 0, 1)
        rose_in = np.clip((UU - 0.88 - 0.05 * aV) / 0.1, 0, 1)
        rose_out = np.clip((UU - 0.8 - 0.06 * aV) / 0.16, 0, 1)
        self.code_in = np.where(rose_in > 0.05, color_code(ROSE, 1 + np.round(rose_in * 4).astype(int)),
                                color_code(PINK, np.round(mix_in * FULL).astype(int)))
        self.code_out = np.where(rose_out > 0.05, color_code(ROSE, 1 + np.round(rose_out * 4).astype(int)),
                                 color_code(PINK, np.round(mix_out * FULL).astype(int)))
        shade = (0.72 + 0.28 * np.clip(UU / 0.25, 0, 1)) * (1 - 0.3 * vein)
        shade = shade * (1 - 0.3 * np.clip((aV - 0.84) / 0.16, 0, 1))            # darker rim
        shade = shade * (1 + 0.1 * np.exp(-((UU - 0.5) / 0.2) ** 2))            # satin sheen
        self.shade = shade


class Lotus:
    def __init__(self):
        self.phase = random.uniform(0, 2 * math.pi)
        spin = random.uniform(0, 2 * math.pi)
        self.rings = []
        gi = 0
        for ri, (n, length, hw, r0, y0, tb, tt, delay) in enumerate(RINGS):
            phi = spin + ri * math.pi / n + np.arange(n) * 2 * math.pi / n + np.random.uniform(-0.05, 0.05, n)
            self.rings.append(dict(
                n=n, length=length, hw=hw, r0=r0, y0=y0,
                tb=np.radians(tb) + np.random.uniform(-0.05, 0.05, n),
                tt=np.radians(tt) + np.random.uniform(-0.06, 0.06, n),
                delay=delay + np.random.uniform(0, 0.05, n),
                phi=phi, len=length * np.random.uniform(0.96, 1.04, n),
                twist=np.random.uniform(-0.18, 0.18, n),
                ruffle=np.random.uniform(0, 2 * math.pi, n),
                rho=1 - 0.12 * ri, gidx=np.arange(gi, gi + n)))
            gi += n
        self.n_petals = gi
        self.max_delay = max(r["delay"].max() for r in self.rings)
        self.span = 1.0 - self.max_delay - 0.01
        self.pph = np.random.uniform(0, 2 * math.pi, gi)          # each petal moves on its own
        self.pspd = np.random.uniform(0.8, 1.25, gi)
        self.kick_t = np.full(gi, -1e9)
        self.kick_a = np.zeros(gi)
        self.st_ang = (np.arange(STAMENS) * 2 * math.pi / STAMENS
                       + np.random.uniform(-0.05, 0.05, STAMENS))
        self.st_len = np.random.uniform(0.85, 1.12, STAMENS)
        self.st_lean = np.random.uniform(-0.18, 0.18, STAMENS)
        self.tilt_x = Spring(0.55, 0.22)
        self.tilt_z = Spring(0.48, 0.22)
        self.squash = Spring(2.2, 0.16)
        self.grids = None
        self.cache = {}

    # --- resolution -----------------------------------------------------------
    def set_resolution(self, scale, pitch):
        """Enough samples that neighbouring samples are about one dot apart."""
        self.grids = []
        for r in self.rings:
            span = r["length"] * scale / pitch
            nu = int(min(max(span * 0.74, 12), 60))
            nv = odd(2 * r["hw"] * scale / pitch * 0.68, 9, 29)
            self.grids.append(RingGrid(nu, nv))
        self.disc_step = 0.9 * pitch / scale
        self.cache = {}
        self.layout_meta()

    def layout_meta(self):
        """Where every petal starts in the big point arrays."""
        start = 0
        self.slices = []
        for r, g in zip(self.rings, self.grids):
            m = g.nu * g.nv
            self.slices.append((start, r["n"], m, g.nu, g.nv))
            start += r["n"] * m
        self.n_petal_pts = start

    def tip_index(self, ri, k, u=1.0, v=0.0):
        start, n, m, nu, nv = self.slices[ri]
        iu = int(round(u * (nu - 1)))
        iv = int(round((v + 1) / 2 * (nv - 1)))
        return start + k * m + iu * nv + iv

    # --- building -------------------------------------------------------------
    def geometry(self, prog):
        """Model-space points of the whole flower at bloom progress prog (0-1).
        A closed bud and the open flower never change shape: built only once."""
        key = None
        if prog <= 0:
            key = "bud"
        elif prog >= 1:
            key = "open"
        if key is not None and key in self.cache:
            return self.cache[key]
        last = self.cache.get("last")
        if key is None and last is not None and abs(last[0] - prog) < 0.0075:
            return last[1]                    # while opening: a new shape every other frame
        geo = self.build(prog)
        if key is not None:
            self.cache[key] = geo
        else:
            self.cache["last"] = (prog, geo)
        return geo

    def petal_open(self, prog):
        """How far each petal is open (0-1), all rings together."""
        return np.concatenate([[ease_out_back((prog - d) / self.span, 0.9) for d in r["delay"]]
                               for r in self.rings])

    def build(self, prog):
        Ps, Ns, cin, cout, shs, kinds, parts = [], [], [], [], [], [], []
        meta = []
        for ri, (r, g) in enumerate(zip(self.rings, self.grids)):
            n, nu, nv = r["n"], g.nu, g.nv
            pb = np.array([ease_out_back((prog - d) / self.span, 0.9) for d in r["delay"]])
            pbc = np.clip(pb, 0, 1)
            cph, sph = np.cos(r["phi"]), np.sin(r["phi"])
            zero = np.zeros(n)
            er = np.stack([cph, zero, sph], 1)                      # out from the middle
            ep = np.stack([-sph, zero, cph], 1)                     # across the petal
            U, V, L = g.U, g.V, r["len"]
            th_open = r["tb"][:, None] + (r["tt"] - r["tb"])[:, None] * U[None] ** 1.3
            th = g.th_bud[None] + (th_open - g.th_bud[None]) * pb[:, None]          # (n, nu)
            rho = r["rho"] + (1 - r["rho"]) * pbc                   # inner rings sit inside the bud
            s_th, c_th = np.sin(th), np.cos(th)
            step = (L / (nu - 1))[:, None]
            reach = cum0(s_th) * step * rho[:, None]
            rise = cum0(c_th) * step
            r0 = lerp(BUD_R0 * r["rho"], r["r0"], pbc)
            y0 = r["y0"] * pbc
            rad = r0[:, None] + reach
            rad_bud = BUD_R0 * r["rho"] + g.r_bud[None] * L[:, None] * r["rho"]
            w_bud = np.maximum(rad_bud, 0.0) * (math.pi / n) * 1.45 + 0.004
            w_open = r["hw"] * (L / r["length"])[:, None] * g.shape[None]
            w = w_bud + (w_open - w_bud) * pbc[:, None]
            # wrap round the bud (a circle through the petal edges), or a boat shape when open
            kap = (0.5 / np.maximum(rad_bud, 0.035)) * (1 - pbc[:, None]) + 0.95 * pbc[:, None]
            spine = rad[..., None] * er[:, None, :] + (y0[:, None] + rise)[..., None] * YV
            n_in = -c_th[..., None] * er[:, None, :] + s_th[..., None] * YV
            tw = r["twist"][:, None] * U[None] * pbc[:, None]
            ctw, stw = np.cos(tw)[..., None], np.sin(tw)[..., None]
            e_w = ctw * ep[:, None, :] + stw * n_in
            n_w = -stw * ep[:, None, :] + ctw * n_in
            vw = V[None, None, :] * w[..., None]                     # (n, nu, nv)
            ruffle = (0.014 * np.sin(U[None, :, None] * 15 + r["ruffle"][:, None, None])
                      * np.abs(V)[None, None, :] ** 3 * pbc[:, None, None])
            shingle = (0.016 * V[None, None, :] * (1 - pbc)[:, None, None]
                       * np.clip(rad_bud / 0.08, 0, 1)[..., None])
            lift = kap[..., None] * vw ** 2 + ruffle - shingle
            P = (spine[:, :, None, :] + vw[..., None] * e_w[:, :, None, :]
                 + lift[..., None] * n_w[:, :, None, :])            # (n, nu, nv, 3)
            du = np.gradient(P, axis=1)
            dv = np.gradient(P, axis=2)
            N = cross3(du, dv)
            N /= np.sqrt((N * N).sum(axis=3, keepdims=True)) + 1e-9
            N *= np.sign((N * n_w[:, :, None, :]).sum(axis=3, keepdims=True) + 1e-9)  # inner face = +N
            shape = (n, nu, nv)
            Ps.append(P.reshape(-1, 3))
            Ns.append(N.reshape(-1, 3))
            cin.append(np.broadcast_to(g.code_in, shape).ravel())
            cout.append(np.broadcast_to(g.code_out, shape).ravel())
            shs.append(np.broadcast_to(g.shade * (1 - 0.04 * ri), shape).ravel())
            kinds.append(np.zeros(n * nu * nv, dtype=np.int8))
            parts.append(np.repeat(ri * 20 + np.arange(n), nu * nv))
            meta.append(dict(n=n, m=nu * nv, hinge=spine[:, 0].copy(), axis=-ep, gidx=r["gidx"]))

        sc = smoothstep(prog * 1.5 - 0.3)                           # seed pod and stamens
        if sc > 0:
            for arr, extra in zip((Ps, Ns, cin, cout, shs, kinds, parts), self.build_center(sc)):
                arr.append(extra)
        geo = dict(P=np.vstack(Ps), N=np.vstack(Ns), code_in=np.concatenate(cin),
                   code_out=np.concatenate(cout), shade=np.concatenate(shs),
                   kind=np.concatenate(kinds), part=np.concatenate(parts), meta=meta)
        return geo

    def build_center(self, sc):
        """Flat-topped seed pod with seed holes, ringed by golden stamens."""
        ds = self.disc_step
        rt, yp = 0.12 * sc, 0.04 + 0.18 * sc
        # top of the pod: a disc
        g = np.arange(-1, 1 + 1e-9, ds / max(rt, 1e-3))
        a, b = np.meshgrid(g, g)
        inside = a * a + b * b <= 1
        a, b = a[inside], b[inside]
        top = np.stack([a * rt, np.full(len(a), yp) + 0.012 * sc * (1 - a * a - b * b), b * rt], 1)
        holes = [(0.0, 0.0)] + [(0.42 * math.cos(i * 1.047), 0.42 * math.sin(i * 1.047)) for i in range(6)] \
            + [(0.76 * math.cos(i * 0.628 + 0.3), 0.76 * math.sin(i * 0.628 + 0.3)) for i in range(10)]
        hole = np.zeros(len(a), dtype=bool)
        for hx, hz in holes:
            hole |= (a - hx) ** 2 + (b - hz) ** 2 < 0.095 ** 2
        # its side: a cone that narrows downward
        nh = max(3, int(yp / ds) + 1)
        na = max(12, int(2 * math.pi * rt / ds))
        hh, aa = np.meshgrid(np.linspace(0, 1, nh), np.linspace(0, 2 * math.pi, na, endpoint=False))
        rr = lerp(0.055 * sc, rt, hh)
        side = np.stack([rr * np.cos(aa), 0.02 + hh * (yp - 0.02), rr * np.sin(aa)], -1).reshape(-1, 3)
        side_n = np.stack([np.cos(aa), np.full(aa.shape, 0.4), np.sin(aa)], -1).reshape(-1, 3)
        # stamens: thin golden threads leaning out and curling, pale tips
        ns = 14
        s = np.linspace(0, 1, ns)
        ang = self.st_ang
        er = np.stack([np.cos(ang), np.zeros(STAMENS), np.sin(ang)], 1)
        ep = np.stack([-np.sin(ang), np.zeros(STAMENS), np.cos(ang)], 1)
        th = 0.15 + 0.75 * s[None] ** 1.3 + 0.1 * self.st_lean[:, None]
        ln = 0.24 * sc * self.st_len
        d = (np.sin(th)[..., None] * er[:, None] + np.cos(th)[..., None] * YV
             + (self.st_lean[:, None, None] * s[None, :, None] ** 2) * ep[:, None])
        fil = np.cumsum(d, axis=1) * (ln / ns)[:, None, None] + (0.13 * sc * er + 0.05 * YV)[:, None]
        fil = fil.reshape(-1, 3)
        anther = np.tile(s > 0.72, STAMENS)

        n_top, n_side, n_fil = len(top), len(side), len(fil)
        P = np.vstack([top, side, fil])
        N = np.vstack([np.tile(YV, (n_top, 1)), side_n / np.linalg.norm(side_n, axis=1, keepdims=True),
                       np.tile(YV, (n_fil, 1))])
        code = np.concatenate([np.where(hole, color_code(ORANGE, FULL), color_code(GOLD, 3)),
                               np.full(n_side, color_code(GREEN, 2)),
                               np.where(anther, color_code(GOLD, 2), color_code(GOLD, FULL))])
        shade = np.concatenate([np.where(hole, 0.22, 1.0), np.full(n_side, 0.8),
                                np.where(anther, 1.0, 0.8)])
        kind = np.concatenate([hole.astype(np.int8), np.zeros(n_side, dtype=np.int8),
                               np.ones(n_fil, dtype=np.int8)])
        part = np.concatenate([np.full(n_top + n_side, P_POD), np.full(n_fil, P_STAMEN)])
        return P, N, code, code, shade, kind, part

    # --- motion ---------------------------------------------------------------
    def kick_petal(self, gi, t, amount):
        self.kick_t[gi] = t
        self.kick_a[gi] = amount

    def move(self, geo, t, amount):
        """World points and normals. Every petal sways on its own around its base,
        the flower breathes, a petal that a drop hits dips and springs back, and
        the whole flower sways on its stem (all in one matrix per petal)."""
        P, N = np.empty_like(geo["P"]), np.empty_like(geo["N"])
        R, S = self.placement()
        DRt = S[:, None] * R.T                             # scale, then sway
        c = PIVOT - PIVOT @ R.T
        breathe = 0.022 * math.sin(t * 0.6 + self.phase)
        start = 0
        for m in geo["meta"]:
            n, k, gi = m["n"], m["m"], m["gidx"]
            age = t - self.kick_t[gi]
            kick = np.where(age >= 0, self.kick_a[gi] * np.exp(-age / 0.55) * np.sin(age * 12), 0.0)
            a = (FLUTTER * amount * (0.035 * np.sin(t * 1.25 * self.pspd[gi] + self.pph[gi]) + breathe)
                 + kick)
            b = FLUTTER * amount * 0.03 * np.sin(t * 0.9 * self.pspd[gi] + 2 * self.pph[gi])
            Rt = rodrigues(m["axis"], a)
            cb, sb = np.cos(b), np.sin(b)
            Ry = np.zeros((n, 3, 3))
            Ry[:, 0, 0], Ry[:, 0, 2], Ry[:, 1, 1], Ry[:, 2, 0], Ry[:, 2, 2] = cb, sb, 1, -sb, cb
            M = (Ry @ Rt).transpose(0, 2, 1)
            h = m["hinge"]
            A = M @ DRt
            off = (h - np.einsum("ni,nij->nj", h, M)) @ DRt + c
            end = start + n * k
            P[start:end] = (np.matmul(geo["P"][start:end].reshape(n, k, 3), A) + off[:, None]).reshape(-1, 3)
            N[start:end] = np.matmul(geo["N"][start:end].reshape(n, k, 3), M @ R.T).reshape(-1, 3)
            start = end
        if len(P) > start:                                   # the stamens quiver together
            Rs = rot_y(0.04 * amount * math.sin(t * 0.7 + self.phase)) @ rot_x(
                0.025 * amount * math.sin(t * 1.7 + 2 * self.phase))
            P[start:] = geo["P"][start:] @ (Rs.T @ DRt) + c
            N[start:] = geo["N"][start:] @ R.T
        return P, N

    def update(self, t, dt):
        """Gentle sway on the stem. Drops push it with springs."""
        tx = SWAY * (0.028 * math.sin(t * 0.43 + self.phase) + 0.012 * math.sin(t * 1.13 + 1.0))
        tz = SWAY * (0.024 * math.sin(t * 0.37 + 2 * self.phase) + 0.01 * math.sin(t * 0.97 + 2.0))
        self.tilt_x.step(tx, dt)
        self.tilt_z.step(tz, dt)
        self.squash.step(0.0, dt)

    def placement(self):
        R = rot_x(self.tilt_x.x) @ rot_z(self.tilt_z.x)
        sq = self.squash.x
        return R, np.array([1 - 0.5 * sq, 1 + sq, 1 - 0.5 * sq])

    def to_world(self, p):
        R, S = self.placement()
        return (np.asarray(p) * S - PIVOT) @ R.T + PIVOT


# ---------------------------------------------------------------------------
# Lotus leaves: round shields that dip in the middle and curl up at a wavy rim,
# with veins running out from the center like the spokes of a wheel.
# ---------------------------------------------------------------------------
class Pad:
    def __init__(self, x, z, radius, lift, tilt, turn, idx):
        self.x, self.z, self.R, self.lift = x, z, radius, lift
        self.tilt, self.turn = math.radians(tilt), math.radians(turn)
        self.idx = idx
        self.phase = random.uniform(0, 2 * math.pi)
        self.wave = random.uniform(0, 2 * math.pi)
        self.bob = Spring(0.9, 0.25)
        self.beads = [self.new_bead() for _ in range(PAD_BEADS)]
        self.local = None

    def new_bead(self, a=None, b=None, born=-1e9):
        if a is None:
            r = self.R * random.uniform(0.15, 0.6)
            ang = random.uniform(0, 2 * math.pi)
            a, b = r * math.cos(ang), r * math.sin(ang)
        return [a, b, random.uniform(0, 2 * math.pi), random.choice((1, 1, 2)), born]

    def height(self, a, b):
        R = self.R
        r = np.sqrt(a * a + b * b) / R
        phi = np.arctan2(b, a)
        return R * (0.09 * r ** 2 + 0.06 * r ** 8 * (0.6 + 0.4 * np.sin(7 * phi + self.wave)))

    def build(self, step):
        R = self.R
        g = np.arange(-R, R + 1e-9, step)
        a, b = np.meshgrid(g, g)
        a, b = a.ravel(), b.ravel()
        phi = np.arctan2(b, a)
        rim = R * (1 + 0.035 * np.sin(5 * phi + self.wave) + 0.02 * np.sin(11 * phi))
        r = np.sqrt(a * a + b * b)
        keep = r <= rim
        a, b, r, phi = a[keep], b[keep], r[keep], phi[keep]
        h = self.height(a, b)
        eps = step * 0.5
        dha = (self.height(a + eps, b) - self.height(a - eps, b)) / (2 * eps)
        dhb = (self.height(a, b + eps) - self.height(a, b - eps)) / (2 * eps)
        N = np.stack([-dha, np.ones(len(a)), -dhb], 1)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        rr = r / R
        spokes = 17
        vein = (0.5 + 0.5 * np.cos(phi * spokes + self.wave)) ** 14 * (rr > 0.07)
        mix = np.where(rr < 0.06, 1, np.where(rr > 0.94, 3, FULL))
        self.code = color_code(GREEN, mix)
        self.shade = (0.74 + 0.16 * rr) * (1 - 0.4 * vein) * np.where(rr > 0.94, 1.12, 1.0)
        self.local = np.stack([a, h, b], 1)
        self.local_n = N

    def matrix(self, t):
        wob = 0.025 * math.sin(t * 0.7 + self.phase) + self.bob.x * 0.5
        return rot_y(self.turn) @ rot_x(self.tilt + wob) @ rot_y(-self.turn)

    def center(self, t):
        return np.array([self.x, WATER_LEVEL + 0.004 + self.lift + 0.006 * math.sin(t * 0.9 + self.phase)
                         - 0.04 * self.bob.x, self.z])

    def world(self, t):
        R = self.matrix(t)
        return self.local @ R.T + self.center(t), self.local_n @ R.T

    def bead_points(self, t):
        R = self.matrix(t)
        out = []
        for bead in self.beads:
            a, b, ph, size, born = bead
            a2 = a + 0.025 * self.R * math.sin(t * 0.5 + ph)          # beads roll in the dish
            b2 = b + 0.025 * self.R * math.cos(t * 0.43 + ph)
            h = float(self.height(np.array([a2]), np.array([b2]))[0])
            out.append((np.array([a2, h + 0.012, b2]) @ R.T + self.center(t), size, ph, born))
        return out

    def contains(self, x, z, margin=0.0):
        return (x - self.x) ** 2 + (z - self.z) ** 2 < (self.R + margin) ** 2


class Layout:
    """Everything that depends on the window size: the braille dot grid."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = min(w / SCENE_W, h / DESIGN_H)
        unit = max(1.0, self.s / 0.95)
        self.dot = max(1, round(DOT_SIZE * unit))
        self.gap = max(1, round(DOT_GAP * unit))
        cell_gap = max(0, round(CELL_GAP * unit))
        step = self.dot + self.gap
        self.cell_w = 2 * step + cell_gap
        self.cell_h = 4 * step + cell_gap
        self.px, self.py = self.cell_w / 2, self.cell_h / 4
        self.pitch = 0.5 * (self.px + self.py)
        self.cols = 2 * (w // self.cell_w + 1)
        self.rows = 4 * (h // self.cell_h + 1)
        self.colmap = self._axis_map(w, self.cell_w, 2, step, self.cols)
        self.rowmap = self._axis_map(h, self.cell_h, 4, step, self.rows)
        self.pixmap = (self.rowmap[None, :] * (self.cols + 1) + self.colmap[:, None]).astype(np.int32)
        self.bayer = np.tile(BAYER4, (self.rows // 4, self.cols // 4 + 1))[:, :self.cols]
        self.scale = LOTUS_SIZE * self.s

    def _axis_map(self, n, cell, per, step, blank):
        p = np.arange(n)
        c, r = p // cell, p % cell
        sub = r // step
        inside = (sub < per) & (r % step < self.dot)
        return np.where(inside, c * per + np.minimum(sub, per - 1), blank)


# ---------------------------------------------------------------------------
# Water sparks drawn straight onto the dot grid: beads (round drops with a
# bright rim, a white catch-light and a tail when they move) and four-point
# glints that grow and shrink as they twinkle.
# ---------------------------------------------------------------------------
def _disc(r):
    pts = [(i, j) for i in range(-r - 1, r + 2) for j in range(-r - 1, r + 2)
           if math.hypot(i, j) <= r + 0.2]
    o = np.array(pts, dtype=float)
    d = np.hypot(o[:, 0], o[:, 1])
    role = np.where(d > r - 0.55, 1, 0)                  # 0 body, 1 rim, 2 catch-light
    if r >= 1:
        hl = np.argmin(np.hypot(o[:, 0] + 0.45 * r, o[:, 1] + 0.45 * r) + 0.01 * d)
        role[hl] = 2
    else:
        role[:] = 1
    return o, role


DISCS = {r: _disc(r) for r in range(4)}
# body, rim, catch-light colors of a bead
BEAD_STYLES = {
    "water": (color_code(DEEP, 3), color_code(AQUA, FULL), color_code(WHITE, 0)),
    "pink": (color_code(PINK, 2), color_code(PINK, FULL), color_code(WHITE, 0)),
    "gold": (color_code(GOLD, 2), color_code(GOLD, FULL), color_code(WHITE, 0)),
}
STYLE_IDS = {name: i for i, name in enumerate(BEAD_STYLES)}
STYLE_CODES = np.array([BEAD_STYLES[name] for name in BEAD_STYLES])
ROLE_BRIGHT = np.array([0.5, 0.95, 1.0])
GLINT_ARMS = np.array([(l * sx, l * sy, l) for l in (1, 2, 3) for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1))],
                      dtype=float)
GLINT_DIAG = np.array([(1, 1), (-1, 1), (1, -1), (-1, -1)], dtype=float)
FILL_PAIRS = [((0, 1), (0, -1)), ((1, 0), (-1, 0)), ((0, 1), (0, -2)), ((1, 0), (-2, 0))]
BRAILLE_BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


def add_beads(pts, L, sx, sy, depth, rad, dx, dy, stretch, tail, bright, style, owner):
    """Round beads. rad: 0-3 dots; (dx, dy): screen direction of motion;
    stretch >= 1 makes them long along it; tail: dots trailing behind."""
    if len(sx) == 0:
        return
    sx, sy, depth = np.asarray(sx, float), np.asarray(sy, float), np.asarray(depth, float)
    rad = np.asarray(rad, int)
    norm = np.hypot(dx, dy) + 1e-9
    ux, uy = dx / norm, dy / norm
    for r in np.unique(rad):
        m = rad == r
        o, role = DISCS[int(r)]
        par = o[None, :, 0] * ux[m, None] + o[None, :, 1] * uy[m, None]
        ox = o[None, :, 0] + ux[m, None] * par * (stretch[m, None] - 1)
        oy = o[None, :, 1] + uy[m, None] * par * (stretch[m, None] - 1)
        x = (sx[m, None] + ox * L.px).ravel()
        y = (sy[m, None] + oy * L.py).ravel()
        codes = STYLE_CODES[style[m]][:, role].ravel()
        b = (bright[m, None] * ROLE_BRIGHT[role][None]).ravel()
        k = len(o)
        pts.add(x, y, np.repeat(depth[m], k), codes, b, 1, np.repeat(owner[m], k))
    tl = np.asarray(tail, int)
    T = int(tl.max()) if len(tl) else 0
    if T > 0:
        ks = np.arange(1, T + 1)
        off = rad[:, None] * stretch[:, None] * 0.8 + ks[None] * 0.9
        x = sx[:, None] - ux[:, None] * off * L.px
        y = sy[:, None] - uy[:, None] * off * L.py
        b = bright[:, None] * 0.85 * (1 - ks[None] / (tl[:, None] + 1))
        keep = ks[None] <= tl[:, None]
        codes = np.broadcast_to(STYLE_CODES[style][:, 1:2], keep.shape)
        pts.add(x[keep], y[keep], np.broadcast_to(depth[:, None], keep.shape)[keep] - 0.01, codes[keep],
                b[keep], 1, np.broadcast_to(owner[:, None], keep.shape)[keep])


def add_glints(pts, L, sx, sy, depth, size, code, bright):
    """Four-point stars: arms up to 3 dots long, short diagonals when big."""
    if len(sx) == 0:
        return
    sx, sy, depth, size = (np.asarray(a, float) for a in (sx, sy, depth, size))
    code, bright = np.asarray(code), np.asarray(bright, float)
    owner = G_FX * 100 + P_ANY
    pts.add(sx, sy, depth, color_code(WHITE, 0), bright, 1, owner)
    lv = GLINT_ARMS[:, 2]
    keep = lv[None] <= size[:, None] + 0.35
    x = sx[:, None] + GLINT_ARMS[None, :, 0] * L.px
    y = sy[:, None] + GLINT_ARMS[None, :, 1] * L.py
    b = bright[:, None] * (1.05 - lv[None] / (size[:, None] + 1.6))
    sh = keep.shape
    pts.add(x[keep], y[keep], np.broadcast_to(depth[:, None], sh)[keep],
            np.broadcast_to(code[:, None], sh)[keep], b[keep], 1, owner)
    big = size > 1.7
    if big.any():
        x = (sx[big, None] + GLINT_DIAG[None, :, 0] * L.px).ravel()
        y = (sy[big, None] + GLINT_DIAG[None, :, 1] * L.py).ravel()
        pts.add(x, y, np.repeat(depth[big], 4), np.repeat(code[big], 4), np.repeat(bright[big] * 0.5, 4),
                1, owner)


# ---------------------------------------------------------------------------
class App:
    def __init__(self, size=None):
        os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        pygame.init()
        pygame.display.set_caption(TITLE)
        info = pygame.display.Info()
        self.desktop = (info.current_w, info.current_h)
        w, h = size or WINDOW_SIZE
        if self.desktop[0] > 0 and self.desktop[1] > 0:
            k = min(1.0, MAX_SCREEN_FRACTION * self.desktop[0] / w,
                    MAX_SCREEN_FRACTION * self.desktop[1] / h)
            w, h = int(w * k), int(h * k)
        w, h = max(w, MIN_WINDOW[0]), max(h, MIN_WINDOW[1])
        self.window_size = (w, h)
        self.fullscreen = False
        self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.boot = time.perf_counter()
        self.cam = Camera()
        self.lotus = None
        self.quality = 0                         # 0 = everything, 1 = no reflection, 2 = no glow
        self.pixel_cap = MAX_RENDER_PIXELS
        self.busy = 1.0 / FPS
        self.slow_for = 0.0
        self.pads = [Pad(*p, idx=i) for i, p in enumerate(PADS)]
        self.letter = None
        self.relayout(w, h)
        self.new_cycle()

    # --- window -----------------------------------------------------------
    def relayout(self, w, h):
        self.out_size = (w, h)
        k = min(1.0, math.sqrt(self.pixel_cap / (w * h)))
        w, h = max(1, int(w * k)), max(1, int(h * k))
        self.view = pygame.Surface((w, h)) if k < 1 else None
        L = self.L = Layout(w, h)
        self.canvas = pygame.Surface((w, h), 0, 32)
        self.shifts = self.canvas.get_shifts()[:3]
        self.dot_rgb = np.zeros((L.rows + 1, L.cols + 1, 3), dtype=np.uint8)
        self.last_on = np.zeros((L.rows, L.cols), dtype=bool)
        n = MOTES
        self.mo_x = np.random.uniform(0, w, n)
        self.mo_y = np.random.uniform(0, h, n)
        self.mo_vy = np.random.uniform(6, 22, n)
        self.mo_ph = np.random.uniform(0, 2 * math.pi, n)
        cols = np.random.choice([WHITE, AQUA, AQUA, PINK, GOLD], n)
        self.mo_code = np.array([color_code(c, 0 if c == WHITE else FULL - 1) for c in cols])
        self.mo_big = np.random.random(n) < 0.3
        self.hint_font = pygame.font.SysFont(FONT_NAMES, max(11, round(13 * L.s ** 0.5)))
        for pad in self.pads:
            pad.build(0.95 * L.pitch / L.scale)
        if self.lotus is not None:
            self.lotus.set_resolution(L.scale, L.pitch)
            self.dews = []                           # they point at the old petal samples
            self.drops = [d for d in self.drops if d["target"][0] != "petal"]

    def set_window(self, w, h):
        if self.desktop[0] > 0:
            w, h = min(w, self.desktop[0]), min(h, self.desktop[1])
        w, h = max(int(w), MIN_WINDOW[0]), max(int(h), MIN_WINDOW[1])
        self.window_size = (w, h)
        self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        self.relayout(w, h)

    def toggle_fullscreen(self):
        try:
            if self.fullscreen:
                self.fullscreen = False
                self.set_window(*self.window_size)
            else:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                self.fullscreen = True
                self.relayout(*self.screen.get_size())
        except pygame.error as err:
            print("Fullscreen is not available here:", err)
            self.fullscreen = False
            self.set_window(*self.window_size)

    # --- story ------------------------------------------------------------
    def new_cycle(self):
        self.start = time.perf_counter()
        self.lotus = Lotus()
        self.lotus.set_resolution(self.L.scale, self.L.pitch)
        self.yaw = math.radians(START_TURN)
        self.hit_time = None                     # when the first drop hits the bud
        self.bloom_end = float("inf")
        self.cycle_len = float("inf")
        self.drops = []
        self.next_drop = DROP_AT
        self.first_drop = True
        self.parts = None                        # flying droplets (3D)
        self.glints = None                       # glints (3D)
        self.ripples = []
        self.rings = []                          # rings of water spreading through the air
        self.dews = []
        self.bloomed = False
        self.next_rain = float("inf")
        self.next_stem_ripple = 2.5
        self.orbit_angle = np.random.uniform(0, 2 * math.pi, len(ORBITS))
        self.orbit_shed = np.zeros(len(ORBITS))
        self.orbit_drip = np.random.uniform(3, 7, len(ORBITS))
        self.flower = None
        self.petal_was = np.zeros(self.lotus.n_petals)
        for pad in self.pads:
            pad.beads = [pad.new_bead() for _ in range(PAD_BEADS)]
        n = WATER_GLINTS
        r = 0.35 + 2.4 * np.sqrt(np.random.random(n))
        a = np.random.uniform(0, 2 * math.pi, n)
        self.wg_pos = np.stack([r * np.cos(a), np.full(n, WATER_LEVEL), r * np.sin(a)], 1)
        self.wg_w = np.random.uniform(0.6, 1.6, n)
        self.wg_ph = np.random.uniform(0, 2 * math.pi, n)
        self.wg_code = np.where(np.random.random(n) < 0.3, color_code(WHITE, 0), color_code(AQUA, 3))

    def bloom_progress(self, t):
        if self.hit_time is None:
            return 0.0
        return clamp01((t - self.hit_time - BLOOM_DELAY) / BLOOM_TIME)

    def camera_progress(self, t):
        if self.hit_time is None:
            return 0.0
        return smootherstep((t - self.hit_time - CAMERA_DELAY) / CAMERA_TIME)

    def update_camera(self, t, dt):
        L = self.L
        c = self.camera_progress(t)
        if self.hit_time is not None:
            spin = math.radians(SPIN_SPEED) * smoothstep((t - self.hit_time - CAMERA_DELAY - 0.5) / 5.0)
            self.yaw += spin * dt
        yaw = self.yaw + 0.035 * math.sin(t * 0.23)                   # the camera drifts a little
        elev = math.radians(lerp(VIEW_START, VIEW_END, c)) + 0.012 * math.sin(t * 0.37)
        zoom = lerp(1.0, ZOOM_END, c)
        look = lerp(0.36, 0.17, c)
        self.cam.set(yaw, elev, L.scale * zoom, L.w / 2, L.h * 0.53, look)

    def spawn_drop(self, target, t):
        """A drop that starts just above the window, over the spot it will hit."""
        tgt = self.target_point(target, t)
        x, z = (0.0, 0.0) if tgt is None else (tgt[0], tgt[2])
        y = self.cam.top_y(x, z, 12 * self.L.s)
        self.drops.append(dict(pos=np.array([x, y, z]), vy=-0.15, target=target, trail=[],
                               born=t, size=3 if target[0] == "bud" else 2))

    def target_point(self, target, t):
        kind = target[0]
        if self.flower is None and kind in ("bud", "petal"):
            return None
        if kind == "bud":
            P = self.flower[0]
            idx = [self.lotus.tip_index(0, k) for k in range(self.lotus.rings[0]["n"])]
            p = P[idx].mean(axis=0)
            p[1] = P[idx, 1].max()
            return p
        if kind == "petal":
            P, N = self.flower[0], self.flower[1]
            return P[target[1]] + N[target[1]] * 0.01
        if kind == "pad":
            pad = self.pads[target[1]]
            a, b = target[2], target[3]
            h = float(pad.height(np.array([a]), np.array([b]))[0])
            return np.array([a, h, b]) @ pad.matrix(t).T + pad.center(t)
        return np.array([target[1], WATER_LEVEL, target[2]])

    def random_target(self):
        """Where the next drop lands: a petal you can see, a leaf or open water."""
        roll = random.random()
        if roll < 0.55 and self.flower is not None:
            P = self.flower[0]
            options = []
            for ri in (0, 1, 2):
                for k in range(self.lotus.rings[ri]["n"]):
                    u = random.uniform(0.55, 0.85)
                    idx = self.lotus.tip_index(ri, k, u, random.uniform(-0.4, 0.4))
                    if P[idx] @ self.cam.fwd > -0.1:
                        options.append((ri, k, idx))
            if options:
                ri, k, idx = random.choice(options)
                return ("petal", idx, int(self.lotus.rings[ri]["gidx"][k]))
        if roll < 0.72:
            pad = random.choice(self.pads)
            r = pad.R * random.uniform(0.1, 0.6)
            a = random.uniform(0, 2 * math.pi)
            return ("pad", pad.idx, r * math.cos(a), r * math.sin(a))
        for _ in range(20):
            r = random.uniform(0.6, 2.0)
            a = random.uniform(0, 2 * math.pi)
            x, z = r * math.cos(a), r * math.sin(a)
            if not any(p.contains(x, z, 0.08) for p in self.pads):
                return ("water", x, z)
        return ("water", 0.0, 1.7)

    def hit(self, drop, p, t):
        kind = drop["target"][0]
        lot = self.lotus
        if kind == "bud":
            self.hit_time = t
            self.bloom_end = t + BLOOM_DELAY + BLOOM_TIME
            self.cycle_len = self.bloom_end + HOLD_TIME
            self.next_rain = self.bloom_end + 2.5 if RAIN_EVERY > 0 else float("inf")
            lot.tilt_x.v += 0.42
            lot.tilt_z.v -= 0.22
            lot.squash.v -= 1.3
            for gi in lot.rings[0]["gidx"]:
                lot.kick_petal(gi, t + random.uniform(0, 0.08), random.uniform(0.05, 0.09))
            self.splash(p, 1.0, SPLASH_BEADS, SPLASH_SPRAY, SPLASH_GLINTS, t)
            self.rings.append(dict(p=p.copy(), t0=t, life=0.95, R=0.55, style="water"))
            self.rings.append(dict(p=p - np.array([0, 0.04, 0]), t0=t + 0.1, life=1.05, R=0.38,
                                   style="pink"))
        elif kind == "petal":
            idx, gi = drop["target"][1], drop["target"][2]
            lot.kick_petal(gi, t, 0.2)
            lot.tilt_x.v += random.uniform(-0.12, 0.12)
            lot.tilt_z.v += random.uniform(-0.12, 0.12)
            self.splash(p, 0.55, 5, 14, 8, t)
            if len(self.dews) < MAX_DEWS:
                self.dews.append([idx, random.choice((1, 2)), random.uniform(0, 6.28), t])
        elif kind == "pad":
            pad = self.pads[drop["target"][1]]
            pad.bob.v += 1.6
            self.splash(p, 0.45, 4, 12, 6, t)
            if len(pad.beads) < PAD_BEADS + 3:
                pad.beads.append(pad.new_bead(drop["target"][2], drop["target"][3], born=t))
        else:
            self.add_ripple(p[0], p[2], t, life=2.6, speed=0.42, amp=1.0)
            self.splash(p + np.array([0, 0.01, 0]), 0.5, 6, 10, 6, t)
            self.add_parts(p[None] + [0, 0.02, 0], np.array([[0.0, 1.25, 0.0]]), [2], ["water"],
                           [1.6])                       # the jet that jumps back up

    def add_ripple(self, x, z, t, life, speed, amp, rose=False, force=False, rings=3):
        live = [rp for rp in self.ripples if t - rp["t0"] < rp["life"]]
        if len(live) >= MAX_RIPPLES and not force:
            return
        self.ripples.append(dict(x=x, z=z, t0=t, life=life, speed=speed, amp=amp, rose=rose, rings=rings))

    def splash(self, p, power, beads, spray, glints, t):
        """Crown of beads, a spray of droplets and a few glints around point p."""
        a = np.linspace(0, 2 * math.pi, beads, endpoint=False) + random.uniform(0, 1)
        h = 0.55 * power * np.random.uniform(0.85, 1.15, beads)
        v = np.stack([np.cos(a) * h, 1.15 * power * np.random.uniform(0.85, 1.15, beads), np.sin(a) * h], 1)
        styles = ["water"] * beads
        if power > 0.9:
            styles = [random.choice(("water", "water", "pink")) for _ in range(beads)]
        self.add_parts(np.tile(p, (beads, 1)), v, np.random.choice((1, 2), beads), styles,
                       np.random.uniform(1.4, 2.2, beads))
        a = np.random.uniform(0, 2 * math.pi, spray)
        h = np.random.uniform(0.2, 1.0, spray) * power
        v = np.stack([np.cos(a) * h, np.random.uniform(0.3, 1.5, spray) * power, np.sin(a) * h], 1)
        self.add_parts(np.tile(p, (spray, 1)), v, np.random.choice((0, 0, 1), spray),
                       [random.choice(("water", "water", "water", "pink", "gold")) for _ in range(spray)],
                       np.random.uniform(0.8, 1.8, spray))
        d = np.random.normal(size=(glints, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        pos = p + d * np.random.uniform(0.04, 0.3, (glints, 1)) * max(power, 0.5)
        self.add_glints3d(pos, t + np.random.uniform(0, 0.35, glints), np.random.uniform(0.4, 0.9, glints),
                          np.random.uniform(1.6, 3.0, glints))

    def add_parts(self, pos, vel, size, styles, life):
        new = dict(p=np.array(pos, float), v=np.array(vel, float), size=np.array(size, int),
                   style=np.array([STYLE_IDS[s] for s in styles]), life=np.array(life, float),
                   life0=np.array(life, float))
        if self.parts is None:
            self.parts = new
        else:
            self.parts = {k: np.concatenate([self.parts[k], new[k]]) for k in new}

    def add_glints3d(self, pos, t0, life, size, code=None, vy=0.0):
        n = len(pos)
        if code is None:
            code = np.where(np.random.random(n) < 0.6, color_code(AQUA, 4), color_code(PINK, 4))
        new = dict(p=np.array(pos, float), t0=np.array(t0, float), life=np.array(life, float),
                   size=np.array(size, float), code=np.asarray(code), vy=np.full(n, vy))
        if self.glints is None:
            self.glints = new
        else:
            self.glints = {k: np.concatenate([self.glints[k], new[k]]) for k in new}

    def update_story(self, t, dt):
        if self.first_drop and t >= self.next_drop:
            self.first_drop = False
            self.spawn_drop(("bud",), t)
        if t >= self.next_rain and t < self.cycle_len - 3:
            self.next_rain = t + RAIN_EVERY * random.uniform(0.7, 1.3)
            self.spawn_drop(self.random_target(), t)
        if t >= self.next_stem_ripple:                  # the stem stirs the water
            self.next_stem_ripple = t + random.uniform(2.6, 4.2)
            base = self.lotus.to_world([0.0, WATER_LEVEL, 0.0])
            self.add_ripple(base[0], base[2], t, life=3.2, speed=0.22, amp=0.4)
        if not self.bloomed and self.hit_time is not None and t >= self.bloom_end:
            self.bloomed = True                          # fully open: a lotus-shaped ring of light
            self.add_ripple(0.0, 0.0, t, life=3.4, speed=0.7, amp=0.7, rose=True, force=True, rings=2)
            n = 40
            a = np.linspace(0, 2 * math.pi, n, endpoint=False)
            r = 1.22 * (1 + 0.08 * np.cos(ORBIT_SCALLOPS * a))
            pos = np.stack([r * np.cos(a), np.full(n, 0.12), r * np.sin(a)], 1)
            self.add_glints3d(pos, t + a / (2 * math.pi) * 0.9, np.full(n, 0.9), np.full(n, 2.4),
                              np.where(np.arange(n) % 2 == 0, color_code(PINK, 4), color_code(AQUA, 4)))

    # --- what to draw -------------------------------------------------------
    def add_lotus(self, pts, t, dt, fade):
        cam, L = self.cam, self.L
        lot = self.lotus
        lot.update(t, dt)
        prog = self.bloom_progress(t)
        geo = lot.geometry(prog)
        amount = 0.25 + 0.75 * smoothstep(prog * 1.6)
        P, N = lot.move(geo, t, amount)
        self.flower = (P, N)
        if 0 < prog < 1:
            # water left from the first drop runs off the outer petals as they open
            po = lot.petal_open(prog)
            n0 = lot.rings[0]["n"] + lot.rings[1]["n"]
            crossed = np.flatnonzero((po[:n0] >= 0.55) & (self.petal_was[:n0] < 0.55))
            for gi in crossed:
                if random.random() < 0.6:
                    ri, k = (0, gi) if gi < lot.rings[0]["n"] else (1, gi - lot.rings[0]["n"])
                    idx = lot.tip_index(ri, k, 0.97)
                    out = P[idx] * np.array([1.0, 0.0, 1.0])
                    out /= np.linalg.norm(out) + 1e-9
                    self.add_parts(P[idx:idx + 1], (out * 0.25 + np.array([0, 0.15, 0]))[None],
                                   [random.choice((1, 2))], ["water"], [2.5])
            self.petal_was = po
        sx, sy, z, _ = cam.project(P)
        Nv = cam.view(N)
        shade, kind = geo["shade"], geo["kind"]
        light = 0.5 + 0.5 * np.abs(Nv @ LIGHT)
        lit = (light * shade) ** 0.8 * 1.08
        back = Nv[:, 2] < 0                              # you see the outer face of the petal
        code = np.where(back, geo["code_out"], geo["code_in"])
        lit = np.where(back, lit * 0.92, lit)
        spec = np.where(back, 0.0, np.maximum(Nv @ HALF, 0) ** 24 * 0.35)
        if self.hit_time is None and t > DROP_AT - 1.0:  # the waiting bud glows softly
            lit = lit * (0.92 + 0.08 * math.sin(t * 3.2))
        bright = np.where(kind == 1, shade, lit + spec) * fade
        owner = G_FLOWER * 100 + geo["part"]
        pts.add(sx, sy, z * DEPTH_K, code, np.clip(bright, 0, 1), kind, owner)

        # the stem: a green tube from the water up to the flower
        top = lot.to_world([0.0, -0.06, 0.0])
        s0 = (WATER_LEVEL - PIVOT[1]) / (top[1] - PIVOT[1])
        ns = max(8, int((top[1] - WATER_LEVEL) * L.scale / (0.8 * L.pitch)))
        nr = max(8, int(2 * math.pi * 0.035 * L.scale / (0.8 * L.pitch)))
        s = np.linspace(s0, 1, ns)
        a = np.linspace(0, 2 * math.pi, nr, endpoint=False)
        bow = 0.03 * s * (1 - s)
        c = PIVOT + s[:, None] * (top - PIVOT) + bow[:, None] * np.array([1.0, 0, 0.4])
        ring = np.stack([np.cos(a), np.zeros(nr), np.sin(a)], 1)
        SP = (c[:, None, :] + 0.034 * ring[None]).reshape(-1, 3)
        SN = np.tile(ring, (ns, 1))
        ssx, ssy, sz, _ = cam.project(SP)
        sl = 0.42 + 0.58 * np.abs(cam.view(SN) @ LIGHT)
        pts.add(ssx, ssy, sz * DEPTH_K, color_code(GREEN, FULL), sl * fade, 0, G_STEM * 100 + P_ANY)

        if REFLECTION and self.quality < 1:
            # the flower upside down in the water, broken up by small waves
            R = np.vstack([P[::4], SP[::2]])
            rb = np.concatenate([lit[::4], sl[::2] * 0.8])
            rc = np.concatenate([code[::4], np.full(len(SP[::2]), color_code(GREEN, FULL))])
            R[:, 1] = 2 * WATER_LEVEL - R[:, 1]
            under = WATER_LEVEL - R[:, 1]
            R[:, 0] += 0.014 * np.sin(R[:, 1] * 26 + t * 2.3) * np.minimum(1.0, under * 6)
            R[:, 2] += 0.012 * np.cos(R[:, 1] * 21 + t * 1.9) * np.minimum(1.0, under * 6)
            rx, ry, rz, _ = cam.project(R)
            br = (0.36 * rb * np.clip(1 - under / 1.2, 0, 1)
                  * (0.75 + 0.25 * np.sin(ry * 0.35 + t * 3.1)) * fade)
            pts.add(rx, ry, rz * DEPTH_K, rc, br, 0, G_REFL * 100 + P_ANY, 0.75)

        # drops that stay on the petals; they catch the light as the flower turns
        if self.dews:
            idx = np.array([d[0] for d in self.dews])
            Pd = P[idx] + N[idx] * 0.016
            dsx, dsy, dz, _ = cam.project(Pd)
            nv = Nv[idx]
            shine = np.maximum(nv @ HALF, 0) ** 6
            grow = np.array([smoothstep((t - d[3]) / 0.25) for d in self.dews])
            size = np.array([d[1] for d in self.dews])
            b = (0.55 + 0.45 * shine) * grow * fade
            n = len(idx)
            add_beads(pts, L, dsx, dsy, dz * DEPTH_K + 0.05, size, np.zeros(n), np.ones(n), np.ones(n),
                      np.zeros(n, int), b, np.zeros(n, int), np.full(n, G_DROP * 100 + P_ANY))
            ph = np.array([d[2] for d in self.dews])
            tw = shine * (0.5 + 0.5 * np.sin(t * 4 + ph)) * grow
            m = tw > 0.35
            add_glints(pts, L, dsx[m], dsy[m] - L.py, dz[m] * DEPTH_K + 0.1, tw[m] * 2.6,
                       np.full(m.sum(), color_code(AQUA, 3)), tw[m] * fade)

    def add_pads(self, pts, t, dt, fade):
        cam, L = self.cam, self.L
        for pad in self.pads:
            pad.bob.step(0.0, dt)
            P, N = pad.world(t)
            sx, sy, z, _ = cam.project(P)
            Nv = cam.view(N)
            light = 0.45 + 0.55 * np.abs(Nv @ LIGHT)
            b = (light * pad.shade) ** 0.9 * fade
            pts.add(sx, sy, z * DEPTH_K, pad.code, np.clip(b, 0, 1), 0, (G_PAD + pad.idx) * 100 + P_ANY)
            if pad.lift > 0:                              # a leaf that stands on its stalk
                c = pad.center(t)
                ns = max(4, int(pad.lift * L.scale / (0.8 * L.pitch)))
                s = np.linspace(0, 1, ns)
                a = np.linspace(0, 2 * math.pi, 8, endpoint=False)
                cc = np.stack([np.full(ns, c[0]), WATER_LEVEL + s * (c[1] - WATER_LEVEL), np.full(ns, c[2])], 1)
                ring = np.stack([np.cos(a), np.zeros(8), np.sin(a)], 1) * 0.018
                SP = (cc[:, None] + ring[None]).reshape(-1, 3)
                ssx, ssy, sz, _ = cam.project(SP)
                pts.add(ssx, ssy, sz * DEPTH_K, color_code(GREEN, FULL), 0.7 * fade, 0,
                        (G_PAD + pad.idx) * 100 + 98)
            beads = pad.bead_points(t)
            if beads:
                bp = np.array([b[0] for b in beads])
                bsx, bsy, bz, _ = cam.project(bp)
                n = len(beads)
                size = np.array([b[1] for b in beads])
                ph = np.array([b[2] for b in beads])
                grow = np.array([smoothstep((t - b[3]) / 0.3) for b in beads])
                tw = 0.5 + 0.5 * np.sin(t * 2.2 + ph)
                add_beads(pts, L, bsx, bsy, bz * DEPTH_K + 0.05, size, np.zeros(n), np.ones(n), np.ones(n),
                          np.zeros(n, int), (0.6 + 0.4 * tw) * grow * fade, np.zeros(n, int),
                          np.full(n, G_DROP * 100 + P_ANY))
                m = tw > 0.93
                add_glints(pts, L, bsx[m], bsy[m] - L.py, bz[m] * DEPTH_K + 0.1, np.full(m.sum(), 2.0),
                           np.full(m.sum(), color_code(AQUA, 3)), np.full(m.sum(), 0.9 * fade))

    def add_water(self, pts, t, dt, fade):
        """Rings on the water and tiny flashes of light."""
        cam, L = self.cam, self.L
        keep = []
        xs, ys, zs, bs, cs = [], [], [], [], []
        for rp in self.ripples:
            age = t - rp["t0"]
            if age > rp["life"]:
                continue
            keep.append(rp)
            if age < 0:
                continue
            for j, lag in enumerate((0.0, 0.16, 0.32)[:rp["rings"]]):
                a_ = age - lag
                if a_ <= 0:
                    continue
                r = rp["speed"] * a_ * (1.0 + 0.4 * (1 - a_ / rp["life"]))
                n = int(min(max(2 * math.pi * r * cam.scale / (1.7 * L.pitch), 10), 420))
                phi = np.linspace(0, 2 * math.pi, n, endpoint=False)
                rr = r * (1 + 0.045 * np.cos(ORBIT_SCALLOPS * phi + t * 0.4)) if rp["rose"] else r
                xs.append(rp["x"] + rr * np.cos(phi))
                zs.append(rp["z"] + rr * np.sin(phi))
                ys.append(np.full(n, WATER_LEVEL + 0.002))
                env = rp["amp"] * (1 - a_ / rp["life"]) ** 1.4 * (1 - 0.3 * j)
                bs.append(np.full(n, env))
                cs.append(np.full(n, color_code(PINK, 4) if rp["rose"] and j == 0 else
                                  color_code(AQUA, FULL if j == 0 else 3)))
        self.ripples = keep
        if xs:
            P = np.stack([np.concatenate(xs), np.concatenate(ys), np.concatenate(zs)], 1)
            sx, sy, z, _ = cam.project(P)
            pts.add(sx, sy, z * DEPTH_K, np.concatenate(cs), np.clip(np.concatenate(bs), 0, 1) * fade, 1,
                    G_FX * 100 + P_ANY)

        flash = np.maximum(0, np.sin(t * self.wg_w + self.wg_ph)) ** 12
        m = flash > 0.04
        if m.any():
            sx, sy, z, _ = cam.project(self.wg_pos[m])
            b = flash[m] * 0.9 * fade
            code = self.wg_code[m]
            pts.add(sx, sy, z * DEPTH_K, code, b, 1, G_FX * 100 + P_ANY)
            w = b > 0.45                                  # bright ones as a short flat dash
            for dx in (-1, 1):
                pts.add(sx[w] + dx * L.px, sy[w], z[w] * DEPTH_K, code[w], b[w] * 0.6, 1, G_FX * 100 + P_ANY)

    def add_drops(self, pts, t, dt, fade):
        """Falling drops: a stretched bead with a faint trail of mist."""
        cam, L = self.cam, self.L
        keep = []
        for d in self.drops:
            tgt = self.target_point(d["target"], t)
            p = d["pos"]
            d["vy"] -= DROP_GRAVITY * dt
            p[1] += d["vy"] * dt
            if tgt is not None:
                k = min(1.0, dt * 6)
                p[0] += (tgt[0] - p[0]) * k
                p[2] += (tgt[2] - p[2]) * k
                if p[1] <= tgt[1]:
                    self.hit(d, tgt, t)
                    continue
            d["trail"].append(p.copy())
            d["trail"] = d["trail"][-12:]
            keep.append(d)
            sx, sy, z, k_ = cam.project(p[None])
            sx2, sy2, _, _ = cam.project((p + np.array([0, -0.05, 0]))[None])
            speed = min(1.0, -d["vy"] / 2.0)
            add_beads(pts, L, sx, sy, z * DEPTH_K + 0.2, np.array([d["size"]]), sx2 - sx, sy2 - sy,
                      np.array([1.0 + 0.6 * speed]), np.array([int(2 + 4 * speed)]), np.array([fade]),
                      np.array([0]), np.array([G_DROP * 100 + P_ANY]))
            if len(d["trail"]) > 3:
                tr = np.array(d["trail"][:-3])
                tsx, tsy, tz, _ = cam.project(tr)
                life = np.linspace(0.15, 0.6, len(tr))
                jitter = np.sin(np.arange(len(tr)) * 2.3 + t * 9) * L.px
                pts.add(tsx + jitter, tsy, tz * DEPTH_K, color_code(AQUA, 3), life * fade, 1, G_FX * 100 + P_ANY)
        self.drops = keep

    def add_particles(self, pts, t, dt, fade):
        cam, L = self.cam, self.L
        pr = self.parts
        if pr is not None and len(pr["p"]):
            pr["v"][:, 1] -= 3.0 * dt
            pr["v"][:, [0, 2]] *= math.exp(-dt * 0.6)
            pr["p"] += pr["v"] * dt
            pr["life"] -= dt
            down = (pr["p"][:, 1] < WATER_LEVEL) & (pr["v"][:, 1] < 0)
            for i in np.flatnonzero(down):                # landed: a ring on the water, or a bead on a leaf
                x, z = pr["p"][i, 0], pr["p"][i, 2]
                pad = next((pd for pd in self.pads if pd.contains(x, z)), None)
                if pad is not None:
                    if pr["size"][i] >= 2 and len(pad.beads) < PAD_BEADS + 3:
                        pad.beads.append(pad.new_bead(x - pad.x, z - pad.z, born=t))
                elif pr["size"][i] >= 2 and random.random() < 0.35:
                    self.add_ripple(x, z, t, life=1.3, speed=0.24, amp=0.32, rings=2)
            live = (pr["life"] > 0) & ~down
            self.parts = pr = {k: v[live] for k, v in pr.items()}
            if len(pr["p"]):
                sx, sy, z, _ = cam.project(pr["p"])
                sx2, sy2, _, _ = cam.project(pr["p"] + pr["v"] * 0.04)
                speed = np.minimum(1.0, np.linalg.norm(pr["v"], axis=1) / 1.6)
                b = np.clip(pr["life"] / pr["life0"] * 2.0, 0, 1) * fade
                owner = np.where(pr["size"] >= 1, G_DROP * 100 + P_ANY, G_FX * 100 + P_ANY)
                add_beads(pts, L, sx, sy, z * DEPTH_K + 0.1, pr["size"], sx2 - sx, sy2 - sy,
                          1 + 0.5 * speed * (pr["size"] > 0), np.round(speed * 3).astype(int) * (pr["size"] > 0),
                          b, pr["style"], owner)
        g = self.glints
        if g is not None and len(g["p"]):
            age = t - g["t0"]
            live = age < g["life"]
            self.glints = g = {k: v[live] for k, v in g.items()}
            age = age[live]
            g["p"][:, 1] += g["vy"] * dt
            on = age >= 0
            if on.any():
                env = np.sin(math.pi * np.clip(age[on] / g["life"][on], 0, 1)) ** 0.8
                sx, sy, z, _ = cam.project(g["p"][on])
                add_glints(pts, L, sx, sy, z * DEPTH_K + 0.15, g["size"][on] * env, g["code"][on], env * fade)
        keep = []
        for rg in self.rings:                             # rings of water spreading through the air
            age = t - rg["t0"]
            if age > rg["life"]:
                continue
            keep.append(rg)
            if age < 0:
                continue
            f = age / rg["life"]
            r = rg["R"] * ease_out(f)
            n = int(min(max(2 * math.pi * r * cam.scale / (2.0 * L.pitch), 8), 300))
            phi = np.linspace(0, 2 * math.pi, n, endpoint=False)
            lift = 0.16 * rg["R"] * math.sin(math.pi * min(1.0, f * 1.3)) - 0.1 * f * f
            P = rg["p"] + np.stack([r * np.cos(phi), np.full(n, lift), r * np.sin(phi)], 1)
            sx, sy, z, _ = cam.project(P)
            code = BEAD_STYLES[rg["style"]][1]
            broken = np.sin(phi * 7 + rg["R"] * 40) > (f * 2.2 - 1.2)      # it breaks into beads
            b = (1 - f) ** 1.3 * (0.6 + 0.4 * np.sin(phi * 6 + t * 10)) * fade * broken
            pts.add(sx, sy, z * DEPTH_K + 0.1, code, b, 1, G_FX * 100 + P_ANY)
        self.rings = keep

    def add_orbits(self, pts, t, dt, fade):
        """Streams of beads circling the flower on lotus-shaped paths."""
        if self.hit_time is None:
            return
        cam, L = self.cam, self.L
        grow = smoothstep((t - (self.hit_time + BLOOM_DELAY + 0.7 * BLOOM_TIME)) / 3.5)
        if grow <= 0:
            return
        for i, (R, H, speed, tilt, style, arc) in enumerate(ORBITS):
            w = math.radians(speed)
            self.orbit_angle[i] += w * dt * (0.4 + 0.6 * grow)
            head = self.orbit_angle[i]
            span = math.radians(arc) * grow
            n = int(max(6, span * R * cam.scale / (1.25 * L.pitch)))
            j = np.arange(n)
            th = head - math.copysign(1, w) * span * j / max(n - 1, 1)
            r = R * (1 + 0.025 * np.cos(ORBIT_SCALLOPS * th + t * 0.3))
            y = H + 0.02 * np.sin(2 * th + t * 0.6 + i)
            P = np.stack([r * np.cos(th), y, r * np.sin(th)], 1)
            tilt_r = rot_y(i * 2.1) @ rot_x(math.radians(tilt)) @ rot_y(-i * 2.1)
            P = P @ tilt_r.T
            # fine spray around the stream
            rng = np.random.default_rng(i * 7 + 1)
            spray = rng.normal(size=(n, 3)) * 0.016
            sx, sy, z, _ = cam.project(P)
            fsx, fsy, fz, _ = cam.project(P + spray * (0.6 + 0.4 * np.sin(t * 2 + j[:, None] * 0.3)))
            f = j / max(n - 1, 1)
            shimmer = 0.7 + 0.3 * np.sin(j * 0.8 - t * 9)
            near = np.clip(0.55 + 0.45 * z / R, 0.35, 1.0)          # the far side is dimmer
            b = (1 - f) ** 1.3 * shimmer * fade * grow * near
            body, rim, hl = BEAD_STYLES[style]
            code = np.where(f < 0.25, hl, np.where(j % 3 == 0, rim, body if style == "water" else rim))
            owner = G_FX * 100 + P_ANY
            pts.add(sx, sy, z * DEPTH_K + 0.05, code, b, 1, owner)
            m = j % 3 == 1
            pts.add(fsx[m], fsy[m], fz[m] * DEPTH_K, rim, b[m] * 0.5, 1, owner)
            # beads along the stream, the biggest at the head
            bi = np.concatenate([[0], np.arange(8, n, 9)])
            bi = bi[bi < n]
            size = np.where(bi == 0, 2, 1)
            ahead = P[bi] + (P[np.maximum(bi - 1, 0)] - P[np.minimum(bi + 1, n - 1)])
            sx2, sy2, _, _ = cam.project(ahead)
            add_beads(pts, L, sx[bi], sy[bi], z[bi] * DEPTH_K + 0.2, size, sx2 - sx[bi], sy2 - sy[bi],
                      np.where(bi == 0, 1.4, 1.0), np.where(bi == 0, 3, 0), np.minimum(1.0, b[bi] * 1.2),
                      np.full(len(bi), STYLE_IDS[style]), np.full(len(bi), G_DROP * 100 + P_ANY))
            # glints that twinkle along the stream
            gi = np.arange(4, n, 11)
            tw = np.maximum(0, np.sin(t * 5 + gi * 1.7)) ** 3
            m = tw > 0.2
            add_glints(pts, L, sx[gi][m], sy[gi][m], z[gi][m] * DEPTH_K + 0.25, tw[m] * 2.5,
                       np.full(m.sum(), rim), tw[m] * fade * grow)
            # the stream sheds glints that hang in the air, and drips now and then
            self.orbit_shed[i] -= dt
            if self.orbit_shed[i] <= 0 and grow > 0.5:
                self.orbit_shed[i] = random.uniform(0.18, 0.4)
                k = random.randrange(0, max(1, n // 2))
                self.add_glints3d(P[k:k + 1] + np.random.normal(size=(1, 3)) * 0.03, [t], [random.uniform(0.6, 1.1)],
                                  [random.uniform(1.5, 2.6)], [rim], vy=-0.05)
            self.orbit_drip[i] -= dt
            if self.orbit_drip[i] <= 0 and grow > 0.9:
                self.orbit_drip[i] = random.uniform(4, 8)
                tangent = (P[0] - P[min(1, n - 1)]) / max(1e-6, np.linalg.norm(P[0] - P[min(1, n - 1)]))
                self.add_parts(P[:1], (tangent * 0.35)[None], [1], [style], [3.0])

    def add_motes(self, pts, t, dt, fade):
        L = self.L
        self.mo_y -= self.mo_vy * L.s * dt
        gone = self.mo_y < -10
        if gone.any():
            self.mo_y[gone] = L.h + 5
            self.mo_x[gone] = np.random.uniform(0, L.w, gone.sum())
        tw = 0.5 + 0.5 * np.sin(t * 2.4 + self.mo_ph)
        x = self.mo_x + 12 * L.s * np.sin(t * 0.6 + self.mo_ph)
        b = tw * fade * 0.7
        owner = G_FX * 100 + P_ANY
        pts.add(x, self.mo_y, D_BACK, self.mo_code, b, 1, owner)
        m = self.mo_big & (tw > 0.7)                      # bright ones twinkle as a small x
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            pts.add(x[m] + dx * L.px, self.mo_y[m] + dy * L.py, D_BACK, self.mo_code[m], b[m] * 0.5, 1, owner)

    # --- dots to pixels -----------------------------------------------------
    def rasterize(self, pts):
        L = self.L
        R, C = L.rows, L.cols
        self.dot_rgb[:] = BACKGROUND
        on = np.zeros((R, C), dtype=bool)
        arrays = pts.arrays()
        if arrays is not None:
            x, y, d, c, b, k, o, tn = arrays
            col = (x * (1 / L.px) + 1).astype(np.int32) - 1
            row = (y * (1 / L.py) + 1).astype(np.int32) - 1
            ok = np.flatnonzero((col >= 0) & (col < C) & (row >= 0) & (row < R) & (b > 0.02))

            # z-buffer: draw far to near, the nearest point wins each dot
            q = np.clip((d[ok] + 64.0) * 500.0, 0, 65535).astype(np.uint16)
            order = np.argsort(q, kind="stable")
            win = np.full(R * C, -1, dtype=np.int64)
            win[(row[ok] * C + col[ok])[order]] = ok[order]

            # Fill tiny holes inside solid things: an empty dot between two dots of
            # the same thing takes its neighbour's point. A dot that shows something
            # far behind, between two dots of one nearer petal or leaf, is a hole too:
            # the samples of the near petal just missed that dot.
            src = win.reshape(R, C).copy()
            ow = np.where(src >= 0, o[src], -1).astype(np.int32)
            solid = (ow >= 0) & (ow < G_DROP * 100)
            fo = np.where(solid, ow, -1)
            fz = np.where(src >= 0, d[src], -1e9).astype(np.float32)
            flat = solid & ((ow % 100 < 90) | (ow // 100 >= G_PAD))      # petals and leaves
            inner = (slice(2, R - 2), slice(2, C - 2))
            fo_in, src_in, fz_in = fo[inner], src[inner], fz[inner]
            for (ay, ax), (by, bx) in FILL_PAIRS:
                sa = (slice(2 - ay, R - 2 - ay), slice(2 - ax, C - 2 - ax))
                sb = (slice(2 - by, R - 2 - by), slice(2 - bx, C - 2 - bx))
                oa, ob = fo[sa], fo[sb]
                za = np.minimum(fz[sa], fz[sb])
                m = (oa >= 0) & (oa == ob) & ((src_in < 0) | (flat[sa] & (fo_in != oa) & (fz_in < za - 0.12)))
                if m.any():
                    src_in[m] = src[sa][m]
                    fo_in[m] = oa[m]
                    fz_in[m] = za[m]
            src = src.ravel()
            has = src >= 0
            sel = src[has]
            code = np.full(R * C, -1, dtype=np.int32)
            bb = np.zeros(R * C, dtype=np.float32)
            kk = np.zeros(R * C, dtype=np.int8)
            dd = np.full(R * C, -1e9, dtype=np.float32)
            oo = np.full(R * C, -1, dtype=np.int32)
            tt = np.ones(R * C, dtype=np.float32)
            code[has], bb[has], kk[has], dd[has], oo[has], tt[has] = c[sel], b[sel], k[sel], d[sel], o[sel], tn[sel]
            code, bb, kk, dd, oo, tt = (a.reshape(R, C) for a in (code, bb, kk, dd, oo, tt))
            grp = np.where(oo >= 0, oo // 100, -1)

            if OUTLINE:
                # thin dark line where something in front touches something behind it,
                # and between neighbouring petals
                part = np.where(oo >= 0, oo % 100, P_ANY)
                gap = np.zeros((R, C), dtype=bool)
                solid = (grp >= 0) & (grp < G_DROP)
                cutter = (grp >= 0) & (grp < G_FX)
                for me, nb in (((slice(None), slice(0, -1)), (slice(None), slice(1, None))),
                               ((slice(None), slice(1, None)), (slice(None), slice(0, -1))),
                               ((slice(0, -1), slice(None)), (slice(1, None), slice(None))),
                               ((slice(1, None), slice(None)), (slice(0, -1), slice(None)))):
                    g0, g1 = grp[me], grp[nb]
                    p0, p1 = part[me], part[nb]
                    d0, d1 = dd[me], dd[nb]
                    same = g1 == g0
                    behind = d1 > d0 + 0.03
                    petals = same & (p1 != p0) & (p0 < 90) & (p1 < 90)
                    gap[me] |= solid[me] & (
                        (cutter[nb] & ~same & (d1 > d0 + 0.3))
                        | (same & (d1 > d0 + 0.35))
                        | (petals & (behind | ((np.abs(d1 - d0) <= 0.03) & (p1 > p0)))))
                code[gap] = -1

            filled = code >= 0
            if DITHER:
                on = filled & ((kk == 1) | (0.15 + np.power(bb, DITHER_CURVE) > L.bayer))
            else:
                on = filled
            bv = bb[on]
            rgb = BASE_RGB[code[on]] * ((0.3 + 0.7 * bv) * tt[on])[:, None]
            hl = np.clip((bv - 0.9) * 2.5, 0, 1)[:, None] * 0.45
            rgb = rgb + (255 - rgb) * hl
            self.dot_rgb[:R, :C][on] = np.clip(rgb, 0, 255).astype(np.uint8)
        self.last_on = on
        rgb = self.dot_rgb.astype(np.uint32)
        r, g, b = self.shifts
        packed = (rgb[..., 0] << r) | (rgb[..., 1] << g) | (rgb[..., 2] << b)
        pygame.surfarray.blit_array(self.canvas, packed.ravel().take(L.pixmap))

    # --- extras -----------------------------------------------------------
    def render_hint(self):
        age = time.perf_counter() - self.boot
        if not SHOW_HINT or age > 7:
            return
        a = 1 - smoothstep((age - 5.5) / 1.5)
        parts = ["drag the window edge or + / - to resize", "F fullscreen    SPACE restart    "
                 "D drop    S screenshot    T braille text"]
        lines = ["    ".join(parts)]
        w, h = self.out_size
        if self.hint_font.size(lines[0])[0] > w - 12:
            lines = parts
        color = tuple(int(120 * a) for _ in range(3))
        y = h - 6
        for text in reversed(lines):
            g = self.hint_font.render(text, True, color)
            y -= g.get_height()
            self.screen.blit(g, ((w - g.get_width()) / 2, y))

    def save_screenshot(self):
        os.makedirs("screenshots", exist_ok=True)
        name = time.strftime("screenshots/lotus_%Y%m%d_%H%M%S.png")
        pygame.image.save(self.screen, name)
        print("Saved", name)

    def braille_text(self):
        on = self.last_on
        R, C = on.shape
        cells = on.reshape(R // 4, 4, C // 2, 2)
        val = np.zeros((R // 4, C // 2), dtype=np.int64)
        for r in range(4):
            for c in range(2):
                val += cells[:, r, :, c] * BRAILLE_BITS[r][c]
        lines = ["".join(chr(0x2800 + v) for v in row).rstrip("⠀") for row in val.tolist()]
        while lines and not lines[0]:
            lines.pop(0)
        while lines and not lines[-1]:
            lines.pop()
        used = [len(l) - len(l.lstrip("⠀")) for l in lines if l]
        cut = min(used) if used else 0
        return "\n".join(l[cut:] for l in lines) + "\n"

    def save_braille(self):
        os.makedirs("screenshots", exist_ok=True)
        name = time.strftime("screenshots/lotus_%Y%m%d_%H%M%S.txt")
        with open(name, "w", encoding="utf-8") as f:
            f.write(self.braille_text())
        print("Saved", name)

    # --- the letter -------------------------------------------------------
    def build_letter(self, w, h):
        """Render the title and the message once for this window size."""
        size = max(10, int(min(h / 24, w / 34)))
        title_font = title_font_for(size)
        body_font = pygame.font.SysFont(LETTER_FONTS, size, italic=True)

        flat = title_font.render(LETTER_TITLE, True, TITLE_COLOR)
        tw, th = flat.get_size()
        lean = int(th * TITLE_SLANT)
        title = pygame.Surface((tw + lean, th), pygame.SRCALPHA)
        for y in range(th):                      # shift each row: more lean at the top
            title.blit(flat, (int(lean * (1 - y / th)), y), (0, y, tw, 1))

        lines = [body_font.render(s, True, TEXT_COLOR) for s in LETTER]
        step = int(body_font.get_linesize() * 1.15)
        body = pygame.Surface((w, step * len(lines)), pygame.SRCALPHA)
        for i, line in enumerate(lines):
            body.blit(line, ((w - line.get_width()) // 2, i * step))
        self.letter = ((w, h), title, body)

    def draw_stars(self, age, show):
        """Twinkling four-point stars, in the same places every frame."""
        w, h = self.out_size
        rng = random.Random(7)
        for _ in range(STARS):
            x, y = rng.random() * w, rng.random() * h
            r = rng.uniform(3, 9) * max(0.7, h / 600)
            twinkle = 0.5 + 0.5 * math.sin(age * rng.uniform(1.0, 3.0) + rng.uniform(0, 6.28))
            r *= show * (0.35 + 0.65 * twinkle)
            q = r * 0.22
            pygame.draw.polygon(self.screen, (212, 83, 126), [
                (x, y - r), (x + q, y - q), (x + r, y), (x + q, y + q),
                (x, y + r), (x - q, y + q), (x - r, y), (x - q, y - q)])

    def draw_letter(self, age):
        """age: seconds since the flower disappeared."""
        w, h = self.out_size
        if self.letter is None or self.letter[0] != (w, h):
            self.build_letter(w, h)
        _, title, body = self.letter
        gap = title.get_height() // 3
        top = (h - title.get_height() - gap - body.get_height()) // 2
        self.screen.fill(BACKGROUND)             # the same black as behind the flower
        self.draw_stars(age, smoothstep(age / 1.0))
        title.set_alpha(int(255 * smoothstep(age / 1.5)))
        self.screen.blit(title, ((w - title.get_width()) // 2, top))
        body.set_alpha(int(255 * smoothstep((age - 2.5) / 2.0)))
        self.screen.blit(body, (0, top + title.get_height() + gap))

    # --- main loop --------------------------------------------------------
    def frame(self, t, dt):
        if t > self.cycle_len + FADE_TIME:       # the flower is gone: show the letter
            self.draw_letter(t - self.cycle_len - FADE_TIME)
            return
        fade = smoothstep(t / FADE_IN) * (1.0 - smoothstep((t - self.cycle_len) / FADE_TIME))
        L = self.L
        self.update_camera(t, dt)
        pts = Points()
        self.add_motes(pts, t, dt, max(fade, 0.3))
        self.update_story(t, dt)
        self.add_lotus(pts, t, dt, fade)
        self.add_pads(pts, t, dt, fade)
        self.add_water(pts, t, dt, fade)
        self.add_drops(pts, t, dt, fade)
        self.add_particles(pts, t, dt, fade)
        self.add_orbits(pts, t, dt, fade)
        self.rasterize(pts)

        out = self.view if self.view is not None else self.screen
        out.blit(self.canvas, (0, 0))
        if GLOW and self.quality < 2:
            small = pygame.transform.smoothscale(self.canvas, (max(1, L.w // 6), max(1, L.h // 6)))
            blur = pygame.transform.smoothscale(small, (L.w, L.h))
            for _ in range(GLOW_PASSES):
                out.blit(blur, (0, 0), special_flags=pygame.BLEND_ADD)
        if self.view is not None:
            pygame.transform.scale(self.view, self.out_size, self.screen)
        self.render_hint()

    def run(self):
        running = True
        last = time.perf_counter()
        while running:
            self.clock.tick(FPS)
            now = time.perf_counter()
            dt = min(now - last, 0.1)
            last = now
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE and not self.fullscreen:
                    if (event.w, event.h) != self.out_size:
                        self.set_window(event.w, event.h)
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        if self.fullscreen and event.key == pygame.K_ESCAPE:
                            self.toggle_fullscreen()
                        else:
                            running = False
                    elif event.key == pygame.K_SPACE:
                        self.new_cycle()
                    elif event.key == pygame.K_d:
                        t = now - self.start
                        if self.hit_time is None:
                            if self.first_drop:
                                self.next_drop = t
                        else:
                            self.spawn_drop(self.random_target(), t)
                    elif event.key == pygame.K_s:
                        self.save_screenshot()
                    elif event.key == pygame.K_t:
                        self.save_braille()
                    elif event.key in (pygame.K_f, pygame.K_F11):
                        self.toggle_fullscreen()
                    elif not self.fullscreen and event.key in (pygame.K_PLUS, pygame.K_EQUALS,
                                                               pygame.K_KP_PLUS):
                        self.set_window(self.out_size[0] * 1.15, self.out_size[1] * 1.15)
                    elif not self.fullscreen and event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                        self.set_window(self.out_size[0] / 1.15, self.out_size[1] / 1.15)
            self.frame(time.perf_counter() - self.start, dt)
            pygame.display.flip()
            self.check_speed(time.perf_counter() - now, dt)
        pygame.quit()

    def check_speed(self, work, dt):
        """Turn off the heaviest extras when frames take too long for a few seconds."""
        self.busy += (work - self.busy) * 0.1
        if not AUTO_QUALITY or self.quality >= 3:
            return
        self.slow_for = self.slow_for + dt if self.busy > 1.4 / FPS else 0.0
        if self.slow_for > 3.0:
            self.slow_for = 0.0
            self.quality += 1
            print(["", "Running slow: reflection off", "Running slow: glow off",
                   "Running slow: drawing a smaller picture"][self.quality])
            if self.quality == 3:
                self.pixel_cap = int(min(self.pixel_cap, self.out_size[0] * self.out_size[1]) * 0.6)
                self.relayout(*self.out_size)


def parse_size(argv):
    """--size 800x500 (or -s 800x500) on the command line."""
    for i, arg in enumerate(argv):
        value = None
        if arg in ("--size", "-s") and i + 1 < len(argv):
            value = argv[i + 1]
        elif arg.startswith("--size="):
            value = arg.split("=", 1)[1]
        if value:
            try:
                w, h = value.lower().split("x")
                return int(w), int(h)
            except ValueError:
                print("Size must look like 800x500; using", WINDOW_SIZE)
    return None


if __name__ == "__main__":
    App(parse_size(sys.argv[1:])).run()