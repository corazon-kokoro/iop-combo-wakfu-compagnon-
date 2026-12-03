from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from spell_catalog import Spell, SpellCatalog


def normalize_cost_token(token: str) -> str:
    cleaned = token.strip().upper().replace(" ", "")
    match = re.match(r"^(\d+)(PA|PM|PW)$", cleaned)
    if match:
        return f"{int(match.group(1))}{match.group(2)}"
    if "WAKFU" in cleaned or "PW" in cleaned:
        num = re.findall(r"\d+", cleaned)
        if num:
            return f"{int(num[0])}PW"
    return cleaned


def effective_spell_cost(
    spell: Spell, active_passives: Optional[Set[str]] = None
) -> Tuple[int, int, int]:
    if spell.spell_id == "bond" and active_passives and "mini_bond" in active_passives:
        return 2, 0, 1
    return spell.pa, spell.pm, spell.pw


def spell_cost_tokens(
    spell: Spell, active_passives: Optional[Set[str]] = None
) -> List[str]:
    """Retourne les jetons de coût d'un sort (ex: ['3PA'], ['1PM'], ['1PW'])."""
    tokens: List[str] = []
    pa, pm, pw = effective_spell_cost(spell, active_passives)
    if pa > 0:
        tokens.append(f"{pa}PA")
    if pm > 0:
        tokens.append(f"{pm}PM")
    if pw > 0:
        tokens.append(f"{pw}PW")
    return tokens if tokens else ["0"]


def spell_primary_cost_token(
    spell: Spell, active_passives: Optional[Set[str]] = None
) -> str:
    """Retourne le coût principal; un PW ajouté à un coût en PA/PM ne compte pas."""
    pa, pm, pw = effective_spell_cost(spell, active_passives)
    if pa > 0:
        return f"{pa}PA"
    if pm > 0:
        return f"{pm}PM"
    if pw > 0:
        return f"{pw}PW"
    return "0"


@dataclass
class ComboDefinition:
    name: str
    cost_steps: List[str]
    spell_steps: List[str]
    description: str = ""


@dataclass
class ComboPossibility:
    combo_name: str
    cost_steps: List[str]
    description: str
    candidate_spells_per_step: List[List[Spell]]
    matched_prefix_len: int
    next_cost: Optional[str]
    next_spells: List[Spell]
    is_active_continuation: bool
    is_completed: bool


@dataclass
class ComboHandoff:
    source_combo: str
    target_combo: str
    cost: str
    bridge_spells: List[Spell]


class ComboEngine:
    """Détecte les sorts par nom depuis le log et évalue tous les combos suivants possibles."""

    def __init__(self, catalog: SpellCatalog, combos_path: str = "combos_iop.json") -> None:
        self.catalog = catalog
        self.combos_path = combos_path
        self.combos: List[ComboDefinition] = []
        self.history: List[Spell] = []
        self.cost_history: List[str] = []
        self.last_completed_combos: List[str] = []
        self.active_passives: Set[str] = set()
        self.preferred_elements: Set[str] = set()
        self._player_cast_this_turn = False
        self.reload_combos()

    def set_active_passives(self, passives: List[str]) -> None:
        selected = set(passives)
        if selected == self.active_passives:
            return
        self.active_passives = selected
        self.reload_combos()
        self._rebuild_cost_history()

    def set_preferred_elements(self, elements: List[str]) -> None:
        self.preferred_elements = {
            element for element in elements if element in {"Terre", "Feu", "Air"}
        }

    def get_spell_cost(self, spell: Spell) -> Tuple[int, int, int]:
        return effective_spell_cost(spell, self.active_passives)

    def reload_combos(self) -> None:
        self.combos.clear()
        if not os.path.exists(self.combos_path):
            return
        with open(self.combos_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)

        for item in data.get("combos", []):
            raw_costs = item.get("cost_steps", [])
            raw_spells = item.get("steps", [])
            norm_costs = [normalize_cost_token(c) for c in raw_costs if str(c).strip()]

            if not norm_costs and raw_spells:
                for step_name in raw_spells:
                    found = self.catalog.find_by_name(step_name)
                    if found:
                        norm_costs.append(
                            spell_primary_cost_token(found, self.active_passives)
                        )

            if norm_costs:
                self.combos.append(
                    ComboDefinition(
                        name=item.get("name", "Combo Iop"),
                        cost_steps=norm_costs,
                        spell_steps=raw_spells,
                        description=item.get("description", ""),
                    )
                )

    def reset(self) -> None:
        self.history.clear()
        self.cost_history.clear()
        self.last_completed_combos.clear()
        self._player_cast_this_turn = False

    def end_player_turn(self) -> bool:
        if not self._player_cast_this_turn:
            return False
        self.reset()
        return True

    def undo(self) -> None:
        if self.history:
            self.history.pop()
            self._rebuild_cost_history()
            self.last_completed_combos.clear()

    def _rebuild_cost_history(self) -> None:
        self.cost_history.clear()
        for sp in self.history:
            self.cost_history.extend(spell_cost_tokens(sp, self.active_passives))

    def _spells_matching_cost(self, cost_token: str) -> List[Spell]:
        """Retourne les sorts du catalogue correspondant au coût demandé."""
        target = normalize_cost_token(cost_token)
        matches = [
            spell
            for spell in self.catalog.spells
            if spell.combo_eligible
            and spell_primary_cost_token(spell, self.active_passives) == target
        ]
        if self.preferred_elements:
            matches.sort(key=lambda spell: spell.element not in self.preferred_elements)
        return matches

    def _spell_matches_cost(self, spell: Spell, cost_token: str) -> bool:
        return (
            spell.combo_eligible
            and spell_primary_cost_token(spell, self.active_passives)
            == normalize_cost_token(cost_token)
        )

    def _spell_matches_step(self, spell: Spell, combo: ComboDefinition, index: int) -> bool:
        if not spell.combo_eligible:
            return False
        if index < len(combo.spell_steps):
            expected_spell = self.catalog.find_by_name(combo.spell_steps[index])
            if expected_spell:
                return spell.norm_name == expected_spell.norm_name
        return self._spell_matches_cost(spell, combo.cost_steps[index])

    def _suffix_matches(self, combo: ComboDefinition, length: int) -> bool:
        if length == 0 or len(self.history) < length:
            return False
        recent_spells = self.history[-length:]
        return all(
            self._spell_matches_step(spell, combo, index)
            for index, spell in enumerate(recent_spells)
        )

    def _longest_suffix_match(self, combo: ComboDefinition) -> int:
        max_len = min(len(self.history), len(combo.cost_steps) - 1)
        for length in range(max_len, 0, -1):
            if self._suffix_matches(combo, length):
                return length
        return 0

    def register_spell(self, spell: Spell, auto_reset_complete: bool = False) -> List[ComboPossibility]:
        self._player_cast_this_turn = True
        self.history.append(spell)
        self.cost_history.extend(spell_cost_tokens(spell, self.active_passives))

        possibilities = self.get_all_possibilities()
        self.last_completed_combos = [p.combo_name for p in possibilities if p.is_completed]

        has_handoff = any(possibility.is_active_continuation for possibility in possibilities)
        if auto_reset_complete and self.last_completed_combos and not has_handoff:
            self.history.clear()
            self.cost_history.clear()

        return possibilities

    def get_all_possibilities(self) -> List[ComboPossibility]:
        output: List[ComboPossibility] = []
        for combo in self.combos:
            steps = combo.cost_steps
            completed_now = self._suffix_matches(combo, len(steps))
            matched_len = 0 if completed_now else self._longest_suffix_match(combo)
            is_active = matched_len > 0

            next_cost: Optional[str] = None
            next_spells: List[Spell] = []
            if not completed_now and matched_len < len(steps):
                next_cost = steps[matched_len]
                next_spells = self._spells_matching_cost(next_cost)

            candidates_per_step = []
            for index, cost in enumerate(steps):
                if index < len(combo.spell_steps):
                    named_spell = self.catalog.find_by_name(combo.spell_steps[index])
                    if named_spell:
                        candidates_per_step.append(
                            [named_spell] if named_spell.combo_eligible else []
                        )
                        continue
                candidates_per_step.append(self._spells_matching_cost(cost))

            output.append(
                ComboPossibility(
                    combo_name=combo.name,
                    cost_steps=steps,
                    description=combo.description,
                    candidate_spells_per_step=candidates_per_step,
                    matched_prefix_len=matched_len,
                    next_cost=next_cost,
                    next_spells=next_spells,
                    is_active_continuation=is_active,
                    is_completed=completed_now,
                )
            )
        return output

    def can_complete_with_resources(
        self,
        possibility: ComboPossibility,
        pa: int,
        pm: int,
        pw: int,
    ) -> bool:
        if possibility.is_completed:
            return True

        first_remaining_step = (
            possibility.matched_prefix_len
            if possibility.is_active_continuation
            else 0
        )
        available = (max(0, pa), max(0, pm), max(0, pw))
        reachable_totals = {(0, 0, 0)}

        for candidates in possibility.candidate_spells_per_step[first_remaining_step:]:
            step_costs = {
                self.get_spell_cost(spell)
                for spell in candidates
                if spell.combo_eligible and spell.in_action_bar
            }
            if not step_costs:
                return False

            next_totals = set()
            for spent in reachable_totals:
                for cost in step_costs:
                    total = tuple(
                        spent[index] + cost[index] for index in range(3)
                    )
                    if all(total[index] <= available[index] for index in range(3)):
                        next_totals.add(total)
            if not next_totals:
                return False
            reachable_totals = next_totals

        return bool(reachable_totals)

    def get_possible_handoffs(self) -> List[ComboHandoff]:
        possibilities = self.get_all_possibilities()
        output: List[ComboHandoff] = []

        for source in possibilities:
            if not source.candidate_spells_per_step:
                continue
            source_spells = [
                spell
                for spell in source.candidate_spells_per_step[-1]
                if spell.in_action_bar
            ]
            source_names = {spell.norm_name for spell in source_spells}
            for target in possibilities:
                if not target.candidate_spells_per_step:
                    continue
                bridge_spells = [
                    spell
                    for spell in target.candidate_spells_per_step[0]
                    if spell.in_action_bar and spell.norm_name in source_names
                ]
                if bridge_spells:
                    output.append(
                        ComboHandoff(
                            source_combo=source.combo_name,
                            target_combo=target.combo_name,
                            cost=spell_primary_cost_token(
                                bridge_spells[0], self.active_passives
                            ),
                            bridge_spells=bridge_spells,
                        )
                    )

        return output

    def get_next_possible_handoffs(self) -> List[ComboHandoff]:
        handoffs = self.get_possible_handoffs()
        if not self.history and not self.last_completed_combos:
            return handoffs

        active_sources = {
            possibility.combo_name
            for possibility in self.get_all_possibilities()
            if possibility.is_active_continuation
        }
        source_names = active_sources or set(self.last_completed_combos)
        return [
            handoff
            for handoff in handoffs
            if handoff.source_combo in source_names
        ]

    def get_possible_handoff_sequences(
        self, starting_handoffs: Optional[List[ComboHandoff]] = None
    ) -> List[List[ComboHandoff]]:
        handoffs = self.get_possible_handoffs()
        starts = handoffs if starting_handoffs is None else starting_handoffs
        outgoing: Dict[str, List[ComboHandoff]] = {}
        for handoff in handoffs:
            outgoing.setdefault(handoff.source_combo, []).append(handoff)

        sequences: Dict[Tuple[str, ...], List[ComboHandoff]] = {}

        def extend(
            sequence: List[ComboHandoff], visited_combos: Set[str]
        ) -> None:
            current_combo = sequence[-1].target_combo
            continuations = [
                handoff
                for handoff in outgoing.get(current_combo, [])
                if handoff.target_combo not in visited_combos
            ]
            if not continuations:
                if len(sequence) > 1:
                    combo_names = (
                        sequence[0].source_combo,
                        *(handoff.target_combo for handoff in sequence),
                    )
                    sequences[combo_names] = sequence
                return

            for handoff in continuations:
                extend(
                    [*sequence, handoff],
                    visited_combos | {handoff.target_combo},
                )

        for handoff in starts:
            if handoff.source_combo == handoff.target_combo:
                continue
            extend(
                [handoff],
                {handoff.source_combo, handoff.target_combo},
            )

        return list(sequences.values())

    def get_next_possible_handoff_sequences(self) -> List[List[ComboHandoff]]:
        return self.get_possible_handoff_sequences(self.get_next_possible_handoffs())

    def get_direct_next_spells(self) -> List[Spell]:
        result: List[Spell] = []
        seen = set()
        for p in self.get_all_possibilities():
            if p.is_active_continuation:
                for sp in p.next_spells:
                    if sp.norm_name not in seen:
                        seen.add(sp.norm_name)
                        result.append(sp)
        return result

    def get_all_combo_spells(self) -> List[Spell]:
        result: List[Spell] = []
        seen = set()
        for combo in self.combos:
            for index, cost in enumerate(combo.cost_steps):
                if index < len(combo.spell_steps):
                    named_spell = self.catalog.find_by_name(combo.spell_steps[index])
                    candidates = [named_spell] if named_spell else self._spells_matching_cost(cost)
                else:
                    candidates = self._spells_matching_cost(cost)
                for spell in candidates:
                    if spell.norm_name not in seen:
                        seen.add(spell.norm_name)
                        result.append(spell)
        return result

    def get_all_possible_next_spells(self) -> Dict[str, List[Spell]]:
        direct: List[Spell] = []
        direct_norms = set()

        for p in self.get_all_possibilities():
            if p.is_active_continuation:
                for sp in p.next_spells:
                    if sp.in_action_bar and sp.norm_name not in direct_norms:
                        direct_norms.add(sp.norm_name)
                        direct.append(sp)

        alternatives: List[Spell] = []
        alt_norms = set()

        for p in self.get_all_possibilities():
            if p.candidate_spells_per_step:
                for sp in p.candidate_spells_per_step[0]:
                    if (
                        sp.in_action_bar
                        and sp.norm_name not in direct_norms
                        and sp.norm_name not in alt_norms
                    ):
                        alt_norms.add(sp.norm_name)
                        alternatives.append(sp)
            for sp in p.next_spells:
                if (
                    sp.in_action_bar
                    and sp.norm_name not in direct_norms
                    and sp.norm_name not in alt_norms
                ):
                    alt_norms.add(sp.norm_name)
                    alternatives.append(sp)

        return {
            "direct": direct,
            "alternatives": alternatives,
        }