"""Bottom control bar for GUI actions."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton


class ControlBar(QFrame):
    step_clicked = pyqtSignal()
    auto_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()
    speed_ms_changed = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("controlBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        self.step_btn = QPushButton("单步执行")
        self.step_btn.setObjectName("primaryButton")
        self.auto_btn = QPushButton("自动运行")
        self.auto_btn.setObjectName("primaryButton")
        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setObjectName("secondaryButton")
        self.reset_btn = QPushButton("重置")
        self.reset_btn.setObjectName("dangerButton")

        self.speed_combo = QComboBox()
        self.speed_combo.setObjectName("speedCombo")
        self.speed_combo.addItem("慢速（900 ms）", 900)
        self.speed_combo.addItem("中速（450 ms）", 450)
        self.speed_combo.addItem("快速（180 ms）", 180)
        self.speed_combo.setCurrentIndex(1)

        self.status_label = QLabel("自动运行：已暂停")
        self.status_label.setObjectName("statusText")

        layout.addWidget(self.step_btn)
        layout.addWidget(self.auto_btn)
        layout.addWidget(self.pause_btn)
        layout.addWidget(self.reset_btn)
        layout.addSpacing(12)
        layout.addWidget(QLabel("速度："))
        layout.addWidget(self.speed_combo)
        layout.addStretch(1)
        layout.addWidget(self.status_label)

        self.step_btn.clicked.connect(self.step_clicked.emit)
        self.auto_btn.clicked.connect(self.auto_clicked.emit)
        self.pause_btn.clicked.connect(self.pause_clicked.emit)
        self.reset_btn.clicked.connect(self.reset_clicked.emit)
        self.speed_combo.currentIndexChanged.connect(self._emit_speed_change)

    def _emit_speed_change(self) -> None:
        self.speed_ms_changed.emit(self.current_interval_ms())

    def current_interval_ms(self) -> int:
        return int(self.speed_combo.currentData())

    def set_running(self, running: bool) -> None:
        if running:
            self.status_label.setText("自动运行：进行中")
            self.auto_btn.setEnabled(False)
            self.pause_btn.setEnabled(True)
        else:
            self.status_label.setText("自动运行：已暂停")
            self.auto_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
