"""Game orchestration and turn loop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from config import GameConfig
from map import GameMap
from models import Action, City, CivilizationState, TechTree
from rules import RuleEngine
from scoring import ScoreCalculator


class Agent(Protocol):
    def choose_action(self, game: "Game") -> Action:
        ...


@dataclass(slots=True)
class TurnResult:
    turn: int
    requested_action: Action
    executed_action: Action
    action_valid: bool
    message: str
    agent_error: str | None
    decision_reason: str | None
    resources: dict[str, int]
    city_count: int
    unlocked_techs: list[str]
    score: int


class Game:
    """Top-level game object for command-line simulation and AI integration."""

    def __init__(self, config: GameConfig | None = None) -> None:
        self.config = config or GameConfig()
        self.map = GameMap(config=self.config, seed=self.config.random_seed)
        self.state: CivilizationState
        self.reset(seed=self.config.random_seed)

    def reset(self, seed: int | None = None) -> None:
        """Reset map and civilization state for a new run."""
        base_seed = seed if seed is not None else self.config.random_seed
        x: int | None = None
        y: int | None = None
        last_best_expansion = -1

        for attempt in range(self.config.capital_selection_max_attempts):
            self.map = GameMap(config=self.config, seed=base_seed + attempt)
            self.map.generate()
            capital_pos, best_expansion = self._choose_initial_capital()
            last_best_expansion = max(last_best_expansion, best_expansion)
            if capital_pos is not None:
                x, y = capital_pos
                break

        if x is None or y is None:
            raise RuntimeError(
                "Failed to place initial capital with sufficient expansion room. "
                f"Required >= {self.config.min_expansion_city_candidates} "
                f"expansion candidates, best seen={last_best_expansion}."
            )

        capital = City(
            city_id=1,
            name=self.config.initial_city_name,
            center_x=x,
            center_y=y,
            control_radius=self.config.city_influence_radius,
        )
        tech_tree = TechTree(tech_costs=dict(self.config.tech_costs))

        self.state = CivilizationState(
            turn=0,
            resources=dict(self.config.initial_resources),
            cities=[capital],
            tech_tree=tech_tree,
        )

    def _choose_initial_capital(self) -> tuple[tuple[int, int] | None, int]:
        """Choose a legal capital with strong local potential and expansion space."""
        candidates = self.map.candidate_city_sites(cities=[], limit=None)
        best_pos: tuple[int, int] | None = None
        best_score: tuple[int, int] | None = None
        fallback_pos: tuple[int, int] | None = None
        fallback_score: tuple[int, int] | None = None
        best_expansion = -1

        for cx, cy in candidates:
            probe_city = City(
                city_id=0,
                name="probe",
                center_x=cx,
                center_y=cy,
                control_radius=self.config.city_influence_radius,
            )
            expansion_count = len(self.map.get_valid_city_locations(cities=[probe_city]))
            best_expansion = max(best_expansion, expansion_count)
            if expansion_count < self.config.min_expansion_city_candidates:
                continue

            base_yield = self.map.city_base_yield_at(cx, cy)
            food_ok = int(base_yield.get("food", 0)) >= int(self.config.initial_capital_min_food)
            wood_ok = int(base_yield.get("wood", 0)) >= int(self.config.initial_capital_min_wood)

            potential = self.map.estimate_resource_potential((cx, cy))
            score = (potential, expansion_count)
            if fallback_score is None or score > fallback_score:
                fallback_score = score
                fallback_pos = (cx, cy)

            if not (food_ok and wood_ok):
                continue
            if best_score is None or score > best_score:
                best_score = score
                best_pos = (cx, cy)

        return (best_pos or fallback_pos), best_expansion

    def get_legal_actions_full(self) -> list[Action]:
        """Return the complete legal action set for baseline AI and evaluation."""
        return RuleEngine.get_legal_actions_full(self.state, self.map, self.config)

    def get_legal_actions_pruned(self) -> list[Action]:
        """Return a pruned legal action set for faster planning/search."""
        return RuleEngine.get_legal_actions_pruned(self.state, self.map, self.config)

    def get_legal_actions(self) -> list[Action]:
        """Backward-compatible alias that returns full legal actions."""
        return self.get_legal_actions_full()

    def step(
        self,
        action: Action | None,
        *,
        verbose: bool = False,
        agent_error: str | None = None,
        decision_reason: str | None = None,
    ) -> TurnResult:
        """Execute one full turn with robust invalid-action handling."""
        if self.is_game_over():
            noop = Action.skip()
            return TurnResult(
                turn=self.state.turn,
                requested_action=noop,
                executed_action=noop,
                action_valid=False,
                message="game already over; no action executed",
                agent_error=agent_error,
                decision_reason=decision_reason,
                resources=dict(self.state.resources),
                city_count=self.state.city_count,
                unlocked_techs=self._unlocked_tech_names(),
                score=self.current_score(),
            )

        requested = action if isinstance(action, Action) else Action.skip()
        turn_number = self.state.turn + 1

        # 1-3. Validate + execute (with fallback) in RuleEngine
        executed_action, action_valid, message = RuleEngine.execute_action(
            requested,
            self.state,
            self.map,
            self.config,
            fallback_to_skip=True,
        )
        # 4. End-of-turn resource settlement
        RuleEngine.settle_turn(self.state, self.map, self.config)

        result = TurnResult(
            turn=turn_number,
            requested_action=requested,
            executed_action=executed_action,
            action_valid=action_valid,
            message=message,
            agent_error=agent_error,
            decision_reason=decision_reason,
            resources=dict(self.state.resources),
            city_count=self.state.city_count,
            unlocked_techs=self._unlocked_tech_names(),
            score=self.current_score(),
        )
        # 5. Turn log (optional)
        if verbose:
            self._print_turn_log(result)
        # 6. turn + 1
        self.state.turn += 1
        return result

    def run(
        self,
        agent: Agent | None = None,
        max_turns: int | None = None,
        *,
        verbose: bool = True,
        auto_reset: bool = True,
    ) -> dict[str, object]:
        """Run a full game loop until max turns are reached."""
        if auto_reset:
            self.reset(seed=self.config.random_seed)

        turn_limit = max_turns if max_turns is not None else self.config.max_turns

        if verbose:
            print("== Micro Civilization ==")
            print(self.render_map())

        while not self.is_game_over(turn_limit):
            # 1. Get action (agent or fallback skip)
            action, agent_error, decision_reason = self._get_action(agent, verbose=verbose)
            # 2-6. validate/execute/settle/log/turn+1
            self.step(
                action,
                verbose=verbose,
                agent_error=agent_error,
                decision_reason=decision_reason,
            )

        summary = self.get_summary()
        if verbose:
            self._print_summary(summary)
        return summary

    def run_episode(
        self,
        agent: Agent | None = None,
        max_turns: int | None = None,
        *,
        verbose: bool = True,
    ) -> dict[str, object]:
        """Explicit one-episode run from a clean reset state."""
        return self.run(
            agent=agent,
            max_turns=max_turns,
            verbose=verbose,
            auto_reset=True,
        )

    def simulate_one_step(self, action: Action) -> CivilizationState:
        """Simulate one action on a copied state without mutating live game state."""
        return RuleEngine.simulate_step(action, self.state, self.map, self.config)

    def current_score(self) -> int:
        return ScoreCalculator.calculate_score(self.state, self.config)

    def score_breakdown(self) -> dict[str, int]:
        return ScoreCalculator.breakdown(self.state, self.config)

    def is_game_over(self, turn_limit: int | None = None) -> bool:
        limit = turn_limit if turn_limit is not None else self.config.max_turns
        return self.state.turn >= limit

    def is_terminal(self) -> bool:
        """Backward-compatible alias."""
        return self.is_game_over()

    def render_map(self) -> str:
        return self.map.render_ascii(self.state.cities)

    def get_summary(self) -> dict[str, object]:
        return {
            "final_score": self.current_score(),
            "total_cities": self.state.city_count,
            "total_buildings": self.state.building_count,
            "total_techs": self.state.unlocked_tech_count,
            "final_resources": dict(self.state.resources),
            "turns_played": self.state.turn,
        }

    def run_auto(self, agent: Agent, max_turns: int | None = None) -> CivilizationState:
        """Backward-compatible wrapper around run()."""
        self.run(agent=agent, max_turns=max_turns, verbose=False, auto_reset=True)
        return self.state

    def _get_action(
        self,
        agent: Agent | None,
        *,
        verbose: bool = False,
    ) -> tuple[Action, str | None, str | None]:
        if agent is None:
            return Action.skip(), None, None
        try:
            set_verbose = getattr(agent, "set_verbose", None)
            if callable(set_verbose):
                set_verbose(bool(verbose))
            action = agent.choose_action(self)
            if isinstance(action, Action):
                decision_reason = getattr(agent, "last_decision_reason", None)
                return action, None, decision_reason
            return (
                Action.skip(),
                "Agent returned non-Action result; fallback to skip.",
                "Invalid agent output; forced skip.",
            )
        except Exception as exc:
            error_message = f"Agent choose_action exception: {exc!r}"
            if self.config.strict_agent_errors:
                raise RuntimeError(error_message) from exc
            print(f"[AgentError] {error_message}")
            return Action.skip(), error_message, "Agent exception; forced skip."

    def _unlocked_tech_names(self) -> list[str]:
        return sorted([tech.name.lower() for tech in self.state.tech_tree.unlocked])

    @staticmethod
    def _format_action(action: Action) -> str:
        if action.action_type.value == "research" and action.tech is not None:
            return f"research {action.tech.name.lower()}"
        if action.action_type.value == "build_city":
            return f"build_city ({action.x}, {action.y})"
        if action.action_type.value == "build_building" and action.building is not None:
            return f"build_building {action.building.name.lower()} city={action.city_id}"
        return "skip"

    def _print_turn_log(self, result: TurnResult) -> None:
        resources = result.resources
        tech_text = ", ".join(result.unlocked_techs) if result.unlocked_techs else "none"
        print(f"Turn {result.turn}")
        if result.agent_error is not None:
            print(f"Agent Error: {result.agent_error}")
        if result.decision_reason is not None:
            print(f"Decision: {result.decision_reason}")
        print(f"Action: {self._format_action(result.requested_action)}")
        if result.action_valid:
            print("Result: Success")
        else:
            reason = result.message.removeprefix("Failed: ").strip()
            print(f"Result: Failed ({reason})")
            print(f"Fallback: {self._format_action(result.executed_action)}")
        print(
            "Resources: "
            f"food={resources['food']} wood={resources['wood']} "
            f"ore={resources['ore']} science={resources['science']}"
        )
        print(f"Cities: {result.city_count}")
        print(f"Unlocked Tech: {tech_text}")
        print(f"Current Score: {result.score}")

    @staticmethod
    def _print_summary(summary: dict[str, object]) -> None:
        final_resources = summary["final_resources"]
        print("== Game Over ==")
        print(f"Final Score: {summary['final_score']}")
        print(f"Total Cities: {summary['total_cities']}")
        print(f"Total Buildings: {summary['total_buildings']}")
        print(f"Total Techs: {summary['total_techs']}")
        print(
            "Final Resources: "
            f"food={final_resources['food']} wood={final_resources['wood']} "
            f"ore={final_resources['ore']} science={final_resources['science']}"
        )
