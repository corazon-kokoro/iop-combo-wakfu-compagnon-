from __future__ import annotations

from dataclasses import dataclass
from typing import List
from action_bar_bridge import ActionBarBridge
from combo_engine import ComboEngine
from spell_catalog import Spell


@dataclass
class UsabilityReport:
    usable_combo_spells: List[Spell]
    usable_other_spells: List[Spell]
    unusable_bar_spells: List[tuple[Spell, str]]
    missing_from_bar: List[Spell]


class UsabilityResolver:
    """Croise barre d'action, ressources disponibles et prochains sorts de combo."""

    def __init__(self, bar_bridge: ActionBarBridge, combo_engine: ComboEngine) -> None:
        self.bar_bridge = bar_bridge
        self.combo_engine = combo_engine

    def resolve(self, pa: int, pm: int, pw: int) -> UsabilityReport:
        bar_spells = self.bar_bridge.get_action_bar_spells()
        suggested_norms = {s.norm_name for s in self.combo_engine.get_direct_next_spells()}

        usable_combo: List[Spell] = []
        usable_other: List[Spell] = []
        unusable_bar: List[tuple[Spell, str]] = []

        for spell in bar_spells:
            spell_pa, spell_pm, spell_pw = self.combo_engine.get_spell_cost(spell)
            if spell_pa > pa:
                unusable_bar.append((spell, f"PA ({pa}/{spell_pa})"))
                continue
            if spell_pm > pm:
                unusable_bar.append((spell, f"PM ({pm}/{spell_pm})"))
                continue
            if spell_pw > pw:
                unusable_bar.append((spell, f"PW ({pw}/{spell_pw})"))
                continue

            if spell.norm_name in suggested_norms:
                usable_combo.append(spell)
            else:
                usable_other.append(spell)

        combo_spell_norms = {
            spell.norm_name for spell in self.combo_engine.get_all_combo_spells()
        }

        missing_from_bar = [
            spell for spell in self.bar_bridge.get_missing_spells()
            if spell.norm_name in combo_spell_norms
        ]

        return UsabilityReport(
            usable_combo_spells=usable_combo,
            usable_other_spells=usable_other,
            unusable_bar_spells=unusable_bar,
            missing_from_bar=missing_from_bar,
        )