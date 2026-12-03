from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional


def normalize_name(text: str) -> str:
    """Normalise un nom de sort (minuscules, sans accents, espaces compacts)."""
    decomposed = unicodedata.normalize("NFD", text.strip().lower())
    without_accents = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(without_accents.split())


@dataclass
class Spell:
    spell_id: str
    name: str
    icon_path: str
    pa: int = 0
    pm: int = 0
    pw: int = 0
    element: str = "Neutre"
    in_action_bar: bool = True
    combo_eligible: bool = True

    @property
    def norm_name(self) -> str:
        return normalize_name(self.name)


class SpellCatalog:
    """Référentiel complet des sorts connus du Iop."""

    _turn_end_pattern = re.compile(
        r"\[information \(combat\)\]\s*[\d\s]+\s+secondes?\s+reportees?\s+pour le tour suivant\.?"
    )
    _combat_end_pattern = re.compile(
        r"\[information \(combat\)\].*\b(?:fin du combat|combat (?:est )?"
        r"(?:termine|fini|gagne|perdu|remporte)|victoire|defaite)\b"
    )

    def __init__(self, json_path: str = "iop_spells.json") -> None:
        self.json_path = json_path
        self.spells: List[Spell] = []
        self._by_norm: Dict[str, Spell] = {}
        self.reload()

    def reload(self) -> None:
        self.spells.clear()
        self._by_norm.clear()
        if not os.path.exists(self.json_path):
            return

        with open(self.json_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)

        for item in data.get("spells", []):
            spell_id = item.get("id") or normalize_name(item["name"]).replace(" ", "_")
            spell = Spell(
                spell_id=spell_id,
                name=item["name"],
                icon_path=item.get("icon", ""),
                pa=int(item.get("pa", 0)),
                pm=int(item.get("pm", 0)),
                pw=int(item.get("pw", 0)),
                element=item.get("element", "Neutre"),
                in_action_bar=bool(item.get("in_action_bar", True)),
                combo_eligible=bool(item.get("combo_eligible", True)),
            )
            self.spells.append(spell)
            self._by_norm[spell.norm_name] = spell

    def save(self) -> None:
        serialized_spells = []
        for spell in self.spells:
            item = {
                "id": spell.spell_id,
                "name": spell.name,
                "icon": spell.icon_path,
                "pa": spell.pa,
                "pm": spell.pm,
                "pw": spell.pw,
                "element": spell.element,
                "in_action_bar": spell.in_action_bar,
            }
            if not spell.combo_eligible:
                item["combo_eligible"] = False
            serialized_spells.append(item)

        payload = {
            "spells": serialized_spells
        }
        with open(self.json_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)

    def find_by_name(self, raw_name: str) -> Optional[Spell]:
        return self._by_norm.get(normalize_name(raw_name))

    def detect_spell_in_text(self, line: str) -> Optional[Spell]:
        """Recherche si le nom d'un sort connu apparaît dans une ligne de log."""
        norm_line = normalize_name(line)
        for spell in sorted(self.spells, key=lambda s: len(s.norm_name), reverse=True):
            if spell.norm_name and re.search(
                rf"(?<!\w){re.escape(spell.norm_name)}(?!\w)",
                norm_line,
            ):
                return spell
        return None

    @classmethod
    def is_turn_end_message(cls, line: str) -> bool:
        """Reconnaît le message de journal marquant le passage au tour suivant."""
        return bool(cls._turn_end_pattern.search(normalize_name(line)))

    @classmethod
    def is_combat_end_message(cls, line: str) -> bool:
        """Reconnaît les annonces de fin de combat dans le journal."""
        return bool(cls._combat_end_pattern.search(normalize_name(line)))

    def detect_player_spell_in_text(
        self, line: str, player_name: str
    ) -> Optional[Spell]:
        """Détecte un sort lancé par le personnage dans une ligne de combat."""
        normalized_player = normalize_name(player_name)
        if not normalized_player:
            return None

        normalized_line = normalize_name(line)
        if "[information (combat)]" not in normalized_line:
            return None

        cast_match = re.search(
            r"\[information \(combat\)\]\s+(.+?)\s+lance le sort\s+(.+)$",
            normalized_line,
        )
        if not cast_match:
            return None
        if cast_match.group(1).strip() != normalized_player:
            return None

        cast_name = cast_match.group(2).strip()
        for spell in sorted(self.spells, key=lambda item: len(item.norm_name), reverse=True):
            exact_cast = rf"{re.escape(spell.norm_name)}(?:\s+\(critiques\))?"
            if re.fullmatch(exact_cast, cast_name):
                return spell
        return None