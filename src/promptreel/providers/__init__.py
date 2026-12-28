"""Provider registry."""

from __future__ import annotations

from ..http import Http
from .base import GenRequest, ModelInfo, PollResult, Provider
from .fal import FalProvider
from .google import GoogleProvider
from .local import LocalProvider
from .luma import LumaProvider
from .replicate import ReplicateProvider
from .runway import RunwayProvider

PROVIDER_CLASSES = [GoogleProvider, RunwayProvider, LumaProvider, ReplicateProvider, FalProvider, LocalProvider]


def build_registry(http: Http | None = None) -> dict[str, Provider]:
    return {cls.id: cls(http) for cls in PROVIDER_CLASSES}


__all__ = ["GenRequest", "ModelInfo", "PollResult", "Provider", "build_registry", "PROVIDER_CLASSES"]
