"""Versioned, domain-separated random draws without shared mutable state."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import numpy as np


RNG_VERSION = "sha256-json-v1+numpy-PCG64"
DOMAINS = frozenset({
    "graph_transform", "concept_and_learner", "item_difficulty",
    "response_uniform", "policy_random", "transition", "statistical_bootstrap",
})


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


@dataclass(frozen=True)
class Streams:
    master_seed: int

    def child_seed(self, domain: str, *key: object) -> int:
        if domain not in DOMAINS or self.master_seed < 0:
            raise ValueError("invalid RNG domain or master seed")
        payload = canonical_bytes({"version": RNG_VERSION, "master_seed": self.master_seed, "domain": domain, "key": key})
        return int.from_bytes(hashlib.sha256(payload).digest()[:16], "big")

    def generator(self, domain: str, *key: object) -> np.random.Generator:
        return np.random.Generator(np.random.PCG64(self.child_seed(domain, *key)))

    def normal(self, domain: str, *key: object) -> float:
        return float(self.generator(domain, *key).normal())

    def uniform(self, domain: str, *key: object) -> float:
        return float(self.generator(domain, *key).random())
