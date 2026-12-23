"""ONIOM (QM/QM2) support: layer assignment and %qmmm generation.

Qt-free so the logic is headless-testable. ORCA's ONIOM is a subtractive
two-layer scheme driven by the QM/QM2 simple-input keyword and the %qmmm
block: the high-level (QM) region is listed 0-based in QMATOMS, and every
atom not listed belongs to the low-level (QM2) region. The charge and
multiplicity on the coordinate line describe the QM region; the values
for the whole system go into the block as Charge_Total / Mult_Total.
"""

import re

BUILTIN_QM2_KEYWORDS = (
    "QM/XTB",
    "QM/XTB1",
    "QM/XTB0",
    "QM/GFN-FF",
    "QM/HF-3C",
    "QM/PBEH-3C",
    "QM/R2SCAN-3C",
    "QM/PM3",
    "QM/AM1",
)

CUSTOM_QM2_KEYWORD = "QM/QM2"

_QM_TOKEN_RE = re.compile(
    # Not the start of a three-layer keyword such as QM/XTB/MM.
    r"(?i)(?<![\w/])QM/(?:XTB1?|XTB0|GFN-FF|HF-3C|PBEH-3C|R2SCAN-3C|PM3|AM1|QM2)"
    r"(?![\w/-])"
)
# The "end" of an atom list is passed over; it does not close the block.
_QMMM_BLOCK_RE = re.compile(
    r"(?is)%qmmm\b((?:\b(?:QM|Active)ATOMS\b(?:\s*\{[^{}]*\})+\s*end\b|.)*?)"
    r"(?:^\s*end\s*$|\bEND\s+END\b)",
    re.MULTILINE,
)
_QMATOMS_ENTRY_RE = re.compile(r"(?is)\bQMATOMS\b(?:\s*\{[^{}]*\})+(?:\s*end\b)?")
_QMATOMS_RE = re.compile(r"(?is)\bQMATOMS\b((?:\s*\{[^{}]*\})+)")
_CHARGE_TOTAL_RE = re.compile(r"(?i)\bCharge_Total\s+(-?\d+)")
_MULT_TOTAL_RE = re.compile(r"(?i)\bMult_Total\s+(\d+)")
_CUSTOM_METHOD_RE = re.compile(r"(?i)\bQM2CUSTOMMETHOD\s+\"([^\"]*)\"")
_CUSTOM_BASIS_RE = re.compile(r"(?i)\bQM2CUSTOMBASIS\s+\"([^\"]*)\"")


def connected_group(mol, start):
    """Atom indices of the connected component containing *start* (BFS)."""
    if mol is None or not 0 <= start < mol.GetNumAtoms():
        return set()
    visited = {start}
    stack = [start]
    while stack:
        idx = stack.pop()
        for neighbor in mol.GetAtomWithIdx(idx).GetNeighbors():
            n_idx = neighbor.GetIdx()
            if n_idx not in visited:
                visited.add(n_idx)
                stack.append(n_idx)
    return visited


def apply_pick(selection, mol, atom_idx, mode):
    """Return the new QM-region selection after one atom pick.

    Mirrors the host's own 3D selection dialogs, so a click means the
    same thing here as there:

    - molecule mode (Move Group): the click toggles the clicked atom's
      whole connected component -- added when any of it is unselected,
      removed when all of it is already selected. Selections accumulate,
      so several molecules (a solute plus solvent shell) are built up
      click by click.
    - atom mode (Move Selected Atoms): the click toggles that one atom.
    """
    current = set(selection)
    if mode == "molecule":
        group = connected_group(mol, atom_idx)
        if not group:
            return current
        if group <= current:
            return current - group
        return current | group
    if mol is not None and not 0 <= atom_idx < mol.GetNumAtoms():
        return current
    if atom_idx in current:
        current.discard(atom_idx)
    else:
        current.add(atom_idx)
    return current


def region_formal_charge(mol, atoms):
    """Sum of the RDKit formal charges of *atoms* (a QM-region hint)."""
    if mol is None:
        return 0
    n = mol.GetNumAtoms()
    return sum(mol.GetAtomWithIdx(i).GetFormalCharge() for i in atoms if 0 <= i < n)


def boundary_bonds(mol, qm_atoms):
    """Sorted (i, j) bonds with exactly one endpoint in the QM region."""
    qm = set(qm_atoms)
    bonds = []
    if mol is None:
        return bonds
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if (i in qm) != (j in qm):
            bonds.append((min(i, j), max(i, j)))
    return sorted(bonds)


def format_qmatoms(qm_atoms):
    """Format 0-based indices as one QMAtoms brace group, coalescing runs.

    The ORCA manual writes ranges and single indices together in a
    single group, e.g. ``{0:5 16 21:30}``.
    """
    indices = sorted(set(qm_atoms))
    if not indices:
        return ""
    groups = []
    run_start = prev = indices[0]
    for idx in indices[1:]:
        if idx == prev + 1:
            prev = idx
            continue
        groups.append((run_start, prev))
        run_start = prev = idx
    groups.append((run_start, prev))
    parts = [str(start) if start == end else f"{start}:{end}" for start, end in groups]
    return "{" + " ".join(parts) + "}"


def parse_qmatoms(text):
    """Parse a QMAtoms value into a set of indices.

    Accepts the manual's single-group form ``{0:5 16 21:30}`` as well as
    several groups ``{0:1} {3:8}`` written by plugin version 4.3.0.
    """
    atoms = set()
    for group in re.findall(r"\{([^{}]*)\}", text or ""):
        for token in re.split(r"[\s,]+", group.strip()):
            if not token:
                continue
            if ":" in token:
                start, _, end = token.partition(":")
                atoms.update(range(int(start), int(end) + 1))
            else:
                atoms.add(int(token))
    return atoms


def qm_keyword(qm2_keyword):
    """The simple-input keyword selecting the QM2 method."""
    return (qm2_keyword or "").strip()


def apply_qm_keyword(keywords_line, qm2_keyword):
    """Insert the QM/QM2 keyword into a simple-input line, replacing any
    QM/... keyword already present so regeneration never duplicates it."""
    keyword = qm_keyword(qm2_keyword)
    lines = (keywords_line or "").strip().splitlines()
    if lines and not lines[0].lstrip().startswith(("!", "%", "#")):
        lines[0] = "! " + lines[0]
    if not any(line.lstrip().startswith("!") for line in lines):
        lines.insert(0, "!")
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("!"):
            continue
        code, hash_, comment = line.lstrip()[1:].partition("#")
        words = [keyword, *_QM_TOKEN_RE.sub("", code).split()]
        keyword = ""  # once, on the first line
        lines[i] = " ".join(["!", *filter(None, words)])
        if hash_:
            lines[i] += f" #{comment}"
    return "\n".join(lines)


def build_qmmm_block(
    qm_atoms, custom_method="", charge_total=None, mult_total=None, custom_basis=""
):
    """Build the %qmmm block for the given QM region, or "" when empty."""
    qmatoms = format_qmatoms(qm_atoms)
    if not qmatoms:
        return ""
    lines = ["%qmmm"]
    if custom_method and custom_method.strip():
        lines.append(f'  QM2CUSTOMMETHOD "{custom_method.strip()}"')
    if custom_basis and custom_basis.strip():
        lines.append(f'  QM2CUSTOMBASIS "{custom_basis.strip()}"')
    if charge_total is not None:
        lines.append(f"  Charge_Total {int(charge_total)}")
    if mult_total is not None:
        lines.append(f"  Mult_Total {int(mult_total)}")
    lines.append(f"  QMAtoms {qmatoms} end")
    lines.append("end")
    return "\n".join(lines)


def parse_qmmm_block(text):
    """Recover ONIOM settings from input text, or None when no %qmmm
    block with QMATOMS is present."""
    if not text:
        return None
    block = _QMMM_BLOCK_RE.search(text)
    if not block:
        return None
    body = block.group(1)
    qmatoms = _QMATOMS_RE.search(body)
    if not qmatoms:
        return None
    charge = _CHARGE_TOTAL_RE.search(body)
    mult = _MULT_TOTAL_RE.search(body)
    custom = _CUSTOM_METHOD_RE.search(body)
    basis = _CUSTOM_BASIS_RE.search(body)
    return {
        "qm_atoms": parse_qmatoms(qmatoms.group(1)),
        "custom_method": custom.group(1) if custom else "",
        "custom_basis": basis.group(1) if basis else "",
        "charge_total": int(charge.group(1)) if charge else None,
        "mult_total": int(mult.group(1)) if mult else None,
    }


def strip_qmmm_block(text):
    """Remove what the ONIOM panel recovers from the %qmmm block.

    Other settings (ActiveAtoms, a force-field file, ...) stay as a block of
    their own, which is merged with the generated one.
    """

    def rest(match):
        body = match.group(1)
        for known in (
            _QMATOMS_ENTRY_RE,
            _CHARGE_TOTAL_RE,
            _MULT_TOTAL_RE,
            _CUSTOM_METHOD_RE,
            _CUSTOM_BASIS_RE,
        ):
            body = known.sub("", body)
        if not re.sub(r"#.*", "", body).strip():
            return ""
        lines = [line for line in body.splitlines() if line.strip()]
        return "\n".join(["%qmmm", *lines, "end"]) + "\n"

    return _QMMM_BLOCK_RE.sub(rest, text or "")


def qm2_keyword_from_route(route):
    """The QM/... keyword in a simple-input line, or "" when absent."""
    match = _QM_TOKEN_RE.search(route or "")
    if not match:
        return ""
    token = match.group(0)
    for keyword in BUILTIN_QM2_KEYWORDS:
        if token.lower() == keyword.lower():
            return keyword
    return CUSTOM_QM2_KEYWORD
