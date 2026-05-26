"""主窗口：支持玩家手动与 AI 托管双模式。"""

from __future__ import annotations

from typing import Iterable

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ai import BaselineAI
from config import GameConfig
from game import Game, TurnResult
from gui.control_bar import ControlBar
from gui.info_panel import BUILDING_CN, InfoPanel, RESOURCE_CN, TECH_CN, TERRAIN_CN
from gui.log_panel import LogPanel
from gui.map_view import MapView
from models import Action, ActionType, City, RESOURCE_KEYS


class MainWindow(QMainWindow):
    """在不重写核心规则的前提下提供可交互 GUI。"""

    def __init__(self, *, show_start_dialog: bool = True) -> None:
        super().__init__()
        self.setObjectName("mainWindow")
        self.setWindowTitle("微型文明可视化演示版")
        self.resize(1480, 920)

        self.config = GameConfig()
        self.game = Game(config=self.config)
        self.agent = BaselineAI(config=self.config, verbose=False)

        self.ai_managed_default = True
        self.ai_managed = self.ai_managed_default

        self.turn_result: TurnResult | None = None
        self.last_action_source: str | None = None
        self.selected_pos: tuple[int, int] | None = None
        self.selected_city_id: int | None = None
        self.control_positions: set[tuple[int, int]] = set()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_auto_tick)

        self.map_view = MapView(width=self.config.width, height=self.config.height)
        self.info_panel = InfoPanel()
        self.log_panel = LogPanel(max_entries=140)
        self.control_bar = ControlBar()
        self.control_bar.set_running(False)

        self._build_layout()
        self._connect_signals()
        if show_start_dialog:
            self.ai_managed_default = self._show_start_mode_dialog()
        self.ai_managed = self.ai_managed_default
        self.log_panel.add_entry("界面已就绪。可手动操作或开启 AI 托管。")
        self.log_panel.add_entry(f"当前模式：{'AI托管' if self.ai_managed else '玩家手动'}")
        self._refresh_all()

    def _build_layout(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.map_view)
        splitter.addWidget(self.info_panel)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)

        root.addWidget(self.log_panel, 0)
        root.addWidget(self.control_bar, 0)

    def _connect_signals(self) -> None:
        self.map_view.tile_clicked.connect(self._on_tile_clicked)
        self.control_bar.step_clicked.connect(self.step_once)
        self.control_bar.auto_clicked.connect(self._start_auto)
        self.control_bar.pause_clicked.connect(self._pause_auto)
        self.control_bar.reset_clicked.connect(self._reset_game)
        self.control_bar.speed_ms_changed.connect(self._on_speed_changed)
        self.info_panel.ai_mode_changed.connect(self._on_ai_mode_changed)
        self.info_panel.manual_action_submitted.connect(self._on_manual_action_submitted)
        self.info_panel.ui_notice.connect(self.log_panel.add_entry)

    def _reset_game(self) -> None:
        self._pause_auto()
        self.game.reset(seed=self.config.random_seed)
        self.agent = BaselineAI(config=self.config, verbose=False)
        self.turn_result = None
        self.last_action_source = None
        self.selected_pos = None
        self.selected_city_id = None
        self.control_positions.clear()
        self.ai_managed_default = self._show_start_mode_dialog()
        self.ai_managed = self.ai_managed_default

        self.log_panel.clear_logs()
        self.log_panel.add_entry(
            f"游戏已重置。默认模式：{'AI托管' if self.ai_managed else '玩家手动'}。"
        )
        self._refresh_all()

    def _show_start_mode_dialog(self) -> bool:
        dialog = QDialog(self)
        dialog.setWindowTitle("选择开局模式")
        dialog.setModal(True)
        dialog.resize(380, 140)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        tip = QLabel("请选择本局起始模式：")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        btn_row = QHBoxLayout()
        manual_btn = QPushButton("玩家手动模式开始")
        ai_btn = QPushButton("AI托管模式开始")
        manual_btn.setObjectName("secondaryButton")
        ai_btn.setObjectName("primaryButton")
        btn_row.addWidget(manual_btn)
        btn_row.addWidget(ai_btn)
        layout.addLayout(btn_row)

        chosen = {"ai": True}

        def choose_manual() -> None:
            chosen["ai"] = False
            dialog.accept()

        def choose_ai() -> None:
            chosen["ai"] = True
            dialog.accept()

        manual_btn.clicked.connect(choose_manual)
        ai_btn.clicked.connect(choose_ai)

        dialog.exec()
        return bool(chosen["ai"])

    def _on_ai_mode_changed(self, checked: bool) -> None:
        self.ai_managed = checked
        if not checked and self.timer.isActive():
            self._pause_auto()
        self.log_panel.add_entry(f"模式切换：{'AI托管' if checked else '玩家手动'}")
        self._refresh_all()

    def _start_auto(self) -> None:
        if self.game.is_game_over():
            self.log_panel.add_entry("游戏已结束，请先点击“重置”。")
            return
        if not self.ai_managed:
            self.log_panel.add_entry("当前为玩家手动模式，自动运行仅支持 AI 托管。")
            return
        self.timer.start(self.control_bar.current_interval_ms())
        self.control_bar.set_running(True)
        self.log_panel.add_entry("已开启自动运行（AI托管）。")

    def _pause_auto(self) -> None:
        self.timer.stop()
        self.control_bar.set_running(False)

    def _on_speed_changed(self, interval_ms: int) -> None:
        if self.timer.isActive():
            self.timer.start(interval_ms)
            self.log_panel.add_entry(f"自动运行速度已调整为 {interval_ms} ms/回合。")

    def _on_auto_tick(self) -> None:
        if self.game.is_game_over():
            self._pause_auto()
            return
        self.step_once()

    def step_once(self) -> None:
        if self.game.is_game_over():
            self._pause_auto()
            self.log_panel.add_entry("游戏已结束，请点击“重置”开始新一局。")
            return

        if self.ai_managed:
            action, agent_error, decision_reason = self._choose_agent_action()
            result = self.game.step(
                action,
                verbose=False,
                agent_error=agent_error,
                decision_reason=decision_reason,
            )
            self._post_turn(result, source="AI托管")
            return

        action, msg = self.info_panel.current_manual_action()
        if action is None:
            self.log_panel.add_entry(f"玩家动作未执行：{msg}")
            return
        result = self.game.step(
            action,
            verbose=False,
            agent_error=None,
            decision_reason="玩家手动选择动作",
        )
        self._post_turn(result, source="玩家")

    def _on_manual_action_submitted(self, action: object) -> None:
        if not isinstance(action, Action):
            self.log_panel.add_entry("动作提交失败：参数非法。")
            return
        if self.ai_managed:
            self.log_panel.add_entry("当前为 AI 托管模式，请先关闭“AI托管”再手动执行。")
            return
        if self.game.is_game_over():
            self.log_panel.add_entry("游戏已结束，请点击“重置”。")
            return
        result = self.game.step(
            action,
            verbose=False,
            agent_error=None,
            decision_reason="玩家手动提交动作",
        )
        self._post_turn(result, source="玩家")

    def _choose_agent_action(self) -> tuple[Action, str | None, str | None]:
        try:
            self.agent.set_verbose(False)
            action = self.agent.choose_action(self.game)
            if not isinstance(action, Action):
                return (
                    Action.skip(),
                    "AI 返回非法动作对象",
                    "AI输出非法，已强制跳过",
                )
            return action, None, self.agent.last_decision_reason
        except Exception as exc:
            error_message = f"AI 异常: {exc!r}"
            if self.config.strict_agent_errors:
                raise RuntimeError(error_message) from exc
            return Action.skip(), error_message, "AI异常，已强制跳过"

    def _post_turn(self, result: TurnResult, source: str) -> None:
        self.turn_result = result
        self.last_action_source = source
        self._append_turn_log(result, source=source)
        self._refresh_all()

        if self.game.is_game_over():
            self._pause_auto()
            summary = self.game.get_summary()
            self.log_panel.add_entry(
                "游戏结束 | "
                f"最终得分={summary['final_score']} | "
                f"城市={summary['total_cities']} | "
                f"建筑={summary['total_buildings']} | "
                f"科技={summary['total_techs']}"
            )

    def _append_turn_log(self, result: TurnResult, *, source: str) -> None:
        requested = self._format_action_cn(result.requested_action)
        status = "成功" if result.action_valid else "失败"

        parts = [f"第 {result.turn:02d} 回合", source, requested, status]

        reason = result.decision_reason or result.agent_error
        if reason:
            parts.append(f"原因：{self._translate_reason(reason)}")
        if not result.action_valid:
            fail_reason = self._translate_reason(result.message.removeprefix("Failed: ").strip())
            parts.append(f"失败原因：{fail_reason}")
            fallback = self._format_action_cn(result.executed_action)
            parts.append(f"已回退为：{fallback}")
        self.log_panel.add_entry(" | ".join(parts))

    def _on_tile_clicked(self, x: int, y: int) -> None:
        self.selected_pos = (x, y)
        city = self._city_at(x, y)
        if city is not None:
            self.selected_city_id = city.city_id
            self.control_positions = {
                (tile.x, tile.y) for tile in self.game.map.get_city_control_area((x, y))
            }
        else:
            self.selected_city_id = None
            self.control_positions = set()
        self._refresh_all()

    def _refresh_all(self) -> None:
        self.map_view.refresh(
            game=self.game,
            selected_pos=self.selected_pos,
            control_positions=self.control_positions,
        )
        self.info_panel.refresh(
            game=self.game,
            turn_result=self.turn_result,
            tile_text=self._build_tile_detail_text(),
            city_text=self._build_city_detail_text(),
            action_source=self.last_action_source,
            ai_managed=self.ai_managed,
            selected_pos=self.selected_pos,
            selected_city_id=self.selected_city_id,
        )

    def _build_tile_detail_text(self) -> str:
        if self.selected_pos is None:
            return "点击地图地块查看详情。"

        x, y = self.selected_pos
        tile = self.game.map.get_tile(x, y)
        tile_name = TERRAIN_CN.get(tile.tile_type.name.lower(), tile.tile_type.name.lower())
        base_yield = self._format_yield_cn(tile.base_yield.items())
        potential = self.game.map.estimate_resource_potential((x, y))
        city = self._city_at(x, y)
        occupied = city is not None
        can_found = (not occupied) and self.game.map.is_valid_city_location(
            x, y, self.game.state.cities
        )

        lines = [
            f"坐标：({x}, {y})",
            f"地形：{tile_name}",
            f"基础产出：{base_yield}",
            f"可建城：{'是' if can_found else '否'}",
            f"资源潜力（控制范围）：{potential}",
        ]
        if occupied:
            marker = "首都（H）" if city.city_id == 1 else "城市（C）"
            lines.append(f"占用：{marker}，城市ID={city.city_id}")
        return "\n".join(lines)

    def _build_city_detail_text(self) -> str:
        if self.selected_city_id is None:
            return "点击城市（H/C）查看详情。"

        city = next((c for c in self.game.state.cities if c.city_id == self.selected_city_id), None)
        if city is None:
            return "所选城市已不存在。"

        buildings = sorted(BUILDING_CN.get(b, b.name.lower()) for b in city.buildings)
        base = self.game.map.city_base_yield(city)
        bonus: dict[str, int] = {key: 0 for key in RESOURCE_KEYS}
        for building in city.buildings:
            by = self.config.building_yields.get(building, {})
            for key in RESOURCE_KEYS:
                bonus[key] += int(by.get(key, 0))
        total = {key: int(base.get(key, 0)) + bonus[key] for key in RESOURCE_KEYS}

        lines = [
            f"城市ID：{city.city_id}",
            f"城市名：{city.name}",
            f"中心坐标：({city.center_x}, {city.center_y})",
            f"已建建筑：{', '.join(buildings) if buildings else '无'}",
            f"控制范围地块数：{len(self.game.map.get_city_control_area(city.position))}",
            f"基础产出：{self._format_yield_cn(base.items())}",
            f"建筑加成：{self._format_yield_cn(bonus.items())}",
            f"总产出：{self._format_yield_cn(total.items())}",
        ]
        return "\n".join(lines)

    def _city_at(self, x: int, y: int) -> City | None:
        return next(
            (city for city in self.game.state.cities if city.center_x == x and city.center_y == y),
            None,
        )

    @staticmethod
    def _format_action_cn(action: Action) -> str:
        if action.action_type == ActionType.RESEARCH and action.tech is not None:
            return f"研究科技：{TECH_CN.get(action.tech, action.tech.name.lower())}"
        if action.action_type == ActionType.BUILD_CITY:
            return f"建造城市 ({action.x}, {action.y})"
        if action.action_type == ActionType.BUILD_BUILDING and action.building is not None:
            name = BUILDING_CN.get(action.building, action.building.name.lower())
            return f"建造建筑：{name}（城市 {action.city_id}）"
        return "跳过回合"

    @staticmethod
    def _format_yield_cn(items: Iterable[tuple[str, int]]) -> str:
        mapped = [f"{RESOURCE_CN.get(k, k)}={v}" for k, v in items if int(v) != 0]
        return "，".join(mapped) if mapped else "无"

    @staticmethod
    def _translate_reason(text: str) -> str:
        if not text:
            return "-"
        out = text
        replacements = {
            "No high-value action found; choose skip.": "未发现更优动作，选择跳过。",
            "玩家手动选择动作": "玩家手动选择动作",
            "玩家手动提交动作": "玩家手动提交动作",
            "AI输出非法，已强制跳过": "AI输出非法，已强制跳过",
            "AI异常，已强制跳过": "AI异常，已强制跳过",
            "not enough resources for city cost": "资源不足，无法建城",
            "city location out of bounds": "建城坐标越界",
            "tile not buildable": "目标地形不可建城",
            "too close to existing city": "与现有城市距离不足 3 格",
            "required tech not unlocked": "前置科技未解锁",
            "not enough resources": "资源不足",
            "not enough science": "科技点不足",
            "tech already unlocked": "科技已研究",
            "building already exists": "该建筑已在该城市建造",
            "Agent returned non-Action result; fallback to skip.": "AI返回非法动作，已回退跳过",
        }
        for en, zh in replacements.items():
            out = out.replace(en, zh)
        out = out.replace("food", "粮食").replace("wood", "木材").replace("ore", "矿石")
        out = out.replace("science", "科技点")
        return out

