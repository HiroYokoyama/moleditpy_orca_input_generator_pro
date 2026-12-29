"""The host must know that the bonds of a loaded input come from the distances."""

from types import SimpleNamespace
from unittest import mock

import pytest

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("rdkit.Chem")

import orca_input_generator_pro as plugin  # noqa: E402
from orca_input_generator_pro import input_loading  # noqa: E402
from orca_input_generator_pro import main_dialog as DIALOGS  # noqa: E402

ROWS = [("O", 0.0, 0.0, 0.0), ("H", 0.96, 0.0, 0.0), ("H", -0.24, 0.93, 0.0)]


def test_loaded_molecule_is_marked():
    mol = input_loading.molecule_from_rows(ROWS)
    assert mol.GetNumBonds() == 2
    assert mol.GetIntProp("_xyz_skip_checks") == 1


def test_host_is_told_before_the_3d_mode(monkeypatch):
    host = SimpleNamespace(is_xyz_derived=False, windowTitle=lambda: "MoleditPy")
    seen = []
    context = mock.MagicMock(current_molecule=input_loading.molecule_from_rows(ROWS))
    context.get_main_window.return_value = host
    context.get_window.return_value = None
    context.enter_3d_viewer_mode.side_effect = lambda: seen.append(host.is_xyz_derived)
    monkeypatch.setattr(plugin, "_context", context)
    name = next(n for n in dir(DIALOGS) if n.endswith("SetupDialogPro"))
    with mock.patch.object(DIALOGS, name) as dialog:
        plugin.run(host)
    display = dialog.call_args.kwargs["display_molecule"]
    mol = input_loading.molecule_from_rows(ROWS)
    display(mol)
    assert context.current_molecule is mol
    assert seen == [True]
