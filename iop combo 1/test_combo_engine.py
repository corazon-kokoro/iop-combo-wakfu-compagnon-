import json
import tempfile
import unittest
from pathlib import Path

from action_bar_bridge import ActionBarBridge
from combo_engine import ComboEngine
from spell_catalog import SpellCatalog
from usability_resolver import UsabilityResolver


BASE_DIR = Path(__file__).resolve().parent


class ComboEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.combos_path = Path(self.temp_dir.name) / "combos.json"
        self.catalog = SpellCatalog(str(BASE_DIR / "iop_spells.json"))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def make_engine(self, combo: dict) -> ComboEngine:
        self.combos_path.write_text(
            json.dumps({"combos": [combo]}),
            encoding="utf-8",
        )
        return ComboEngine(self.catalog, str(self.combos_path))

    def test_catalog_matches_stratfu_spell_names_and_base_costs(self) -> None:
        expected_costs = {
            "Épée Céleste": (2, 0, 0),
            "Fulgur": (3, 0, 0),
            "Super Iop Punch": (4, 0, 0),
            "Jugement": (1, 0, 0),
            "Colère de Iop": (6, 0, 1),
            "Ravage": (5, 0, 0),
            "Charge": (1, 0, 0),
            "Fendoir": (3, 0, 0),
            "Roknocerok": (4, 0, 0),
            "Ébranler": (2, 0, 0),
            "Jabs": (3, 0, 0),
            "Rafale": (1, 0, 0),
            "Torgnole": (2, 0, 0),
            "Tannée": (4, 0, 0),
            "Épée de Iop": (3, 0, 0),
            "Éventrail": (0, 1, 0),
            "Uppercut": (0, 0, 1),
            "Bond": (4, 0, 0),
            "Étendard de bravoure": (2, 0, 0),
            "Heure de gloire": (3, 0, 0),
            "Maîtrise d'Armes": (2, 0, 0),
            "Posture": (2, 0, 1),
            "Vertu": (2, 0, 1),
            "Duel": (1, 0, 0),
            "Amplification": (0, 2, 2),
            "Focus": (2, 0, 0),
        }

        self.assertEqual(
            {spell.name for spell in self.catalog.spells},
            set(expected_costs),
        )
        for spell_name, expected in expected_costs.items():
            with self.subTest(spell=spell_name):
                spell = self.catalog.find_by_name(spell_name)
                self.assertIsNotNone(spell)
                self.assertEqual((spell.pa, spell.pm, spell.pw), expected)

    def test_neutral_spells_use_bundled_icon_assets(self) -> None:
        expected_icons = {
            "Duel": "duel.png",
            "Posture": "posture.png",
            "Vertu": "vertu.png",
            "Focus": "focus.png",
            "Amplification": "amplification.png",
            "Heure de gloire": "heure_de_gloire.png",
            "Maîtrise d'Armes": "maitrise_d_armes.png",
        }
        for spell_name, icon_name in expected_icons.items():
            with self.subTest(spell=spell_name):
                spell = self.catalog.find_by_name(spell_name)
                self.assertIsNotNone(spell)
                self.assertEqual(spell.icon_path, f"assets/spells/{icon_name}")
                self.assertTrue((BASE_DIR / spell.icon_path).is_file())

    def test_charge_and_roknocerok_use_swapped_icon_assets(self) -> None:
        expected_icons = {
            "Charge": "slot_09.png",
            "Roknocerok": "slot_07.png",
        }
        for spell_name, icon_name in expected_icons.items():
            with self.subTest(spell=spell_name):
                spell = self.catalog.find_by_name(spell_name)
                self.assertIsNotNone(spell)
                self.assertEqual(spell.icon_path, f"assets/spells/{icon_name}")

    def test_ebranler_and_ravage_use_correct_icon_assets(self) -> None:
        expected_icons = {
            "Ébranler": "slot_06.png",
            "Ravage": "slot_10.png",
        }
        for spell_name, icon_name in expected_icons.items():
            with self.subTest(spell=spell_name):
                spell = self.catalog.find_by_name(spell_name)
                self.assertIsNotNone(spell)
                self.assertEqual(spell.icon_path, f"assets/spells/{icon_name}")

    def test_one_cast_with_multiple_costs_counts_as_one_combo_step(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["6PA", "1PA"]}
        )
        engine.register_spell(self.catalog.find_by_name("Colère de Iop"))

        possibility = engine.get_all_possibilities()[0]
        self.assertTrue(possibility.is_active_continuation)
        self.assertEqual(possibility.next_cost, "1PA")

        engine.register_spell(self.catalog.find_by_name("Jugement"))
        self.assertTrue(engine.get_all_possibilities()[0].is_completed)

    def test_completion_check_uses_available_pa_pm_and_pw(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["2PA", "1PM"]}
        )
        possibility = engine.get_all_possibilities()[0]

        self.assertTrue(engine.can_complete_with_resources(possibility, 2, 1, 0))
        self.assertFalse(engine.can_complete_with_resources(possibility, 2, 0, 0))

        pw_engine = self.make_engine(
            {"name": "Combo PW", "cost_steps": ["6PA"]}
        )
        pw_possibility = pw_engine.get_all_possibilities()[0]
        self.assertFalse(
            pw_engine.can_complete_with_resources(pw_possibility, 6, 0, 0)
        )
        self.assertTrue(
            pw_engine.can_complete_with_resources(pw_possibility, 6, 0, 1)
        )

    def test_completion_check_only_counts_steps_after_combo_progress(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["2PA", "3PA"]}
        )
        engine.register_spell(self.catalog.find_by_name("Ébranler"))
        possibility = engine.get_all_possibilities()[0]

        self.assertTrue(engine.can_complete_with_resources(possibility, 3, 0, 0))
        self.assertFalse(engine.can_complete_with_resources(possibility, 2, 0, 0))

    def test_completion_check_requires_equipped_spells_for_every_step(self) -> None:
        engine = self.make_engine(
            {"name": "Combo non équipé", "cost_steps": ["5PA"]}
        )
        possibility = engine.get_all_possibilities()[0]

        self.assertFalse(engine.can_complete_with_resources(possibility, 12, 6, 6))

    def test_additional_pw_does_not_change_a_spell_pa_combo_cost(self) -> None:
        engine = self.make_engine(
            {"name": "Combo PW pur", "cost_steps": ["1PW"]}
        )
        candidates = engine.get_all_possibilities()[0].candidate_spells_per_step[0]
        colere = self.catalog.find_by_name("Colère de Iop")

        self.assertIn("Uppercut", [spell.name for spell in candidates])
        self.assertNotIn("Colère de Iop", [spell.name for spell in candidates])

        engine.register_spell(colere)
        self.assertFalse(engine.get_all_possibilities()[0].is_completed)
        engine.register_spell(self.catalog.find_by_name("Uppercut"))
        self.assertTrue(engine.get_all_possibilities()[0].is_completed)

    def test_mini_bond_changes_bond_cost_for_combos_and_resources(self) -> None:
        engine = self.make_engine(
            {"name": "Combo 2 PA", "cost_steps": ["2PA"]}
        )
        bond = self.catalog.find_by_name("Bond")
        self.assertIsNotNone(bond)

        base_candidates = engine.get_all_possibilities()[0].candidate_spells_per_step[0]
        self.assertNotIn("Bond", [spell.name for spell in base_candidates])

        engine.set_active_passives(["mini_bond"])
        modified_candidates = engine.get_all_possibilities()[0].candidate_spells_per_step[0]
        self.assertNotIn("Bond", [spell.name for spell in modified_candidates])
        self.assertEqual(engine.get_spell_cost(bond), (2, 0, 1))

        resolver = UsabilityResolver(ActionBarBridge(self.catalog), engine)
        report = resolver.resolve(pa=2, pm=0, pw=1)
        self.assertIn("Bond", [spell.name for spell in report.usable_other_spells])
        self.assertNotIn("Bond", [spell.name for spell, _ in report.unusable_bar_spells])

    def test_completed_combo_hands_off_its_last_spell_to_the_next_combo(self) -> None:
        self.combos_path.write_text(
            json.dumps(
                {
                    "combos": [
                        {"name": "Préparation", "cost_steps": ["1PM", "1PM", "1PW"]},
                        {"name": "Combo PA", "cost_steps": ["1PW", "3PA", "1PW", "1PA"]},
                        {"name": "Dégâts", "cost_steps": ["1PA", "3PA", "3PA"]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        engine = ComboEngine(self.catalog, str(self.combos_path))

        for spell_name in ("Éventrail", "Éventrail", "Uppercut"):
            engine.register_spell(self.catalog.find_by_name(spell_name), auto_reset_complete=True)

        states = {item.combo_name: item for item in engine.get_all_possibilities()}
        self.assertTrue(states["Préparation"].is_completed)
        self.assertTrue(states["Combo PA"].is_active_continuation)
        self.assertEqual(len(engine.history), 3)

        for spell_name in ("Fulgur", "Uppercut", "Jugement"):
            engine.register_spell(self.catalog.find_by_name(spell_name), auto_reset_complete=True)

        states = {item.combo_name: item for item in engine.get_all_possibilities()}
        self.assertTrue(states["Combo PA"].is_completed)
        self.assertTrue(states["Dégâts"].is_active_continuation)

        for spell_name in ("Fulgur", "Fulgur"):
            engine.register_spell(self.catalog.find_by_name(spell_name), auto_reset_complete=True)

        self.assertEqual(engine.last_completed_combos, ["Dégâts"])
        self.assertEqual(engine.history, [])

    def test_any_matching_combo_boundary_can_be_chained(self) -> None:
        self.combos_path.write_text(
            json.dumps(
                {
                    "combos": [
                        {"name": "Alpha", "cost_steps": ["2PA", "1PM"]},
                        {"name": "Bêta", "cost_steps": ["1PM", "3PA"]},
                        {"name": "Gamma", "cost_steps": ["3PA", "1PW"]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        engine = ComboEngine(self.catalog, str(self.combos_path))

        for spell_name in ("Ébranler", "Éventrail"):
            engine.register_spell(self.catalog.find_by_name(spell_name), auto_reset_complete=True)

        states = {item.combo_name: item for item in engine.get_all_possibilities()}
        self.assertTrue(states["Alpha"].is_completed)
        self.assertTrue(states["Bêta"].is_active_continuation)

        engine.register_spell(self.catalog.find_by_name("Fulgur"), auto_reset_complete=True)
        states = {item.combo_name: item for item in engine.get_all_possibilities()}
        self.assertTrue(states["Bêta"].is_completed)
        self.assertTrue(states["Gamma"].is_active_continuation)

        engine.register_spell(self.catalog.find_by_name("Uppercut"), auto_reset_complete=True)
        self.assertEqual(engine.last_completed_combos, ["Gamma"])
        self.assertEqual(engine.history, [])

    def test_every_overlapping_boundary_in_the_configured_combo_list_works(self) -> None:
        configured_combos = json.loads(
            (BASE_DIR / "combos_iop.json").read_text(encoding="utf-8")
        )["combos"]
        configured_costs = {
            combo["name"]: combo["cost_steps"] for combo in configured_combos
        }
        self.assertEqual(
            configured_costs,
            {
                "Combo de préparation": ["1PM", "1PM", "1PW"],
                "Combo de poussée": ["1PA", "1PA", "2PA"],
                "Combo Vol de vie": ["1PM", "3PA", "3PA"],
                "Combo PA": ["1PW", "3PA", "1PW", "1PA"],
                "Combo dommages": ["2PA", "1PA", "1PM"],
            },
        )
        self.combos_path.write_text(
            json.dumps({"combos": configured_combos}),
            encoding="utf-8",
        )

        definitions_engine = ComboEngine(self.catalog, str(self.combos_path))
        definitions = definitions_engine.combos
        overlap_count = 0
        transitions = set()
        for source in definitions:
            for target in definitions:
                max_overlap = min(len(source.cost_steps), len(target.cost_steps) - 1)
                overlap = max(
                    (
                        length
                        for length in range(1, max_overlap + 1)
                        if source.cost_steps[-length:] == target.cost_steps[:length]
                    ),
                    default=0,
                )
                if not overlap:
                    continue
                overlap_count += 1
                transitions.add((source.name, target.name))

                engine = ComboEngine(self.catalog, str(self.combos_path))
                source_possibility = next(
                    item
                    for item in engine.get_all_possibilities()
                    if item.combo_name == source.name
                )
                for candidates in source_possibility.candidate_spells_per_step:
                    self.assertTrue(candidates, f"Aucun sort candidat dans {source.name}")
                    engine.register_spell(candidates[0])

                target_possibility = next(
                    item
                    for item in engine.get_all_possibilities()
                    if item.combo_name == target.name
                )
                self.assertTrue(target_possibility.is_active_continuation)
                self.assertEqual(target_possibility.matched_prefix_len, overlap)

        self.assertEqual(
            transitions,
            {
                ("Combo de poussée", "Combo dommages"),
                ("Combo de préparation", "Combo PA"),
                ("Combo dommages", "Combo de préparation"),
                ("Combo dommages", "Combo Vol de vie"),
                ("Combo PA", "Combo de poussée"),
            },
        )
        self.assertEqual(overlap_count, len(transitions))
        self.assertEqual(
            {
                (handoff.source_combo, handoff.target_combo)
                for handoff in definitions_engine.get_possible_handoffs()
            },
            transitions,
        )

    def test_possible_handoffs_only_include_shared_boundary_spells(self) -> None:
        self.combos_path.write_text(
            json.dumps(
                {
                    "combos": [
                        {"name": "Source", "steps": ["Fulgur", "Jugement"]},
                        {"name": "Different spell", "steps": ["Rafale", "Uppercut"]},
                        {"name": "Shared spell", "steps": ["Jugement", "Fulgur"]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        engine = ComboEngine(self.catalog, str(self.combos_path))

        handoffs = engine.get_possible_handoffs()
        handoff_pairs = {
            (handoff.source_combo, handoff.target_combo)
            for handoff in handoffs
        }

        self.assertIn(("Source", "Shared spell"), handoff_pairs)
        self.assertNotIn(("Source", "Different spell"), handoff_pairs)
        shared = next(
            handoff
            for handoff in handoffs
            if handoff.source_combo == "Source"
            and handoff.target_combo == "Shared spell"
        )
        self.assertEqual(shared.cost, "1PA")
        self.assertEqual([spell.name for spell in shared.bridge_spells], ["Jugement"])

    def test_next_handoffs_follow_the_combo_currently_in_progress(self) -> None:
        self.combos_path.write_text(
            json.dumps(
                {
                    "combos": [
                        {"name": "Alpha", "cost_steps": ["2PA", "1PM"]},
                        {"name": "Bêta", "cost_steps": ["1PM", "3PA"]},
                        {"name": "Gamma", "cost_steps": ["3PA", "1PW"]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        engine = ComboEngine(self.catalog, str(self.combos_path))
        for spell_name in ("Ébranler", "Éventrail", "Fulgur"):
            spell = self.catalog.find_by_name(spell_name)
            self.assertIsNotNone(spell)
            spell.in_action_bar = True

        self.assertEqual(
            {
                (handoff.source_combo, handoff.target_combo)
                for handoff in engine.get_next_possible_handoffs()
            },
            {("Alpha", "Bêta"), ("Bêta", "Gamma")},
        )
        sequence_names = [
            [sequence[0].source_combo]
            + [handoff.target_combo for handoff in sequence]
            for sequence in engine.get_possible_handoff_sequences()
        ]
        self.assertIn(["Alpha", "Bêta", "Gamma"], sequence_names)

        engine.register_spell(self.catalog.find_by_name("Ébranler"))
        self.assertEqual(
            {
                (handoff.source_combo, handoff.target_combo)
                for handoff in engine.get_next_possible_handoffs()
            },
            {("Alpha", "Bêta")},
        )
        self.assertEqual(
            [
                [sequence[0].source_combo]
                + [handoff.target_combo for handoff in sequence]
                for sequence in engine.get_next_possible_handoff_sequences()
            ],
            [["Alpha", "Bêta", "Gamma"]],
        )

        engine.register_spell(self.catalog.find_by_name("Éventrail"))
        self.assertEqual(
            {
                (handoff.source_combo, handoff.target_combo)
                for handoff in engine.get_next_possible_handoffs()
            },
            {("Bêta", "Gamma")},
        )
        self.assertEqual(engine.get_next_possible_handoff_sequences(), [])

        engine.register_spell(self.catalog.find_by_name("Fulgur"))
        self.assertEqual(engine.get_next_possible_handoffs(), [])

    def test_next_spell_suggestions_only_show_action_bar_spells(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["2PA", "3PA"]}
        )
        selected_first = self.catalog.find_by_name("Ébranler")
        unselected_first = self.catalog.find_by_name("Posture")
        selected_next = self.catalog.find_by_name("Jabs")
        unselected_next = self.catalog.find_by_name("Fulgur")
        self.assertIsNotNone(selected_first)
        self.assertIsNotNone(unselected_first)
        self.assertIsNotNone(selected_next)
        self.assertIsNotNone(unselected_next)

        selected_first.in_action_bar = True
        unselected_first.in_action_bar = False
        selected_next.in_action_bar = True
        unselected_next.in_action_bar = False

        starting_spells = engine.get_all_possible_next_spells()["alternatives"]
        self.assertIn("Ébranler", [spell.name for spell in starting_spells])
        self.assertNotIn("Posture", [spell.name for spell in starting_spells])

        engine.register_spell(selected_first)
        continuation_spells = engine.get_all_possible_next_spells()["direct"]
        self.assertIn("Jabs", [spell.name for spell in continuation_spells])
        self.assertNotIn("Fulgur", [spell.name for spell in continuation_spells])

    def test_preferred_elements_are_sorted_first_without_hiding_other_spells(self) -> None:
        engine = self.make_engine(
            {"name": "Priorité élémentaire", "cost_steps": ["3PA"]}
        )
        engine.set_preferred_elements(["Terre"])

        candidates = engine.get_all_possibilities()[0].candidate_spells_per_step[0]
        elements = [spell.element for spell in candidates]

        self.assertIn("Terre", elements)
        self.assertIn("Feu", elements)
        first_other_element = next(
            index for index, element in enumerate(elements) if element != "Terre"
        )
        self.assertTrue(
            all(element == "Terre" for element in elements[:first_other_element])
        )
        self.assertIn("Fulgur", [spell.name for spell in candidates])

    def test_non_combo_spells_are_not_suggested_or_counted(self) -> None:
        excluded_spells = {
            "bond": "4PA",
            "etendard_de_bravoure": "2PA",
            "focus": "2PA",
            "vertu": "2PA",
            "amplification": "2PM",
            "duel": "1PA",
            "posture": "2PA",
            "heure_de_gloire": "3PA",
            "maitrise_d_armes": "2PA",
        }
        for spell_id, cost in excluded_spells.items():
            with self.subTest(spell=spell_id):
                spell = next(
                    item for item in self.catalog.spells if item.spell_id == spell_id
                )
                spell.in_action_bar = True
                engine = self.make_engine(
                    {"name": "Combo excluant ce sort", "cost_steps": [cost]}
                )

                suggestions = engine.get_all_possible_next_spells()["alternatives"]
                self.assertNotIn(spell, suggestions)

                engine.register_spell(spell)
                self.assertFalse(engine.get_all_possibilities()[0].is_completed)

    def test_combo_eligibility_survives_catalog_save(self) -> None:
        catalog_path = Path(self.temp_dir.name) / "iop_spells.json"
        catalog_path.write_bytes((BASE_DIR / "iop_spells.json").read_bytes())
        catalog = SpellCatalog(str(catalog_path))
        catalog.save()
        reloaded = SpellCatalog(str(catalog_path))

        for spell_id in (
            "bond",
            "etendard_de_bravoure",
            "focus",
            "vertu",
            "amplification",
            "duel",
            "posture",
            "heure_de_gloire",
            "maitrise_d_armes",
        ):
            with self.subTest(spell=spell_id):
                spell = next(item for item in reloaded.spells if item.spell_id == spell_id)
                self.assertFalse(spell.combo_eligible)

    def test_named_combo_steps_filter_spells_and_match_in_order(self) -> None:
        engine = self.make_engine(
            {"name": "Suite nommée", "steps": ["Fulgur", "Jugement"]}
        )

        self.assertEqual(
            [spell.name for spell in engine.get_all_possibilities()[0].candidate_spells_per_step[0]],
            ["Fulgur"],
        )

        engine.register_spell(self.catalog.find_by_name("Fulgur"))
        self.assertTrue(engine.get_all_possibilities()[0].is_active_continuation)
        engine.register_spell(self.catalog.find_by_name("Jugement"))
        self.assertTrue(engine.get_all_possibilities()[0].is_completed)

    def test_resolver_lists_spells_used_by_configured_combos(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["3PA", "1PA"]}
        )
        resolver = UsabilityResolver(ActionBarBridge(self.catalog), engine)

        report = resolver.resolve(pa=12, pm=6, pw=6)

        available_names = [
            spell.name
            for spell in report.usable_combo_spells + report.usable_other_spells
        ]
        self.assertIn("Fulgur", available_names)
        self.assertIn("Jugement", available_names)

    def test_spell_detection_requires_name_boundaries(self) -> None:
        self.assertIsNone(self.catalog.detect_spell_in_text("GrandJabster approche"))
        self.assertEqual(
            self.catalog.detect_spell_in_text("Le sort Jabs est lancé").name,
            "Jabs",
        )

    def test_player_spell_detection_ignores_enemy_charge_and_requires_exact_name(self) -> None:
        enemy_line = (
            "INFO 17:29:57,603 [AWT-EventQueue-0] - "
            "[Information (combat)] Chef de Guerre Bouftou lance le sort Charge Cornue"
        )
        player_line = (
            "INFO 17:30:44,100 [AWT-EventQueue-0] - "
            "[Information (combat)] Stuhi-Deta lance le sort Épée céleste (Critiques)"
        )
        own_charge_line = (
            "INFO 17:30:44,100 [AWT-EventQueue-0] - "
            "[Information (combat)] Stuhi-Deta lance le sort Charge"
        )

        self.assertIsNone(
            self.catalog.detect_player_spell_in_text(enemy_line, "Stuhi-Deta")
        )
        self.assertEqual(
            self.catalog.detect_player_spell_in_text(player_line, "Stuhi-Deta").name,
            "Épée Céleste",
        )
        self.assertEqual(
            self.catalog.detect_player_spell_in_text(
                own_charge_line, "Stuhi-Deta"
            ).name,
            "Charge",
        )
        self.assertIsNone(
            self.catalog.detect_player_spell_in_text(player_line, "Autre Iop")
        )
        self.assertIsNone(
            self.catalog.detect_player_spell_in_text(player_line, "Deta")
        )

    def test_turn_end_message_recognizes_reported_seconds_variants(self) -> None:
        self.assertTrue(
            self.catalog.is_turn_end_message(
                "[Information (combat)] 52 secondes reportées pour le tour suivant."
            )
        )
        self.assertTrue(
            self.catalog.is_turn_end_message(
                "[Information (combat)] 0 seconde reportée pour le tour suivant."
            )
        )
        self.assertFalse(
            self.catalog.is_turn_end_message(
                "[Information (combat)] 52 secondes restantes dans le tour."
            )
        )

    def test_combat_end_message_recognizes_french_end_states(self) -> None:
        self.assertTrue(
            self.catalog.is_combat_end_message(
                "[Information (combat)] Le combat est terminé."
            )
        )
        self.assertTrue(
            self.catalog.is_combat_end_message(
                "[Information (combat)] Victoire !"
            )
        )
        self.assertFalse(
            self.catalog.is_combat_end_message(
                "[Information (combat)] Le combat commence."
            )
        )

    def test_combo_progress_is_cleared_at_end_of_turn(self) -> None:
        engine = self.make_engine(
            {"name": "Suite de test", "cost_steps": ["3PA", "1PA"]}
        )
        self.assertFalse(engine.end_player_turn())

        engine.register_spell(self.catalog.find_by_name("Fulgur"))
        self.assertTrue(engine.get_all_possibilities()[0].is_active_continuation)
        self.assertTrue(engine.end_player_turn())
        self.assertEqual(engine.history, [])
        self.assertFalse(engine.get_all_possibilities()[0].is_active_continuation)

        engine.register_spell(self.catalog.find_by_name("Jugement"))
        possibility = engine.get_all_possibilities()[0]
        self.assertFalse(possibility.is_active_continuation)
        self.assertFalse(possibility.is_completed)


if __name__ == "__main__":
    unittest.main()
