"""右侧信息卡片与玩家操作区。"""

from __future__ import annotations

from typing import Iterable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from game import Game, TurnResult
from models import Action, ActionType, BuildingType, RESOURCE_KEYS, TechType


RESOURCE_CN = {
    "food": "粮食",
    "wood": "木材",
    "ore": "矿石",
    "science": "科技点",
}
TERRAIN_CN = {
    "plains": "平原",
    "forest": "森林",
    "mountain": "山地",
    "river": "河流",
    "wasteland": "荒地",
}
TECH_CN = {
    TechType.AGRICULTURE: "农业",
    TechType.LOGGING: "伐木",
    TechType.MINING: "采矿",
    TechType.EDUCATION: "教育",
}
BUILDING_CN = {
    BuildingType.FARM: "农场",
    BuildingType.LUMBER_MILL: "伐木场",
    BuildingType.MINE: "矿场",
    BuildingType.LIBRARY: "图书馆",
}


class InfoCard(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("infoCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        layout.addWidget(title_label)

        self.body = QVBoxLayout()
        self.body.setSpacing(6)
        layout.addLayout(self.body)


class InfoPanel(QWidget):
    manual_action_submitted = pyqtSignal(object)
    ai_mode_changed = pyqtSignal(bool)
    ui_notice = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("infoPanel")

        self._map_width = 10
        self._map_height = 10

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(14, 14, 14, 14)
        self.content_layout.setSpacing(10)

        self._build_overview_card()
        self._build_resource_card()
        self._build_tech_card()
        self._build_action_card()
        self._build_player_control_card()
        self._build_tile_card()
        self._build_city_card()
        self.content_layout.addStretch(1)

    def _build_overview_card(self) -> None:
        card = InfoCard("文明总览")
        self.overview_values = {
            "turn": self._add_value_row(card.body, "当前回合"),
            "score": self._add_value_row(card.body, "当前得分"),
            "cities": self._add_value_row(card.body, "城市数量"),
            "buildings": self._add_value_row(card.body, "建筑数量"),
            "techs": self._add_value_row(card.body, "科技数量"),
        }
        self.content_layout.addWidget(card)

    def _build_resource_card(self) -> None:
        card = InfoCard("资源面板")
        self.resource_values = {
            key: self._add_value_row(card.body, RESOURCE_CN[key]) for key in RESOURCE_KEYS
        }
        self.content_layout.addWidget(card)

    def _build_tech_card(self) -> None:
        card = InfoCard("科技状态")
        self.tech_unlocked = self._add_paragraph(card.body, "")
        self.tech_remaining = self._add_paragraph(card.body, "")
        self.content_layout.addWidget(card)

    def _build_action_card(self) -> None:
        card = InfoCard("当前动作说明")
        self.action_source = self._add_paragraph(card.body, "来源：-")
        self.action_requested = self._add_paragraph(card.body, "动作：-")
        self.action_result = self._add_paragraph(card.body, "结果：-")
        self.action_reason = self._add_paragraph(card.body, "原因：-")
        self.action_fallback = self._add_paragraph(card.body, "回退：-")
        self.content_layout.addWidget(card)

    def _build_player_control_card(self) -> None:
        card = InfoCard("玩家操作区")

        self.mode_label = self._add_paragraph(card.body, "当前模式：AI托管")
        self.ai_toggle = QCheckBox("开启 AI 托管")
        self.ai_toggle.setChecked(True)
        self.ai_toggle.toggled.connect(self._on_ai_toggled)
        card.body.addWidget(self.ai_toggle)

        self.action_type_combo = QComboBox()
        self.action_type_combo.addItem("建造城市", ActionType.BUILD_CITY)
        self.action_type_combo.addItem("建造建筑", ActionType.BUILD_BUILDING)
        self.action_type_combo.addItem("研究科技", ActionType.RESEARCH)
        self.action_type_combo.addItem("跳过回合", ActionType.SKIP)
        self.action_type_combo.currentIndexChanged.connect(self._sync_param_visibility)
        card.body.addWidget(self._row_wrap("动作类型", self.action_type_combo))

        self.coord_editor = QWidget()
        coord_row = QHBoxLayout(self.coord_editor)
        coord_row.setContentsMargins(0, 0, 0, 0)
        coord_row.setSpacing(6)
        coord_row.addWidget(QLabel("x"))
        self.city_x_spin = QSpinBox()
        self.city_x_spin.setRange(0, 9)
        coord_row.addWidget(self.city_x_spin)
        coord_row.addWidget(QLabel("y"))
        self.city_y_spin = QSpinBox()
        self.city_y_spin.setRange(0, 9)
        coord_row.addWidget(self.city_y_spin)
        card.body.addWidget(self._row_wrap("城市坐标", self.coord_editor))

        self.city_combo = QComboBox()
        self.city_combo.currentIndexChanged.connect(self._on_city_changed)
        card.body.addWidget(self._row_wrap("目标城市", self.city_combo))

        self.building_combo = QComboBox()
        card.body.addWidget(self._row_wrap("建筑类型", self.building_combo))

        self.tech_combo = QComboBox()
        card.body.addWidget(self._row_wrap("科技类型", self.tech_combo))

        self.manual_hint = self._add_paragraph(card.body, "请选择动作并点击“执行当前动作”。")
        self.execute_btn = QPushButton("执行当前动作")
        self.execute_btn.setObjectName("primaryButton")
        self.execute_btn.clicked.connect(self._submit_manual_action)
        card.body.addWidget(self.execute_btn)

        self.content_layout.addWidget(card)

    def _build_tile_card(self) -> None:
        card = InfoCard("地块详情")
        self.tile_details = self._add_paragraph(card.body, "点击地图地块查看详情。")
        self.content_layout.addWidget(card)

    def _build_city_card(self) -> None:
        card = InfoCard("城市详情")
        self.city_details = self._add_paragraph(card.body, "点击城市（H/C）查看详情。")
        self.content_layout.addWidget(card)

    @staticmethod
    def _add_value_row(layout: QVBoxLayout, name: str) -> QLabel:
        row = QHBoxLayout()
        key_label = QLabel(name)
        key_label.setObjectName("valueKey")
        val_label = QLabel("-")
        val_label.setObjectName("valueData")
        val_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(key_label)
        row.addStretch(1)
        row.addWidget(val_label)
        layout.addLayout(row)
        return val_label

    @staticmethod
    def _add_paragraph(layout: QVBoxLayout, text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setObjectName("paragraph")
        layout.addWidget(label)
        return label

    @staticmethod
    def _row_wrap(title: str, widget: QWidget) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        label = QLabel(f"{title}：")
        label.setObjectName("valueKey")
        row.addWidget(label)
        row.addWidget(widget, 1)
        return holder

    def _on_ai_toggled(self, checked: bool) -> None:
        self._update_mode_label(checked)
        self._sync_manual_widgets_enabled(checked)
        self.ai_mode_changed.emit(checked)

    def _sync_manual_widgets_enabled(self, ai_managed: bool) -> None:
        self.action_type_combo.setEnabled(True)
        self.city_x_spin.setEnabled(True)
        self.city_y_spin.setEnabled(True)
        self.city_combo.setEnabled(True)
        self.building_combo.setEnabled(True)
        self.tech_combo.setEnabled(True)
        self.execute_btn.setEnabled(True)
        if ai_managed:
            self.execute_btn.setText("执行当前动作（将自动关闭AI托管）")
        else:
            self.execute_btn.setText("执行当前动作")

    def _update_mode_label(self, ai_managed: bool) -> None:
        self.mode_label.setText(f"当前模式：{'AI托管' if ai_managed else '玩家手动'}")

    def _sync_param_visibility(self) -> None:
        action_type = self.current_action_type()
        self.coord_editor.parentWidget().setVisible(action_type == ActionType.BUILD_CITY)
        show_build = action_type == ActionType.BUILD_BUILDING
        self.city_combo.parentWidget().setVisible(show_build)
        self.building_combo.parentWidget().setVisible(show_build)
        self.tech_combo.parentWidget().setVisible(action_type == ActionType.RESEARCH)

    def _on_city_changed(self) -> None:
        self._populate_building_combo()

    def _submit_manual_action(self) -> None:
        if self.ai_toggle.isChecked():
            self.ai_toggle.setChecked(False)
            self.ui_notice.emit("已自动关闭 AI 托管，切换到玩家手动模式。")

        action, msg = self.current_manual_action()
        if action is None:
            self.manual_hint.setText(f"提示：{msg}")
            self.ui_notice.emit(f"动作未执行：{msg}")
            return
        self.manual_hint.setText("动作已提交，等待执行。")
        self.manual_action_submitted.emit(action)

    def current_action_type(self) -> ActionType:
        data = self.action_type_combo.currentData()
        if isinstance(data, ActionType):
            return data
        return ActionType.SKIP

    def current_manual_action(self) -> tuple[Action | None, str]:
        action_type = self.current_action_type()
        if action_type == ActionType.SKIP:
            return Action.skip(), ""

        if action_type == ActionType.BUILD_CITY:
            return Action.build_city(int(self.city_x_spin.value()), int(self.city_y_spin.value())), ""

        if action_type == ActionType.BUILD_BUILDING:
            if self.city_combo.count() == 0:
                return None, "当前没有可用城市。"
            city_id = self.city_combo.currentData()
            building = self.building_combo.currentData()
            if not isinstance(city_id, int) or not isinstance(building, BuildingType):
                return None, "建筑参数不完整。"
            return Action.build_building(city_id, building), ""

        if action_type == ActionType.RESEARCH:
            if self.tech_combo.count() == 0:
                return None, "当前没有可研究科技。"
            tech = self.tech_combo.currentData()
            if not isinstance(tech, TechType):
                return None, "科技参数无效。"
            return Action.research(tech), ""

        return None, "未知动作类型。"

    def refresh(
        self,
        *,
        game: Game,
        turn_result: TurnResult | None,
        tile_text: str,
        city_text: str,
        action_source: str | None,
        ai_managed: bool,
        selected_pos: tuple[int, int] | None,
        selected_city_id: int | None,
    ) -> None:
        self._refresh_overview(game)
        self._refresh_resources(game)
        self._refresh_tech(game)
        self._refresh_action(turn_result, action_source)
        self._refresh_player_controls(game, ai_managed, selected_pos, selected_city_id)
        self.tile_details.setText(tile_text)
        self.city_details.setText(city_text)

    def _refresh_overview(self, game: Game) -> None:
        summary = game.get_summary()
        self.overview_values["turn"].setText(str(game.state.turn))
        self.overview_values["score"].setText(str(summary["final_score"]))
        self.overview_values["cities"].setText(str(summary["total_cities"]))
        self.overview_values["buildings"].setText(str(summary["total_buildings"]))
        self.overview_values["techs"].setText(str(summary["total_techs"]))

    def _refresh_resources(self, game: Game) -> None:
        for key in RESOURCE_KEYS:
            self.resource_values[key].setText(str(game.state.resources.get(key, 0)))

    def _refresh_tech(self, game: Game) -> None:
        unlocked = sorted(TECH_CN[t] for t in game.state.tech_tree.unlocked)
        remaining = sorted(TECH_CN[t] for t in game.state.tech_tree.remaining())
        self.tech_unlocked.setText("已解锁： " + (", ".join(unlocked) if unlocked else "无"))
        self.tech_remaining.setText("未解锁： " + (", ".join(remaining) if remaining else "无"))

    def _refresh_action(self, turn_result: TurnResult | None, action_source: str | None) -> None:
        if turn_result is None:
            self.action_source.setText("来源：-")
            self.action_requested.setText("动作：-")
            self.action_result.setText("结果：等待首回合执行")
            self.action_reason.setText("原因：-")
            self.action_fallback.setText("回退：-")
            return

        requested = self._format_action_cn(turn_result.requested_action)
        executed = self._format_action_cn(turn_result.executed_action)
        source = action_source or "未知"
        self.action_source.setText(f"来源：{source}")
        self.action_requested.setText(f"动作：{requested}")

        if turn_result.action_valid:
            self.action_result.setText("结果：成功")
            self.action_fallback.setText("回退：无")
        else:
            reason = self._translate_reason(turn_result.message.removeprefix("Failed: ").strip())
            self.action_result.setText(f"结果：失败（{reason}）")
            self.action_fallback.setText(f"回退：{executed}")

        reason_text = turn_result.decision_reason or turn_result.agent_error or "-"
        self.action_reason.setText(f"原因：{self._translate_reason(reason_text)}")

    def _refresh_player_controls(
        self,
        game: Game,
        ai_managed: bool,
        selected_pos: tuple[int, int] | None,
        selected_city_id: int | None,
    ) -> None:
        if self.ai_toggle.isChecked() != ai_managed:
            self.ai_toggle.blockSignals(True)
            self.ai_toggle.setChecked(ai_managed)
            self.ai_toggle.blockSignals(False)
        self._update_mode_label(ai_managed)
        self._sync_manual_widgets_enabled(ai_managed)

        self._map_width = int(game.config.width)
        self._map_height = int(game.config.height)
        self.city_x_spin.setMaximum(max(0, self._map_width - 1))
        self.city_y_spin.setMaximum(max(0, self._map_height - 1))
        if selected_pos is not None:
            self.city_x_spin.setValue(int(selected_pos[0]))
            self.city_y_spin.setValue(int(selected_pos[1]))

        self.city_combo.blockSignals(True)
        self.city_combo.clear()
        for city in sorted(game.state.cities, key=lambda c: c.city_id):
            self.city_combo.addItem(f"城市 {city.city_id} ({city.center_x}, {city.center_y})", city.city_id)
        if selected_city_id is not None:
            idx = self.city_combo.findData(selected_city_id)
            if idx >= 0:
                self.city_combo.setCurrentIndex(idx)
        self.city_combo.blockSignals(False)

        self._populate_building_combo()

        self.tech_combo.blockSignals(True)
        self.tech_combo.clear()
        for tech in game.config.tech_costs:
            self.tech_combo.addItem(TECH_CN.get(tech, tech.name.lower()), tech)
        self.tech_combo.blockSignals(False)

        self._sync_param_visibility()

    def _populate_building_combo(self) -> None:
        self.building_combo.clear()
        city_id = self.city_combo.currentData()
        if not isinstance(city_id, int):
            return
        for building in BuildingType:
            self.building_combo.addItem(BUILDING_CN.get(building, building.name.lower()), building)

    @staticmethod
    def _format_action_cn(action: Action) -> str:
        if action.action_type == ActionType.RESEARCH and action.tech is not None:
            return f"研究科技：{TECH_CN.get(action.tech, action.tech.name.lower())}"
        if action.action_type == ActionType.BUILD_CITY:
            return f"建造城市 ({action.x}, {action.y})"
        if action.action_type == ActionType.BUILD_BUILDING and action.building is not None:
            building_name = BUILDING_CN.get(action.building, action.building.name.lower())
            return f"建造建筑：{building_name}（城市 {action.city_id}）"
        return "跳过回合"

    @staticmethod
    def _translate_reason(text: str) -> str:
        if not text or text == "-":
            return "-"
        out = text
        replacements = {
            "No high-value action found; choose skip.": "未发现更优动作，选择跳过。",
            "Invalid agent output; forced skip.": "AI输出非法，已强制跳过。",
            "Agent exception; forced skip.": "AI异常，已强制跳过。",
            "not enough resources for city cost": "资源不足，无法建城",
            "city location out of bounds": "城市坐标越界",
            "tile not buildable": "该地形不可建城",
            "too close to existing city": "与已有城市距离过近",
            "required tech not unlocked": "前置科技未解锁",
            "not enough resources": "资源不足",
            "not enough science": "科技点不足",
            "tech already unlocked": "科技已研究",
            "building already exists": "该建筑已在此城市建造过",
        }
        for en, zh in replacements.items():
            out = out.replace(en, zh)
        out = out.replace("food", "粮食").replace("wood", "木材").replace("ore", "矿石")
        out = out.replace("science", "科技点")
        return out

    @staticmethod
    def format_list(items: Iterable[str]) -> str:
        values = list(items)
        return ", ".join(values) if values else "无"
