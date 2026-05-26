"""Centralized configuration for Micro Civilization.

Keep all tunable parameters here so future experiments and report tracking
can reference a single source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from models import (
    BuildingType,
    TechType,
    TileType,
    RESOURCE_FOOD,
    RESOURCE_KEYS,
    RESOURCE_ORE,
    RESOURCE_SCIENCE,
    RESOURCE_WOOD,
)


def _default_tech_costs() -> dict[TechType, int]:
    return {
        TechType.AGRICULTURE: 6,
        TechType.LOGGING: 6,
        TechType.MINING: 8,
        TechType.EDUCATION: 10,
    }


def _default_building_costs() -> dict[BuildingType, dict[str, int]]:
    return {
        BuildingType.FARM: {RESOURCE_WOOD: 2},
        BuildingType.LUMBER_MILL: {RESOURCE_WOOD: 2},
        BuildingType.MINE: {RESOURCE_WOOD: 3},
        BuildingType.LIBRARY: {RESOURCE_WOOD: 2, RESOURCE_ORE: 2},
    }


def _default_building_yields() -> dict[BuildingType, dict[str, int]]:
    return {
        BuildingType.FARM: {RESOURCE_FOOD: 1},
        BuildingType.LUMBER_MILL: {RESOURCE_WOOD: 1},
        BuildingType.MINE: {RESOURCE_ORE: 2},
        BuildingType.LIBRARY: {RESOURCE_SCIENCE: 2},
    }


def _default_building_required_tech() -> dict[BuildingType, TechType]:
    return {
        BuildingType.FARM: TechType.AGRICULTURE,
        BuildingType.LUMBER_MILL: TechType.LOGGING,
        BuildingType.MINE: TechType.MINING,
        BuildingType.LIBRARY: TechType.EDUCATION,
    }


def _default_tile_weights() -> dict[TileType, int]:
    return {
        TileType.PLAINS: 30,
        TileType.FOREST: 25,
        TileType.MOUNTAIN: 20,
        TileType.RIVER: 15,
        TileType.WASTELAND: 10,
    }


def _default_tile_base_yields() -> dict[TileType, dict[str, int]]:
    return {
        TileType.PLAINS: {RESOURCE_FOOD: 1},
        TileType.FOREST: {RESOURCE_WOOD: 1},
        TileType.MOUNTAIN: {RESOURCE_ORE: 1},
        TileType.RIVER: {RESOURCE_FOOD: 1, RESOURCE_SCIENCE: 1},
        TileType.WASTELAND: {},
    }


@dataclass(slots=True)
class GameConfig:
    # Map and flow
    width: int = 10
    height: int = 10
    max_turns: int = 30
    random_seed: int = 42
    map_generation_max_attempts: int = 10
    min_initial_valid_city_locations: int = 8
    min_expansion_city_candidates: int = 3
    capital_selection_max_attempts: int = 8

    # City rules
    min_city_distance: int = 3
    city_influence_radius: int = 1
    city_cost: dict[str, int] = field(
        default_factory=lambda: {RESOURCE_FOOD: 3, RESOURCE_WOOD: 3}
    )

    # Tech and buildings
    tech_costs: dict[TechType, int] = field(default_factory=_default_tech_costs)
    building_costs: dict[BuildingType, dict[str, int]] = field(
        default_factory=_default_building_costs
    )
    building_yields: dict[BuildingType, dict[str, int]] = field(
        default_factory=_default_building_yields
    )
    building_required_tech: dict[BuildingType, TechType] = field(
        default_factory=_default_building_required_tech
    )

    # Scoring (revised baseline)
    score_city_weight: int = 15
    score_building_weight: int = 8
    score_tech_weight: int = 8
    score_resource_divisor: int = 4

    # Initial state
    initial_resources: dict[str, int] = field(
        default_factory=lambda: {
            RESOURCE_FOOD: 0,
            RESOURCE_WOOD: 0,
            RESOURCE_ORE: 0,
            RESOURCE_SCIENCE: 0,
        }
    )
    initial_city_name: str = "Capital"
    initial_capital_min_food: int = 1
    initial_capital_min_wood: int = 1

    # Map generation
    tile_weights: dict[TileType, int] = field(default_factory=_default_tile_weights)
    tile_base_yields: dict[TileType, dict[str, int]] = field(
        default_factory=_default_tile_base_yields
    )
    buildable_tile_types: set[TileType] = field(
        default_factory=lambda: {TileType.PLAINS, TileType.FOREST, TileType.RIVER}
    )

    # Search/AI-oriented controls
    action_top_k_city_sites: int = 12
    strict_agent_errors: bool = False

    def resource_keys(self) -> tuple[str, ...]:
        return RESOURCE_KEYS

    def __post_init__(self) -> None:
        """Validate core constraints shared by map and game initialization."""
        if not (8 <= self.width <= 12):
            raise ValueError(f"width must be in [8, 12], got {self.width}")
        if not (8 <= self.height <= 12):
            raise ValueError(f"height must be in [8, 12], got {self.height}")
