"""Map grid widget for GUI."""

from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from game import Game
from gui import theme


@dataclass(slots=True)
class CellRenderState:
    marker: str
    selected: bool
    in_control: bool


class MapTileCell(QFrame):
    clicked = pyqtSignal(int, int)

    def __init__(self, x: int, y: int, size: int = 52) -> None:
        super().__init__()
        self.x = x
        self.y = y
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.marker_label = QLabel("")
        self.marker_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.marker_label.setFixedSize(26, 26)
        layout.addWidget(self.marker_label)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.x, self.y)
        super().mousePressEvent(event)

    def apply_render_state(self, game: Game, state: CellRenderState) -> None:
        tile = game.map.get_tile(self.x, self.y)
        bg = theme.tile_background(
            tile.tile_type,
            selected=state.selected,
            in_control=state.in_control,
        )
        border = theme.tile_border(
            selected=state.selected,
            in_control=state.in_control,
            has_city=bool(state.marker),
        )
        self.setStyleSheet(
            f"background-color: {bg}; border: {border}; border-radius: 8px;"
        )

        self.marker_label.setText(state.marker)
        if state.marker == "H":
            self.marker_label.setStyleSheet(
                "background-color: #1D4E8A; color: white; border-radius: 13px; "
                "font-size: 12px; font-weight: 700; border: 1px solid #FFFFFF;"
            )
        elif state.marker == "C":
            self.marker_label.setStyleSheet(
                "background-color: #2E6CB6; color: white; border-radius: 13px; "
                "font-size: 12px; font-weight: 700; border: 1px solid #FFFFFF;"
            )
        else:
            self.marker_label.setStyleSheet("background: transparent; border: none;")


class MapView(QWidget):
    tile_clicked = pyqtSignal(int, int)

    def __init__(self, width: int, height: int) -> None:
        super().__init__()
        self.width = width
        self.height = height
        self.cells: dict[tuple[int, int], MapTileCell] = {}

        self.setObjectName("mapPanel")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        title = QLabel("地图区域")
        title.setObjectName("panelTitle")
        root.addWidget(title)

        grid_wrap = QFrame()
        grid_wrap.setObjectName("mapGridWrap")
        grid_layout = QGridLayout(grid_wrap)
        grid_layout.setContentsMargins(8, 8, 8, 8)
        grid_layout.setHorizontalSpacing(4)
        grid_layout.setVerticalSpacing(4)

        for y in range(self.height):
            for x in range(self.width):
                cell = MapTileCell(x=x, y=y, size=50)
                cell.clicked.connect(self.tile_clicked.emit)
                self.cells[(x, y)] = cell
                grid_layout.addWidget(cell, y, x)

        root.addWidget(grid_wrap, 1)

    def refresh(
        self,
        game: Game,
        *,
        selected_pos: tuple[int, int] | None,
        control_positions: set[tuple[int, int]],
    ) -> None:
        city_lookup = {(city.center_x, city.center_y): city for city in game.state.cities}

        for y in range(self.height):
            for x in range(self.width):
                cell = self.cells[(x, y)]
                city = city_lookup.get((x, y))
                marker = ""
                if city is not None:
                    marker = "H" if city.city_id == 1 else "C"
                state = CellRenderState(
                    marker=marker,
                    selected=(selected_pos == (x, y)),
                    in_control=((x, y) in control_positions),
                )
                cell.apply_render_state(game, state)
