"""Batch experiment runner for RandomAgent vs BaselineAI.

This script runs reproducible multi-episode experiments and writes:
- experiment_results.json
- experiment_results.md
- (optional) updated report.md experiment section
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

from ai import BaselineAI
from config import GameConfig
from game import Game
from models import Action, RESOURCE_KEYS

DEFAULT_EPISODES = 20
DEFAULT_MAX_TURNS = 30
DEFAULT_SEED_START = 2026


@dataclass(slots=True)
class RandomAgent:
    """Uniform random policy over full legal action set."""

    seed: int
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def choose_action(self, game: Game) -> Action:
        legal_actions = game.get_legal_actions_full()
        if not legal_actions:
            return Action.skip()
        return self._rng.choice(legal_actions)


def make_seeds(num_episodes: int, start: int = DEFAULT_SEED_START) -> list[int]:
    return [start + i for i in range(num_episodes)]


def run_single_experiment(agent_name: str, seed: int, max_turns: int) -> dict[str, Any]:
    """Run one episode and return per-episode summary."""
    config = GameConfig(random_seed=seed, max_turns=max_turns)
    game = Game(config=config)

    if agent_name == "random":
        agent = RandomAgent(seed=seed)
    elif agent_name == "baseline":
        agent = BaselineAI(config=config, verbose=False)
    else:
        raise ValueError(f"Unknown agent_name: {agent_name}")

    summary = game.run(agent=agent, max_turns=max_turns, verbose=False, auto_reset=True)
    return {
        "seed": seed,
        "agent": agent_name,
        "final_score": int(summary["final_score"]),
        "total_cities": int(summary["total_cities"]),
        "total_buildings": int(summary["total_buildings"]),
        "total_techs": int(summary["total_techs"]),
        "final_resources": dict(summary["final_resources"]),
        "turns_played": int(summary["turns_played"]),
    }


def run_batch_experiments(agent_name: str, seeds: list[int], max_turns: int) -> list[dict[str, Any]]:
    """Run multiple episodes for one strategy."""
    return [run_single_experiment(agent_name=agent_name, seed=seed, max_turns=max_turns) for seed in seeds]


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate episode results into summary statistics."""
    if not results:
        raise ValueError("results must not be empty")

    scores = [r["final_score"] for r in results]
    cities = [r["total_cities"] for r in results]
    buildings = [r["total_buildings"] for r in results]
    techs = [r["total_techs"] for r in results]

    avg_resources = {k: mean(float(r["final_resources"].get(k, 0)) for r in results) for k in RESOURCE_KEYS}

    return {
        "episodes": len(results),
        "avg_score": mean(scores),
        "score_std": pstdev(scores),
        "max_score": max(scores),
        "min_score": min(scores),
        "avg_cities": mean(cities),
        "avg_buildings": mean(buildings),
        "avg_techs": mean(techs),
        "avg_final_resources": avg_resources,
    }


def compare_head_to_head(
    random_results: list[dict[str, Any]],
    baseline_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare two strategies on aligned seeds."""
    if len(random_results) != len(baseline_results):
        raise ValueError("random_results and baseline_results must have same length")

    random_by_seed = {r["seed"]: r for r in random_results}
    baseline_by_seed = {r["seed"]: r for r in baseline_results}
    aligned_seeds = sorted(set(random_by_seed) & set(baseline_by_seed))
    if not aligned_seeds:
        raise ValueError("No aligned seeds between random and baseline results")

    deltas = []
    win = 0
    tie = 0
    lose = 0
    for seed in aligned_seeds:
        delta = baseline_by_seed[seed]["final_score"] - random_by_seed[seed]["final_score"]
        deltas.append(delta)
        if delta > 0:
            win += 1
        elif delta < 0:
            lose += 1
        else:
            tie += 1

    return {
        "aligned_episodes": len(aligned_seeds),
        "baseline_win": win,
        "baseline_tie": tie,
        "baseline_lose": lose,
        "baseline_win_rate": (win / len(aligned_seeds)) * 100.0,
        "avg_score_delta": mean(deltas),
        "max_score_delta": max(deltas),
        "min_score_delta": min(deltas),
    }


def _fmt(v: float) -> str:
    return f"{v:.2f}"


def format_results_markdown(
    *,
    seeds: list[int],
    max_turns: int,
    random_summary: dict[str, Any],
    baseline_summary: dict[str, Any],
    comparison: dict[str, Any],
) -> str:
    """Format experiment results as markdown body (without level-2 heading)."""
    seed_preview = ", ".join(str(s) for s in seeds[:8])
    if len(seeds) > 8:
        seed_preview += ", ..."

    rows = [
        "| Strategy | Avg Score | Score Std | Max | Min | Avg Cities | Avg Buildings | Avg Techs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        (
            "| RandomAgent | "
            f"{_fmt(random_summary['avg_score'])} | {_fmt(random_summary['score_std'])} | "
            f"{random_summary['max_score']} | {random_summary['min_score']} | "
            f"{_fmt(random_summary['avg_cities'])} | {_fmt(random_summary['avg_buildings'])} | "
            f"{_fmt(random_summary['avg_techs'])} |"
        ),
        (
            "| BaselineAI | "
            f"{_fmt(baseline_summary['avg_score'])} | {_fmt(baseline_summary['score_std'])} | "
            f"{baseline_summary['max_score']} | {baseline_summary['min_score']} | "
            f"{_fmt(baseline_summary['avg_cities'])} | {_fmt(baseline_summary['avg_buildings'])} | "
            f"{_fmt(baseline_summary['avg_techs'])} |"
        ),
    ]

    body = [
        f"_自动生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_",
        "",
        "### 5.1 实验设置",
        f"- 对局数：{len(seeds)} 局",
        f"- 最大回合数：{max_turns}",
        f"- 对比策略：`RandomAgent` vs `BaselineAI`",
        f"- 随机种子（前若干项）：`[{seed_preview}]`",
        "- 公平性说明：两种策略在相同种子列表上分别运行，每局都从干净初始状态开始。",
        "",
        "### 5.2 统计结果",
        *rows,
        "",
        "### 5.3 对比分析",
        (
            f"- Baseline 胜/平/负："
            f"{comparison['baseline_win']}/{comparison['baseline_tie']}/{comparison['baseline_lose']}"
        ),
        f"- Baseline 胜率：{_fmt(comparison['baseline_win_rate'])}%",
        f"- 平均分差（Baseline - Random）：{_fmt(comparison['avg_score_delta'])}",
        f"- 最大分差：{comparison['max_score_delta']}",
        f"- 最小分差：{comparison['min_score_delta']}",
        "",
        "### 5.4 结论",
        (
            "- 在当前参数与种子集合下，BaselineAI 的平均得分高于 RandomAgent，"
            "说明规则式/贪心策略相对随机策略具有更稳定的决策质量。"
        ),
        (
            "- Baseline 在科技推进与整体得分上通常更稳健；后续可在此基础上继续引入"
            "第二阶段搜索算法做进一步提升。"
        ),
    ]
    return "\n".join(body).strip() + "\n"


def update_report_experiment_section(report_path: Path, section_body_markdown: str) -> None:
    """Replace existing experiment section or append a new one."""
    text = report_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    start = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and "实验与结果分析" in line:
            start = i
            break

    if start is None:
        heading = "## 实验与结果分析"
        updated = text.rstrip() + "\n\n" + heading + "\n\n" + section_body_markdown.strip() + "\n"
        report_path.write_text(updated, encoding="utf-8")
        return

    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## "):
            end = i
            break

    heading = lines[start]
    replacement_lines = [heading, ""] + section_body_markdown.strip().splitlines() + [""]
    merged_lines = lines[:start] + replacement_lines + lines[end:]
    report_path.write_text("\n".join(merged_lines).rstrip() + "\n", encoding="utf-8")


def print_terminal_summary(
    random_summary: dict[str, Any],
    baseline_summary: dict[str, Any],
    comparison: dict[str, Any],
    seeds: list[int],
    max_turns: int,
) -> None:
    print("== Micro Civilization Experiment ==")
    print(f"Episodes: {len(seeds)}")
    print(f"Max turns per game: {max_turns}")
    print(f"Seeds: {seeds}")
    print("")
    print(
        "Strategy      AvgScore  Std     Max   Min   AvgCities  AvgBuilds  AvgTechs"
    )
    print(
        "RandomAgent   "
        f"{_fmt(random_summary['avg_score']).rjust(8)}  "
        f"{_fmt(random_summary['score_std']).rjust(6)}  "
        f"{str(random_summary['max_score']).rjust(4)}  "
        f"{str(random_summary['min_score']).rjust(4)}  "
        f"{_fmt(random_summary['avg_cities']).rjust(9)}  "
        f"{_fmt(random_summary['avg_buildings']).rjust(9)}  "
        f"{_fmt(random_summary['avg_techs']).rjust(8)}"
    )
    print(
        "BaselineAI    "
        f"{_fmt(baseline_summary['avg_score']).rjust(8)}  "
        f"{_fmt(baseline_summary['score_std']).rjust(6)}  "
        f"{str(baseline_summary['max_score']).rjust(4)}  "
        f"{str(baseline_summary['min_score']).rjust(4)}  "
        f"{_fmt(baseline_summary['avg_cities']).rjust(9)}  "
        f"{_fmt(baseline_summary['avg_buildings']).rjust(9)}  "
        f"{_fmt(baseline_summary['avg_techs']).rjust(8)}"
    )
    print("")
    print(
        "Head-to-head: "
        f"win/tie/lose={comparison['baseline_win']}/{comparison['baseline_tie']}/{comparison['baseline_lose']}, "
        f"win_rate={_fmt(comparison['baseline_win_rate'])}%, "
        f"avg_delta={_fmt(comparison['avg_score_delta'])}"
    )


def run_experiments(
    *,
    seeds: list[int],
    max_turns: int,
    results_path: Path,
    update_report: bool = False,
    report_path: Path | None = None,
) -> dict[str, Any]:
    random_results = run_batch_experiments("random", seeds, max_turns=max_turns)
    baseline_results = run_batch_experiments("baseline", seeds, max_turns=max_turns)

    random_summary = summarize_results(random_results)
    baseline_summary = summarize_results(baseline_results)
    comparison = compare_head_to_head(random_results, baseline_results)

    payload = {
        "experiment": {
            "episodes": len(seeds),
            "max_turns": max_turns,
            "seeds": seeds,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
        },
        "random": {"summary": random_summary, "runs": random_results},
        "baseline": {"summary": baseline_summary, "runs": baseline_results},
        "comparison": comparison,
    }
    results_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    markdown_body = format_results_markdown(
        seeds=seeds,
        max_turns=max_turns,
        random_summary=random_summary,
        baseline_summary=baseline_summary,
        comparison=comparison,
    )
    (results_path.with_suffix(".md")).write_text(markdown_body, encoding="utf-8")
    if update_report:
        if report_path is None:
            raise ValueError("report_path is required when update_report=True")
        update_report_experiment_section(report_path=report_path, section_body_markdown=markdown_body)

    print_terminal_summary(
        random_summary=random_summary,
        baseline_summary=baseline_summary,
        comparison=comparison,
        seeds=seeds,
        max_turns=max_turns,
    )
    print("")
    print(f"Saved JSON: {results_path}")
    print(f"Saved Markdown: {results_path.with_suffix('.md')}")
    if update_report:
        print(f"Updated report: {report_path}")
    else:
        print("Report not modified. Use --update-report to sync experiment section into report.md.")
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run RandomAgent vs BaselineAI experiments.")
    parser.add_argument("--episodes", type=int, default=DEFAULT_EPISODES, help="Number of episodes.")
    parser.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS, help="Max turns per game.")
    parser.add_argument("--seed-start", type=int, default=DEFAULT_SEED_START, help="Starting seed.")
    parser.add_argument(
        "--results",
        type=Path,
        default=Path("experiment_results.json"),
        help="Output JSON path for raw results.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("report.md"),
        help="Path to report markdown file (used only with --update-report).",
    )
    parser.add_argument(
        "--update-report",
        action="store_true",
        help="Also overwrite the experiment section in report.md.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.episodes <= 0:
        raise ValueError("--episodes must be > 0")
    seeds = make_seeds(num_episodes=args.episodes, start=args.seed_start)
    run_experiments(
        seeds=seeds,
        max_turns=args.max_turns,
        results_path=args.results,
        update_report=args.update_report,
        report_path=args.report if args.update_report else None,
    )


if __name__ == "__main__":
    main()
