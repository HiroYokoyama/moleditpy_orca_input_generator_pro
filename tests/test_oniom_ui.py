"""Real-widget checks for the ONIOM (QM/QM2) panel in the main dialog."""

import importlib

# Importing the extended dialog tests first restores the genuine
# PySide6/RDKit modules that sibling test files replace with mocks.
from .test_main_dialog_extended import (
    AllChem,
    Chem,
    _RealDialogTestCase,
    main_dialog_mod,
)

input_loading_mod = importlib.import_module(
    f"{main_dialog_mod.__package__}.input_loading"
)
oniom_mod = importlib.import_module(f"{main_dialog_mod.__package__}.oniom")


def _make_two_fragments():
    mol = Chem.AddHs(Chem.MolFromSmiles("CC.O"))
    AllChem.EmbedMolecule(mol, randomSeed=5)
    return mol


class TestOniomPanel(_RealDialogTestCase):
    def make_dialog(self, **kwargs):
        dialog = self._make_dialog(**kwargs)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_generated_input_contains_qm_keyword_and_qmmm_block(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("0-1")
        content = dialog.generate_input_content()
        assert "! QM/XTB" in content
        assert "%qmmm" in content
        assert "QMATOMS {0:1} END" in content
        assert "Charge_Total 0" in content
        assert "Mult_Total 1" in content

    def test_custom_qm2_method(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_qm2_combo.setCurrentText(oniom_mod.CUSTOM_QM2_KEYWORD)
        dialog.oniom_custom_edit.setText("PBE D3BJ def2-SVP")
        dialog.oniom_atoms_edit.setText("0")
        content = dialog.generate_input_content()
        assert "! QM/QM2" in content
        assert 'QM2CUSTOMMETHOD "PBE D3BJ def2-SVP"' in content

    def test_no_block_when_disabled_or_no_atoms(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_atoms_edit.setText("0-1")
        assert "%qmmm" not in dialog.generate_input_content()
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("")
        assert "%qmmm" not in dialog.generate_input_content()

    def test_picking_molecule_and_atom_modes(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.on_atom_picked(0)
        group = oniom_mod.connected_group(mol, 0)
        assert dialog.oniom_qm_atoms == group
        other = next(i for i in range(mol.GetNumAtoms()) if i not in group)
        dialog.on_atom_picked(other)
        assert dialog.oniom_qm_atoms == group | oniom_mod.connected_group(mol, other)
        dialog.on_atom_picked(0)
        assert dialog.oniom_qm_atoms == oniom_mod.connected_group(mol, other)
        dialog.oniom_mode_atom.setChecked(True)
        dialog.oniom_atoms_edit.setText("0-1")
        dialog.on_atom_picked(2)
        assert dialog.oniom_qm_atoms == {0, 1, 2}
        dialog.on_atom_picked(2)
        assert dialog.oniom_qm_atoms == {0, 1}

    def test_picking_mixin_eventfilter_is_used(self):
        # QDialog must not shadow the mixin's eventFilter, or 3D clicks
        # never reach on_atom_picked.
        cls = type(self.make_dialog(mol=_make_two_fragments()))
        assert cls.eventFilter is main_dialog_mod.Dialog3DPickingMixin.eventFilter

    def test_empty_click_keeps_region(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("0-1")
        dialog.clear_selection()
        assert dialog.oniom_qm_atoms == {0, 1}

    def test_enable_seeds_whole_system_totals(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.charge_spin.setValue(-1)
        dialog.mult_spin.setValue(2)
        dialog.oniom_enable.setChecked(True)
        assert dialog.oniom_total_charge_spin.value() == -1
        assert dialog.oniom_total_mult_spin.value() == 2

    def test_out_of_range_atoms_are_not_written(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText(f"0, {mol.GetNumAtoms() + 5}")
        content = dialog.generate_input_content()
        assert "QMATOMS {0} END" in content

    def test_enabled_without_atoms_warns(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.oniom_enable.setChecked(True)
        content = dialog.generate_input_content()
        assert "%qmmm" not in content
        assert "no QM atoms are selected" in content

    def test_parse_recovers_oniom_settings(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_total_charge_spin.setValue(1)
        dialog.oniom_atoms_edit.setText("0-2")
        content = dialog.generate_input_content()
        settings, _rows, _notes = input_loading_mod.parse_input(content, "orca")
        assert settings["oniom_enabled"] is True
        assert settings["oniom_qm_atoms"] == [0, 1, 2]
        assert settings["oniom_qm2"] == "QM/XTB"
        assert settings["oniom_total_charge"] == 1
        assert "%qmmm" not in settings["adv"]

    def test_analytic_freq_warns_numfreq_does_not(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("0-1")
        dialog.keywords_edit.setPlainText("! B3LYP def2-SVP Opt Freq")
        assert "use NumFreq" in dialog.generate_input_content()
        dialog.keywords_edit.setPlainText("! B3LYP def2-SVP Opt NumFreq")
        assert "use NumFreq" not in dialog.generate_input_content()
