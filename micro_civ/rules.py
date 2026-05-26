"""Rule validation and action application.

This module is the rule center:
- legality checks
- action execution
- end-of-turn settlement
"""

from __future__ import annotations

from config import GameConfig
from map import GameMap
from models import (
    Action,
    ActionType,
    BuildingType,
    City,
    CivilizationState,
    RESOURCE_SCIENCE,
    TechType,
)


class RuleEngine:
    """Stateless rules utility class."""

    @staticmethod
    def get_legal_actions_full(
        state: CivilizationState, game_map: GameMap, config: GameConfig
    ) -> list[Action]:
        """Enumerate the complete legal action set in current state."""
        return RuleEngine._enumerate_legal_actions(
            state=state,
            game_map=game_map,
            config=config,
            city_site_limit=None,
        )

    @staticmethod
    def get_legal_actions_pruned(
        state: CivilizationState, game_map: GameMap, config: GameConfig
    ) -> list[Action]:
        """Enumerate a pruned legal action set for faster search/planning."""
        return RuleEngine._enumerate_legal_actions(
            state=state,
            game_map=game_map,
            config=config,
            city_site_limit=config.action_top_k_city_sites,
        )

    @staticmethod
    def get_legal_actions(
        state: CivilizationState, game_map: GameMap, config: GameConfig
    ) -> list[Action]:
        """Backward-compatible alias; returns the complete legal action set."""
        return RuleEngine.get_legal_actions_full(state, game_map, config)

    @staticmethod
    def _enumerate_legal_actions(
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
        city_site_limit: int | None,
    ) -> list[Action]:
        """Shared action enumeration implementation."""
        actions: list[Action] = [Action.skip()]

        # Build city
        candidates = game_map.candidate_city_sites(
            cities=state.cities,
            limit=city_site_limit,
        )
        for x, y in candidates:
            candidate = Action.build_city(x=x, y=y)
            is_legal, _ = RuleEngine.is_action_legal(candidate, state, game_map, config)
            if is_legal:
                actions.append(candidate)

        # Research
        for tech in config.tech_costs:
            candidate = Action.research(tech=tech)
            is_legal, _ = RuleEngine.is_action_legal(candidate, state, game_map, config)
            if is_legal:
                actions.append(candidate)

        # Build building
        for city in state.cities:
            for building in config.building_costs:
                candidate = Action.build_building(city_id=city.city_id, building=building)
                is_legal, _ = RuleEngine.is_action_legal(candidate, state, game_map, config)
                if is_legal:
                    actions.append(candidate)

        return actions

    @staticmethod
    def is_action_legal(
        action: Action | None,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> tuple[bool, str]:
        """Fine-grained action legality check with explicit failure reason."""
        if action is None:
            return False, "action is None"
        if not isinstance(action, Action):
            return False, "action must be Action instance"

        if action.action_type == ActionType.SKIP:
            return True, "ok"

        if action.action_type == ActionType.BUILD_CITY:
            return RuleEngine._check_build_city(action, state, game_map, config)

        if action.action_type == ActionType.BUILD_BUILDING:
            return RuleEngine._check_build_building(action, state, config)

        if action.action_type == ActionType.RESEARCH:
            return RuleEngine._check_research(action, state, config)

        return False, f"unsupported action type: {action.action_type}"

    @staticmethod
    def validate_action(
        action: Action,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> tuple[bool, str]:
        """Compatibility wrapper for legality checks."""
        return RuleEngine.is_action_legal(action, state, game_map, config)

    @staticmethod
    def execute_action(
        action: Action | None,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
        *,
        fallback_to_skip: bool = True,
    ) -> tuple[Action, bool, str]:
        """Validate and execute one action safely.

        Illegal actions are rejected and optionally downgraded to skip.
        Execution is atomic by applying to a cloned state and committing.
        """
        requested = action if isinstance(action, Action) else Action.skip()
        is_valid, reason = RuleEngine.is_action_legal(requested, state, game_map, config)
        if is_valid:
            staged = state.clone()
            RuleEngine._apply_action_unchecked(requested, staged, game_map, config)
            RuleEngine._commit_state(state, staged)
            return requested, True, "Success"

        if fallback_to_skip:
            fallback = Action.skip()
            staged = state.clone()
            RuleEngine._apply_action_unchecked(fallback, staged, game_map, config)
            RuleEngine._commit_state(state, staged)
            return fallback, False, f"Failed: {reason}"

        return requested, False, f"Failed: {reason}"

    @staticmethod
    def apply_action(
        action: Action,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> None:
        """Safe action apply entry point with legality gate."""
        is_valid, reason = RuleEngine.is_action_legal(action, state, game_map, config)
        if not is_valid:
            raise ValueError(f"Illegal action: {reason}")
        RuleEngine._apply_action_unchecked(action, state, game_map, config)

    @staticmethod
    def _apply_action_unchecked(
        action: Action,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> None:
        """Apply action effects (no turn settlement; caller guarantees legality)."""
        if action.action_type == ActionType.SKIP:
            state.record_action(action)
            return

        if action.action_type == ActionType.BUILD_CITY:
            x, y = int(action.x), int(action.y)
            state.apply_cost(config.city_cost)
            new_id = 1 + max((city.city_id for city in state.cities), default=0)
            state.cities.append(
                City(
                    city_id=new_id,
                    name=f"City-{new_id}",
                    center_x=x,
                    center_y=y,
                    control_radius=config.city_influence_radius,
                )
            )
            state.record_action(action)
            return

        if action.action_type == ActionType.RESEARCH:
            tech = action.tech
            state.apply_cost({RESOURCE_SCIENCE: config.tech_costs[tech]})
            state.tech_tree.unlock(tech)
            state.record_action(action)
            return

        if action.action_type == ActionType.BUILD_BUILDING:
            city_id = int(action.city_id)
            building: BuildingType = action.building
            city = RuleEngine._find_city_by_id(state, city_id)
            state.apply_cost(config.building_costs[building])
            city.add_building(building)
            state.record_action(action)
            return

        raise ValueError(f"Unsupported action type: {action.action_type}")

    @staticmethod
    def settle_turn(state: CivilizationState, game_map: GameMap, config: GameConfig) -> None:
        """Apply per-turn yields from city tiles and buildings.

        Current chosen rule: new city/building from this turn is effective immediately.
        """
        for city in state.cities:
            yield_parts = [game_map.city_base_yield(city)]
            for building in city.buildings:
                yield_parts.append(config.building_yields.get(building, {}))
            state.add_resources(state.get_total_yield(yield_parts))

    @staticmethod
    def simulate_step(
        action: Action,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> CivilizationState:
        """Pure simulation interface for planning/search expansion."""
        next_state = state.clone()
        executed_action, _, message = RuleEngine.execute_action(
            action,
            next_state,
            game_map,
            config,
            fallback_to_skip=False,
        )
        if message != "Success":
            raise ValueError(message)
        _ = executed_action
        RuleEngine.settle_turn(next_state, game_map, config)
        next_state.turn += 1
        return next_state

    @staticmethod
    def _check_build_city(
        action: Action,
        state: CivilizationState,
        game_map: GameMap,
        config: GameConfig,
    ) -> tuple[bool, str]:
        if action.x is None or action.y is None:
            return False, "build_city requires x and y"
        x, y = int(action.x), int(action.y)

        if not game_map.in_bounds(x, y):
            return False, "city location out of bounds"
        if not game_map.is_valid_city_location(x, y, state.cities):
            tile = game_map.get_tile(x, y)
            if tile.tile_type not in config.buildable_tile_types:
                return False, f"tile not buildable: {tile.tile_type.name.lower()}"
            return False, "too close to existing city"
        if not state.can_afford(config.city_cost):
            return False, "not enough resources for city cost"
        return True, "ok"

    @staticmethod
    def _check_build_building(
        action: Action,
        state: CivilizationState,
        config: GameConfig,
    ) -> tuple[bool, str]:
        if action.city_id is None:
            return False, "build_building requires city_id"
        if action.building is None:
            return False, "build_building requires building type"

        building = action.building
        if building not in config.building_costs:
            return False, f"unknown building type: {building}"

        city = RuleEngine._find_city_by_id(state, int(action.city_id), raise_if_missing=False)
        if city is None:
            return False, f"city not found: {action.city_id}"
        if city.has_building(building):
            return False, f"building already exists in city {city.city_id}"

        required_tech = config.building_required_tech.get(building)
        if required_tech is not None and not state.tech_tree.is_unlocked(required_tech):
            return False, f"required tech not unlocked: {required_tech.name.lower()}"

        cost = config.building_costs[building]
        if not state.can_afford(cost):
            return False, f"not enough resources for {building.name.lower()}"

        return True, "ok"

    @staticmethod
    def _check_research(
        action: Action,
        state: CivilizationState,
        config: GameConfig,
    ) -> tuple[bool, str]:
        if action.tech is None:
            return False, "research requires tech"
        tech: TechType = action.tech
        if tech not in config.tech_costs:
            return False, f"unknown tech: {tech}"
        if state.tech_tree.is_unlocked(tech):
            return False, f"tech already unlocked: {tech.name.lower()}"
        science = state.resources[RESOURCE_SCIENCE]
        if not state.tech_tree.can_research(tech, available_science=science):
            return False, f"not enough science for {tech.name.lower()}"
        return True, "ok"

    @staticmethod
    def _find_city_by_id(
        state: CivilizationState,
        city_id: int,
        *,
        raise_if_missing: bool = True,
    ) -> City | None:
        for city in state.cities:
            if city.city_id == city_id:
                return city
        if raise_if_missing:
            raise ValueError(f"City id not found: {city_id}")
        return None

    @staticmethod
    def _commit_state(target: CivilizationState, source: CivilizationState) -> None:
        """Commit a staged state into live state (atomic action update)."""
        target.resources = source.resources
        target.cities = source.cities
        target.tech_tree = source.tech_tree
        target.history = source.history
