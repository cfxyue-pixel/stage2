"""Turn log panel for GUI."""

from __future__ import annotations

from collections import deque

from PyQt6.QtWidgets import QFrame, QLabel, QPlainTextEdit, QVBoxLayout, QWidget


class LogPanel(QFrame):
    def __init__(self, max_entries: int = 120) -> None:
        super().__init__()
        self.setObjectName("logPanel")
        self._entries: deque[str] = deque(maxlen=max_entries)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        title = QLabel("日志输出")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        self.viewer = QPlainTextEdit()
        self.viewer.setObjectName("logViewer")
        self.viewer.setReadOnly(True)
        self.viewer.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.viewer.setMinimumHeight(150)
        layout.addWidget(self.viewer)

    def clear_logs(self) -> None:
        self._entries.clear()
        self.viewer.setPlainText("")

    def add_entry(self, text: str) -> None:
        self._entries.append(text)
        self.viewer.setPlainText("\n".join(self._entries))
        self.viewer.verticalScrollBar().setValue(self.viewer.verticalScrollBar().maximum())
