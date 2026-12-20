"""Generic replay ambiguity analyzer (AMB-01, docs/REPLAY_AMBIGUITY.md).

Detects collisions where identical visible structural evidence hides two or more
independently labeled failure causes, and evaluates candidate privacy-reviewed
disambiguating fields without retaining raw user values.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ObservationSample:
    """One labeled structural observation (only safe finite codes, never raw inputs)."""

    symptom: str
    visible_features: tuple[tuple[str, Any], ...]
    independent_label: str
    candidate_fields: dict[str, Any]


@dataclass(frozen=True)
class FieldDisambiguationScore:
    field_name: str
    remaining_collisions: int
    eliminated_collisions: int
    separates_all: bool
    requires_privacy_review: bool = True


@dataclass(frozen=True)
class AmbiguityReport:
    total_samples: int
    distinct_labels: int
    collision_groups: tuple[tuple[str, tuple[tuple[str, Any], ...], tuple[str, ...]], ...]
    has_collision: bool
    candidate_scores: tuple[FieldDisambiguationScore, ...]
    wilson_collision_rate_95: tuple[float, float]


def wilson_interval_95(successes: int, total: int) -> tuple[float, float]:
    """Compute exact 95% Wilson score interval for binary outcomes (Doc 23)."""
    if total <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (max(0.0, round(center - half, 4)), min(1.0, round(center + half, 4)))


def analyze_ambiguity(samples: list[ObservationSample] | tuple[ObservationSample, ...]) -> AmbiguityReport:
    """Group samples by `(symptom, visible_features)` and score optional disambiguating fields."""
    groups: dict[tuple[str, tuple[tuple[str, Any], ...]], list[ObservationSample]] = {}
    all_labels: set[str] = set()
    candidate_names: set[str] = set()

    for sample in samples:
        all_labels.add(sample.independent_label)
        candidate_names.update(sample.candidate_fields.keys())
        key = (sample.symptom, tuple(sorted(sample.visible_features)))
        groups.setdefault(key, []).append(sample)

    collisions: list[tuple[str, tuple[tuple[str, Any], ...], tuple[str, ...]]] = []
    for (symptom, feats), members in sorted(groups.items()):
        labels = tuple(sorted({m.independent_label for m in members}))
        if len(labels) > 1:
            collisions.append((symptom, feats, labels))

    base_collision_count = len(collisions)
    scores: list[FieldDisambiguationScore] = []
    for fname in sorted(candidate_names):
        split_groups: dict[tuple[str, tuple[tuple[str, Any], ...], Any], set[str]] = {}
        for sample in samples:
            fval = sample.candidate_fields.get(fname, "__MISSING__")
            gkey = (sample.symptom, tuple(sorted(sample.visible_features)), fval)
            split_groups.setdefault(gkey, set()).add(sample.independent_label)
        rem = sum(1 for lbls in split_groups.values() if len(lbls) > 1)
        scores.append(
            FieldDisambiguationScore(
                field_name=fname,
                remaining_collisions=rem,
                eliminated_collisions=max(0, base_collision_count - rem),
                separates_all=(rem == 0),
                requires_privacy_review=True,
            )
        )
    scores.sort(key=lambda s: (s.remaining_collisions, s.field_name))

    return AmbiguityReport(
        total_samples=len(samples),
        distinct_labels=len(all_labels),
        collision_groups=tuple(collisions),
        has_collision=bool(collisions),
        candidate_scores=tuple(scores),
        wilson_collision_rate_95=wilson_interval_95(base_collision_count, len(groups)),
    )
