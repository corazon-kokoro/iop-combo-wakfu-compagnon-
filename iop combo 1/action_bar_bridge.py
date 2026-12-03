from __future__ import annotations

from typing import List, Set
from spell_catalog import Spell, SpellCatalog


class ActionBarBridge:
    """Pont gérant les sorts présents dans la barre d'action du Iop."""

    def __init__(self, catalog: SpellCatalog) -> None:
        self.catalog = catalog

    def get_action_bar_spells(self) -> List[Spell]:
        return [spell for spell in self.catalog.spells if spell.in_action_bar]

    def get_missing_spells(self) -> List[Spell]:
        return [spell for spell in self.catalog.spells if not spell.in_action_bar]

    def get_action_bar_norm_set(self) -> Set[str]:
        return {spell.norm_name for spell in self.get_action_bar_spells()}

    def set_spell_in_bar(self, spell_name: str, in_bar: bool, persist: bool = True) -> bool:
        spell = self.catalog.find_by_name(spell_name)
        if not spell:
            return False
        spell.in_action_bar = in_bar
        if persist:
            self.catalog.save()
        return True