"""Offline demo provider: renders a short animated GIF on this machine, no key or network.

It exists so the studio, job queue and library can be tried and tested without spending
credits. The animation is procedural (colors and motion come from the prompt text); it does
not interpret the prompt.
"""

from __future__ import annotations

import colorsys
import hashlib
import math
import struct

from .base import GenRequest, ModelInfo, PollResult, Provider

SIZES = {"16:9": (192, 108), "9:16": (108, 192), "1:1": (144, 144)}


class DemoProvider(Provider):
    id = "demo"
    name = "Offline demo"
    key_label = ""
    key_help = "No key needed. Renders a short procedural GIF on this machine to try the studio."
    docs_url = ""
    verified_note = "Runs locally. Not an AI model."
    needs_key = False

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="procedural",
                label="Procedural preview",
                modes=("text",),
                durations=(2, 3),
                aspects=("16:9", "9:16", "1:1"),
                resolutions=("preview",),
                note="Animated GIF preview, not AI generated.",
            )
        ]

    def submit(self, key: str, req: GenRequest) -> dict:
        return {"prompt": req.prompt, "aspect": req.aspect, "duration": req.duration}

    def poll(self, key: str, handle: dict) -> PollResult:
        gif = render_gif(handle["prompt"], handle.get("aspect", "16:9"), int(handle.get("duration", 2)))
        return PollResult("succeeded", 1.0, video_bytes=gif)


def _palette(seed: bytes) -> list[tuple[int, int, int]]:
    hue = seed[0] / 255
    colors = []
    for i in range(64):
        t = i / 63
        h = (hue + 0.18 * t) % 1.0
        r, g, b = colorsys.hls_to_rgb(h, 0.12 + 0.7 * t, 0.55 + 0.35 * (1 - t))
        colors.append((int(r * 255), int(g * 255), int(b * 255)))
    return colors


def render_frames(prompt: str, aspect: str, duration: int, fps: int = 10) -> tuple[list[list[int]], int, int, list]:
    seed = hashlib.sha256(prompt.encode("utf-8")).digest()
    w, h = SIZES.get(aspect, SIZES["16:9"])
    pal = _palette(seed)
    n = max(1, duration * fps)
    hills = [(seed[i] / 255, 0.5 + seed[i + 1] / 512) for i in range(2, 8, 2)]
    frames = []
    for f in range(n):
        t = f / n
        sun_x = w * (0.2 + 0.6 * t)
        sun_y = h * (0.35 - 0.12 * math.sin(math.pi * t))
        px = []
        for y in range(h):
            sky = 40 + int(20 * y / h)
            for x in range(w):
                c = sky
                if (x - sun_x) ** 2 + (y - sun_y) ** 2 < (h * 0.12) ** 2:
                    c = 62
                for k, (phase, height) in enumerate(hills):
                    ridge = h * (height + 0.06 * math.sin(6.28 * (x / w * (k + 1.3) + phase + t * (k + 1) * 0.5)))
                    if y > ridge:
                        c = 8 + k * 9 + int(6 * (y - ridge) / h)
                px.append(max(0, min(63, c)))
        frames.append(px)
    return frames, w, h, pal


def render_gif(prompt: str, aspect: str = "16:9", duration: int = 2) -> bytes:
    frames, w, h, pal = render_frames(prompt, aspect, duration)
    return encode_gif(frames, w, h, pal, delay_cs=10)


def encode_gif(frames: list[list[int]], w: int, h: int, palette: list, delay_cs: int = 10) -> bytes:
    """Minimal GIF89a encoder with a 64-color palette and a looping animation.

    Pixels are written as literal codes with a clear code every 60 pixels, so the LZW stream
    never needs to grow its code size. Larger files than a full LZW encoder, always valid.
    """
    out = bytearray(b"GIF89a")
    out += struct.pack("<HHBBB", w, h, 0xF5, 0, 0)  # global color table, 64 entries (2^(5+1))
    for r, g, b in palette:
        out += bytes((r, g, b))
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"  # loop forever
    for px in frames:
        out += b"\x21\xf9\x04\x04" + struct.pack("<H", delay_cs) + b"\x00\x00"
        out += b"\x2c" + struct.pack("<HHHHB", 0, 0, w, h, 0)
        out += bytes((6,))  # LZW minimum code size
        data = _lzw_literal(px, 6)
        for i in range(0, len(data), 255):
            chunk = data[i : i + 255]
            out += bytes((len(chunk),)) + chunk
        out += b"\x00"
    out += b"\x3b"
    return bytes(out)


def _lzw_literal(pixels: list[int], min_size: int) -> bytes:
    clear, eoi, size = 1 << min_size, (1 << min_size) + 1, min_size + 1
    buf, nbits, out = 0, 0, bytearray()

    def emit(code: int) -> None:
        nonlocal buf, nbits
        buf |= code << nbits
        nbits += size
        while nbits >= 8:
            out.append(buf & 0xFF)
            buf >>= 8
            nbits -= 8

    emit(clear)
    for i, p in enumerate(pixels):
        if i and i % 60 == 0:
            emit(clear)
        emit(p)
    emit(eoi)
    if nbits:
        out.append(buf & 0xFF)
    return bytes(out)
