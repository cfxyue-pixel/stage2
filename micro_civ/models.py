"""Core data models for Micro Civilization."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Iterable, Mapping

RESOURCE_FOOD = "food"
RESOURCE_WOOD = "wood"
RESOURCE_ORE = "ore"
RESOURCE_SCIENCE = "science"
RESOURCE_KEYS = (RESOURCE_FOOD, RESOURCE_WOOD, RESOURCE_ORE, RESOURCE_SCIENCE)
RESOURCE_KEY_SET = frozenset(RESOURCE_KEYS)


def normalize_resource_dict(
    values: Mapping[str, int] | None,
    *,
    strict: bool = True,
    allow_negative: bool = False,
) -> dict[str, int]:
    """Normalize resource dict to canonical keys: food/wood/ore/science.

    Missing keys are treated as 0. Unknown keys raise ValueError when strict=True.
    """
    raw = dict(values or {})
    unknown = [k for k in raw if k not in RESOURCE_KEY_SET]
    if strict and unknown:
        raise ValueError(f"Unknown resource keys: {unknown}. Allowed={RESOURCE_KEYS}")

    normalized = {k: int(raw.get(k, 0)) for k in RESOURCE_KEYS}
    if not allow_negative:
        neg = {k: v for k, v in normalized.items() if v < 0}
        if neg:
            raise ValueError(f"Negative resource values not allowed: {neg}")
    return normalized


class TileType(Enum):
    PLAINS = auto()
    FOREST = auto()
    MOUNTAIN = auto()
    RIVER = auto()
    WASTELAND = auto()

    @property
    def symbol(self) -> str:
        symbols = {
            TileType.PLAINS: ".",
            TileType.FOREST: "F",
            TileType.MOUNTAIN: "M",
            TileType.RIVER: "R",
            TileType.WASTELAND: "W",
        }
        return symbols[self]


class TechType(Enum):
    AGRICULTURE = auto()
    LOGGING = auto()
    MINING = auto()
    EDUCATION = auto()


class BuildingType(Enum):
    FARM = auto()
    LUMBER_MILL = auto()
    MINE = auto()
    LIBRARY = auto()


@dataclass(frozen=True, slots=True)
class Building:
    """Metadata definition for a building archetype."""

    building_type: BuildingType
    name: str
    cost: dict[str, int]
    yield_per_turn: dict[str, int]
    required_tech: TechType | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "cost", normalize_resource_dict(self.cost))
        object.__setattr__(self, "yield_per_turn", normalize_resource_dict(self.yield_per_turn))


class ActionType(Enum):
    BUILD_CITY = "build_city"
    BUILD_BUILDING = "build_building"
    RESEARCH = "research"
    SKIP = "skip"


@dataclass(slots=True)
class Tile:
    x: int
    y: int
    tile_type: TileType
    base_yield: dict[str, int] = field(default_factory=dict)

    @property
    def symbol(self) -> str:
        return self.tile_type.symbol


@dataclass(slots=True)
class City:
    city_id: int
    name: str
    center_x: int
    center_y: int
    control_radius: int = 1
    buildings: set[BuildingType] = field(default_factory=set)

    @property
    def position(self) -> tuple[int, int]:
        return (self.center_x, self.center_y)

    def has_building(self, building: BuildingType) -> bool:
        return building in self.buildings

    def add_building(self, building: BuildingType) -> None:
        if self.has_building(building):
            raise ValueError(f"Building already exists in city {self.city_id}: {building}")
        self.buildings.add(building)

    def controlled_positions(self) -> set[tuple[int, int]]:
        """Return map coordinates covered by city control area."""
        cells: set[tuple[int, int]] = set()
        for dy in range(-self.control_radius, self.control_radius + 1):
            for dx in range(-self.control_radius, self.control_radius + 1):
                cells.add((self.center_x + dx, self.center_y + dy))
        return cells

    @property
    def building_count(self) -> int:
        return len(self.buildings)


@dataclass(slots=True)
class TechTree:
    """Tracks unlocked technologies and their costs."""

    unlocked: set[TechType] = field(default_factory=set)
    tech_costs: dict[TechType, int] = field(default_factory=dict)

    def is_unlocked(self, tech: TechType) -> bool:
        return tech in self.unlocked

    def get_cost(self, tech: TechType) -> int:
        if tech not in self.tech_costs:
            raise ValueError(f"Unknown tech: {tech}")
        return self.tech_costs[tech]

    def can_research(self, tech: TechType, available_science: int) -> bool:
        if tech not in self.tech_costs:
            return False
        if tech in self.unlocked:
            return False
        return available_science >= self.tech_costs[tech]

    def unlock(self, tech: TechType) -> None:
        if tech in self.tech_costs:
            self.unlocked.add(tech)

    def remaining(self) -> list[TechType]:
        return [t for t in self.tech_costs if t not in self.unlocked]


@dataclass(slots=True)
class Action:
    """Unified action schema used by rules, baseline AI, and future search."""

    action_type: ActionType
    x: int | None = None
    y: int | None = None
    city_id: int | None = None
    building: BuildingType | None = None
    tech: TechType | None = None

    def __post_init__(self) -> None:
        if isinstance(self.action_type, str):
            self.action_type = ActionType(self.action_type)

    @classmethod
    def build_city(cls, x: int, y: int) -> "Action":
        return cls(action_type=ActionType.BUILD_CITY, x=x, y=y)

    @classmethod
    def build_building(cls, city_id: int, building: BuildingType) -> "Action":
        return cls(
            action_type=ActionType.BUILD_BUILDING,
            city_id=city_id,
            building=building,
        )

    @classmethod
    def research(cls, tech: TechType) -> "Action":
        return cls(action_type=ActionType.RESEARCH, tech=tech)

    @classmethod
    def skip(cls) -> "Action":
        return cls(action_type=ActionType.SKIP)

    def __str__(self) -> str:
        if self.action_type == ActionType.BUILD_CITY:
            return f"{self.action_type.value}(x={self.x}, y={self.y})"
        if self.action_type == ActionType.BUILD_BUILDING:
            return f"{self.action_type.value}(city_id={self.city_id}, building={self.building})"
        if self.action_type == ActionType.RESEARCH:
            return f"{self.action_type.value}(tech={self.tech})"
        return self.action_type.value


@dataclass(slots=True)
class CivilizationState:
    """Mutable civilization state only (no map cache / no derived yield cache)."""

    turn: int
    resources: dict[str, int]
    cities: list[City]
    tech_tree: TechTree
    # Records only successfully executed actions in chronological order.
    history: list[Action] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.resources = normalize_resource_dict(self.resources)

    def clone(self) -> "CivilizationState":
        return deepcopy(self)

    def get_total_yield(self, yield_parts: Iterable[dict[str, int]]) -> dict[str, int]:
        """Aggregate dynamic yield chunks; no map/rule logic is embedded here."""
        total = normalize_resource_dict({})
        for part in yield_parts:
            normalized = normalize_resource_dict(part)
            for key in RESOURCE_KEYS:
                total[key] += normalized[key]
        return total

    def add_resources(self, delta: dict[str, int]) -> None:
        normalized = normalize_resource_dict(delta)
        for key in RESOURCE_KEYS:
            self.resources[key] += normalized[key]

    def can_afford(self, cost: dict[str, int]) -> bool:
        normalized = normalize_resource_dict(cost)
        for key in RESOURCE_KEYS:
            if self.resources[key] < normalized[key]:
                return False
        return True

    def apply_cost(self, cost: dict[str, int]) -> None:
        normalized = normalize_resource_dict(cost)
        if not self.can_afford(normalized):
            raise ValueError(f"Insufficient resources for cost: {normalized}")
        for key in RESOURCE_KEYS:
            self.resources[key] -= normalized[key]

    def record_action(self, action: Action) -> None:
        """Append one successfully executed action into state history."""
        self.history.append(action)

    @property
    def city_count(self) -> int:
        return len(self.cities)

    @property
    def building_count(self) -> int:
        return sum(city.building_count for city in self.cities)

    @property
    def unlocked_tech_count(self) -> int:
        return len(self.tech_tree.unlocked)
