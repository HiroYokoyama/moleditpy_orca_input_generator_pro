"""Tests for the Qt-free ONIOM (QM/QM2) core module."""

import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), "..")))

# Sibling test modules replace sys.modules["rdkit*"] with mocks at import
# time; conftest stashed the genuine modules under "<name>__real".
for _name in ("rdkit", "rdkit.Chem", "rdkit.Chem.AllChem"):
    _cur = sys.modules.get(_name)
    if _cur is not None and not hasattr(_cur, "__file__"):
        _real = sys.modules.get(_name + "__real")
        if _real is not None:
            sys.modules[_name] = _real
if "rdkit" in sys.modules and "rdkit.Chem" in sys.modules:
    sys.modules["rdkit"].Chem = sys.modules["rdkit.Chem"]

import pytest

_rdkit_mod = sys.modules.get("rdkit")
if _rdkit_mod is None or not hasattr(_rdkit_mod, "__file__"):
    pytest.skip("requires real RDKit (host app dep)", allow_module_level=True)

from rdkit import Chem
from rdkit.Chem import AllChem

from orca_input_generator_pro import oniom


def _mol(smiles):
    mol = Chem.MolFromSmiles(smiles)
    mol = Chem.AddHs(mol)
    AllChem.EmbedMolecule(mol, randomSeed=0xF00D)
    return mol


def test_connected_group_covers_one_molecule_only():
    mol = _mol("CC.O")
    ethanol = oniom.connected_group(mol, 0)
    assert 0 in ethanol and 1 in ethanol
    other_start = next(i for i in range(mol.GetNumAtoms()) if i not in ethanol)
    water = oniom.connected_group(mol, other_start)
    assert ethanol.isdisjoint(water)
    assert ethanol | water == set(range(mol.GetNumAtoms()))


def test_connected_group_invalid_start():
    mol = _mol("CC")
    assert oniom.connected_group(mol, 99) == set()
    assert oniom.connected_group(None, 0) == set()


def test_apply_pick_molecule_mode_toggles_groups_like_move_group():
    mol = _mol("CC.O")
    ethane = oniom.connected_group(mol, 0)
    water = oniom.connected_group(mol, mol.GetNumAtoms() - 1)
    first = oniom.apply_pick(set(), mol, 0, "molecule")
    assert first == ethane
    # A second molecule accumulates rather than replacing the first.
    both = oniom.apply_pick(first, mol, mol.GetNumAtoms() - 1, "molecule")
    assert both == ethane | water
    # Clicking a fully selected molecule removes it again.
    assert oniom.apply_pick(both, mol, 0, "molecule") == water
    # A partly selected molecule is completed, not removed.
    assert oniom.apply_pick({0}, mol, 1, "molecule") == ethane


def test_apply_pick_atom_mode_toggles():
    mol = _mol("CCC")
    assert oniom.apply_pick(set(), mol, 1, "atom") == {1}
    assert oniom.apply_pick({1}, mol, 2, "atom") == {1, 2}
    assert oniom.apply_pick({1, 2}, mol, 2, "atom") == {1}
    assert oniom.apply_pick({1}, mol, 99, "atom") == {1}


def test_region_formal_charge():
    mol = _mol("C[NH3+].[Cl-]")
    n_idx = next(a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() == "N")
    cl_idx = next(a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() == "Cl")
    assert oniom.region_formal_charge(mol, {0, n_idx}) == 1
    assert oniom.region_formal_charge(mol, {n_idx, cl_idx}) == 0
    assert oniom.region_formal_charge(mol, {999}) == 0


def test_format_qmatoms_coalesces_runs():
    # One brace group, as in the ORCA manual's {0:5 16 21:30}.
    assert oniom.format_qmatoms({2, 3, 6, 7, 8, 9, 10, 11, 12, 13}) == "{2:3 6:13}"
    assert oniom.format_qmatoms({0}) == "{0}"
    assert oniom.format_qmatoms(set()) == ""
    assert oniom.format_qmatoms({5, 1, 2}) == "{1:2 5}"


def test_parse_qmatoms_accepts_manual_and_multi_group_forms():
    assert oniom.parse_qmatoms("{0:5 16 21:23}") == {0, 1, 2, 3, 4, 5, 16, 21, 22, 23}
    # Several groups, as written by plugin version 4.3.0.
    assert oniom.parse_qmatoms("{0:1} {3:4}") == {0, 1, 3, 4}


def test_parse_qmatoms_round_trip():
    atoms = {0, 1, 2, 5, 9, 10}
    assert oniom.parse_qmatoms(oniom.format_qmatoms(atoms)) == atoms


def test_boundary_bonds():
    mol = _mol("CCO")
    assert oniom.boundary_bonds(mol, set(range(mol.GetNumAtoms()))) == []
    bonds = oniom.boundary_bonds(mol, {0})
    assert (0, 1) in bonds
    assert all(i == 0 for i, _j in bonds)
    assert bonds == sorted(bonds)
    assert oniom.boundary_bonds(None, {0}) == []


def test_apply_qm_keyword_inserts_and_replaces():
    line = oniom.apply_qm_keyword("! B3LYP def2-SVP Opt", "QM/XTB")
    assert line == "! QM/XTB B3LYP def2-SVP Opt"
    again = oniom.apply_qm_keyword(line, "QM/PM3")
    assert again == "! QM/PM3 B3LYP def2-SVP Opt"
    assert oniom.qm2_keyword_from_route(line) == "QM/XTB"
    assert oniom.qm2_keyword_from_route("! B3LYP def2-SVP") == ""
    custom = oniom.apply_qm_keyword("! PBE0 def2-TZVP", "QM/QM2")
    assert oniom.qm2_keyword_from_route(custom) == "QM/QM2"


def test_build_and_parse_qmmm_block():
    block = oniom.build_qmmm_block(
        {2, 3, 6},
        custom_method="PBE D3BJ",
        charge_total=1,
        mult_total=2,
        custom_basis="def2-SVP def2/J",
    )
    assert block.splitlines()[0] == "%qmmm"
    assert block.splitlines()[-1] == "end"
    assert 'QM2CUSTOMMETHOD "PBE D3BJ"' in block
    assert 'QM2CUSTOMBASIS "def2-SVP def2/J"' in block
    assert "Charge_Total 1" in block
    assert "Mult_Total 2" in block
    assert "QMAtoms {2:3 6} end" in block
    parsed = oniom.parse_qmmm_block(block)
    assert parsed["qm_atoms"] == {2, 3, 6}
    assert parsed["custom_method"] == "PBE D3BJ"
    assert parsed["custom_basis"] == "def2-SVP def2/J"
    assert parsed["charge_total"] == 1
    assert parsed["mult_total"] == 2


def test_parse_compact_oneline_block():
    text = "!QM/AM1 PBE0 def2-TZVP\n%QMMM QMATOMS {0:11} END END\n* xyz 0 1\n"
    parsed = oniom.parse_qmmm_block(text)
    assert parsed["qm_atoms"] == set(range(12))
    assert parsed["custom_method"] == ""
    assert parsed["charge_total"] is None


def test_parse_without_block():
    assert oniom.parse_qmmm_block("! B3LYP def2-SVP\n* xyz 0 1\n") is None
    assert oniom.build_qmmm_block(set()) == ""


def test_apply_qm_keyword_keeps_comments_and_further_lines():
    route = "! B3LYP def2-SVP # functional\n! TightSCF Opt"
    assert oniom.apply_qm_keyword(route, "QM/XTB") == (
        "! QM/XTB B3LYP def2-SVP # functional\n! TightSCF Opt"
    )


def test_strip_qmmm_block_keeps_settings_without_a_control():
    block = "%qmmm\nQMATOMS {0} end\nCharge_Total -1\nEmbedding Mechanical\nend"
    rest = oniom.strip_qmmm_block(block)
    assert rest.split() == ["%qmmm", "Embedding", "Mechanical", "end"]
