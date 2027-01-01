"""Real-time OpenCV/NumPy AR visual spell effects for Vox Arcana Arena mode."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import time
from typing import Optional

import cv2
import numpy as np


DEFAULT_EFFECT_DURATION = 2.6


@dataclass
class _Particle:
    x: float
    y: float
    vx: float
    vy: float
    size: float
    life: float
    max_life: float
    color: tuple[int, int, int]  # BGR
    kind: str  # "flame" | "snow" | "shard" | "rock" | "dust"
    angle: float = 0.0
    spin: float = 0.0


class AREffectsEngine:
    """Applies animated elemental AR overlays onto BGR video frames."""

    def __init__(self, duration: float = DEFAULT_EFFECT_DURATION) -> None:
        self.duration = duration
        self.active_element: Optional[str] = None
        self.intensity_scale: float = 1.0
        self.is_ulti: bool = False
        self.start_time: float = 0.0
        self.last_update_time: float = time.monotonic()
        self.particles: list[_Particle] = []
        self._bolts: list[list[tuple[tuple[int, int], tuple[int, int], int]]] = []
        self._next_bolt_refresh: float = 0.0
        self._rng = random.Random()
        self._vignette_cache: dict[tuple[int, int], np.ndarray] = {}

    @property
    def is_active(self) -> bool:
        return self.active_element is not None and self.remaining_seconds() > 0.0

    def remaining_seconds(self) -> float:
        if not self.active_element:
            return 0.0
        rem = self.duration - (time.monotonic() - self.start_time)
        return max(0.0, rem)

    def progress(self) -> float:
        """Return normalized progress 0.0 (start) -> 1.0 (finished)."""
        if not self.active_element:
            return 1.0
        elapsed = time.monotonic() - self.start_time
        return min(1.0, max(0.0, elapsed / self.duration))

    def trigger(
        self,
        element: str,
        width: int = 960,
        height: int = 540,
        intensity_scale: float = 1.0,
        is_ulti: bool = False,
    ) -> None:
        """Trigger a new elemental AR effect scaled by vocal intensity."""
        self.active_element = element
        self.intensity_scale = max(0.5, min(2.2, float(intensity_scale)))
        self.is_ulti = is_ulti
        self.duration = 3.6 if is_ulti else DEFAULT_EFFECT_DURATION
        now = time.monotonic()
        self.start_time = now
        self.last_update_time = now
        self.particles.clear()
        self._bolts.clear()
        self._next_bolt_refresh = 0.0

        count_mult = self.intensity_scale
        if is_ulti:
            for _ in range(135):
                self._spawn_fire_particle(width, height, initial=True)
            self._generate_lightning_bolts(width, height)
            self._next_bolt_refresh = now + 0.09
        elif element == "Fire":
            for _ in range(int(85 * count_mult)):
                self._spawn_fire_particle(width, height, initial=True)
        elif element == "Ice":
            for _ in range(int(80 * count_mult)):
                self._spawn_ice_particle(width, height, initial=True)
        elif element == "Earth":
            for _ in range(int(65 * count_mult)):
                self._spawn_earth_particle(width, height, initial=True)
        elif element == "Lightning":
            self._generate_lightning_bolts(width, height)
            self._next_bolt_refresh = now + 0.12

    def clear(self) -> None:
        self.active_element = None
        self.intensity_scale = 1.0
        self.is_ulti = False
        self.particles.clear()
        self._bolts.clear()

    def apply(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Render the currently active effect onto a copy of `frame_bgr`."""
        now = time.monotonic()
        dt = min(0.06, max(0.001, now - self.last_update_time))
        self.last_update_time = now

        output = frame_bgr.copy()
        if not self.active_element:
            return output

        elapsed = now - self.start_time
        if elapsed >= self.duration:
            self.clear()
            return output

        h, w = output.shape[:2]
        prog = elapsed / self.duration
        intensity = max(0.0, 1.0 - (prog ** 1.4)) * min(1.6, self.intensity_scale)

        if self.is_ulti:
            output = self._render_earth(output, w, h, dt, elapsed, min(1.4, intensity))
            self._render_fire(output, w, h, dt, elapsed, min(1.5, intensity))
            self._render_lightning(output, w, h, now, elapsed, min(1.6, intensity))
            self._render_magic_circle(output, w, h, elapsed, min(1.5, intensity), "Lightning")
            return output

        element = self.active_element
        if element == "Fire":
            self._render_fire(output, w, h, dt, elapsed, intensity)
        elif element == "Ice":
            self._render_ice(output, w, h, dt, elapsed, intensity)
        elif element == "Lightning":
            self._render_lightning(output, w, h, now, elapsed, intensity)
        elif element == "Earth":
            output = self._render_earth(output, w, h, dt, elapsed, intensity)
        elif element == "Shadow":
            self._render_shadow(output, w, h, elapsed, intensity)

        self._render_magic_circle(output, w, h, elapsed, intensity, element)
        return output

    # ------------------------------------------------------------------
    # Spawners
    # ------------------------------------------------------------------
    def _spawn_fire_particle(self, w: int, h: int, initial: bool = False) -> None:
        x = self._rng.uniform(0.04 * w, 0.96 * w)
        y = self._rng.uniform(0.55 * h, h + 15) if initial else h + self._rng.uniform(0, 20)
        vx = self._rng.uniform(-42, 42)
        vy = self._rng.uniform(-240, -105)
        size = self._rng.uniform(6, 22)
        max_life = self._rng.uniform(0.65, 1.55)
        palette = [
            (0, 69, 255),    # fiery orange-red
            (18, 125, 255),  # bright orange
            (35, 210, 255),  # warm gold
            (20, 35, 230),   # deep red
        ]
        self.particles.append(
            _Particle(
                x=x,
                y=y,
                vx=vx,
                vy=vy,
                size=size,
                life=self._rng.uniform(0, max_life * 0.6) if initial else 0.0,
                max_life=max_life,
                color=self._rng.choice(palette),
                kind="flame",
            )
        )

    def _spawn_ice_particle(self, w: int, h: int, initial: bool = False) -> None:
        kind = "shard" if self._rng.random() < 0.32 else "snow"
        x = self._rng.uniform(0, w)
        y = self._rng.uniform(0, h) if initial else self._rng.uniform(-30, -5)
        vx = self._rng.uniform(-35, 35)
        vy = self._rng.uniform(110, 250) if kind == "shard" else self._rng.uniform(50, 125)
        size = self._rng.uniform(6, 15) if kind == "shard" else self._rng.uniform(2, 6)
        max_life = self._rng.uniform(1.6, 3.0)
        palette = [
            (255, 240, 200),
            (255, 215, 145),
            (245, 248, 255),
            (235, 190, 95),
        ]
        self.particles.append(
            _Particle(
                x=x,
                y=y,
                vx=vx,
                vy=vy,
                size=size,
                life=0.0,
                max_life=max_life,
                color=self._rng.choice(palette),
                kind=kind,
                angle=self._rng.uniform(0, math.pi * 2),
                spin=self._rng.uniform(-3.0, 3.0),
            )
        )

    def _spawn_earth_particle(self, w: int, h: int, initial: bool = False) -> None:
        kind = "rock" if self._rng.random() < 0.52 else "dust"
        x = self._rng.uniform(0.02 * w, 0.98 * w)
        y = h + self._rng.uniform(0, 24) if not initial else self._rng.uniform(0.7 * h, h)
        vx = self._rng.uniform(-55, 55)
        vy = self._rng.uniform(-320, -145) if kind == "rock" else self._rng.uniform(-160, -70)
        size = self._rng.uniform(7, 18) if kind == "rock" else self._rng.uniform(12, 28)
        max_life = self._rng.uniform(0.9, 1.9)
        palette = (
            [(55, 78, 102), (42, 62, 82), (72, 96, 118), (48, 86, 62)]
            if kind == "rock"
            else [(118, 148, 170), (96, 126, 150), (138, 166, 186)]
        )
        self.particles.append(
            _Particle(
                x=x,
                y=y,
                vx=vx,
                vy=vy,
                size=size,
                life=0.0,
                max_life=max_life,
                color=self._rng.choice(palette),
                kind=kind,
                angle=self._rng.uniform(0, math.pi * 2),
                spin=self._rng.uniform(-4.0, 4.0),
            )
        )

    # ------------------------------------------------------------------
    # Element Renderers
    # ------------------------------------------------------------------
    def _render_fire(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        dt: float,
        elapsed: float,
        intensity: float,
    ) -> None:
        # Warm screen flash at start
        if elapsed < 0.45:
            flash_alpha = (1.0 - elapsed / 0.45) * 0.40
            warm = np.full_like(frame, (20, 105, 255), dtype=np.uint8)
            cv2.addWeighted(warm, flash_alpha, frame, 1.0 - flash_alpha, 0, frame)

        # Warm bottom ember glow gradient
        glow_h = int(h * 0.36)
        grad = np.linspace(0.0, 0.38 * intensity, glow_h, dtype=np.float32)[:, None, None]
        region = frame[h - glow_h : h].astype(np.float32)
        tint = np.array([15.0, 85.0, 255.0], dtype=np.float32)
        blended = region * (1.0 - grad) + tint * grad
        frame[h - glow_h : h] = np.clip(blended, 0, 255).astype(np.uint8)

        # Maintain rising flame particles while strong
        if intensity > 0.25 and len(self.particles) < 95:
            for _ in range(4):
                self._spawn_fire_particle(w, h)

        glow_layer = np.zeros_like(frame)
        alive: list[_Particle] = []
        for p in self.particles:
            p.life += dt
            if p.life >= p.max_life:
                continue
            p.x += p.vx * dt + math.sin(elapsed * 7.0 + p.y * 0.04) * 32 * dt
            p.y += p.vy * dt
            fade = max(0.0, 1.0 - p.life / p.max_life)
            radius = max(2, int(p.size * (0.4 + 0.8 * fade)))
            cx, cy = int(p.x), int(p.y)
            cv2.circle(glow_layer, (cx, cy), int(radius * 1.7), p.color, -1)
            core_color = (80, 235, 255) if fade > 0.45 else p.color
            cv2.circle(frame, (cx, cy), max(1, int(radius * 0.65)), core_color, -1)
            alive.append(p)
        self.particles = alive

        cv2.addWeighted(frame, 1.0, glow_layer, 0.48 * intensity, 0, frame)

    def _render_ice(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        dt: float,
        elapsed: float,
        intensity: float,
    ) -> None:
        # Cool frost tint
        frost_alpha = min(0.28, 0.28 * intensity)
        frost_tint = np.full_like(frame, (245, 195, 115), dtype=np.uint8)
        cv2.addWeighted(frost_tint, frost_alpha, frame, 1.0 - frost_alpha, 0, frame)

        # Crystalline frost border
        border_overlay = frame.copy()
        thickness = max(8, int(min(w, h) * 0.045 * (0.55 + 0.45 * intensity)))
        cv2.rectangle(border_overlay, (0, 0), (w - 1, h - 1), (255, 225, 145), thickness)

        # Jagged frost crystals around perimeter
        step = max(36, w // 18)
        crystal_color = (255, 240, 190)
        for x in range(0, w + step, step):
            spike = int((26 + 22 * math.sin(x * 0.09 + 1.2)) * intensity)
            if spike > 4:
                pts_top = np.array(
                    [[x - step // 3, 0], [x, spike], [x + step // 3, 0]], np.int32
                )
                pts_bot = np.array(
                    [[x - step // 3, h - 1], [x, h - 1 - spike], [x + step // 3, h - 1]],
                    np.int32,
                )
                cv2.fillPoly(border_overlay, [pts_top, pts_bot], crystal_color)

        for y in range(0, h + step, step):
            spike = int((24 + 20 * math.cos(y * 0.11)) * intensity)
            if spike > 4:
                pts_left = np.array(
                    [[0, y - step // 3], [spike, y], [0, y + step // 3]], np.int32
                )
                pts_right = np.array(
                    [[w - 1, y - step // 3], [w - 1 - spike, y], [w - 1, y + step // 3]],
                    np.int32,
                )
                cv2.fillPoly(border_overlay, [pts_left, pts_right], crystal_color)

        cv2.addWeighted(border_overlay, 0.55 * intensity, frame, 1.0 - 0.55 * intensity, 0, frame)

        # Falling snow & ice shards
        if intensity > 0.2 and len(self.particles) < 95:
            self._spawn_ice_particle(w, h)

        alive: list[_Particle] = []
        for p in self.particles:
            p.life += dt
            if p.life >= p.max_life or p.y > h + 25:
                continue
            p.x += p.vx * dt + math.sin(elapsed * 3.0 + p.y * 0.02) * 18 * dt
            p.y += p.vy * dt
            p.angle += p.spin * dt
            cx, cy = int(p.x), int(p.y)
            if p.kind == "snow":
                cv2.circle(frame, (cx, cy), max(1, int(p.size)), p.color, -1)
            else:
                dx = math.cos(p.angle) * p.size
                dy = math.sin(p.angle) * p.size
                px = -math.sin(p.angle) * (p.size * 0.42)
                py = math.cos(p.angle) * (p.size * 0.42)
                diamond = np.array(
                    [
                        [int(cx + dx), int(cy + dy)],
                        [int(cx + px), int(cy + py)],
                        [int(cx - dx), int(cy - dy)],
                        [int(cx - px), int(cy - py)],
                    ],
                    np.int32,
                )
                cv2.fillPoly(frame, [diamond], p.color)
            alive.append(p)
        self.particles = alive

    def _generate_lightning_bolts(self, w: int, h: int) -> None:
        self._bolts.clear()
        num_bolts = self._rng.randint(2, 4)
        for _ in range(num_bolts):
            start_x = int(self._rng.uniform(0.12 * w, 0.88 * w))
            start_y = 0
            cur_x, cur_y = start_x, start_y
            segments = self._rng.randint(8, 12)
            step_y = h / segments
            for s in range(segments):
                nxt_x = int(np.clip(cur_x + self._rng.uniform(-68, 68), 10, w - 10))
                nxt_y = int(min(h, cur_y + step_y * self._rng.uniform(0.75, 1.25)))
                self._bolts.append(((cur_x, cur_y), (nxt_x, nxt_y), 4))
                # Branching arc
                if self._rng.random() < 0.45 and s > 1:
                    bx, by = cur_x, cur_y
                    for _b in range(self._rng.randint(2, 4)):
                        nbx = int(np.clip(bx + self._rng.uniform(-55, 55), 10, w - 10))
                        nby = int(min(h, by + self._rng.uniform(22, 60)))
                        self._bolts.append(((bx, by), (nbx, nby), 2))
                        bx, by = nbx, nby
                cur_x, cur_y = nxt_x, nxt_y

    def _render_lightning(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        now: float,
        elapsed: float,
        intensity: float,
    ) -> None:
        if now >= self._next_bolt_refresh:
            self._generate_lightning_bolts(w, h)
            self._next_bolt_refresh = now + self._rng.uniform(0.08, 0.16)

        # Brief white/cyan flash
        flash = 0.0
        if elapsed < 0.22:
            flash = (1.0 - elapsed / 0.22) * 0.55
        elif 0.38 < elapsed < 0.48:
            flash = 0.28
        if flash > 0.0:
            cyan_white = np.full_like(frame, (255, 250, 220), dtype=np.uint8)
            cv2.addWeighted(cyan_white, flash, frame, 1.0 - flash, 0, frame)

        glow = np.zeros_like(frame)
        for p1, p2, thick in self._bolts:
            cv2.line(glow, p1, p2, (255, 220, 40), thick * 3, cv2.LINE_AA)
            cv2.line(frame, p1, p2, (255, 255, 245), max(1, thick), cv2.LINE_AA)

        cv2.addWeighted(frame, 1.0, glow, 0.65 * intensity, 0, frame)

    def _render_earth(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        dt: float,
        elapsed: float,
        intensity: float,
    ) -> np.ndarray:
        # Brief camera shake strongest during first second
        shake_strength = max(0.0, 1.0 - elapsed / 1.1)
        if shake_strength > 0.0:
            amp = 15.0 * shake_strength
            dx = self._rng.uniform(-amp, amp)
            dy = self._rng.uniform(-amp, amp)
            matrix = np.float32([[1, 0, dx], [0, 1, dy]])
            frame = cv2.warpAffine(frame, matrix, (w, h), borderMode=cv2.BORDER_REFLECT)

        # Rising rock & dust particles from bottom
        if intensity > 0.25 and len(self.particles) < 85:
            for _ in range(3):
                self._spawn_earth_particle(w, h)

        alive: list[_Particle] = []
        for p in self.particles:
            p.life += dt
            if p.life >= p.max_life:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            if p.kind == "rock":
                p.vy += 260.0 * dt  # subtle gravity arc
            p.angle += p.spin * dt
            cx, cy = int(p.x), int(p.y)
            fade = max(0.0, 1.0 - p.life / p.max_life)
            if p.kind == "dust":
                overlay = frame.copy()
                r = max(4, int(p.size * (0.8 + 0.7 * (1.0 - fade))))
                cv2.circle(overlay, (cx, cy), r, p.color, -1)
                cv2.addWeighted(overlay, 0.28 * fade, frame, 1.0 - 0.28 * fade, 0, frame)
            else:
                pts = []
                for k in range(5):
                    ang = p.angle + k * (2 * math.pi / 5)
                    rad = p.size * (0.72 + 0.35 * ((k * 3) % 2))
                    pts.append([int(cx + math.cos(ang) * rad), int(cy + math.sin(ang) * rad)])
                poly = np.array(pts, np.int32)
                cv2.fillPoly(frame, [poly], p.color)
                cv2.polylines(frame, [poly], True, (28, 38, 48), 1, cv2.LINE_AA)
            alive.append(p)
        self.particles = alive
        return frame

    def _get_vignette_mask(self, w: int, h: int) -> np.ndarray:
        key = (w, h)
        if key not in self._vignette_cache:
            y, x = np.ogrid[0:h, 0:w]
            cx, cy = w / 2.0, h / 2.0
            nx = (x - cx) / max(1.0, cx)
            ny = (y - cy) / max(1.0, cy)
            dist = np.sqrt(nx * nx + ny * ny)
            mask = np.clip((dist - 0.25) / 1.05, 0.0, 1.0).astype(np.float32)
            self._vignette_cache[key] = mask[:, :, None]
        return self._vignette_cache[key]

    def _render_shadow(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        elapsed: float,
        intensity: float,
    ) -> None:
        # Dark purple vignette darkening
        mask = self._get_vignette_mask(w, h) * (0.82 * intensity)
        dark_purple = np.array([42.0, 10.0, 38.0], dtype=np.float32)
        blended = frame.astype(np.float32) * (1.0 - mask) + dark_purple * mask
        frame[:] = np.clip(blended, 0, 255).astype(np.uint8)

        # Expanding purple / obsidian energy rings
        cx, cy = w // 2, h // 2
        max_radius = int(math.hypot(cx, cy))
        ring_layer = np.zeros_like(frame)
        for i in range(4):
            phase = (elapsed * 0.85 + i * 0.25) % 1.0
            radius = int(20 + phase * max_radius)
            alpha = (1.0 - phase) * intensity
            if alpha <= 0.04:
                continue
            outer_col = (180, 50, 145)
            inner_col = (35, 10, 45)
            cv2.circle(ring_layer, (cx, cy), radius, outer_col, max(2, int(10 * alpha)), cv2.LINE_AA)
            cv2.circle(
                ring_layer,
                (cx, cy),
                max(1, radius - 10),
                inner_col,
                max(1, int(5 * alpha)),
                cv2.LINE_AA,
            )

        cv2.addWeighted(frame, 1.0, ring_layer, 0.85, 0, frame)

    def _render_magic_circle(
        self,
        frame: np.ndarray,
        w: int,
        h: int,
        elapsed: float,
        intensity: float,
        element: str,
    ) -> None:
        """Render a brief rotating glowing geometric magic circle at center."""
        palette_bgr = {
            "Fire": (40, 120, 255),
            "Ice": (255, 215, 110),
            "Lightning": (255, 240, 95),
            "Earth": (95, 195, 110),
            "Shadow": (215, 85, 185),
        }
        color = palette_bgr.get(element, (180, 210, 255))
        bright = (min(255, color[0] + 60), min(255, color[1] + 60), min(255, color[2] + 60))

        # Scale up briefly at start and shrink slightly as it fades
        base_r = int(min(w, h) * 0.24 * min(1.38, 0.85 + 0.35 * self.intensity_scale))
        pulse = 1.0 + 0.08 * math.sin(elapsed * 8.0)
        r = max(30, int(base_r * pulse))
        cx, cy = w // 2, h // 2
        angle = elapsed * (2.6 if self.is_ulti else 1.55)

        layer = np.zeros_like(frame)
        cv2.circle(layer, (cx, cy), r, color, 3, cv2.LINE_AA)
        cv2.circle(layer, (cx, cy), int(r * 0.86), bright, 1, cv2.LINE_AA)
        cv2.circle(layer, (cx, cy), int(r * 0.48), color, 2, cv2.LINE_AA)

        # Two counter-rotating equilateral triangles (hexagram rune)
        for sign in (1.0, -1.0):
            pts = []
            for k in range(3):
                a = sign * angle + k * (2.0 * math.pi / 3.0)
                pts.append([int(cx + math.cos(a) * r * 0.86), int(cy + math.sin(a) * r * 0.86)])
            cv2.polylines(layer, [np.array(pts, np.int32)], True, bright, 2, cv2.LINE_AA)

        # Outer rune ticks
        for k in range(12):
            a = -angle * 0.7 + k * (2.0 * math.pi / 12.0)
            x1 = int(cx + math.cos(a) * r * 0.88)
            y1 = int(cy + math.sin(a) * r * 0.88)
            x2 = int(cx + math.cos(a) * r * 1.04)
            y2 = int(cy + math.sin(a) * r * 1.04)
            cv2.line(layer, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)

        alpha = min(0.75, 0.58 * intensity)
        if alpha > 0.04:
            cv2.addWeighted(frame, 1.0, layer, alpha, 0, frame)
