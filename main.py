"""Entry point for Vox Arcana — Phase 1: The Grimoire."""

from __future__ import annotations

from pathlib import Path
import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui.grimoire_window import GrimoireWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Vox Arcana")
    app.setOrganizationName("Vox Arcana Studio")
    app.setFont(QFont("Segoe UI", 10))

    project_root = Path(__file__).resolve().parent
    spells_path = project_root / "assets" / "spells.json"

    window = GrimoireWindow(spells_path=spells_path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
