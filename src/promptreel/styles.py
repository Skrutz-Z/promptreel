"""Style presets, camera moves and the prompt builder.

Presets add plain descriptive words to the prompt. None of them name a studio, franchise,
artist or living person, so the prompt stays original.
"""

from __future__ import annotations

import re

STYLES = [
    {"id": "none", "label": "No style", "group": "Any", "text": ""},
    {
        "id": "cinematic",
        "label": "Cinematic realism",
        "group": "Realistic",
        "text": "cinematic live-action footage, natural lighting, shallow depth of field, subtle film grain, "
        "realistic textures",
    },
    {
        "id": "documentary",
        "label": "Documentary",
        "group": "Realistic",
        "text": "handheld documentary footage, available light, authentic everyday detail, realistic motion",
    },
    {
        "id": "drone",
        "label": "Aerial drone",
        "group": "Realistic",
        "text": "aerial drone footage, smooth sweeping flight, wide establishing view, golden hour light",
    },
    {
        "id": "product",
        "label": "Product shot",
        "group": "Realistic",
        "text": "studio product video, seamless background, soft key light, slow turntable rotation, crisp detail",
    },
    {
        "id": "anime",
        "label": "2D anime-style",
        "group": "Animation",
        "text": "2D hand-drawn anime-style animation, clean line art, cel shading, expressive motion, vibrant palette",
    },
    {
        "id": "3d",
        "label": "3D animated film",
        "group": "Animation",
        "text": "stylized 3D animated film look, soft global illumination, appealing character design, smooth motion",
    },
    {
        "id": "clay",
        "label": "Stop-motion clay",
        "group": "Animation",
        "text": "stop-motion claymation, handmade clay textures, miniature set, gentle frame-to-frame jitter",
    },
    {
        "id": "watercolor",
        "label": "Watercolor",
        "group": "Animation",
        "text": "animated watercolor painting, flowing pigment, visible paper texture, soft edges",
    },
    {
        "id": "pixel",
        "label": "Pixel art",
        "group": "Animation",
        "text": "animated pixel art, limited palette, crisp pixels, retro game look",
    },
]
CAMERAS = [
    {"id": "auto", "label": "Model decides", "text": ""},
    {"id": "static", "label": "Locked-off static", "text": "static camera, no camera movement"},
    {"id": "push", "label": "Slow push-in", "text": "slow push-in toward the subject"},
    {"id": "pan", "label": "Pan left to right", "text": "smooth pan from left to right"},
    {"id": "orbit", "label": "Orbit", "text": "camera slowly orbits around the subject"},
    {"id": "tracking", "label": "Tracking shot", "text": "tracking shot following the subject"},
    {"id": "handheld", "label": "Handheld", "text": "handheld camera with light natural shake"},
]
_BY_ID = {s["id"]: s for s in STYLES}
_CAM = {c["id"]: c for c in CAMERAS}

# A minimal local check. Providers apply their own, stricter moderation.
_MINOR = re.compile(
    r"\b(child|children|kid|kids|minor|minors|underage|teen|teens|toddler|preteen|schoolgirl|schoolboy)\b", re.I
)
_SEXUAL = re.compile(r"\b(nude|naked|sex|sexual|explicit|porn|erotic|nsfw|lingerie|undress)\w*", re.I)


def build_prompt(prompt: str, style_id: str = "none", camera_id: str = "auto") -> str:
    parts = [prompt.strip().rstrip(".")]
    style = _BY_ID.get(style_id, _BY_ID["none"])["text"]
    camera = _CAM.get(camera_id, _CAM["auto"])["text"]
    if camera:
        parts.append(camera)
    if style:
        parts.append(style)
    return ". ".join(p for p in parts if p) + "."


def check_prompt(prompt: str) -> str:
    """Return a refusal message, or an empty string when the prompt may be sent."""
    if not prompt.strip():
        return "Write a prompt first."
    if len(prompt) > 4000:
        return "Keep the prompt under 4,000 characters."
    if _MINOR.search(prompt) and _SEXUAL.search(prompt):
        return "This prompt can't be sent: it combines minors with sexual content."
    return ""
