"""Minimal smoke tests for Step-6 readiness."""

from __future__ import annotations

import unittest

from config import GameConfig
from game import Game
from models import Action, RESOURCE_KEYS


class _CrashAgent:
    def choose_action(self, game: Game) -> Action:
        raise RuntimeError("agent crash")


class SmokeTests(unittest.TestCase):
    def test_invalid_action_fallback_to_skip(self) -> None:
        game = Game(GameConfig(max_turns=3))
        result = game.step(Action.build_city(-1, -1), verbose=False)
        self.assertFalse(result.action_valid)
        self.assertEqual(result.executed_action.action_type.value, "skip")
        self.assertIn("Failed:", result.message)

    def test_single_turn_settlement_only_once(self) -> None:
        game = Game(GameConfig(max_turns=3))
        before = dict(game.state.resources)
        city = game.state.cities[0]
        expected_delta = game.map.city_base_yield(city)

        game.step(Action.skip(), verbose=False)
        after = dict(game.state.resources)

        for key in RESOURCE_KEYS:
            self.assertEqual(after[key] - before[key], expected_delta.get(key, 0))

    def test_simulate_one_step_is_pure(self) -> None:
        game = Game(GameConfig(max_turns=3))
        before_turn = game.state.turn
        before_resources = dict(game.state.resources)
        before_city_count = game.state.city_count

        _ = game.simulate_one_step(Action.skip())

        self.assertEqual(game.state.turn, before_turn)
        self.assertEqual(game.state.resources, before_resources)
        self.assertEqual(game.state.city_count, before_city_count)

    def test_reset_clears_runtime_state(self) -> None:
        game = Game(GameConfig(max_turns=3))
        game.step(Action.skip(), verbose=False)
        game.step(Action.skip(), verbose=False)

        game.reset(seed=game.config.random_seed)
        self.assertEqual(game.state.turn, 0)
        self.assertEqual(len(game.state.history), 0)
        self.assertEqual(game.state.resources, game.config.initial_resources)
        self.assertEqual(game.state.city_count, 1)

    def test_reset_seed_zero_is_honored(self) -> None:
        game = Game(GameConfig(max_turns=3, random_seed=99))
        game.reset(seed=0)
        map_a = game.render_map()
        game.reset(seed=0)
        map_b = game.render_map()
        self.assertEqual(map_a, map_b)

    def test_run_auto_reset_makes_runs_independent(self) -> None:
        game = Game(GameConfig(max_turns=2))
        first = game.run(agent=None, verbose=False, auto_reset=True)
        second = game.run(agent=None, verbose=False, auto_reset=True)
        self.assertEqual(first, second)
        self.assertEqual(game.state.turn, 2)

    def test_agent_exception_strict_mode(self) -> None:
        game = Game(GameConfig(max_turns=1, strict_agent_errors=True))
        with self.assertRaises(RuntimeError):
            game.run(agent=_CrashAgent(), verbose=False, auto_reset=True)


if __name__ == "__main__":
    unittest.main()
