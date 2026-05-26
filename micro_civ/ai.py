"""Rule-based baseline AI policies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from config import GameConfig
from models import (
    Action,
    ActionType,
    BuildingType,
    RESOURCE_FOOD,
    RESOURCE_KEYS,
    RESOURCE_ORE,
    RESOURCE_SCIENCE,
    RESOURCE_WOOD,
    TechType,
)

if TYPE_CHECKING:
    from game import Game


@dataclass(slots=True)
class BaselineAI:
    """Rule-based / greedy baseline for Step-1 coursework."""

    config: GameConfig
    verbose: bool = False
    city_expand_score_threshold: float = 10.0
    research_score_threshold: float = 0.5
    building_score_threshold: float = 0.5
    last_decision_reason: str = "not decided yet"

    _TECH_RESOURCE_MAP = {
        TechType.AGRICULTURE: RESOURCE_FOOD,
        TechType.LOGGING: RESOURCE_WOOD,  # assignment text may call this "lumbering"
        TechType.MINING: RESOURCE_ORE,
        TechType.EDUCATION: RESOURCE_SCIENCE,
    }
    _TECH_BUILDING_MAP = {
        TechType.AGRICULTURE: BuildingType.FARM,
        TechType.LOGGING: BuildingType.LUMBER_MILL,
        TechType.MINING: BuildingType.MINE,
        TechType.EDUCATION: BuildingType.LIBRARY,
    }
    _BUILDING_RESOURCE_MAP = {
        BuildingType.FARM: RESOURCE_FOOD,
        BuildingType.LUMBER_MILL: RESOURCE_WOOD,
        BuildingType.MINE: RESOURCE_ORE,
        BuildingType.LIBRARY: RESOURCE_SCIENCE,
    }

    def choose_action(self, game: "Game") -> Action:
        """Compatibility entry point expected by Game."""
        return self.get_action(game)

    def set_verbose(self, verbose: bool) -> None:
        self.verbose = verbose

    def get_action(self, game: "Game") -> Action:
        """Select one legal action with interpretable rule-based logic."""
        try:
            legal_actions = game.get_legal_actions_full()
            if not legal_actions:
                return self._decide(Action.skip(), "No legal actions available; fallback skip.")

            needs = self.analyze_resource_needs(game)
            city_actions, research_actions, building_actions = self._split_actions(legal_actions)

            city_choice = self.choose_best_city_action(city_actions, game, needs)
            if city_choice is not None:
                return city_choice

            research_choice = self.choose_best_research_action(research_actions, game, needs)
            if research_choice is not None:
                return research_choice

            building_choice = self.choose_best_building_action(building_actions, game, needs)
            if building_choice is not None:
                return building_choice

            skip_action = next(
                (action for action in legal_actions if action.action_type == ActionType.SKIP),
                Action.skip(),
            )
            return self._decide(skip_action, "No high-value action found; choose skip.")
        except Exception as exc:
            self._log(f"Internal error while choosing action: {exc!r}")
            raise

    def analyze_resource_needs(self, game: "Game") -> dict[str, dict[str, float] | list[str]]:
        """Analyze resource pressure from current stock and current per-turn income."""
        state = game.state
        current = {key: float(state.resources.get(key, 0)) for key in RESOURCE_KEYS}
        income = {key: 0.0 for key in RESOURCE_KEYS}

        for city in state.cities:
            city_income = game.map.city_base_yield(city)
            for building in city.buildings:
                bonus = self.config.building_yields.get(building, {})
                for key in RESOURCE_KEYS:
                    city_income[key] = city_income.get(key, 0) + bonus.get(key, 0)
            for key in RESOURCE_KEYS:
                income[key] += float(city_income.get(key, 0))

        target_stock = {
            RESOURCE_FOOD: 10.0,
            RESOURCE_WOOD: 10.0,
            RESOURCE_ORE: 8.0,
            RESOURCE_SCIENCE: 10.0,
        }
        target_income = {
            RESOURCE_FOOD: 5.0,
            RESOURCE_WOOD: 4.0,
            RESOURCE_ORE: 3.0,
            RESOURCE_SCIENCE: 4.0,
        }
        base_weights = {
            RESOURCE_FOOD: 1.0,
            RESOURCE_WOOD: 1.0,
            RESOURCE_ORE: 0.95,
            RESOURCE_SCIENCE: 1.05,
        }

        pressure: dict[str, float] = {}
        for key in RESOURCE_KEYS:
            stock_gap = max(0.0, target_stock[key] - current[key])
            income_gap = max(0.0, target_income[key] - income[key])
            pressure[key] = 0.35 * stock_gap + 0.65 * income_gap

        if max(pressure.values()) == 0:
            for key in RESOURCE_KEYS:
                pressure[key] = 0.1

        dynamic_weights = {
            key: base_weights[key] + 0.45 * pressure[key] for key in RESOURCE_KEYS
        }
        bottlenecks = sorted(RESOURCE_KEYS, key=lambda key: pressure[key], reverse=True)

        return {
            "current": current,
            "income": income,
            "pressure": pressure,
            "weights": dynamic_weights,
            "bottlenecks": bottlenecks,
        }

    def choose_best_city_action(
        self,
        actions: list[Action],
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> Action | None:
        if not actions:
            return None

        best_action: Action | None = None
        best_score = float("-inf")
        best_reason = ""

        for action in actions:
            score, reason = self.score_city_site(action, game, needs)
            if score > best_score:
                best_score = score
                best_action = action
                best_reason = reason

        if best_action is None or best_score < self.city_expand_score_threshold:
            return None

        return self._decide(
            best_action,
            f"Chose build_city at ({best_action.x}, {best_action.y}): {best_reason}",
        )

    def choose_best_research_action(
        self,
        actions: list[Action],
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> Action | None:
        if not actions:
            return None

        best_action: Action | None = None
        best_score = float("-inf")
        best_reason = ""

        for action in actions:
            score, reason = self.score_research_action(action, game, needs)
            if score > best_score:
                best_score = score
                best_action = action
                best_reason = reason

        if best_action is None or best_score < self.research_score_threshold:
            return None

        tech_name = best_action.tech.name.lower() if best_action.tech else "unknown"
        return self._decide(best_action, f"Chose research {tech_name}: {best_reason}")

    def choose_best_building_action(
        self,
        actions: list[Action],
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> Action | None:
        if not actions:
            return None

        best_action: Action | None = None
        best_score = float("-inf")
        best_reason = ""

        for action in actions:
            score, reason = self.score_building_action(action, game, needs)
            if score > best_score:
                best_score = score
                best_action = action
                best_reason = reason

        if best_action is None or best_score < self.building_score_threshold:
            return None

        building_name = best_action.building.name.lower() if best_action.building else "unknown"
        city_id = best_action.city_id if best_action.city_id is not None else "?"
        return self._decide(
            best_action,
            f"Chose build {building_name} in city {city_id}: {best_reason}",
        )

    def score_city_site(
        self,
        action: Action,
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> tuple[float, str]:
        if action.x is None or action.y is None:
            return float("-inf"), "missing city coordinates"

        weights = needs["weights"]
        area = game.map.get_city_control_area((int(action.x), int(action.y)))
        resource_totals = {key: 0.0 for key in RESOURCE_KEYS}
        for tile in area:
            for key in RESOURCE_KEYS:
                resource_totals[key] += float(tile.base_yield.get(key, 0))

        weighted_score = sum(resource_totals[key] * float(weights[key]) for key in RESOURCE_KEYS)
        raw_potential = sum(resource_totals.values())
        diversity = sum(1 for key in RESOURCE_KEYS if resource_totals[key] > 0)
        score = weighted_score + 0.20 * raw_potential + 0.40 * diversity

        top_resource = max(RESOURCE_KEYS, key=lambda key: resource_totals[key] * float(weights[key]))
        reason = (
            f"score={score:.2f}, potential={raw_potential:.1f}, "
            f"best_resource={top_resource}"
        )
        return score, reason

    def score_building_action(
        self,
        action: Action,
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> tuple[float, str]:
        if action.building is None:
            return float("-inf"), "missing building type"

        weights = needs["weights"]
        building = action.building
        target_resource = self._BUILDING_RESOURCE_MAP.get(building)
        if target_resource is None:
            return float("-inf"), f"unknown building map: {building}"

        building_yield = self.config.building_yields.get(building, {})
        direct_gain = float(building_yield.get(target_resource, 0))
        weighted_gain = sum(
            float(building_yield.get(key, 0)) * float(weights[key]) for key in RESOURCE_KEYS
        )

        city_focus_bonus = 0.0
        if action.city_id is not None:
            city = next((c for c in game.state.cities if c.city_id == action.city_id), None)
            if city is not None:
                base_yield = game.map.city_base_yield(city)
                if base_yield.get(target_resource, 0) == 0:
                    city_focus_bonus = 0.5

        score = 2.0 * weighted_gain + 1.0 * direct_gain + city_focus_bonus
        reason = (
            f"{target_resource} bottleneck relief, weighted_gain={weighted_gain:.2f}, "
            f"direct_gain={direct_gain:.1f}"
        )
        return score, reason

    def score_research_action(
        self,
        action: Action,
        game: "Game",
        needs: dict[str, dict[str, float] | list[str]],
    ) -> tuple[float, str]:
        if action.tech is None:
            return float("-inf"), "missing tech type"

        weights = needs["weights"]
        tech = action.tech
        target_resource = self._TECH_RESOURCE_MAP.get(tech)
        unlock_building = self._TECH_BUILDING_MAP.get(tech)
        if target_resource is None or unlock_building is None:
            return float("-inf"), f"unknown tech map: {tech}"

        resource_pressure = float(needs["pressure"][target_resource])
        resource_weight = float(weights[target_resource])
        city_slots = sum(1 for city in game.state.cities if not city.has_building(unlock_building))
        cost_penalty = 0.15 * float(self.config.tech_costs.get(tech, 0))
        intrinsic_value = max(1.0, float(self.config.score_tech_weight) / 4.0)
        top_bottleneck = needs["bottlenecks"][0] if needs["bottlenecks"] else None
        bottleneck_bonus = 0.8 if top_bottleneck == target_resource else 0.0
        missing_production_bonus = 0.6 if city_slots > 0 else 0.0

        score = (
            intrinsic_value
            + bottleneck_bonus
            + missing_production_bonus
            + 1.5 * resource_weight
            + 0.8 * resource_pressure
            + 0.25 * city_slots
            - cost_penalty
        )
        reason = (
            f"{target_resource} bottleneck, pressure={resource_pressure:.2f}, "
            f"city_slots={city_slots}, intrinsic={intrinsic_value:.2f}, "
            f"cost_penalty={cost_penalty:.2f}"
        )
        return score, reason

    def _split_actions(self, legal_actions: list[Action]) -> tuple[list[Action], list[Action], list[Action]]:
        city_actions: list[Action] = []
        research_actions: list[Action] = []
        building_actions: list[Action] = []
        for action in legal_actions:
            if action.action_type == ActionType.BUILD_CITY:
                city_actions.append(action)
            elif action.action_type == ActionType.RESEARCH:
                research_actions.append(action)
            elif action.action_type == ActionType.BUILD_BUILDING:
                building_actions.append(action)
        return city_actions, research_actions, building_actions

    def _decide(self, action: Action, reason: str) -> Action:
        self.last_decision_reason = reason
        self._log(reason)
        return action

    def _log(self, message: str) -> None:
        if self.verbose:
            print(f"[BaselineAI] {message}")
