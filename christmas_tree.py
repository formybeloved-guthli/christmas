#!/usr/bin/env python3
"""Full-Terminal 3D Rotating ASCII Christmas Tree (Point-Cloud + Z-Buffer).

Inspired by @dwcminh.ascii — pure Python standard library (zero dependencies),
24-bit TrueColor ANSI, full terminal coverage, and background audio (song.m4a).

Timeline:
- 0.0s .. 4.5s : Snowfall + snowy ground, 3D pine branches with snow tips grow upward
- 4.5s .. 8.0s : Warm-white/gold 3D spiral garland wraps around the tree (snake pattern)
- 8.0s .. 11.5s: Warm white fairy lights fill up the tree & gift boxes appear on snow
- 11.5s+       : Glowing 3D star pops at the top & "MERRY CHRISTMAS 2026" types out
"""

import math
import os
import random
import shutil
import signal
import subprocess
import sys
import time

SONG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "song.m4a")

RESET = "\033[0m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"
CLEAR_SCREEN = "\033[2J"
HOME = "\033[H"

# Density ramp for 3D shaded ASCII
RAMP_FOLIAGE = ".,-~vx%W#"
RAMP_GARLAND = "=-@#"
RAMP_STAR = "*#@%"

# Timing milestones (seconds)
T_GROW = (0.5, 4.5)
T_GARLAND = (4.5, 8.0)
T_LIGHTS = (7.5, 11.2)
T_GIFTS = (8.5, 10.5)
T_STAR = 11.2
T_MSG = 12.2

Y0 = -0.78       # Bottom of foliage
Y1 = 0.96        # Top of foliage
Y_GROUND = -0.98 # Snow ground plane

MESSAGE = "M E R R Y   C H R I S T M A S   2 0 2 6"


def fg(r, g, b):
    return f"\033[38;2;{r};{g};{b}m"


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def envelope(y):
    """Cone radius as a function of y in [Y0, Y1]."""
    u = clamp((y - Y0) / (Y1 - Y0), 0.0, 1.0)
    return 0.82 * ((1.0 - u) ** 0.92) + 0.02


def grow_time(y):
    """Return the timestamp at which height y becomes visible."""
    u = clamp((y - Y_GROUND) / (Y1 - Y_GROUND), 0.0, 1.0)
    return T_GROW[0] + (T_GROW[1] - T_GROW[0]) * u


def build_point_cloud():
    """Generate 3D points: (x, y, z, nx, ny, nz, r, g, b, kind, t_appear, phase)."""
    rng = random.Random(7)
    pts = []

    # 1. Trunk (dark brown cylinder)
    for _ in range(180):
        u = rng.random()
        y = Y_GROUND + u * (Y0 - Y_GROUND + 0.14)
        a = rng.uniform(0, math.tau)
        rad = 0.085 * rng.uniform(0.75, 1.0)
        cx, cz = math.cos(a), math.sin(a)
        pts.append((
            cx * rad, y, cz * rad,
            cx, 0.1, cz,
            115, 72, 38,
            "trunk", grow_time(y), 0.0
        ))

    # 2. Inner dark occlusion cone so back branches don't bleed through
    for _ in range(950):
        u = rng.random()
        y = Y0 + u * (Y1 - Y0 - 0.05)
        r = envelope(y) * 0.68
        a = rng.uniform(0, math.tau)
        cx, cz = math.cos(a), math.sin(a)
        pts.append((
            cx * r, y, cz * r,
            cx, 0.25, cz,
            14, 48, 22,
            "inner", grow_time(y), 0.0
        ))

    # 3. 24 whorls of drooping 3D pine branches with white snow tips
    num_whorls = 24
    for i in range(num_whorls):
        u = i / (num_whorls - 1)
        y = (Y0 + 0.02) + u * ((Y1 - 0.06) - (Y0 + 0.02))
        R = envelope(y) + 0.05
        nb = int(6 + 11 * (1.0 - u))
        for b in range(nb):
            a = math.tau * (b + 0.5 * rng.random()) / nb + i * 0.77
            L = R * rng.uniform(0.85, 1.08)
            n = int(14 + 95 * L)
            dx, dz = math.cos(a), math.sin(a)
            sx, sz = -dz, dx
            for _ in range(n):
                s = rng.random() ** 0.65
                sl = s * L
                spread = (0.022 + 0.085 * s) * rng.gauss(0, 0.65)
                px = dx * sl + sx * spread
                pz = dz * sl + sz * spread
                py = y + 0.06 * sl - 0.20 * (sl ** 2) + 0.012 * rng.gauss(0, 0.7)

                # Normal vector
                nx = dx * 0.75 + rng.gauss(0, 0.25)
                ny = 0.55 + rng.gauss(0, 0.2)
                nz = dz * 0.75 + rng.gauss(0, 0.25)
                nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

                is_snow = (s > 0.52) and (rng.random() < 0.08 * s) and (ny > 0.45)
                if is_snow:
                    cr, cg, cb = 235, 245, 255
                    kind = "snow_tip"
                else:
                    tone = rng.random()
                    cr = int(26 + tone * 32)
                    cg = int(120 + tone * 95)
                    cb = int(42 + tone * 35)
                    kind = "foliage"

                t_app = grow_time(y) + 0.40 * s
                pts.append((px, py, pz, nx, ny, nz, cr, cg, cb, kind, t_app, 0.0))

    # 4. Warm-white / golden 3D spiral garland (snake pattern wrapping upward)
    n_garland = 1100
    turns = 3.8
    for i in range(n_garland):
        u = i / (n_garland - 1)
        yg = (Y0 + 0.12) + u * ((Y1 - Y0) - 0.34)
        ag = math.tau * turns * u + 0.9
        swag = -0.065 * abs(math.sin(ag * 2.5))
        rg = envelope(yg) + 0.075
        gx = math.cos(ag) * rg
        gz = math.sin(ag) * rg
        gy = yg + swag

        t_app = T_GARLAND[0] + u * (T_GARLAND[1] - T_GARLAND[0])
        for _ in range(2):
            px = gx + rng.gauss(0, 0.014)
            py = gy + rng.gauss(0, 0.014)
            pz = gz + rng.gauss(0, 0.014)
            pts.append((
                px, py, pz,
                math.cos(ag), 0.3, math.sin(ag),
                255, 232, 160,
                "garland", t_app, rng.uniform(0, math.tau)
            ))

    # 5. Warm white fairy lights filling up the 3D tree
    n_lights = 185
    for k in range(n_lights):
        u = (k + rng.random()) / n_lights
        y = (Y0 + 0.06) + u * ((Y1 - Y0) - 0.20)
        a = k * 2.39996 + rng.uniform(-0.35, 0.35)  # Golden angle distribution
        rad = envelope(y) + 0.055
        lx = math.cos(a) * rad
        lz = math.sin(a) * rad
        ly = y - 0.02

        t_app = T_LIGHTS[0] + u * (T_LIGHTS[1] - T_LIGHTS[0])
        phase = rng.uniform(0, math.tau)
        pts.append((
            lx, ly, lz,
            math.cos(a), 0.2, math.sin(a),
            255, 246, 200,
            "light", t_app, phase
        ))

    # 6. Gift boxes under the tree on the snow
    boxes = [
        (-0.56, 0.24, 0.18, (220, 50, 55), (255, 220, 120)),
        (0.54, 0.22, 0.16, (50, 130, 225), (245, 245, 255)),
        (-0.28, -0.45, 0.15, (45, 170, 90), (255, 215, 110)),
        (0.32, -0.48, 0.14, (210, 70, 145), (255, 240, 190)),
    ]
    for bx, bz, size, box_col, ribbon_col in boxes:
        half = size / 2.0
        for _ in range(130):
            # Sample points on box faces
            face = rng.randint(0, 4)
            u = rng.uniform(-half, half)
            v = rng.uniform(0, size)
            if face == 0:
                px, py, pz = bx + u, Y_GROUND + v, bz + half
                nx, ny, nz = 0, 0, 1
            elif face == 1:
                px, py, pz = bx + u, Y_GROUND + v, bz - half
                nx, ny, nz = 0, 0, -1
            elif face == 2:
                px, py, pz = bx + half, Y_GROUND + v, bz + u
                nx, ny, nz = 1, 0, 0
            elif face == 3:
                px, py, pz = bx - half, Y_GROUND + v, bz + u
                nx, ny, nz = -1, 0, 0
            else:
                px, py, pz = bx + u, Y_GROUND + size, bz + rng.uniform(-half, half)
                nx, ny, nz = 0, 1, 0

            is_ribbon = abs(u) < size * 0.14 or (face < 4 and abs(v - size * 0.5) < size * 0.12)
            col = ribbon_col if is_ribbon else box_col
            pts.append((
                px, py, pz,
                nx, ny, nz,
                col[0], col[1], col[2],
                "gift", T_GIFTS[0] + rng.random() * (T_GIFTS[1] - T_GIFTS[0]), 0.0
            ))

    return pts


def build_star_points():
    """Generate a 3D star at the top of the tree."""
    pts = []
    rng = random.Random(42)
    cy = Y1 + 0.08
    for _ in range(110):
        # 5-pointed star + center glow
        k = rng.randint(0, 4)
        ang = k * (math.tau / 5.0) + math.pi / 2.0
        r = rng.random() ** 0.7 * 0.15
        px = math.cos(ang) * r + rng.gauss(0, 0.015)
        py = cy + math.sin(ang) * r + rng.gauss(0, 0.015)
        pz = rng.gauss(0, 0.025)
        pts.append((px, py, pz))
    return pts


class Snowflake:
    def __init__(self, cols, rows, random_y=False):
        self.cols = cols
        self.rows = rows
        self.reset(random_y=random_y)

    def reset(self, random_y=False):
        self.x = random.uniform(0, self.cols - 1)
        self.y = random.uniform(0, self.rows - 4) if random_y else random.uniform(-3, 0)
        self.speed = random.uniform(4.5, 11.0)
        self.drift = random.uniform(-1.5, 1.5)
        self.phase = random.uniform(0, math.tau)
        self.ch = random.choice(["+", "*", ".", "·"])
        self.bright = self.ch in ("+", "*")

    def update(self, dt, t):
        self.y += self.speed * dt
        self.x += (self.drift + math.sin(t * 1.4 + self.phase) * 1.8) * dt
        if self.x < 0:
            self.x += self.cols
        elif self.x >= self.cols:
            self.x -= self.cols
        if self.y >= self.rows - 2:
            self.reset(random_y=False)


def render_frame(cols, rows, t, angle, pts, star_pts, snowflakes):
    """Project 3D point cloud onto full-terminal Z-buffer and return ANSI frame."""
    # Preallocate buffers
    zbuf = [[-1e9] * cols for _ in range(rows)]
    cbuf = [[" "] * cols for _ in range(rows)]
    rgb_buf = [[None] * cols for _ in range(rows)]

    # Projection parameters scaled to fill the entire terminal
    # Terminal character aspect ratio is ~0.5 (width / height)
    scale_y = rows * 0.40
    scale_x = scale_y * 2.05
    if scale_x * 1.05 > cols * 0.48:
        scale_x = cols * 0.45
        scale_y = scale_x / 2.05

    cx_screen = cols * 0.5
    cy_screen = rows * 0.50

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    # 1. Background snowflakes
    for sf in snowflakes:
        ix, iy = int(sf.x), int(sf.y)
        if 0 <= ix < cols and 0 <= iy < rows:
            cbuf[iy][ix] = sf.ch
            rgb_buf[iy][ix] = (230, 240, 255) if sf.bright else (130, 155, 185)

    # 2. Snowy ground plane across the full terminal width
    ground_screen_y = int(cy_screen - Y_GROUND * scale_y)
    for gy in range(max(0, ground_screen_y), rows):
        depth_u = (gy - ground_screen_y) / max(1, rows - ground_screen_y)
        for gx in range(cols):
            if cbuf[gy][gx] == " ":
                h = ((gx * 37 + gy * 91) % 17)
                if h == 0:
                    cbuf[gy][gx] = "-"
                    rgb_buf[gy][gx] = (140, 165, 200)
                elif h < 4:
                    cbuf[gy][gx] = "."
                    v = int(95 + 65 * (1.0 - depth_u))
                    rgb_buf[gy][gx] = (v, v + 12, v + 30)

    # Light direction (front-top-left)
    lx, ly, lz = -0.45, 0.55, 0.70

    letters_drawn = 0
    lights_drawn = 0

    # 3. Project 3D tree, garland, warm white lights, and gifts
    for (x, y, z, nx, ny, nz, r, g, b, kind, t_app, phase) in pts:
        if t < t_app:
            continue

        # Rotate around Y axis
        rx = x * cos_a + z * sin_a
        rz = -x * sin_a + z * cos_a

        # Perspective projection
        cam_dist = 3.2
        persp = cam_dist / (cam_dist - rz)
        sx = int(cx_screen + rx * scale_x * persp)
        sy = int(cy_screen - y * scale_y * persp)

        if not (0 <= sx < cols and 0 <= sy < rows):
            continue

        if rz <= zbuf[sy][sx]:
            continue

        # Rotate normal for 3D shading
        rnx = nx * cos_a + nz * sin_a
        rnz = -nx * sin_a + nz * cos_a
        diff = max(0.0, rnx * lx + ny * ly + rnz * lz)
        shade = 0.30 + 0.70 * diff

        if kind == "light":
            twinkle = 0.5 + 0.5 * math.sin(t * 4.5 + phase)
            if twinkle > 0.72:
                ch = "✦"
                col = (255, 252, 232)
            elif twinkle > 0.35:
                ch = "●"
                col = (255, 236, 170)
            else:
                ch = "•"
                col = (245, 198, 95)
            zbuf[sy][sx] = rz + 0.02
            cbuf[sy][sx] = ch
            rgb_buf[sy][sx] = col
            lights_drawn += 1
            letters_drawn += 1
            continue

        if kind == "garland":
            pulse = 0.75 + 0.25 * math.sin(t * 3.0 + phase)
            idx = min(len(RAMP_GARLAND) - 1, int(shade * pulse * len(RAMP_GARLAND)))
            ch = RAMP_GARLAND[idx]
            col = (
                min(255, int(r * (0.65 + 0.35 * shade))),
                min(255, int(g * (0.65 + 0.35 * shade))),
                min(255, int(b * (0.65 + 0.35 * shade))),
            )
            zbuf[sy][sx] = rz + 0.01
            cbuf[sy][sx] = ch
            rgb_buf[sy][sx] = col
            letters_drawn += 1
            continue

        if kind == "inner":
            ch = "."
            col = (12, 42, 18)
        elif kind == "trunk":
            ch = "#" if shade > 0.5 else "|"
            col = (int(r * shade), int(g * shade), int(b * shade))
        elif kind == "snow_tip":
            ch = "#" if shade > 0.6 else "*"
            col = (int(r * (0.7 + 0.3 * shade)), int(g * (0.7 + 0.3 * shade)), int(b * (0.7 + 0.3 * shade)))
        elif kind == "gift":
            ch = "#" if shade > 0.55 else "="
            col = (int(r * (0.45 + 0.55 * shade)), int(g * (0.45 + 0.55 * shade)), int(b * (0.45 + 0.55 * shade)))
        else:
            idx = min(len(RAMP_FOLIAGE) - 1, int(shade * len(RAMP_FOLIAGE)))
            ch = RAMP_FOLIAGE[idx]
            col = (
                min(255, int(r * shade * 1.15)),
                min(255, int(g * shade * 1.15)),
                min(255, int(b * shade * 1.15)),
            )

        zbuf[sy][sx] = rz
        cbuf[sy][sx] = ch
        rgb_buf[sy][sx] = col
        letters_drawn += 1

    # 4. Glowing 3D Star at the top
    if t >= T_STAR:
        star_age = t - T_STAR
        flash = max(0.0, 1.0 - star_age) ** 2
        pulse = 0.80 + 0.20 * math.sin(t * 4.0)
        for (x, y, z) in star_pts:
            rx = x * cos_a + z * sin_a
            rz = -x * sin_a + z * cos_a
            persp = 3.2 / (3.2 - rz)
            sx = int(cx_screen + rx * scale_x * persp)
            sy = int(cy_screen - y * scale_y * persp)
            if 0 <= sx < cols and 0 <= sy < rows:
                ch = "#" if (flash > 0.2 or pulse > 0.88) else "*"
                if abs(x) < 0.04 and abs(y - (Y1 + 0.08)) < 0.04:
                    ch = "@"
                cbuf[sy][sx] = ch
                rgb_buf[sy][sx] = (255, int(230 + 25 * flash), int(120 + 135 * flash))
                letters_drawn += 1

    # 5. Typed-out "M E R R Y   C H R I S T M A S   2 0 2 6" banner
    if t > T_MSG and rows > 8 and cols > len(MESSAGE) + 4:
        msg_row = min(rows - 3, ground_screen_y + 2)
        x0 = (cols - len(MESSAGE)) // 2
        shown = min(len(MESSAGE), int((t - T_MSG) * 14))
        for i in range(shown):
            ch = MESSAGE[i]
            if ch != " ":
                tw = 0.75 + 0.25 * math.sin(t * 4.0 + i * 0.4)
                cbuf[msg_row][x0 + i] = ch
                rgb_buf[msg_row][x0 + i] = (
                    int(255 * tw),
                    int(235 * tw),
                    int(165 * tw),
                )

    # 6. Minimal HUD overlays
    hud_top = f"● t {t:05.2f}s"
    if cols > len(hud_top) + 4:
        hx = cols - len(hud_top) - 2
        for i, ch in enumerate(hud_top):
            cbuf[1][hx + i] = ch
            rgb_buf[1][hx + i] = (255, 200, 90) if i == 0 else (150, 160, 180)

    deg = math.degrees(angle) % 360.0
    hud_bot = [
        f"rotation {deg:06.2f}°   lights {lights_drawn}",
        f"letters {letters_drawn:,}",
    ]
    if rows > 4 and cols > 35:
        for line_idx, text in enumerate(hud_bot):
            ry = rows - 2 + line_idx
            if 0 <= ry < rows:
                for i, ch in enumerate(text):
                    if 2 + i < cols:
                        cbuf[ry][2 + i] = ch
                        rgb_buf[ry][2 + i] = (140, 150, 170)

    # 7. Serialize to ANSI string
    lines = [HOME]
    for r_idx in range(rows):
        row_chars = cbuf[r_idx]
        row_rgbs = rgb_buf[r_idx]
        parts = []
        last_rgb = None
        for c_idx in range(cols):
            ch = row_chars[c_idx]
            rgb = row_rgbs[c_idx]
            if rgb != last_rgb:
                if rgb is not None:
                    parts.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                elif last_rgb is not None:
                    parts.append(RESET)
                last_rgb = rgb
            parts.append(ch)
        if last_rgb is not None:
            parts.append(RESET)
        lines.append("".join(parts))

    return "\n".join(lines)


def start_audio():
    """Start playing song.m4a in the background using macOS afplay."""
    if os.path.exists(SONG_FILE) and shutil.which("afplay"):
        return subprocess.Popen(
            ["afplay", SONG_FILE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return None


def main():
    audio_proc = start_audio()

    def cleanup(*_):
        if audio_proc and audio_proc.poll() is None:
            audio_proc.terminate()
            try:
                audio_proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                audio_proc.kill()
        sys.stdout.write(SHOW_CURSOR + RESET + "\n")
        sys.stdout.flush()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    pts = build_point_cloud()
    star_pts = build_star_points()

    term = shutil.get_terminal_size((120, 40))
    cols = term.columns
    rows = max(20, term.lines - 1)
    snowflakes = [Snowflake(cols, rows, random_y=True) for _ in range(max(70, (cols * rows) // 65))]

    sys.stdout.write(HIDE_CURSOR + CLEAR_SCREEN)
    sys.stdout.flush()

    t_start = time.perf_counter()
    last_t = 0.0

    try:
        while True:
            new_term = shutil.get_terminal_size((120, 40))
            if new_term.columns != cols or max(20, new_term.lines - 1) != rows:
                cols = new_term.columns
                rows = max(20, new_term.lines - 1)
                snowflakes = [Snowflake(cols, rows, random_y=True) for _ in range(max(70, (cols * rows) // 65))]
                sys.stdout.write(CLEAR_SCREEN)

            if audio_proc is not None and audio_proc.poll() is not None:
                audio_proc = start_audio()

            t = time.perf_counter() - t_start
            dt = min(0.1, max(0.001, t - last_t))
            last_t = t

            for sf in snowflakes:
                sf.update(dt, t)

            # Smooth continuous 3D rotation
            angle = t * 0.45

            frame = render_frame(cols, rows, t, angle, pts, star_pts, snowflakes)
            sys.stdout.write(frame)
            sys.stdout.flush()

            time.sleep(0.033)  # ~30 fps target
    except KeyboardInterrupt:
        cleanup()


if __name__ == "__main__":
    main()
