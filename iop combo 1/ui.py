from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Set

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QGroupBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from action_bar_bridge import ActionBarBridge
from combo_engine import ComboEngine
from log_watcher import LogWatcher
from resource_tracker import ResourceTracker
from spell_catalog import Spell, SpellCatalog
from usability_resolver import UsabilityResolver


BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "assets" / "iop_companion_logo.png"
APP_ICON_PATH = BASE_DIR / "assets" / "iop_companion_icon.ico"
BACKGROUND_PATH = BASE_DIR / "assets" / "iop_companion_background.jpg"
COMBO_BADGE_FILES = {
    "combo de préparation": "preparation.png",
    "combo de poussée": "poussee.png",
    "combo vol de vie": "vol_de_vie.png",
    "combo pa": "gain_pa.png",
    "combo dommages": "dommages.png",
}


class SettingsDialog(QDialog):
    def __init__(
        self, config: dict, catalog: SpellCatalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Paramètres du compagnon")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setVerticalSpacing(10)

        path_row = QWidget()
        path_layout = QHBoxLayout(path_row)
        path_layout.setContentsMargins(0, 0, 0, 0)
        self.log_path_edit = QLineEdit(str(config.get("log_path", "")))
        self.log_path_edit.setPlaceholderText("Sélectionne le fichier wakfu.log")
        browse_button = QPushButton("Parcourir…")
        browse_button.clicked.connect(self._browse_log)
        path_layout.addWidget(self.log_path_edit, stretch=1)
        path_layout.addWidget(browse_button)
        form.addRow("Journal du jeu :", path_row)

        self.character_name_edit = QLineEdit(str(config.get("character_name", "")))
        self.character_name_edit.setPlaceholderText("Nom exact affiché dans le journal")
        self.character_name_edit.setToolTip(
            "Nom du personnage qui apparaît comme lanceur dans les lignes de combat."
        )
        form.addRow("Nom du personnage à suivre :", self.character_name_edit)

        self.resource_inputs = {}
        for label, key, default, maximum in (
            ("PA au début du tour :", "current_pa", 12, 30),
            ("PM au début du tour :", "current_pm", 6, 20),
            ("PW au début du tour :", "current_pw", 6, 20),
        ):
            spin = QSpinBox()
            spin.setRange(0, maximum)
            spin.setValue(int(config.get(key, default)))
            self.resource_inputs[key] = spin
            form.addRow(label, spin)

        self.auto_reset_check = QCheckBox(
            "Effacer la séquence après un combo, sauf si elle enchaîne sur un autre"
        )
        self.auto_reset_check.setChecked(bool(config.get("auto_reset_on_complete", False)))
        form.addRow("", self.auto_reset_check)
        layout.addLayout(form)

        element_group = QGroupBox("Éléments à privilégier")
        element_layout = QVBoxLayout(element_group)
        element_note = QLabel(
            "Les sorts des éléments cochés seront proposés en premier; "
            "les autres resteront disponibles."
        )
        element_note.setWordWrap(True)
        element_note.setStyleSheet("color: #c7d4da;")
        element_layout.addWidget(element_note)
        element_row = QHBoxLayout()
        preferred_elements = set(config.get("preferred_elements", []))
        self.preferred_element_checks: dict[str, QCheckBox] = {}
        for element in ("Terre", "Feu", "Air"):
            check = QCheckBox(element)
            check.setChecked(element in preferred_elements)
            self.preferred_element_checks[element] = check
            element_row.addWidget(check)
        element_row.addStretch(1)
        element_layout.addLayout(element_row)
        layout.addWidget(element_group)

        bar_group = QGroupBox("Sorts présents dans la barre d’action")
        bar_layout = QVBoxLayout(bar_group)
        bar_layout.addWidget(QLabel("Coche les sorts actuellement équipés en jeu."))
        spell_scroll = QScrollArea()
        spell_scroll.setWidgetResizable(True)
        spell_scroll.setFixedHeight(172)
        spell_container = QWidget()
        spell_grid = QGridLayout(spell_container)
        spell_grid.setContentsMargins(2, 2, 2, 2)
        spell_grid.setHorizontalSpacing(8)
        spell_grid.setVerticalSpacing(3)
        self.action_bar_checks: dict[str, QCheckBox] = {}
        for index, spell in enumerate(catalog.spells):
            check = QCheckBox(spell.name)
            check.setChecked(spell.in_action_bar)
            self.action_bar_checks[spell.spell_id] = check
            spell_grid.addWidget(check, index // 4, index % 4)
        spell_scroll.setWidget(spell_container)
        bar_layout.addWidget(spell_scroll)
        layout.addWidget(bar_group)

        passive_group = QGroupBox("Passifs modifiant directement un coût")
        passive_layout = QVBoxLayout(passive_group)
        active_passives = config.get("active_passives", [])
        self.mini_bond_check = QCheckBox(
            "Mini-Bond — Bond coûte 2 PA + 1 PW au lieu de 4 PA"
        )
        self.mini_bond_check.setChecked("mini_bond" in active_passives)
        passive_layout.addWidget(self.mini_bond_check)
        passive_note = QLabel(
            "Charge reste à son coût de base : son coût dépend de la distance. "
            "Les remboursements d’Impétueux et de Pétulance ne changent pas le coût "
            "au lancement et ne sont pas inclus dans les étapes de combo."
        )
        passive_note.setWordWrap(True)
        passive_note.setStyleSheet("color: #c7d4da;")
        passive_layout.addWidget(passive_note)
        layout.addWidget(passive_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Enregistrer")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annuler")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_log(self) -> None:
        selected_path, _ = QFileDialog.getOpenFileName(
            self,
            "Choisir le journal WAKFU",
            self.log_path_edit.text().strip(),
            "Journaux (*.log);;Tous les fichiers (*)",
        )
        if selected_path:
            self.log_path_edit.setText(selected_path)

    def values(self) -> dict:
        return {
            "log_path": self.log_path_edit.text().strip(),
            "character_name": self.character_name_edit.text().strip(),
            **{key: spin.value() for key, spin in self.resource_inputs.items()},
            "auto_reset_on_complete": self.auto_reset_check.isChecked(),
            "action_bar_spell_ids": [
                spell_id
                for spell_id, check in self.action_bar_checks.items()
                if check.isChecked()
            ],
            "active_passives": (
                ["mini_bond"] if self.mini_bond_check.isChecked() else []
            ),
            "preferred_elements": [
                element
                for element, check in self.preferred_element_checks.items()
                if check.isChecked()
            ],
        }


class MysticBackground(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._background = QPixmap(str(BACKGROUND_PATH))
        if self._background.isNull():
            raise RuntimeError(f"Impossible de charger l’image de fond : {BACKGROUND_PATH}")
        overlay_path = BASE_DIR / "assets" / "quantum_background.svg"
        self._energy_overlay = QSvgRenderer(str(overlay_path))
        if not self._energy_overlay.isValid():
            raise RuntimeError(f"Impossible de charger le fond SVG : {overlay_path}")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bounds = self.rect()
        width = max(1, bounds.width())
        height = max(1, bounds.height())
        scaled_background = self._background.scaled(
            bounds.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        source = QRect(
            (scaled_background.width() - width) // 2,
            (scaled_background.height() - height) // 2,
            width,
            height,
        )
        painter.drawPixmap(bounds, scaled_background, source)
        painter.fillRect(bounds, QColor(11, 10, 14, 132))

        glows = (
            (0.15, 0.20, 0.58, QColor(196, 54, 34, 38)),
            (0.82, 0.28, 0.52, QColor(45, 168, 216, 24)),
            (0.50, 0.85, 0.58, QColor(212, 148, 42, 24)),
            (0.74, 0.72, 0.36, QColor(123, 80, 190, 13)),
        )
        for x, y, radius_scale, glow_color in glows:
            radial = QRadialGradient(
                QPointF(width * x, height * y),
                max(width, height) * radius_scale,
            )
            radial.setColorAt(0.0, glow_color)
            radial.setColorAt(
                1.0,
                QColor(
                    glow_color.red(),
                    glow_color.green(),
                    glow_color.blue(),
                    0,
                ),
            )
            painter.fillRect(bounds, radial)

        self._energy_overlay.render(painter, QRectF(bounds))
        painter.end()


def make_spell_badge(spell: Spell, highlight: bool = False, subtitle: str = "") -> QFrame:
    badge = QFrame()
    border = "#f0c45f" if highlight else "#53677a"
    badge.setStyleSheet(
        f"background-color: #122235; border: 1px solid {border}; border-radius: 7px;"
    )
    badge.setToolTip(f"{spell.name} — {spell.pa} PA, {spell.pm} PM, {spell.pw} PW")
    badge.setFixedSize(125, 42)

    layout = QHBoxLayout(badge)
    layout.setContentsMargins(4, 3, 5, 3)
    layout.setSpacing(4)

    icon = QLabel()
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setFixedSize(26, 26)
    icon_path = BASE_DIR / spell.icon_path
    if spell.icon_path and icon_path.is_file():
        pixmap = QPixmap(str(icon_path))
        icon.setPixmap(
            pixmap.scaled(
                24,
                24,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
    else:
        icon.setText(spell.name[:1].upper())
        icon.setStyleSheet("color: #fff0c2; font-size: 17px; font-weight: bold;")
    layout.addWidget(icon)

    text_layout = QVBoxLayout()
    text_layout.setContentsMargins(0, 0, 0, 0)
    text_layout.setSpacing(1)
    name = QLabel(spell.name)
    name.setWordWrap(True)
    name.setStyleSheet("color: #f0ebe0; border: none; font-size: 9px; font-weight: 600;")
    text_layout.addWidget(name)

    if subtitle:
        detail = QLabel(subtitle)
        detail.setStyleSheet("color: #e9a365; border: none; font-size: 9px;")
        text_layout.addWidget(detail)
    layout.addLayout(text_layout, stretch=1)

    return badge


class NextSpellOverlay(QWidget):
    def __init__(
        self,
        parent: QWidget,
        config: dict,
        on_position_change: Callable[[QPoint], None],
    ) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(parent, flags)
        self._on_position_change = on_position_change
        self._drag_offset: QPoint | None = None
        self._locked = bool(config.get("overlay_locked", False))
        self._tooltip_context: list[str] = []
        self._visible_spell_signature: tuple[str, ...] = ()
        self._icon_opacity_effects: list[QGraphicsOpacityEffect] = []
        self._icon_animations: list[QPropertyAnimation] = []
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Prochain sort — Quantumiop")
        self.setFixedSize(360, 112)
        self.setWindowOpacity(0.9)
        self.setStyleSheet(
            "background-color: rgba(25, 13, 17, 248); "
            "border: 2px solid #f0b354; border-radius: 12px;"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 7, 11, 8)
        layout.setSpacing(3)
        self.title = QLabel("QUANTUMIOP  •  PROCHAIN SORT")
        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.title.setStyleSheet(
            "color: #fff0cf; "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #75471f, stop:0.55 #563520, stop:1 #38231f); "
            "border: 1px solid #d99a4e; border-radius: 6px; "
            "padding: 3px 7px; font-size: 10px; font-weight: bold; "
            "letter-spacing: 0.5px;"
        )
        layout.addWidget(self.title)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(5)
        self.icons: list[QLabel] = []
        for _ in range(3):
            icon = QLabel()
            icon.setFixedSize(38, 38)
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            icon.setStyleSheet(
                "color: #fff6dc; background-color: rgba(112, 59, 25, 245); "
                "border: 2px solid #e9ae55; border-radius: 8px; font-weight: bold;"
            )
            opacity_effect = QGraphicsOpacityEffect(icon)
            opacity_effect.setOpacity(1.0)
            icon.setGraphicsEffect(opacity_effect)
            animation = QPropertyAnimation(opacity_effect, b"opacity", self)
            animation.setDuration(300)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            icon.hide()
            self.icons.append(icon)
            self._icon_opacity_effects.append(opacity_effect)
            self._icon_animations.append(animation)
            content.addWidget(icon)
        self.spell_names = QLabel()
        self.spell_names.setWordWrap(True)
        self.spell_names.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.spell_names.setStyleSheet(
            "color: #fff4e2; background: transparent; border: none; "
            "font-size: 12px; font-weight: 600;"
        )
        content.addWidget(self.spell_names, stretch=1)
        layout.addLayout(content)
        self.overlay_status = QLabel()
        self.overlay_status.setWordWrap(True)
        self.overlay_status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.overlay_status.setStyleSheet(
            "color: #ffd18a; background-color: rgba(115, 63, 31, 130); "
            "border: none; border-left: 2px solid #e2a04b; "
            "border-radius: 3px; padding: 2px 5px; font-size: 9px;"
        )
        layout.addWidget(self.overlay_status)
        self.setToolTip(self._drag_message())

        screen_geometries = [
            screen.availableGeometry() for screen in QApplication.screens()
        ]
        saved_position = config.get("overlay_position")
        position = None
        if (
            isinstance(saved_position, list)
            and len(saved_position) == 2
            and all(isinstance(value, int) for value in saved_position)
        ):
            candidate = QPoint(saved_position[0], saved_position[1])
            candidate_rect = QRect(candidate, self.size())
            if any(geometry.contains(candidate_rect) for geometry in screen_geometries):
                position = candidate
        if position is None:
            screen = QApplication.primaryScreen()
            if screen is None:
                raise RuntimeError("Aucun écran disponible pour placer le badge.")
            geometry = screen.availableGeometry()
            position = QPoint(
                geometry.right() - self.width() - 18,
                geometry.top() + 100,
            )
        self.move(position)

    def set_next_spells(
        self,
        spells: List[Spell],
        combo_name: str,
        continuation_from: str | None = None,
    ) -> None:
        visible_spells = spells[: len(self.icons)]
        spell_signature = tuple(spell.spell_id for spell in spells)
        animate_new_spells = (
            bool(spells) and spell_signature != self._visible_spell_signature
        )
        for index, icon in enumerate(self.icons):
            if index >= len(visible_spells):
                icon.clear()
                icon.hide()
                self._icon_animations[index].stop()
                self._icon_opacity_effects[index].setOpacity(1.0)
                continue
            spell = visible_spells[index]
            icon_path = BASE_DIR / spell.icon_path
            if spell.icon_path and icon_path.is_file():
                pixmap = QPixmap(str(icon_path))
                icon.setPixmap(
                    pixmap.scaled(
                        34,
                        34,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                icon.setText(spell.name[:1].upper())
            icon.show()

        if animate_new_spells:
            for index in range(len(visible_spells)):
                animation = self._icon_animations[index]
                effect = self._icon_opacity_effects[index]
                animation.stop()
                effect.setOpacity(0.05)
                animation.setStartValue(0.05)
                animation.setEndValue(1.0)
                animation.start()
        self._visible_spell_signature = spell_signature

        if not spells:
            self.spell_names.setText("Aucun sort équipé pour cette étape")
            self.spell_names.setToolTip("")
        else:
            names = [spell.name for spell in spells]
            visible_names = names[:3]
            if len(names) > 3:
                visible_names.append(f"+ {len(names) - 3} autres")
            self.spell_names.setText(
                visible_names[0]
                if len(names) == 1
                else "Choix : " + " · ".join(visible_names)
            )
            self.spell_names.setToolTip(", ".join(names))
        self.title.setText(f"QUANTUMIOP  •  {combo_name}")
        self.overlay_status.setText(
            f"Suite après : {continuation_from}"
            if continuation_from
            else "Prochaine étape du combo"
        )
        self.overlay_status.setToolTip("")
        self._tooltip_context = [f"Combo affiché : {combo_name}"]
        if continuation_from:
            self._tooltip_context.append(f"Suite du combo : {continuation_from}")
        self._update_overlay_tooltip()

    def set_completed(self, combo_name: str) -> None:
        for index, icon in enumerate(self.icons):
            self._icon_animations[index].stop()
            self._icon_opacity_effects[index].setOpacity(1.0)
            icon.clear()
            icon.hide()
        self._visible_spell_signature = ()
        self.title.setText(f"QUANTUMIOP  •  {combo_name} terminé")
        self.spell_names.setText("Combo terminé")
        self.spell_names.setToolTip("")
        self.overlay_status.setText("En attente du prochain combo.")
        self.overlay_status.setToolTip("")
        self._tooltip_context = []
        self._update_overlay_tooltip()

    def set_idle(self) -> None:
        for index, icon in enumerate(self.icons):
            self._icon_animations[index].stop()
            self._icon_opacity_effects[index].setOpacity(1.0)
            icon.clear()
            icon.hide()
        self._visible_spell_signature = ()
        self.title.setText("QUANTUMIOP  •  EN ATTENTE")
        self.spell_names.setText("Aucun combo en cours")
        self.spell_names.setToolTip("")
        self.overlay_status.setText(
            "Badge verrouillé." if self._locked else "Déplace-moi où tu veux."
        )
        self.overlay_status.setToolTip("")
        self._tooltip_context = []
        self._update_overlay_tooltip()

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        self._drag_offset = None
        self._update_overlay_tooltip()
        if self.title.text() == "QUANTUMIOP  •  EN ATTENTE":
            self.overlay_status.setText(
                "Badge verrouillé." if locked else "Déplace-moi où tu veux."
            )

    def _drag_message(self) -> str:
        if self._locked:
            return "Badge verrouillé — déverrouille-le pour le déplacer."
        return "Fais glisser ce badge pour le déplacer."

    def _update_overlay_tooltip(self) -> None:
        self.setToolTip("\n".join([self._drag_message(), *self._tooltip_context]))

    def mousePressEvent(self, event) -> None:
        if not self._locked and event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (
            not self._locked
            and self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if (
            not self._locked
            and event.button() == Qt.MouseButton.LeftButton
            and self._drag_offset is not None
        ):
            self._drag_offset = None
            self._on_position_change(self.pos())
            event.accept()
            return
        super().mouseReleaseEvent(event)


class IopComboCompanionWindow(QMainWindow):
    def __init__(
        self,
        catalog: SpellCatalog,
        bar_bridge: ActionBarBridge,
        combo_engine: ComboEngine,
        resolver: UsabilityResolver,
        watcher: LogWatcher,
        config: dict,
        on_config_change: Callable[[dict], None],
    ) -> None:
        super().__init__()
        self.catalog = catalog
        self.bar_bridge = bar_bridge
        self.combo_engine = combo_engine
        self.resolver = resolver
        self.watcher = watcher
        self.config = config
        self.resource_tracker = ResourceTracker(
            int(config.get("current_pa", 12)),
            int(config.get("current_pm", 6)),
            int(config.get("current_pw", 6)),
        )
        self.on_config_change = on_config_change

        self.setWindowTitle("Compagnon combos Iop — WAKFU")
        self.setWindowIcon(QIcon(str(APP_ICON_PATH)))
        self.resize(1360, 900)
        self.setMinimumSize(1080, 740)
        self.setStyleSheet(
            """
            QMainWindow, QDialog { background-color: #100e12; }
            QWidget { background-color: transparent; color: #e7edf5; }
            QFrame#panel { background-color: rgba(22, 18, 22, 204); border: 1px solid rgba(186, 145, 95, 155); border-radius: 10px; }
            QLabel#sectionTitle { color: #f3d9a0; font-size: 13px; font-weight: bold; }
            QLabel#heroSubtitle { color: #e2a35e; font-size: 9px; font-weight: bold; letter-spacing: 1px; }
            QGroupBox { background-color: rgba(22, 18, 22, 204); border: 1px solid rgba(186, 145, 95, 155); border-radius: 8px; margin-top: 8px; padding-top: 6px; }
            QGroupBox::title { color: #f3d9a0; subcontrol-origin: margin; left: 8px; padding: 0 3px; }
            QLineEdit, QSpinBox {
                background-color: rgba(16, 13, 18, 235); border: 1px solid #69534a; border-radius: 6px;
                padding: 5px; color: #e7edf5;
            }
            QLineEdit:focus, QSpinBox:focus { border: 1px solid #edaa52; }
            QPushButton {
                background-color: rgba(48, 31, 29, 225); border: 1px solid #8a6040; border-radius: 6px;
                padding: 6px 10px; color: #e7edf5;
            }
            QPushButton:hover { background-color: rgba(89, 49, 32, 240); border-color: #edaa52; }
            QPushButton:checked { background-color: rgba(87, 57, 29, 235); border-color: #edaa52; color: #fff0c2; }
            QCheckBox { color: #d7e0e8; spacing: 6px; }
            QCheckBox::indicator { width: 15px; height: 15px; }
            QCheckBox::indicator:unchecked { background: #100d13; border: 1px solid #83706c; border-radius: 3px; }
            QCheckBox::indicator:checked { background: #a64c32; border: 1px solid #edaa52; border-radius: 3px; }
            """
        )

        self._build_ui()
        self.next_spell_overlay = NextSpellOverlay(
            self,
            self.config,
            self._save_overlay_position,
        )
        self._connect_controls()
        self._update_resource_summary()
        self._refresh_all()

        self.log_timer = QTimer(self)
        self.log_timer.setInterval(500)
        self.log_timer.timeout.connect(self._poll_log)
        self.log_timer.start()
        self._refresh_log_status()

    def _build_ui(self) -> None:
        central = MysticBackground()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(7)

        header = QHBoxLayout()
        emblem = QLabel()
        emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        emblem.setFixedSize(44, 44)
        logo = QPixmap(str(LOGO_PATH))
        if logo.isNull():
            emblem.setText("I")
            emblem.setStyleSheet("color: #fff0c2; font-size: 21px; font-weight: 900;")
        else:
            emblem.setPixmap(
                logo.scaled(
                    44,
                    44,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        header.addWidget(emblem)
        title_layout = QVBoxLayout()
        title_layout.setContentsMargins(2, 0, 0, 0)
        title_layout.setSpacing(0)
        heading = QLabel("Compagnon Iop")
        heading.setStyleSheet("font-size: 20px; font-weight: bold; color: #fff0c2;")
        subtitle = QLabel("COMBOS  •  PUISSANCE  •  HONNEUR")
        subtitle.setObjectName("heroSubtitle")
        title_layout.addWidget(heading)
        title_layout.addWidget(subtitle)
        header.addLayout(title_layout)
        header.addStretch()
        self.resource_summary = QLabel()
        self.resource_summary.setMinimumWidth(145)
        self.resource_summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.resource_summary.setStyleSheet(
            "background-color: #182b36; border: 1px solid #b39a5a; border-radius: 6px;"
            "padding: 6px 9px; color: #efe1ad; font-weight: bold;"
        )
        header.addWidget(self.resource_summary)
        self.log_status = QLabel()
        self.log_status.setWordWrap(False)
        self.log_status.setMinimumWidth(135)
        self.log_status.setMaximumWidth(220)
        self.log_status.setStyleSheet("color: #baa995;")
        header.addWidget(self.log_status)
        self.overlay_toggle = QPushButton("Badge")
        self.overlay_toggle.setCheckable(True)
        overlay_enabled = bool(self.config.get("overlay_enabled", False))
        self.overlay_toggle.setChecked(overlay_enabled)
        self.overlay_toggle.setText("Badge : ON" if overlay_enabled else "Badge : OFF")
        self.overlay_toggle.setFixedSize(88, 38)
        self.overlay_toggle.setToolTip(
            "Afficher ou masquer le badge flottant, même hors combat."
        )
        self.overlay_toggle.setAccessibleName("Afficher le badge flottant")
        header.addWidget(self.overlay_toggle)
        overlay_locked = bool(self.config.get("overlay_locked", False))
        self.overlay_lock = QPushButton("🔒" if overlay_locked else "🔓")
        self.overlay_lock.setCheckable(True)
        self.overlay_lock.setChecked(overlay_locked)
        self.overlay_lock.setFixedSize(34, 38)
        self.overlay_lock.setToolTip(
            "Déverrouiller le déplacement du badge"
            if overlay_locked
            else "Verrouiller le déplacement du badge"
        )
        self.overlay_lock.setAccessibleName(
            "Déverrouiller le déplacement du badge"
            if overlay_locked
            else "Verrouiller le déplacement du badge"
        )
        self.overlay_lock.setStyleSheet(
            "QPushButton { background-color: rgba(48, 31, 29, 225); "
            "border: 1px solid #8a6040; border-radius: 6px; "
            "padding: 0; color: #e7edf5; font-size: 16px; } "
            "QPushButton:hover { background-color: rgba(89, 49, 32, 240); "
            "border-color: #edaa52; } "
            "QPushButton:checked { background-color: rgba(87, 57, 29, 235); "
            "border-color: #edaa52; }"
        )
        header.addWidget(self.overlay_lock)
        self.settings_button = QPushButton("⚙")
        self.settings_button.setFixedSize(38, 38)
        self.settings_button.setToolTip("Paramètres du journal et des ressources")
        self.settings_button.setAccessibleName("Ouvrir les paramètres")
        self.settings_button.setStyleSheet(
            "background-color: #1b2d3b; border: 1px solid #c5aa62; border-radius: 19px;"
            "color: #efe1ad; font-size: 19px; font-weight: bold;"
        )
        header.addWidget(self.settings_button)
        root.addLayout(header)

        history_panel = self._make_panel()
        history_layout = QVBoxLayout(history_panel)
        history_layout.setContentsMargins(9, 7, 9, 7)
        history_layout.setSpacing(5)
        history_header = QHBoxLayout()
        history_header.addWidget(self._section_title("Séquence détectée"))
        history_header.addStretch()
        self.undo_button = QPushButton("Annuler")
        self.reset_button = QPushButton("Effacer")
        history_header.addWidget(self.undo_button)
        history_header.addWidget(self.reset_button)
        history_layout.addLayout(history_header)
        self.history_row = QHBoxLayout()
        history_layout.addLayout(self.history_row)
        root.addWidget(history_panel)

        possible_panel = self._make_panel()
        possible_layout = QVBoxLayout(possible_panel)
        possible_layout.setContentsMargins(9, 7, 9, 7)
        possible_layout.setSpacing(4)
        possible_layout.addWidget(self._section_title("Sorts possibles pour la suite"))
        self.next_spell_status = QLabel()
        self.next_spell_status.setWordWrap(True)
        self.next_spell_status.setStyleSheet("color: #c7d9e1; font-weight: 600;")
        possible_layout.addWidget(self.next_spell_status)
        self.next_spells_grid = QGridLayout()
        self.next_spells_grid.setContentsMargins(0, 0, 0, 0)
        self.next_spells_grid.setHorizontalSpacing(4)
        self.next_spells_grid.setVerticalSpacing(3)
        possible_layout.addLayout(self.next_spells_grid)
        root.addWidget(possible_panel)

        usable_panel = self._make_panel()
        usable_layout = QHBoxLayout(usable_panel)
        usable_layout.setContentsMargins(9, 6, 9, 6)
        self.usable_spells_row = QHBoxLayout()
        usable_layout.addWidget(self._section_title("Lançables"))
        usable_layout.addLayout(self.usable_spells_row, stretch=1)
        root.addWidget(usable_panel)

        combos_panel = self._make_panel()
        combos_layout = QVBoxLayout(combos_panel)
        combos_layout.setContentsMargins(9, 8, 9, 8)
        combos_layout.setSpacing(5)
        combos_title = self._section_title("Combos Iop")
        combos_title.setToolTip(
            "Chaque combo donne 5 niveaux de Concentration. Une élimination en donne "
            "40, une seule fois par tour."
        )
        combos_layout.addWidget(combos_title)
        combos_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.combos_list_layout = QVBoxLayout()
        self.combos_list_layout.setContentsMargins(0, 0, 0, 0)
        self.combos_list_layout.setSpacing(3)
        self.combos_list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        combos_layout.addLayout(self.combos_list_layout)
        root.addWidget(combos_panel)

        chains_panel = self._make_panel()
        chains_layout = QVBoxLayout(chains_panel)
        chains_layout.setContentsMargins(9, 7, 9, 7)
        chains_layout.setSpacing(4)
        chains_title = self._section_title("Enchaînements de combos")
        chains_title.setToolTip(
            "Le même sort peut terminer le premier combo et démarrer le suivant."
        )
        chains_layout.addWidget(chains_title)
        chains_scroll = QScrollArea()
        chains_scroll.setFrameShape(QFrame.Shape.NoFrame)
        chains_scroll.setWidgetResizable(True)
        chains_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        chains_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        chains_scroll.setFixedHeight(116)
        chains_content = QWidget()
        self.combo_chains_layout = QHBoxLayout(chains_content)
        self.combo_chains_layout.setContentsMargins(0, 0, 0, 0)
        self.combo_chains_layout.setSpacing(8)
        self.combo_chains_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        chains_scroll.setWidget(chains_content)
        chains_layout.addWidget(chains_scroll)
        root.addWidget(chains_panel)
        root.addStretch(1)

    @staticmethod
    def _make_panel() -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        return panel

    @staticmethod
    def _section_title(text: str) -> QLabel:
        title = QLabel(text)
        title.setObjectName("sectionTitle")
        return title

    def _connect_controls(self) -> None:
        self.settings_button.clicked.connect(self._open_settings)
        self.overlay_toggle.toggled.connect(self._set_overlay_enabled)
        self.overlay_lock.toggled.connect(self._set_overlay_locked)
        self.undo_button.clicked.connect(self._undo_spell)
        self.reset_button.clicked.connect(self._reset_sequence)

    def _set_overlay_enabled(self, enabled: bool) -> None:
        self.config["overlay_enabled"] = enabled
        self.overlay_toggle.setText("Badge : ON" if enabled else "Badge : OFF")
        self.on_config_change(self.config)
        self._refresh_all()

    def _set_overlay_locked(self, locked: bool) -> None:
        self.config["overlay_locked"] = locked
        self.overlay_lock.setText("🔒" if locked else "🔓")
        action = (
            "Déverrouiller le déplacement du badge"
            if locked
            else "Verrouiller le déplacement du badge"
        )
        self.overlay_lock.setToolTip(action)
        self.overlay_lock.setAccessibleName(action)
        self.next_spell_overlay.set_locked(locked)
        self.on_config_change(self.config)

    def _open_settings(self) -> None:
        configured_resources = (
            int(self.config.get("current_pa", 12)),
            int(self.config.get("current_pm", 6)),
            int(self.config.get("current_pw", 6)),
        )
        dialog = SettingsDialog(self.config, self.catalog, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        values = dialog.values()
        updated_resources = (
            int(values.get("current_pa", 12)),
            int(values.get("current_pm", 6)),
            int(values.get("current_pw", 6)),
        )
        selected_spell_ids = set(values.pop("action_bar_spell_ids"))
        character_name_changed = (
            self.config.get("character_name", "") != values.get("character_name", "")
        )
        bar_changed = False
        for spell in self.catalog.spells:
            is_selected = spell.spell_id in selected_spell_ids
            if spell.in_action_bar != is_selected:
                self.bar_bridge.set_spell_in_bar(
                    spell.name,
                    is_selected,
                    persist=False,
                )
                bar_changed = True
        if bar_changed:
            self.catalog.save()

        self.config.update(values)
        if updated_resources != configured_resources:
            self.resource_tracker.configure(*updated_resources)
        if character_name_changed:
            self.combo_engine.reset()
        self.combo_engine.set_active_passives(
            self.config.get("active_passives", [])
        )
        self.combo_engine.set_preferred_elements(
            self.config.get("preferred_elements", [])
        )
        self.watcher.set_log_path(self.config["log_path"])
        self.on_config_change(self.config)
        self._refresh_log_status()
        self._update_resource_summary()
        self._refresh_all()

    def _poll_log(self) -> None:
        try:
            self.watcher.poll()
        except OSError as error:
            self.log_status.setText(f"Erreur de lecture du journal : {error}")
            self.log_status.setStyleSheet("color: #f87171;")
            return
        self._refresh_log_status()

    def _refresh_log_status(self) -> None:
        path = self.watcher.log_path
        if not path:
            message = "Journal non configuré"
            color = "#fbbf24"
        elif not Path(path).is_file():
            message = "Journal introuvable ⚠"
            color = "#f87171"
        elif not str(self.config.get("character_name", "")).strip():
            message = "Nom du personnage à configurer"
            color = "#fbbf24"
        else:
            message = f"Lecture active · {Path(path).name}"
            color = "#34d399"
        self.log_status.setText(message)
        self.log_status.setToolTip(path)
        self.log_status.setStyleSheet(f"color: {color};")

    def handle_log_line(self, line: str) -> None:
        if self.catalog.is_combat_end_message(line):
            self.combo_engine.reset()
            self.resource_tracker.reset_turn()
            self._update_resource_summary()
            self._refresh_all()
            return

        if self.catalog.is_turn_end_message(line):
            if self.combo_engine.end_player_turn():
                self.resource_tracker.reset_turn()
                self._update_resource_summary()
                self._refresh_all()
            return

        spell = self.catalog.detect_player_spell_in_text(
            line,
            str(self.config.get("character_name", "")),
        )
        if spell:
            self.handle_detected_spell(spell)

    def _update_resource_summary(self) -> None:
        pa, pm, pw = self.resource_tracker.remaining
        self.resource_summary.setText(
            f"PA  {pa}     PM  {pm}     PW  {pw}"
        )

    def handle_detected_spell(self, spell: Spell) -> None:
        self.resource_tracker.spend(self.combo_engine.get_spell_cost(spell))
        self._update_resource_summary()
        self.combo_engine.register_spell(
            spell,
            auto_reset_complete=bool(self.config.get("auto_reset_on_complete", False)),
        )
        self._refresh_all()

    def _undo_spell(self) -> None:
        self.combo_engine.undo()
        self._refresh_all()

    def _reset_sequence(self) -> None:
        self.combo_engine.reset()
        self._refresh_all()

    def _refresh_all(self) -> None:
        self._render_current_and_next()
        self._render_usable_spells()
        self._render_all_combos()
        self._render_combo_chains()

    def _save_overlay_position(self, position: QPoint) -> None:
        self.config["overlay_position"] = [position.x(), position.y()]
        self.on_config_change(self.config)

    @staticmethod
    def _clear_layout(layout: QLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                IopComboCompanionWindow._clear_layout(item.layout())

    def _render_current_and_next(self) -> None:
        self._clear_layout(self.history_row)
        self._clear_layout(self.next_spells_grid)

        if not self.combo_engine.history:
            history = QLabel("En attente d’un sort dans le journal.")
            history.setStyleSheet("color: #9bb9c8; font-style: italic;")
        else:
            recent_spells = self.combo_engine.history[-6:]
            history = QLabel(
                "Derniers sorts : " + "  ➜  ".join(spell.name for spell in recent_spells)
            )
            history.setStyleSheet("color: #fff0c2; font-weight: 600;")
            history.setToolTip(
                "Séquence complète : "
                + "  ➜  ".join(spell.name for spell in self.combo_engine.history)
            )
        self.history_row.addWidget(history)
        self.history_row.addStretch()

        possibilities = self.combo_engine.get_all_possibilities()
        active_possibilities = [
            item
            for item in possibilities
            if item.is_active_continuation and item.next_cost
        ]
        active = [
            f"{item.combo_name} — prochaine étape : "
            f"{item.next_cost[:-2]} {item.next_cost[-2:]}"
            for item in active_possibilities
        ]
        grouped = self.combo_engine.get_all_possible_next_spells()
        possible_spells: List[Spell] = grouped["direct"]
        if active:
            state_text = (
                "Relais partagé : " + "  →  ".join(active)
                if self.combo_engine.last_completed_combos
                else "Suite en cours : " + "  →  ".join(active)
            )
            state_color = "#73dbe3"
            current_combo = max(
                active_possibilities,
                key=lambda item: item.matched_prefix_len,
            )
            combo_spells = [
                spell
                for spell in current_combo.next_spells
                if spell.in_action_bar
            ]
            self.next_spell_overlay.set_next_spells(
                combo_spells,
                current_combo.combo_name,
                self.combo_engine.last_completed_combos[0]
                if self.combo_engine.last_completed_combos
                else None,
            )
        else:
            possible_spells = grouped["alternatives"]
            state_text = "Aucun combo commencé — sorts de départ"
            state_color = "#c7d9e1"
            if self.combo_engine.last_completed_combos:
                self.next_spell_overlay.set_completed(
                    self.combo_engine.last_completed_combos[0]
                )
            else:
                self.next_spell_overlay.set_idle()
            if self.config.get("overlay_enabled", False):
                self.next_spell_overlay.set_idle()

        if self.config.get("overlay_enabled", False):
            self.next_spell_overlay.show()
        else:
            self.next_spell_overlay.hide()

        completed = ""
        if self.combo_engine.last_completed_combos:
            completed = (
                "Combo validé : "
                + ", ".join(self.combo_engine.last_completed_combos)
                + "   →   "
            )
        self.next_spell_status.setText(completed + state_text)
        self.next_spell_status.setStyleSheet(
            f"color: {state_color}; font-weight: 600;"
        )

        if not possible_spells:
            empty = QLabel("Aucun sort de la barre d’action ne correspond.")
            empty.setStyleSheet("color: #f0ebe0;")
            self.next_spells_grid.addWidget(empty, 0, 0)
        else:
            for index, spell in enumerate(possible_spells):
                badge = make_spell_badge(spell, highlight=bool(active))
                pa, pm, pw = self.combo_engine.get_spell_cost(spell)
                badge.setToolTip(
                    f"{spell.name} — {pa} PA, {pm} PM, {pw} PW"
                )
                self.next_spells_grid.addWidget(badge, index // 7, index % 7)

    def _render_usable_spells(self) -> None:
        self._clear_layout(self.usable_spells_row)
        pa, pm, pw = self.resource_tracker.remaining
        report = self.resolver.resolve(pa, pm, pw)

        if report.usable_combo_spells:
            names = [spell.name for spell in report.usable_combo_spells]
            visible_names = ", ".join(names[:8])
            if len(names) > 8:
                visible_names += f" et {len(names) - 8} autres"
            label = QLabel(visible_names)
            label.setToolTip(", ".join(names))
            label.setWordWrap(False)
            label.setStyleSheet("color: #63d7a4;")
            self.usable_spells_row.addWidget(label)
        else:
            empty = QLabel("Aucun sort de la suite active avec ces ressources.")
            empty.setStyleSheet("color: #9bb9c8;")
            self.usable_spells_row.addWidget(empty)
        self.usable_spells_row.addStretch()

    @staticmethod
    def _combo_step_badge(
        cost: str,
        candidates: List[Spell],
        step_state: str,
        dimmed: bool = False,
        used_spell: Spell | None = None,
        preferred_elements: Set[str] | None = None,
    ) -> QFrame:
        step_candidates = (
            [used_spell]
            if used_spell
            else [spell for spell in candidates if spell.in_action_bar]
            if step_state == "next"
            else candidates
        )
        preferred_candidates = [
            spell
            for spell in step_candidates
            if preferred_elements and spell.element in preferred_elements
        ]
        other_candidates = [
            spell
            for spell in step_candidates
            if preferred_elements and spell.element not in preferred_elements
        ]
        display_candidates = (
            preferred_candidates
            if preferred_candidates
            else step_candidates[:3]
        )
        other_candidate_count = len(step_candidates) - len(display_candidates)
        show_multiple_candidates = len(display_candidates) > 1

        if used_spell:
            choice_text = used_spell.name
        elif preferred_candidates:
            choice_text = ", ".join(spell.name for spell in preferred_candidates)
            if other_candidate_count:
                choice_text += f" + {other_candidate_count}"
        elif len(step_candidates) == 1:
            choice_text = step_candidates[0].name
        elif step_candidates:
            choice_text = ", ".join(spell.name for spell in display_candidates)
            if other_candidate_count:
                choice_text += f" + {other_candidate_count}"
        elif step_state == "next":
            choice_text = "Aucun sort équipé"
        else:
            choice_text = "Aucun sort"

        step = QFrame()
        border = (
            "#293648"
            if dimmed
            else "#ffd166"
            if step_state == "next"
            else "#58b982"
            if step_state == "used"
            else "#53677a"
        )
        background = (
            "#111722"
            if dimmed
            else "#302a18"
            if step_state == "next"
            else "#102b26"
            if step_state == "used"
            else "#182638"
        )
        border_width = 1 if dimmed or step_state == "future" else 2
        step.setStyleSheet(
            f"background-color: {background}; border: {border_width}px solid {border}; "
            "border-radius: 6px;"
        )
        if show_multiple_candidates:
            badge_width = min(360, max(260, 150 + len(choice_text) * 4))
        else:
            badge_width = 160
        badge_height = 64 if show_multiple_candidates else 58
        step.setFixedSize(badge_width, badge_height)
        layout = QHBoxLayout(step)
        layout.setContentsMargins(4, 3, 5, 3)
        layout.setSpacing(5)

        icon_spells = (
            display_candidates
            if show_multiple_candidates
            else display_candidates[:1]
        )
        if len(icon_spells) > 1:
            icons_layout = QHBoxLayout()
            icons_layout.setContentsMargins(0, 0, 0, 0)
            icons_layout.setSpacing(3)
            for spell in icon_spells:
                icon = QLabel()
                icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
                icon.setFixedSize(44, 44)
                icon_path = BASE_DIR / spell.icon_path
                if spell.icon_path and icon_path.is_file():
                    pixmap = QPixmap(str(icon_path))
                    icon.setPixmap(
                        pixmap.scaled(
                            42,
                            42,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                else:
                    icon.setText(spell.name[:1].upper())
                    icon.setStyleSheet(
                        "color: #756b62;" if dimmed else "color: #fff0c2;"
                    )
                icons_layout.addWidget(icon)
            layout.addLayout(icons_layout)
        else:
            icon = QLabel()
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setFixedSize(46, 46)
            if icon_spells:
                spell = icon_spells[0]
                icon_path = BASE_DIR / spell.icon_path
                if spell.icon_path and icon_path.is_file():
                    pixmap = QPixmap(str(icon_path))
                    icon.setPixmap(
                        pixmap.scaled(
                            42,
                            42,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                else:
                    icon.setText(spell.name[:1].upper())
                    icon_color = "#756b62" if dimmed else "#fff0c2"
                    icon.setStyleSheet(
                        f"color: {icon_color}; font-weight: bold; font-size: 20px;"
                    )
            else:
                icon.setText("—")
                icon.setStyleSheet(
                    "color: #62584f;" if dimmed else "color: #8d7b6a;"
                )
            layout.addWidget(icon)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(1)
        cost_text = f"{cost[:-2]} {cost[-2:]}" if len(cost) > 2 else cost
        if step_state == "used":
            cost_text = f"UTILISÉ · {cost_text}"
        elif step_state == "next":
            cost_text = f"PROCHAIN · {cost_text}"
        cost_label = QLabel(cost_text)
        cost_color = (
            "#756b62"
            if dimmed
            else "#ffe39b"
            if step_state == "next"
            else "#8de0ad"
            if step_state == "used"
            else "#fff0c2"
        )
        cost_font_size = "10px" if step_state in {"used", "next"} else "12px"
        cost_label.setStyleSheet(
            f"color: {cost_color}; border: none; font-size: {cost_font_size}; "
            "font-weight: bold;"
        )
        text_layout.addWidget(cost_label)
        choice_label = QLabel(choice_text)
        choice_color = (
            "#645b53"
            if dimmed
            else "#fff5d6"
            if step_state == "next"
            else "#a5e5bb"
            if step_state == "used"
            else "#e0d1bf"
        )
        choice_label.setStyleSheet(
            f"color: {choice_color}; border: none; "
            f"font-size: {'11px' if show_multiple_candidates else '10px'};"
        )
        choice_label.setWordWrap(show_multiple_candidates)
        text_layout.addWidget(choice_label)
        layout.addLayout(text_layout, stretch=1)

        names = ", ".join(spell.name for spell in step_candidates)
        if step_state == "used" and used_spell:
            tooltip = f"Sort utilisé : {used_spell.name} — {cost_label.text()}"
        elif step_state == "next":
            tooltip = (
                f"Sort suivant — {cost_label.text()}\n"
                "Sorts équipés possibles : "
                f"{', '.join(spell.name for spell in step_candidates) or 'aucun'}"
            )
        elif preferred_candidates:
            tooltip = (
                f"{cost_label.text()}\nÉléments cochés : "
                f"{', '.join(spell.name for spell in preferred_candidates)}"
            )
            if other_candidate_count:
                tooltip += (
                    "\nAutres choix : "
                    + ", ".join(spell.name for spell in other_candidates)
                )
        else:
            tooltip = f"{cost_label.text()} — {names or 'Aucun sort correspondant'}"
        step.setToolTip(tooltip)
        return step

    def _render_all_combos(self) -> None:
        self._clear_layout(self.combos_list_layout)
        possibilities = self.combo_engine.get_all_possibilities()
        resources = self.resource_tracker.remaining
        has_progress = bool(
            self.combo_engine.history or self.combo_engine.last_completed_combos
        )
        last_completed = set(self.combo_engine.last_completed_combos)
        if not possibilities:
            self.combos_list_layout.addWidget(
                QLabel("Aucun combo trouvé dans combos_iop.json.")
            )
            return

        for possibility in possibilities:
            is_active = possibility.is_active_continuation
            is_completed = (
                possibility.is_completed or possibility.combo_name in last_completed
            )
            used_step_count = (
                possibility.matched_prefix_len
                if is_active
                else len(possibility.cost_steps)
                if possibility.is_completed
                else 0
            )
            used_spells = (
                self.combo_engine.history[-used_step_count:]
                if used_step_count
                and len(self.combo_engine.history) >= used_step_count
                else []
            )
            dimmed = has_progress and not is_active and not is_completed
            border = (
                "#d9ad47"
                if is_active
                else "#4dab86"
                if is_completed
                else "#293648"
                if dimmed
                else "#53677a"
            )
            background = (
                "#24291d"
                if is_active
                else "#10231f"
                if is_completed
                else "#101722"
                if dimmed
                else "#111f2e"
            )
            box = QFrame()
            box.setStyleSheet(
                f"background-color: {background}; border: 1px solid {border}; border-radius: 7px;"
            )
            box.setFixedHeight(76)
            layout = QHBoxLayout(box)
            layout.setContentsMargins(6, 3, 6, 3)
            layout.setSpacing(5)

            badge_file = COMBO_BADGE_FILES.get(possibility.combo_name.casefold())
            if badge_file:
                emblem = QLabel()
                emblem.setFixedSize(54, 54)
                emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
                emblem.setStyleSheet("background: transparent; border: none;")
                emblem_path = BASE_DIR / "assets" / "combo_badges" / badge_file
                if emblem_path.is_file():
                    pixmap = QPixmap(str(emblem_path))
                    emblem.setPixmap(
                        pixmap.scaled(
                            52,
                            52,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                layout.addWidget(emblem)

            title = QLabel(possibility.combo_name)
            title.setFixedWidth(112 if badge_file else 165)
            title.setWordWrap(bool(badge_file))
            title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            title_color = (
                "#fff0c2"
                if is_active
                else "#a9e3c2"
                if is_completed
                else "#71685f"
                if dimmed
                else "#f0ebe0"
            )
            title.setStyleSheet(f"color: {title_color}; font-weight: bold;")
            title.setToolTip(
                f"{possibility.combo_name}\n{possibility.description}"
                if possibility.description
                else possibility.combo_name
            )
            layout.addWidget(title)

            for index, cost in enumerate(possibility.cost_steps):
                if index:
                    arrow = QLabel("➜")
                    arrow_color = "#536072" if dimmed else "#c9aa59"
                    arrow.setStyleSheet(
                        f"color: {arrow_color}; font-weight: bold;"
                    )
                    layout.addWidget(arrow)

                used_spell = used_spells[index] if index < len(used_spells) else None
                if used_spell:
                    step_state = "used"
                elif is_active and index == possibility.matched_prefix_len:
                    step_state = "next"
                else:
                    step_state = "future"
                layout.addWidget(
                    self._combo_step_badge(
                        cost,
                        possibility.candidate_spells_per_step[index],
                        step_state,
                        dimmed,
                        used_spell,
                        self.combo_engine.preferred_elements,
                    )
                )

            layout.addStretch()
            status_text = (
                "VALIDÉ"
                if is_completed
                else "EN COURS"
                if is_active
                else "À DÉMARRER"
            )
            status_color = (
                "#63d7a4"
                if is_completed
                else "#fff0c2"
                if is_active
                else "#62584f"
                if dimmed
                else "#8eacbb"
            )
            status_tooltip = ""
            if not is_completed:
                can_finish = self.combo_engine.can_complete_with_resources(
                    possibility, *resources
                )
                status_text += "  ✓" if can_finish else "  ✕"
                status_color = "#63d7a4" if can_finish else "#f87171"
                availability = (
                    "Ce combo peut être terminé"
                    if can_finish
                    else "Ressources insuffisantes pour terminer ce combo"
                )
                status_tooltip = (
                    f"{availability} avec les sorts équipés.\n"
                    f"Ressources restantes indiquées : {resources[0]} PA, "
                    f"{resources[1]} PM, {resources[2]} PW.\n"
                    "Le calcul tient compte des coûts complets des sorts "
                    "et des étapes restantes."
                )
            status = QLabel(status_text)
            status.setFixedWidth(120)
            status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            status.setToolTip(status_tooltip)
            status.setStyleSheet(f"color: {status_color}; font-size: 10px; font-weight: bold;")
            layout.addWidget(status)
            self.combos_list_layout.addWidget(box)

    def _render_combo_chains(self) -> None:
        self._clear_layout(self.combo_chains_layout)
        handoffs = self.combo_engine.get_next_possible_handoffs()
        sequences = self.combo_engine.get_next_possible_handoff_sequences()
        if not handoffs and not sequences:
            message = (
                "Aucun combo suivant possible depuis la séquence actuelle."
                if self.combo_engine.history or self.combo_engine.last_completed_combos
                else "Aucun enchaînement possible entre les combos configurés."
            )
            empty = QLabel(message)
            empty.setStyleSheet("color: #c7d4da;")
            self.combo_chains_layout.addWidget(empty)
            return

        routes = [
            ([handoff.source_combo, handoff.target_combo], [handoff])
            for handoff in handoffs
        ]
        routes.extend(
            (
                [sequence[0].source_combo]
                + [handoff.target_combo for handoff in sequence],
                sequence,
            )
            for sequence in sequences
        )

        for combo_names, route_handoffs in routes:
            is_sequence = len(combo_names) > 2
            card = QFrame()
            card.setStyleSheet(
                "background-color: #122331; border: 1px solid "
                f"{'#c5aa62' if is_sequence else '#719a75'}; border-radius: 7px;"
            )
            card.setFixedSize(360 if is_sequence else 260, 96)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(5, 3, 5, 3)
            card_layout.setSpacing(2)

            route_title = "  ➜  ".join(combo_names)
            if is_sequence:
                route_title = f"{len(combo_names)} combos : {route_title}"
            title = QLabel(route_title)
            title.setWordWrap(True)
            title.setStyleSheet(
                "color: #e7edf5; border: none; font-size: 11px; font-weight: 600;"
            )
            card_layout.addWidget(title)

            bridge_row = QHBoxLayout()
            bridge_row.setSpacing(4)
            bridge_icon = QLabel()
            bridge_icon.setFixedSize(42, 42)
            bridge_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bridge_spell = route_handoffs[0].bridge_spells[0]
            icon_path = BASE_DIR / bridge_spell.icon_path
            if bridge_spell.icon_path and icon_path.is_file():
                pixmap = QPixmap(str(icon_path))
                bridge_icon.setPixmap(
                    pixmap.scaled(
                        40,
                        40,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                bridge_icon.setText(bridge_spell.name[:1].upper())
                bridge_icon.setStyleSheet("color: #f0c45f; font-weight: bold;")
            bridge_row.addWidget(bridge_icon)

            if is_sequence:
                relay_labels = []
                for handoff in route_handoffs:
                    first_spell = handoff.bridge_spells[0]
                    relay_labels.append(
                        first_spell.name
                        if len(handoff.bridge_spells) == 1
                        else f"{first_spell.name} +{len(handoff.bridge_spells) - 1}"
                    )
                detail_text = "Relais : " + "  ➜  ".join(relay_labels)
            else:
                handoff = route_handoffs[0]
                cost = f"{handoff.cost[:-2]} {handoff.cost[-2:]}"
                bridge_text = (
                    bridge_spell.name
                    if len(handoff.bridge_spells) == 1
                    else f"{len(handoff.bridge_spells)} sorts compatibles"
                )
                detail_text = f"{cost}  ·  {bridge_text}"
            detail = QLabel(detail_text)
            detail.setWordWrap(True)
            detail.setStyleSheet("color: #c7d4da; border: none; font-size: 10px;")
            bridge_row.addWidget(detail)
            bridge_row.addStretch(1)
            card_layout.addLayout(bridge_row)

            relay_details = "\n".join(
                f"{handoff.source_combo} → {handoff.target_combo} : "
                + ", ".join(spell.name for spell in handoff.bridge_spells)
                for handoff in route_handoffs
            )
            card.setToolTip(
                f"{' → '.join(combo_names)}\nSorts relais possibles :\n{relay_details}"
            )
            self.combo_chains_layout.addWidget(card)
