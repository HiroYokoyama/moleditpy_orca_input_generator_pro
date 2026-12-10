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
        assert "QMAtoms {0:1} end" in content
        assert "Charge_Total 0" in content
        assert "Mult_Total 1" in content

    def test_custom_qm2_method(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_qm2_combo.setCurrentText(oniom_mod.CUSTOM_QM2_KEYWORD)
        dialog.oniom_custom_edit.setText("PBE D3BJ")
        dialog.oniom_custom_basis_edit.setText("def2-SVP def2/J")
        dialog.oniom_atoms_edit.setText("0")
        content = dialog.generate_input_content()
        assert "! QM/QM2" in content
        assert 'QM2CUSTOMMETHOD "PBE D3BJ"' in content
        assert 'QM2CUSTOMBASIS "def2-SVP def2/J"' in content
        settings, _rows, _notes = input_loading_mod.parse_input(content, "orca")
        assert settings["oniom_custom_basis"] == "def2-SVP def2/J"
        # Built-in QM2 methods write no custom lines.
        dialog.oniom_qm2_combo.setCurrentText("QM/XTB")
        assert "QM2CUSTOM" not in dialog.generate_input_content()

    def test_no_block_when_disabled_or_no_atoms(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_atoms_edit.setText("0-1")
        assert "%qmmm" not in dialog.generate_input_content()
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("")
        assert "%qmmm" not in dialog.generate_input_content()

    def open_layers(self, dialog):
        layer_dialog = dialog.open_oniom_layer_dialog()
        self.addCleanup(layer_dialog.close)
        return layer_dialog

    def test_picking_molecule_and_atom_modes(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.oniom_enable.setChecked(True)
        layers = self.open_layers(dialog)
        layers.on_atom_picked(0)
        group = oniom_mod.connected_group(mol, 0)
        assert dialog.oniom_qm_atoms == group
        other = next(i for i in range(mol.GetNumAtoms()) if i not in group)
        layers.on_atom_picked(other)
        assert dialog.oniom_qm_atoms == group | oniom_mod.connected_group(mol, other)
        layers.on_atom_picked(0)
        assert dialog.oniom_qm_atoms == oniom_mod.connected_group(mol, other)
        layers.mode_combo.setCurrentIndex(1)
        dialog.oniom_atoms_edit.setText("0-1")
        layers.on_atom_picked(2)
        assert dialog.oniom_qm_atoms == {0, 1, 2}
        layers.on_atom_picked(2)
        assert dialog.oniom_qm_atoms == {0, 1}
        assert "QM region" in layers.status_label.text()
        assert not layers.target_combo.isVisibleTo(layers)

    def test_layer_dialog_picker_eventfilter_is_used(self):
        # QDialog must not shadow the mixin's eventFilter, or 3D clicks
        # never reach on_atom_picked.
        oniom_dialog_mod = importlib.import_module(
            f"{main_dialog_mod.__package__}.oniom_dialog"
        )
        mixins_mod = importlib.import_module(f"{main_dialog_mod.__package__}.mixins")
        assert (
            oniom_dialog_mod.OniomLayerDialog.eventFilter
            is mixins_mod.Dialog3DPickingMixin.eventFilter
        )

    def test_empty_click_keeps_region(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.oniom_enable.setChecked(True)
        dialog.oniom_atoms_edit.setText("0-1")
        self.open_layers(dialog).clear_selection()
        assert dialog.oniom_qm_atoms == {0, 1}

    def test_disabling_oniom_closes_layer_dialog(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        dialog.oniom_enable.setChecked(True)
        layers = self.open_layers(dialog)
        assert layers.isVisible()
        dialog.oniom_enable.setChecked(False)
        assert not layers.isVisible()

    def test_color_and_reset_use_batch_api(self):
        from unittest.mock import MagicMock, patch

        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        context = MagicMock()
        with patch.object(dialog, "_plugin_context", return_value=context):
            dialog.oniom_enable.setChecked(True)
            dialog.oniom_atoms_edit.setText("0")
            dialog.oniom_color_layers()
            colors = context.set_atom_colors.call_args[0][0]
            assert colors[0] == dialog.LAYER_COLORS["H"]
            assert colors[1] == dialog.LAYER_COLORS["L"]
            assert len(colors) == mol.GetNumAtoms()
            # Colors follow later edits until Reset.
            dialog.oniom_atoms_edit.setText("0-1")
            assert (
                context.set_atom_colors.call_args[0][0][1] == dialog.LAYER_COLORS["H"]
            )
            dialog.oniom_reset_colors()
            reset = context.set_atom_colors.call_args[0][0]
            assert set(reset) == set(range(mol.GetNumAtoms()))
            assert all(value is None for value in reset.values())
            calls = context.set_atom_colors.call_count
            dialog.oniom_atoms_edit.setText("0-2")
            assert context.set_atom_colors.call_count == calls

    def test_panel_sits_above_second_job(self):
        dialog = self.make_dialog(mol=_make_two_fragments())
        layout = dialog.oniom_group.parentWidget().layout()
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        position = widgets.index(dialog.oniom_group)
        assert widgets[position + 1].title().startswith("Second Job")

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
        assert "QMAtoms {0} end" in content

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

    def _fake_view(self, positions):
        """A host 3D view stand-in whose display projection is (x, y)."""
        from unittest.mock import MagicMock

        main_window = MagicMock()
        v3d = main_window.view_3d_manager
        v3d.atom_positions_3d = positions
        renderer = v3d.plotter.renderer
        state = {}
        renderer.SetWorldPoint.side_effect = lambda x, y, z, w: state.update(p=(x, y))
        renderer.GetDisplayPoint.side_effect = lambda: (*state["p"], 0.0)
        return main_window

    def test_box_selection_adds_to_qm_region(self):
        import types

        mol = _make_two_fragments()
        n = mol.GetNumAtoms()
        positions = [(10, 10, 0)] + [(500 + i, 500, 0) for i in range(1, n)]
        dialog = self.make_dialog(mol=mol)
        dialog.main_window = self._fake_view(positions)
        dialog.oniom_enable.setChecked(True)
        layers = self.open_layers(dialog)
        layers.mode_combo.setCurrentIndex(1)
        box = types.SimpleNamespace(viewport=(0, 0, 40, 40))
        layers.on_rectangle_picked(box)
        assert dialog.oniom_qm_atoms == {0}
        layers.on_rectangle_picked(box)
        assert dialog.oniom_qm_atoms == {0}
        layers.mode_combo.setCurrentIndex(0)
        layers.on_rectangle_picked(box)
        assert dialog.oniom_qm_atoms == oniom_mod.connected_group(mol, 0)
        layers.on_rectangle_picked(types.SimpleNamespace(viewport=(0, 0, 3, 3)))
        assert dialog.oniom_qm_atoms == oniom_mod.connected_group(mol, 0)

    def test_box_mode_swaps_picker_and_restores_style(self):
        mol = _make_two_fragments()
        dialog = self.make_dialog(mol=mol)
        dialog.main_window = self._fake_view([(0, 0, 0)] * mol.GetNumAtoms())
        dialog.oniom_enable.setChecked(True)
        layers = self.open_layers(dialog)
        plotter = dialog.main_window.view_3d_manager.plotter
        original_style = plotter.interactor.GetInteractorStyle.return_value
        layers.box_btn.setChecked(True)
        plotter.interactor.removeEventFilter.assert_called_with(layers)
        plotter.enable_rectangle_picking.assert_called_once()
        layers.close()
        assert not layers.box_btn.isChecked()
        plotter.disable_picking.assert_called()
        assert plotter.iren.style is original_style
