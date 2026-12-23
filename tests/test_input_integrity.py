"""What the user set must reach the written input.

Header text of %-blocks, the molecule as it is when the file is saved, the
ONIOM total charge, the correlation fitting basis and the solvent.

The block tests load orca_blocks.py and oniom.py directly (no Qt needed). The dialog tests
reuse the real-Qt module copies from test_main_dialog_extended and skip where
real PySide6/RDKit are unavailable.
"""

import os
import re
import sys
import unittest
from unittest.mock import MagicMock, patch

from .test_blocks_tab import B, _load

oniom = _load("_oniom_under_test", "oniom.py")

try:
    from .test_main_dialog_extended import (
        _make_water,
        _real_module,
        _RealDialogTestCase,
        keyword_builder_mod,
        main_dialog_mod,
    )
except BaseException:  # real PySide6/RDKit unavailable (module skips itself)
    main_dialog_mod = None

BLOCKS = {
    "smd": '%cpcm smd true\n  SMDsolvent "water"\nend',
    "smd, comment": '%cpcm smd true  # on until the end\n  SMDsolvent "water"\nend',
    "tddft": "%tddft nroots 20\n  tda false\nend",
    "end behind the last setting": "%tddft nroots 20\n  tda false end",
    "casscf": "%casscf nel 6\n  norb 6\nend",
    "single setting": "%scf MaxIter 300\nend",
    "inhess": '%geom inhess read\n  inhessname "h2o.hess"\nend',
    "constraints": "%geom Constraints\n  { B 0 1 1.25 C }\n  end\nend",
    "constraints, not indented": "%geom Constraints\n{ B 0 1 1.25 C }\nend\nend",
    "constraints, end on the entry": "%geom Constraints\n  { B 0 1 C } end\nend",
    "constraints, both ends": "%geom Constraints\n  { B 0 1 C } end end",
    "constraints, then a setting": (
        "%geom Constraints { B 0 1 C } end\n  invertConstraints true\nend"
    ),
    "constraints, one line": "%geom Constraints { B 0 1 C } end end",
    "constraints, block end missing": "%geom Constraints { B 0 1 C } end",
    "setting, then constraints": (
        "%geom Calc_Hess true Constraints\n  { B 0 1 C }\n  end\nend"
    ),
    "scan": "%geom Scan\n  B 0 1 = 1.0, 2.0, 10\n  end\nend",
    "basis": '%basis newgto O "def2-TZVP" end\n  newgto H "def2-SVP" end\nend',
    "basis, one line": '%basis newgto O "def2-TZVP" end newgto H "SVP" end end',
    "frag": "%frag Definition\n  1 {0 1} end\n  2 {2 3} end\n  end\nend",
    "fragments, one line": "%geom Fragments 1 {0 1} end 2 {2 3} end end end",
    "unknown group": "%eprnmr Foo {1 2} end\n  gtensor true\nend",
    "mrci": "%mrci newblock 1 *\n    refs cas(2,2) end\n    nroots 5\n  end\nend",
    "value named like a group": "%method RunTyp Scan\nend",
}
NEXT = "%rel order 2 end"


def _words(text):
    """The words ORCA reads: no comments, no layout."""
    text = re.sub(r'("[^"]*")|#.*', lambda m: m[1] or "", text)
    return re.sub(r"([{}])", r" \1 ", text).lower().split()


class TestBlockHeaderText(unittest.TestCase):
    """'%name setting' on the first line is part of the block."""

    def test_iter_blocks_keeps_every_word(self):
        for label, block in BLOCKS.items():
            with self.subTest(label):
                written = [
                    "\n".join([f"%{name}", *(ln for u in units for ln in u), "end"])
                    for name, _header, units in B.iter_blocks(f"{block}\n{NEXT}")
                ]
                self.assertEqual(_words(written[0]), _words(block))
                self.assertEqual(written[1:], ["%rel\norder 2\nend"])

    def test_two_blocks_on_one_line(self):
        text = "%scf maxiter 200 end %tddft nroots 4\n  tda false\nend"
        blocks = [(name, units) for name, _, units in B.iter_blocks(text)]
        self.assertEqual(
            blocks,
            [
                ("scf", [["maxiter 200"]]),
                ("tddft", [["nroots 4"], ["  tda false"]]),
            ],
        )

    def test_groups_on_one_line_are_separate_units(self):
        text = "%geom Constraints { B 0 1 C } end Scan B 1 2 = 1, 2, 5 end end"
        units = next(B.iter_blocks(text))[2]
        self.assertEqual(
            units, [["Constraints { B 0 1 C } end"], ["Scan B 1 2 = 1, 2, 5 end"]]
        )

    def test_templates_are_read_to_their_own_end(self):
        for template in B.BLOCK_TEMPLATES:
            with self.subTest(template.name):
                names = [n for n, _, _ in B.iter_blocks(f"{template.text}\n{NEXT}")]
                self.assertEqual(names[-1], "rel")

    def test_atom_numbers_are_recognised(self):
        self.assertTrue(B.has_atom_numbers(BLOCKS["constraints"]))
        self.assertTrue(B.has_atom_numbers(BLOCKS["scan"]))
        self.assertFalse(B.has_atom_numbers(BLOCKS["tddft"]))

    def test_qmmm_settings_after_a_split_atom_list_are_read(self):
        block = "%qmmm QMAtoms\n  {0:2}\n  end\n  Charge_Total -1\nend"
        self.assertEqual(oniom.parse_qmmm_block(block)["charge_total"], -1)
        self.assertEqual(oniom.strip_qmmm_block(block), "")


class TestCompoundTemplate(unittest.TestCase):
    def test_dlpno_step_has_a_fitting_basis(self):
        text = next(t.text for t in B.BLOCK_TEMPLATES if "compound" in t.name)
        self.assertIn("! DLPNO-CCSD(T) def2-TZVP def2-TZVP/C", text)


if main_dialog_mod is not None:

    class _DialogCase(_RealDialogTestCase):
        def setUp(self):
            super().setUp()
            # The dialog imports from these at run time; other test modules may
            # have left stubs under their names.
            names = ("PySide6", "PySide6.QtCore", "PySide6.QtGui")
            names += ("PySide6.QtWidgets", "rdkit", "rdkit.Chem")
            modules = {name: _real_module(name) for name in names}
            patches = [patch.dict(sys.modules, modules)]
            for name in names:
                parent, _, child = name.rpartition(".")
                if parent:
                    patches.append(patch.object(modules[parent], child, modules[name]))
            for item in patches:
                item.start()
                self.addCleanup(item.stop)
            self.live = _make_water()

        def make_dialog(self, state=None, **kwargs):
            dialog = self._make_dialog(persistent_settings=state, **kwargs)
            self.addCleanup(dialog.deleteLater)
            return dialog

        def open(self, state=None, **kwargs):
            return self.make_dialog(
                {} if state is None else state,
                mol=self.live,
                get_molecule=lambda: self.live,
                **kwargs,
            )

        def path(self, name="job.inp"):
            return os.path.join(self._tmpdir, name)

        def saved(self, name="job.inp"):
            with open(self.path(name), encoding="utf-8") as handle:
                return handle.read()

        def save(self, dialog, name="job.inp"):
            target = self.path(name) if name else ""
            with patch.object(
                main_dialog_mod.QFileDialog,
                "getSaveFileName",
                return_value=(target, ""),
            ):
                dialog.save_file()

        def move_atom(self, z=4.321):
            mol = _real_module("rdkit.Chem").Mol(self.live)
            mol.GetConformer().SetAtomPosition(0, (0.0, 0.0, z))
            self.live = mol

        def smiles(self, smiles):
            chem = _real_module("rdkit.Chem")
            mol = chem.AddHs(chem.MolFromSmiles(smiles))
            _real_module("rdkit.Chem.AllChem").EmbedMolecule(mol, randomSeed=7)
            self.live = mol

    class TestHeaderTextReachesTheInput(_DialogCase):
        def test_typed_blocks_before_and_after_the_coordinates(self):
            for label, block in BLOCKS.items():
                for box in ("adv_edit", "post_adv_edit"):
                    with self.subTest(label, box=box):
                        dialog = self.open()
                        getattr(dialog, box).setPlainText(f"{block}\n{NEXT}")
                        text = dialog.preview_text.toPlainText()
                        name = _words(block)[0]
                        written = text[text.index(name) :].split("\n\n")[0]
                        self.assertEqual(sorted(_words(written)), sorted(_words(block)))
                        self.assertIn("%rel\norder 2\nend", text)

        def test_load_reset_save_is_the_same_calculation(self):
            head = "! B3LYP def2-SVP CPCM Opt\n%maxcore 2000\n"
            xyz = "* xyz 0 1\n  O 0.000000 0.000000 0.000000\n*\n"
            for label, block in BLOCKS.items():
                for text in (
                    f"{head}{block}\n{NEXT}\n{xyz}",
                    f"{head}{xyz}{block}\n{NEXT}\n",
                ):
                    with self.subTest(label, text=text):
                        with open(self.path("in.inp"), "w", encoding="utf-8") as f:
                            f.write(text)
                        dialog = self.make_dialog({})
                        self.assertTrue(dialog.load_input_file(self.path("in.inp")))
                        dialog.refresh_input_preview()
                        once = dialog.preview_text.toPlainText()
                        self.assertEqual(sorted(_words(once)), sorted(_words(text)))
                        self.assertEqual(
                            dialog.consolidate_orca_blocks(once), once, "second pass"
                        )

        def test_a_later_nroots_replaces_only_nroots(self):
            out = main_dialog_mod.OrcaSetupDialogPro.consolidate_orca_blocks(
                None, "%tddft nroots 20 tda false\nend\n%tddft\n  NRoots 5\nend"
            )
            self.assertEqual(
                sorted(_words(out)),
                sorted(["%tddft", "nroots", "5", "tda", "false", "end"]),
            )

        def test_builder_apply_keeps_the_block(self):
            for label, block in BLOCKS.items():
                with self.subTest(label):
                    dialog = self.open()
                    builder = keyword_builder_mod.OrcaKeywordBuilderDialog(
                        None, f"! B3LYP def2-SVP Opt\n{block}"
                    )
                    self.addCleanup(builder.deleteLater)
                    dialog.keywords_edit.setPlainText(builder.get_route())
                    text = dialog.preview_text.toPlainText()
                    name = _words(block)[0]
                    written = text[text.index(name) :].split("\n\n")[0]
                    self.assertLessEqual(set(_words(block)), set(_words(written)))
                    self.assertEqual(
                        _words(written).count("end") - _words(block).count("end"), 0
                    )

        def rebuilt(self, block, change=None):
            """The block text after Apply, and after opening and applying again."""
            builder = keyword_builder_mod.OrcaKeywordBuilderDialog(
                None, f"! B3LYP def2-SVP Opt\n{block}"
            )
            self.addCleanup(builder.deleteLater)
            if change:
                change(builder)
            once = builder.get_route()
            builder.parse_route(once)
            merge = main_dialog_mod.OrcaSetupDialogPro.consolidate_orca_blocks
            texts = [merge(None, text) for text in (once, builder.get_route())]
            self.assertEqual(_words(texts[0]), _words(texts[1]))
            return _words(texts[0])

        def test_new_roots_win_over_the_header_line(self):
            for block in (
                "%tddft nroots 20 tda false\n  dosoc true\nend",
                "%tddft nroots 20 # many\n  tda false\n  dosoc true\nend",
            ):
                with self.subTest(block):
                    words = self.rebuilt(block, lambda b: b.tddft_nroots.setValue(30))
                    self.assertEqual(words[words.index("nroots") + 1], "30")
                    self.assertEqual(words[words.index("tda") + 1], "false")
                    self.assertIn("dosoc", words)
                    for name in ("nroots", "tda"):
                        self.assertEqual(words.count(name), 1)

        def test_groups_are_not_doubled(self):
            for block in (
                "%geom Constraints { B 0 1 C } end Scan B 1 2 = 1, 2, 5 end end",
                "%geom Scan # C-O\n  B 1 2 = 1, 2, 5\n  end\nend",
            ):
                with self.subTest(block):
                    self.assertEqual(self.rebuilt(block).count("scan"), 1)

    class TestMoleculeEditedWhileOpen(_DialogCase):
        """The window is not modal: the host's molecule changes behind it."""

        def test_save_writes_the_moved_atom(self):
            dialog = self.open()
            self.move_atom()
            self.save(dialog)
            self.assertIn("4.321", self.saved())
            self.assertEqual(self.saved(), dialog.preview_text.toPlainText())

        def test_save_writes_new_atoms_and_their_charge(self):
            dialog = self.open()
            self.smiles("CC(=O)[O-]")
            self.save(dialog)
            block = self.saved().split("* xyz ")[1].splitlines()
            self.assertEqual(block[0], "-1 1")
            self.assertEqual(block.index("*"), 8)

        def test_ctrl_s_writes_the_moved_atom(self):
            dialog = self.open()
            self.save(dialog)
            self.move_atom()
            dialog._on_ctrl_s()
            self.assertIn("4.321", self.saved())
            self.assertFalse(dialog._is_modified())

        def test_submit_saves_the_moved_atom_first(self):
            dialog = self.open()
            self.save(dialog)
            self.move_atom()
            submit = MagicMock(return_value=True)
            with (
                patch.object(main_dialog_mod.cluster_link, "submit_to_cluster", submit),
                patch.object(
                    main_dialog_mod.QFileDialog,
                    "getSaveFileName",
                    return_value=(self.path(), ""),
                ),
            ):
                dialog.submit_to_cluster()
            self.assertIn("4.321", self.saved())
            submit.assert_called_once()

        def test_cancelled_save_does_not_submit_the_old_file(self):
            dialog = self.open()
            self.save(dialog)
            self.move_atom()
            submit = MagicMock(return_value=True)
            with (
                patch.object(main_dialog_mod.cluster_link, "submit_to_cluster", submit),
                patch.object(
                    main_dialog_mod.QFileDialog,
                    "getSaveFileName",
                    return_value=("", ""),
                ),
            ):
                dialog.submit_to_cluster()
            submit.assert_not_called()

        def activate(self, dialog):
            core = _real_module("PySide6.QtCore")
            with patch.object(dialog, "isVisible", return_value=True):
                dialog.event(core.QEvent(core.QEvent.Type.WindowActivate))

        def test_returning_to_the_window_shows_the_moved_atom(self):
            dialog = self.open()
            self.move_atom()
            self.activate(dialog)
            self.assertIn("4.321", dialog.preview_text.toPlainText())

        def test_returning_without_an_edit_changes_nothing(self):
            marked = MagicMock()
            dialog = self.open(mark_modified=marked)
            marked.reset_mock()
            self.activate(dialog)
            marked.assert_not_called()

        def test_typed_charge_is_kept_when_atoms_only_move(self):
            dialog = self.open()
            dialog.charge_spin.setValue(1)
            dialog.mult_spin.setValue(2)
            self.move_atom()
            self.save(dialog)
            self.assertIn("* xyz 1 2", self.saved())

        def test_hand_edited_text_is_kept(self):
            dialog = self.open()
            text = dialog.preview_text.toPlainText() + "# mine\n"
            dialog.preview_text.setPlainText(text)
            self.move_atom()
            self.activate(dialog)
            self.save(dialog)
            self.assertEqual(self.saved(), text)

        def test_other_atoms_point_out_typed_atom_numbers(self):
            dialog = self.open()
            dialog.adv_edit.setPlainText(BLOCKS["constraints"])
            self.move_atom()
            self.activate(dialog)
            self.assertTrue(dialog.input_notice.isHidden())
            self.smiles("CO")
            self.activate(dialog)
            self.assertFalse(dialog.input_notice.isHidden())
            self.assertIn("atom numbers", dialog.input_notice.text())

        def test_oniom_puts_the_new_charge_on_the_whole_system(self):
            self.smiles("CC(=O)[O-].O")
            dialog = self.open()
            dialog.oniom_enable.setChecked(True)
            dialog.oniom_qm_atoms = {4}
            dialog.charge_spin.setValue(0)
            self.smiles("CC(=O)O.O")
            dialog.follow_molecule()
            text = dialog.preview_text.toPlainText()
            self.assertIn("Charge_Total 0", text)
            self.assertIn("* xyz 0 1", text)

        def test_charge_is_read_again_when_oniom_is_switched(self):
            self.smiles("CC(=O)[O-].O")
            dialog = self.open()
            dialog.oniom_enable.setChecked(True)
            dialog.oniom_qm_atoms = {4}
            dialog.charge_spin.setValue(-2)
            self.smiles("CC(=O)O.O")
            dialog.follow_molecule()
            dialog.oniom_enable.setChecked(False)
            self.assertIn("* xyz 0 1", dialog.preview_text.toPlainText())
            self.smiles("CC(=O)[O-].O")
            dialog.follow_molecule()
            dialog.oniom_enable.setChecked(True)
            self.assertIn("Charge_Total -1", dialog.preview_text.toPlainText())

    class TestOniomTotalCharge(_DialogCase):
        def reopened(self, charge, before):
            state = {}
            dialog = self.open(state)
            dialog.oniom_enable.setChecked(True)
            dialog.oniom_qm_atoms = {0}
            dialog.oniom_total_charge_spin.setValue(charge)
            dialog.update_preview()
            again = self.make_dialog({}, mol=self.live)
            again.oniom_total_charge_spin.setValue(before)
            again._apply_oniom_settings(state)
            again.update_preview()
            return again.preview_text.toPlainText()

        def test_negative_and_zero_totals_come_back(self):
            self.assertIn("Charge_Total -1", self.reopened(-1, 0))
            self.assertIn("Charge_Total 0", self.reopened(0, 2))

        def test_loaded_file_keeps_the_total_after_reset(self):
            text = (
                "! QM/XTB B3LYP def2-SVP\n%qmmm\n  Charge_Total -1\n"
                "  Mult_Total 1\n  QMAtoms {0} end\nend\n"
                "* xyz 0 1\nO 0 0 0\nH 0 0 1\nH 0 1 0\n*\n"
            )
            dialog = self.make_dialog({})
            dialog.restore_input_text(text)
            dialog.refresh_input_preview()
            self.assertIn("Charge_Total -1", dialog.preview_text.toPlainText())

    class _BuilderCase(_DialogCase):
        def builder(self, route, **kwargs):
            builder = keyword_builder_mod.OrcaKeywordBuilderDialog(
                None, route, **kwargs
            )
            self.addCleanup(builder.deleteLater)
            return builder

        def route(self, route, **kwargs):
            """The '!' line after Apply; applying again must not change it."""
            text = self.builder(route, **kwargs).get_route()
            self.assertEqual(self.builder(text, **kwargs).get_route(), text)
            return text.splitlines()[0]

        def fitting(self, route, **kwargs):
            return [
                word
                for word in self.route(route, **kwargs).split()
                if word.lower().endswith(("/c", "-mp2fit")) or word == "AutoAux"
            ]

    class TestCorrelationFittingBasis(_BuilderCase):
        def test_matching_basis_is_added(self):
            for route, expected in (
                ("! DLPNO-CCSD(T) def2-TZVP", "def2-TZVP/C"),
                ("! DLPNO-CCSD(T) def2-TZVP RI", "def2-TZVP/C"),
                ("! STEOM-DLPNO-CCSD def2-SVP", "def2-SVP/C"),
                ("! RI-MP2 cc-pVTZ", "cc-pVTZ/C"),
                ("! HFLD aug-cc-pVDZ", "aug-cc-pVDZ/C"),
                ("! OO-RI-MP2 aug-cc-pVDZ", "aug-cc-pVDZ/C"),
                ("! B2PLYP def2-TZVPP RIJCOSX Def2/J", "def2-TZVPP/C"),
                ("! PWPB95 def2-QZVPP D3BJ", "def2-QZVPP/C"),
                ("! RI-B2PLYP def2-TZVP", "def2-TZVP/C"),
                ("! DLPNO-CCSD(T)-F12 cc-pVTZ-F12", "cc-pVTZ-F12-MP2Fit"),
                ("! RI-MP2 6-31G*", "AutoAux"),
                ("! B2PLYP def2-QZVP RIJCOSX Def2/J", "AutoAux"),
            ):
                with self.subTest(route):
                    self.assertEqual(self.fitting(route), [expected])

        def test_autoaux_replaces_def2j(self):
            line = self.route("! B2PLYP 6-31G* RIJCOSX Def2/J")
            self.assertIn("RIJCOSX AutoAux", line)
            self.assertNotIn("Def2/J", line)

        def test_scf_fitting_basis_stays(self):
            line = self.route("! B2PLYP def2-TZVP RIJCOSX Def2/J")
            self.assertIn("RIJCOSX Def2/J def2-TZVP/C", line)

        def test_a_given_basis_is_the_only_one(self):
            for route, expected in (
                ("! RI-MP2 def2-TZVP def2-TZVP/C", "def2-TZVP/C"),
                ("! RI-MP2 def2-TZVP def2-QZVPP/C", "def2-QZVPP/C"),
                ("! RI-MP2 def2-TZVP AutoAux", "AutoAux"),
                ("! RI-MP2 def2-TZVP RIJCOSX def2/J cc-pVTZ/C", "cc-pVTZ/C"),
                ("! B2PLYP def2-TZVP def2-TZVP/C RIJCOSX def2/J", "def2-TZVP/C"),
            ):
                with self.subTest(route):
                    self.assertEqual(self.fitting(route), [expected])

        def test_a_basis_block_with_auxc_is_enough(self):
            block = '%basis\n  AuxC "def2-TZVPP/C"\nend'
            route = "! RI-MP2 def2-TZVP"
            self.assertEqual(self.fitting(f"{route}\n{block}"), [])
            self.assertEqual(self.fitting(route, blocks_text=block), [])
            comment = '%basis\n  # AuxC "def2-TZVPP/C"\nend'
            self.assertEqual(self.fitting(route, blocks_text=comment), ["def2-TZVP/C"])

        def test_other_methods_and_none_get_nothing(self):
            for route in (
                "! B3LYP def2-SVP RIJCOSX Def2/J Opt Freq",
                "! MP2 def2-TZVP",
                "! CCSD(T) cc-pVTZ",
                "! r2SCAN50 def2-TZVP",
                "! DLPNO-CCSD(T) Extrapolate(3/4,cc)",
            ):
                with self.subTest(route):
                    self.assertEqual(self.fitting(route), [])
            builder = self.builder("! RI-MP2 def2-TZVP")
            builder.aux_basis.setCurrentText("None")
            self.assertNotIn("/C", builder.get_route())

        def test_it_follows_the_method_and_the_basis(self):
            builder = self.builder("! RI-MP2 def2-TZVP")
            builder.basis_set.setCurrentText("def2-QZVPP")
            self.assertIn("def2-QZVPP def2-QZVPP/C", builder.get_route())
            builder.method_name.setCurrentText("PBE0")
            self.assertNotIn("/C", builder.get_route())

        def test_default_second_job_has_one(self):
            dialog = self.open()
            dialog.second_job_enable.setChecked(True)
            second = dialog.preview_text.toPlainText().split("$new_job")[1]
            self.assertIn("! DLPNO-CCSD(T) def2-TZVP def2-TZVP/C TightSCF", second)

    class TestOneSolvent(_BuilderCase):
        def solvents(self, route):
            return [
                word
                for word in self.route(route).split()
                if word.upper().startswith(("CPC", "SMD", "ALPB"))
            ]

        def test_unlisted_solvent_is_the_only_one(self):
            for method, keyword in (
                ("B3LYP def2-SVP", "CPCM(Hexane)"),
                ("B3LYP def2-SVP", "SMD(1,1,1-trichloroethane)"),
                ("B3LYP def2-SVP", "CPCM(CH2Cl2)"),
                ("XTB2", "ALPB(Hexane)"),
                ("XTB2", "ALPB(CCl4)"),
            ):
                with self.subTest(keyword):
                    self.assertEqual(
                        self.solvents(f"! {method} {keyword} Opt"), [keyword]
                    )

        def test_input_that_already_has_two_keeps_the_typed_one(self):
            route = "! B3LYP def2-SVP CPCM(Water) CPCM(Hexane)"
            self.assertEqual(self.solvents(route), ["CPCM(Hexane)"])

        def test_old_smd_spelling_gives_one_keyword(self):
            route = "! B3LYP def2-SVP CPCM(Hexane) SMD"
            self.assertEqual(self.solvents(route), ["SMD(Hexane)"])

        def test_smd_block_gets_no_solvent_keyword(self):
            route = f"! B3LYP def2-SVP CPCM\n{BLOCKS['smd']}"
            self.assertEqual(self.solvents(route), ["CPCM"])

        def test_choosing_another_solvent_replaces_it(self):
            builder = self.builder("! B3LYP def2-SVP CPCM(Hexane)")
            builder.solvent.setCurrentText("Water")
            self.assertEqual(
                re.findall(r"CPCM\(\w+\)", builder.get_route()), ["CPCM(Water)"]
            )
