"""PyQt6 desktop entry for Micro Civilization Stage-1 GUI demo."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Micro Civilization PyQt6 GUI demo.")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Open GUI briefly then exit (for quick environment verification).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        from PyQt6.QtCore import QTimer
        from PyQt6.QtWidgets import QApplication
    except ModuleNotFoundError as exc:
        print("PyQt6 is required for GUI mode.")
        print("Install with: python -m pip install PyQt6")
        print(f"Details: {exc}")
        return 1

    from gui.window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Micro Civilization GUI")

    style_path = Path(__file__).resolve().parent / "gui" / "styles.qss"
    if style_path.exists():
        app.setStyleSheet(style_path.read_text(encoding="utf-8"))

    window = MainWindow(show_start_dialog=not args.smoke)
    window.show()

    if args.smoke:
        QTimer.singleShot(450, app.quit)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
