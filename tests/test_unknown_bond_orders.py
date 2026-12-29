"""The host must know that the bonds of a loaded input come from the distances."""

import sys
from types import SimpleNamespace
from unittest import mock

import pytest

# Sibling test modules replace sys.modules["rdkit*"] with MagicMock instances;
# conftest stashed the genuine modules under "<name>__real". Note that
# hasattr(MagicMock(), "__file__") is True, so check for a real str path.
for _name in (
    "rdkit",
    "rdkit.Chem",
    "rdkit.Chem.AllChem",
    "rdkit.Chem.rdMolTransforms",
):
    _cur = sys.modules.get(_name)
    if _cur is not None and not isinstance(getattr(_cur, "__file__", None), str):
        _real = sys.modules.get(_name + "__real")
        if _real is not None:
            sys.modules[_name] = _real
if "rdkit" in sys.modules and "rdkit.Chem" in sys.modules:
    sys.modules["rdkit"].Chem = sys.modules["rdkit.Chem"]

pytest.importorskip("PySide6.QtWidgets")
_rdkit_mod = sys.modules.get("rdkit")
if _rdkit_mod is None or not isinstance(getattr(_rdkit_mod, "__file__", None), str):
    pytest.skip("requires real RDKit (host app dep)", allow_module_level=True)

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
