"""Verifier registry.

Every verifier returns P(supported) in [0, 1] for each example. Heavy model
dependencies are imported lazily so the core package and tests stay light.
"""

from __future__ import annotations

from typing import Callable

from microjudge.verifiers.base import ConstantVerifier, Verifier

_REGISTRY: dict[str, Callable[[], Verifier]] = {}


def register(name: str):
    def deco(factory: Callable[[], Verifier]):
        if name in _REGISTRY:
            raise ValueError(f"Verifier {name!r} already registered")
        _REGISTRY[name] = factory
        return factory

    return deco


def get_verifier(name: str) -> Verifier:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown verifier {name!r}. Available: {sorted(_REGISTRY)}")
    return _REGISTRY[name]()


def available() -> list[str]:
    return sorted(_REGISTRY)


@register("constant-supported")
def _const() -> Verifier:
    return ConstantVerifier(1.0)


@register("minicheck-flan-t5-large")
def _mc_ft5() -> Verifier:
    from microjudge.verifiers.minicheck import MiniCheckVerifier

    return MiniCheckVerifier("flan-t5-large")


@register("minicheck-deberta-v3-large")
def _mc_deb() -> Verifier:
    from microjudge.verifiers.minicheck import MiniCheckVerifier

    return MiniCheckVerifier("deberta-v3-large")


@register("minicheck-roberta-large")
def _mc_rob() -> Verifier:
    from microjudge.verifiers.minicheck import MiniCheckVerifier

    return MiniCheckVerifier("roberta-large")


@register("hhem-2.1-open")
def _hhem() -> Verifier:
    from microjudge.verifiers.hhem import HHEMVerifier

    return HHEMVerifier()


@register("lettucedetect-base")
def _lettuce() -> Verifier:
    from microjudge.verifiers.lettucedetect import LettuceDetectVerifier

    return LettuceDetectVerifier("KRLabsOrg/lettucedect-base-modernbert-en-v1")


@register("nli-deberta-v3-large")
def _nli() -> Verifier:
    from microjudge.verifiers.nli import NLIVerifier

    return NLIVerifier()
