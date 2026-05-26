"""Score calculation helpers."""

from __future__ import annotations

from config import GameConfig
from models import CivilizationState


class ScoreCalculator:
    """Centralized score formula implementation."""

    @staticmethod
    def calculate_score(state: CivilizationState, config: GameConfig) -> int:
        resources_total = sum(max(0, state.resources.get(k, 0)) for k in config.resource_keys())
        return (
            config.score_city_weight * state.city_count
            + config.score_building_weight * state.building_count
            + config.score_tech_weight * state.unlocked_tech_count
            + (resources_total // config.score_resource_divisor)
        )

    @staticmethod
    def breakdown(state: CivilizationState, config: GameConfig) -> dict[str, int]:
        resources_total = sum(max(0, state.resources.get(k, 0)) for k in config.resource_keys())
        return {
            "city_part": config.score_city_weight * state.city_count,
            "building_part": config.score_building_weight * state.building_count,
            "tech_part": config.score_tech_weight * state.unlocked_tech_count,
            "resource_part": resources_total // config.score_resource_divisor,
            "total": ScoreCalculator.calculate_score(state, config),
        }
