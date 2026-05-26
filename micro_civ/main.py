"""CLI entry for the Micro Civilization skeleton project."""

from __future__ import annotations

from ai import BaselineAI
from config import GameConfig
from game import Game


def run_demo(turns: int | None = None) -> None:
    """Run one full game with CLI logs."""
    config = GameConfig()
    game = Game(config=config)
    agent = BaselineAI(config=config)

    game.run(agent=agent, max_turns=turns, verbose=True)


if __name__ == "__main__":
    run_demo()
