from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from action_bar_bridge import ActionBarBridge
from combo_engine import ComboEngine
from log_watcher import LogWatcher
from spell_catalog import SpellCatalog
from ui import IopComboCompanionWindow
from usability_resolver import UsabilityResolver

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
APP_ICON_PATH = BASE_DIR / "assets" / "iop_companion_icon.ico"
DEFAULT_CONFIG = {
    "log_path": "",
    "character_name": "",
    "current_pa": 12,
    "current_pm": 6,
    "current_pw": 6,
    "auto_reset_on_complete": False,
    "active_passives": [],
    "preferred_elements": [],
    "overlay_enabled": False,
    "overlay_locked": False,
}


def load_config() -> dict:
    if CONFIG_FILE.is_file():
        with CONFIG_FILE.open("r", encoding="utf-8") as handle:
            config = json.load(handle)
        return {**DEFAULT_CONFIG, **config}
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    with CONFIG_FILE.open("w", encoding="utf-8") as handle:
        json.dump(cfg, handle, indent=2, ensure_ascii=False)


def main() -> int:
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(APP_ICON_PATH)))
    config = load_config()

    catalog = SpellCatalog(str(BASE_DIR / "iop_spells.json"))
    bar_bridge = ActionBarBridge(catalog)
    combo_engine = ComboEngine(catalog, str(BASE_DIR / "combos_iop.json"))
    combo_engine.set_active_passives(config.get("active_passives", []))
    combo_engine.set_preferred_elements(config.get("preferred_elements", []))
    resolver = UsabilityResolver(bar_bridge, combo_engine)

    window_holder: dict[str, IopComboCompanionWindow] = {}

    def on_log_line(line: str) -> None:
        if "win" in window_holder:
            window_holder["win"].handle_log_line(line)

    watcher = LogWatcher(log_path=config.get("log_path", ""), on_line=on_log_line)

    win = IopComboCompanionWindow(
        catalog=catalog,
        bar_bridge=bar_bridge,
        combo_engine=combo_engine,
        resolver=resolver,
        watcher=watcher,
        config=config,
        on_config_change=save_config,
    )
    window_holder["win"] = win
    win.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())