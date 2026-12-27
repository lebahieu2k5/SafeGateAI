"""Small, deterministic PPE rule engine."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuleDecision:
    missing: tuple[str, ...]
    severity: str
    should_alert: bool


def evaluate_rule(required: list[str], states: dict[str, str],
                  unknown_is_violation: bool = False) -> RuleDecision:
    missing = tuple(item for item in required
                    if states.get(item) == "missing"
                    or (unknown_is_violation and states.get(item) == "unknown"))
    if not missing:
        severity = "ok" if all(states.get(item) == "present" for item in required) else "uncertain"
        return RuleDecision((), severity, False)
    if len(missing) >= 2:
        severity = "critical"
    else:
        severity = "warning"
    return RuleDecision(missing, severity, True)
