"""Small shared utilities used across modules."""

from __future__ import annotations


def manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def can_pay(resources: dict[str, int], cost: dict[str, int]) -> bool:
    for key, amount in cost.items():
        if resources.get(key, 0) < amount:
            return False
    return True


def pay_cost(resources: dict[str, int], cost: dict[str, int]) -> None:
    if not can_pay(resources, cost):
        raise ValueError(f"Insufficient resources for cost: {cost}")
    for key, amount in cost.items():
        resources[key] = resources.get(key, 0) - amount


def add_resources(resources: dict[str, int], delta: dict[str, int]) -> None:
    for key, amount in delta.items():
        resources[key] = resources.get(key, 0) + amount
