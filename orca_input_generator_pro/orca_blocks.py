"""ORCA ``%`` blocks: reading them, and the insertable templates.

The parsing helpers are shared by the main dialog's block consolidation
and the keyword builder's round-trip check, so both agree on where a
block starts and ends. BLOCK_TEMPLATES is the declarative catalog the
builder's Blocks tab offers.
"""

import re
from typing import NamedTuple, Optional

from .constants import OrcaVersion, version_range_label

# %-directives that take one argument on their own line and have no "end".
SINGLE_LINE_DIRECTIVES = {"moinp", "maxcore", "base", "pointcharges", "id"}

# Keywords that open a sub-block closed by its own "end" inside a %-block.
# Known ones are matched regardless of indentation; an unknown sub-block
# still works when its "end" is indented (see read_block).
SUBBLOCK_KEYWORDS = {
    "definition",
    "constraints",
    "scan",
    "coords",
    "modify_internal",
    "fragments",
    "connectfragments",
    "newgto",
    "addgto",
    "newecp",
    "newauxjgto",
    "newauxcgto",
    "newauxjkgto",
    "newauxgto",
    "newblock",
    "ptsettings",
    "qmatoms",
    "activeatoms",
}

# Sub-blocks that hold plain entries only, so an "end" after the last entry on
# a line ("{ B 0 1 C } end") closes them. The others hold groups with their own.
_ENTRY_SUBBLOCKS = SUBBLOCK_KEYWORDS - {
    "definition",
    "fragments",
    "coords",
    "newblock",
}

_BOUNDARY_PREFIXES = ("%", "*", "!", "$")

# A comment runs to the end of the line, or to a second "#" before an 'end'.
_QUOTED_OR_COMMENT = re.compile(
    r'"[^"]*"|#(?:.*#(?=\s*(?:end\s*)+$)|.*)', re.IGNORECASE
)
_NUMBERED_GROUP = re.compile(r"\b\d+\s*\{[^{}]*\}\s*end\b", re.IGNORECASE)
_WORD = re.compile(r"[^\s{}]+")


def block_name(stripped):
    """'scf' for '%scf ...', else None."""
    m = re.match(r"^%(\w+)", stripped)
    return m.group(1).lower() if m else None


def is_single_line_directive(stripped):
    """True for '%moinp "x.gbw"', '%maxcore 3000', '%compound "a.cmp"' ...

    A '%name' followed by one quoted or numeric argument and no 'end' is a
    directive, not the start of a block; reading on to the next 'end' would
    swallow whatever block follows it.
    """
    name = block_name(stripped)
    if name is None:
        return False
    rest = stripped[len(name) + 1 :].strip()
    if name in SINGLE_LINE_DIRECTIVES:
        return True
    if not rest or re.search(r"\bend\s*$", rest, re.IGNORECASE):
        return False
    return rest[0] in "\"'" or re.match(r"^[+-]?\d", rest) is not None


def _masked(line):
    """*line* with comments and quoted text blanked, every column kept."""
    return _QUOTED_OR_COMMENT.sub(lambda m: " " * len(m[0]), line)


def _advance(stack, line):
    """Follow the sub-blocks *line* opens and closes on *stack*.

    Returns the matches of every 'end' that closes none of them: the end of the
    block itself, or of an inline group this module does not know by name.
    """
    code = _NUMBERED_GROUP.sub(lambda m: " " * len(m[0]), _masked(line))
    words = list(_WORD.finditer(code))
    ends = [m.start() for m in words if m[0].lower() == "end"]
    inherited = len(stack)
    unmatched = []
    for k, m in enumerate(words):
        word = m[0].lower()
        if word == "end":
            if len(stack) > inherited:
                stack.pop()
            elif stack and (len(words) == 1 or stack[-1] in _ENTRY_SUBBLOCKS):
                stack.pop()
                inherited -= 1
            else:
                unmatched.append(m)
        elif word in SUBBLOCK_KEYWORDS and (
            # Elsewhere on a line the word may be a value, unless an 'end'
            # follows, as in "H 0 0 0 NewGTO "def2-SVP" end".
            k == 0
            or words[k - 1][0].lower() == "end"
            or any(position > m.start() for position in ends)
        ):
            stack.append(word)
    return unmatched


def _split_subblocks(line):
    """*line* cut before every sub-block that follows a finished one.

    "Constraints {...} end Scan ... end" holds two units of a block.
    """
    parts = []
    words = list(_WORD.finditer(_masked(line)))
    start = 0
    for k, m in enumerate(words):
        if k and words[k - 1][0].lower() == "end" and m[0].lower() in SUBBLOCK_KEYWORDS:
            stack = []
            if not _advance(stack, line[start : m.start()]) and not stack:
                parts.append(line[start : m.start()].rstrip())
                start = m.start()
    return [*parts, line[start:]]


def _header_lines(line):
    """The text after '%name', as the first line(s) of the block's body.

    ORCA reads a block free-format, so "%cpcm smd true" already holds a setting.
    A sub-block opened there gets a line of its own.
    """
    rest = re.sub(r"^\s*%\w+", "", line).strip()
    if not rest:
        return []
    for m in _WORD.finditer(_masked(rest)):
        if m[0].lower() in SUBBLOCK_KEYWORDS:
            before = rest[: m.start()].strip()
            if before:
                return [before, rest[m.start() :]]
            break
    return [rest]


def _is_end(line):
    return line.split("#", 1)[0].strip().lower() == "end"


def _later_unindented_end(lines, start):
    """True when an unindented 'end' follows before the next top-level item."""
    for line in lines[start:]:
        s = line.strip()
        if s.startswith(_BOUNDARY_PREFIXES):
            return False
        if _is_end(line) and not line[:1].isspace():
            return True
    return False


def _final_end(line):
    """Column of an 'end' that is the last word of *line*, else None."""
    words = list(_WORD.finditer(_masked(line)))
    return words[-1].start() if words and words[-1][0].lower() == "end" else None


def _nothing_follows(lines, start):
    """True when the next line with content starts a top-level item, or none does.

    A block that is still open there has no other 'end' to come.
    """
    for line in lines[start:]:
        s = line.strip()
        if s and not s.startswith("#"):
            return s.startswith(_BOUNDARY_PREFIXES)
    return True


def _end_follows(lines, start):
    """True when a line ending in 'end' comes before the next top-level item."""
    for line in lines[start:]:
        if line.strip().startswith(_BOUNDARY_PREFIXES):
            return False
        if _final_end(line) is not None:
            return True
    return False


def _read_header(lines, start, stack):
    """Read what stands on the header line itself.

    Returns (body_lines, rest): *rest* is None while the block goes on below,
    else the text left after the 'end' that closed it on this line.
    """
    body = _header_lines(lines[start])
    ends = []
    for line in body:
        ends = _advance(stack, line)
    if not body or block_name(lines[start].strip()) == "compound":
        return body, None
    line = body[-1]
    code = _masked(line)
    for m in ends:
        if code[m.end() :].lstrip().startswith("%"):
            return body[:-1] + [line[: m.start()].rstrip()], line[m.end() :].strip()
    final = _final_end(line)
    if (
        final is not None
        and not stack
        # "%qmmm Embedding {...} end" may go on below: that 'end' was not the
        # block's when a later one is there before the next block.
        and (
            _nothing_follows(lines, start + 1)
            or (ends and not _end_follows(lines, start + 1))
        )
    ):
        return body[:-1] + [line[:final].rstrip()], ""
    return body, None


def is_one_liner(lines, start):
    """True for a block that is closed on its header line."""
    return _read_header(lines, start, [])[1] is not None


def read_block(lines, start):
    """Read the block whose header is lines[start].

    Returns (next_index, body_lines) with the closing 'end' consumed and
    excluded. Text after '%name' is the first body line. Sub-blocks keep their
    own 'end' lines in the body. When another block follows a one-line block on
    the same line, lines[start] is cut to it and next_index is *start*.
    """
    stack = []
    body, rest = _read_header(lines, start, stack)
    if rest is not None:
        if rest:
            lines[start] = rest
            return start, body
        return start + 1, body
    free_text = block_name(lines[start].strip()) == "compound"
    i = start + 1
    while i < len(lines):
        line = lines[i]
        if _is_end(line):
            if stack:
                closed = stack.pop()
                if (
                    closed != "%"
                    and not stack
                    and not free_text
                    and _nothing_follows(lines, i + 1)
                ):
                    # No 'end' is left for the block, so this one closes it.
                    return i + 1, body
                body.append(line)
                i += 1
                continue
            # An indented 'end' with an unindented one still to come closes
            # a sub-block this module does not know by name.
            if line[:1].isspace() and _later_unindented_end(lines, i + 1):
                body.append(line)
                i += 1
                continue
            return i + 1, body
        s = line.strip()
        if s.startswith("%"):
            if not is_single_line_directive(s):
                nested = []
                ends = []
                for part in _header_lines(line):
                    ends += _advance(nested, part)
                if not ends:
                    stack.append("%")
                    stack.extend(nested)
        else:
            _advance(stack, line)
            final = _final_end(line)
            if (
                final is not None
                and not stack
                and not free_text
                and _nothing_follows(lines, i + 1)
            ):
                # The block's own 'end' stands behind its last setting.
                body.append(line[:final].rstrip())
                return i + 1, body
        body.append(line)
        i += 1
    return i, body


def body_units(body_lines):
    """Group a block body into top-level units: single lines and sub-blocks."""
    units = []
    i = 0
    while i < len(body_lines):
        line = body_lines[i]
        if not line.strip():
            i += 1
            continue
        *finished, line = _split_subblocks(line)
        units.extend([part] for part in finished)
        stack = []
        _advance(stack, line)
        unit = [line]
        i += 1
        while i < len(body_lines) and stack:
            unit.append(body_lines[i])
            _advance(stack, body_lines[i])
            i += 1
        units.append(unit)
    return units


def iter_blocks(text):
    """Yield (name, header_line, units) for every %-block/directive in *text*.

    For a single-line directive *units* is None and *header_line* is the
    whole directive.
    """
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        name = block_name(s)
        if name is None:
            i += 1
            continue
        if is_single_line_directive(s):
            yield name, lines[i], None
            i += 1
            continue
        header = lines[i]
        i, body = read_block(lines, i)
        yield name, header, body_units(body)


def has_atom_numbers(text):
    """True when a block in *text* names atoms by number (constraints, scan ...)."""
    for _name, _header, units in iter_blocks(text or ""):
        for unit in units or []:
            code = "\n".join(_masked(line) for line in unit)
            if re.search(r"\{[^{}]*\d[^{}]*\}|^\s*scan\b", code, re.IGNORECASE):
                return True
    return False


def without_comments(text):
    """*text* without its comments; a "#" inside quotes is kept."""
    return "\n".join(
        _QUOTED_OR_COMMENT.sub(lambda m: m[0] if m[0][0] == '"' else "", line)
        for line in text.splitlines()
    )


def unit_key(unit):
    """Identity of a block unit: case, whitespace and comments do not count."""
    code = "\n".join(without_comments(line) for line in unit)
    return re.sub(r"\s+", "", code).lower()


def without_settings(line, settings):
    """*line* without the *settings* ("NRoots 20", "TDA false") it holds."""
    for setting in settings:
        words = r"\s+".join(re.escape(word) for word in setting.split())
        found = re.search(rf"(?<!\S){words}(?!\S)", _masked(line), re.IGNORECASE)
        if words and found:
            line = line[: found.start()].rstrip() + line[found.end() :]
    return line


def without_pattern(line, pattern):
    """*line* without every match of *pattern* outside comments and quotes."""
    for found in reversed(list(pattern.finditer(_masked(line)))):
        line = line[: found.start()].rstrip() + line[found.end() :]
    return line


class BlockTemplate(NamedTuple):
    """One %-block template offered by the builder's Blocks tab.

    target is where the template lands: "pre" (before the coordinates)
    or "post" (after them). min_version/max_version bound the ORCA
    major versions that accept it; None means unbounded, as in
    constants.KeywordEntry.
    """

    name: str
    description: str
    text: str
    target: str = "pre"
    min_version: Optional[OrcaVersion] = None
    max_version: Optional[OrcaVersion] = None

    def available_in(self, version):
        if self.min_version is not None and version < self.min_version:
            return False
        if self.max_version is not None and version > self.max_version:
            return False
        return True

    def version_label(self):
        return version_range_label(self.min_version, self.max_version)


# The template texts are the ones the main dialog used to insert;
# only documented version differences are tagged.
BLOCK_TEMPLATES = (
    BlockTemplate('%output (Basis/MOs)', 'Print basis set and molecular orbitals', '%output\n  Print[P_Basis] 2   # print basis set info\n  Print[P_Mos]   1   # print MO coefficients\n  # Print[P_Overlap] 1\nend\n'),
    BlockTemplate('%eprnmr (NMR/J-coupling)', 'NMR shifts, spin-spin couplings, EPR tensors', '%eprnmr\n  NUCLEI = ALL H  {SHIFT, SSALL}   # NMR shifts + all SS couplings for H\n  # NUCLEI = ALL C {SHIFT}          # 13C shifts\n  # NUCLEI = ALL   {SHIFT}          # all nuclei\n  # Ori    = CenterOfMass\n  # gtensor true                    # EPR g-tensor\n  # HFC    true                     # hyperfine couplings\nend\n', target='post'),
    BlockTemplate('%scf ... end', 'SCF cycles, convergence, guess, DIIS/SOSCF', '%scf\n  MaxIter      125          # max SCF cycles\n  # Convergence Tight       # threshold preset (Sloppy/Loose/Normal/Strong/Tight/VeryTight/Extreme)\n  # Guess       PModel      # initial guess (PModel/Hueckel/HCore/MORead)\n  # DIIS        true\n  # SOSCF       true        # second-order SCF (helps open-shell)\nend\n'),
    BlockTemplate('%geom ... end', 'Geometry optimization steps and Hessian recalculation', '%geom\n  MaxIter      256          # max geometry steps (default 50)\n  Calc_Hess    true         # compute exact Hessian at start\n  Recalc_Hess  5            # recalculate every N steps\n  # Trust       0.3         # initial trust radius (Å)\n  # Coordsys    Internal    # Internal / Cartesian / Delocalized\nend\n'),
    BlockTemplate('%elprop ... end', 'Dipole, quadrupole and polarizability', '%elprop\n  Dipole      true   # electric dipole moment\n  Quadrupole  true   # electric quadrupole\n  # Polarizability true\nend\n'),
    BlockTemplate('%plots ... end', 'Cube files for orbitals and electron density', '%plots\n  Format      Gaussian_Cube   # Gaussian_Cube / MOPlot\n  # MO("homo.cube", 0, 0, 1, homo, 80, 80, 80)     # plot HOMO\n  # MO("lumo.cube", 0, 0, 1, lumo, 80, 80, 80)     # plot LUMO\n  # ElDens("density.cube", 0, 0, 1, 80, 80, 80)    # electron density\nend\n'),
    BlockTemplate('%tddft ... end', 'TD-DFT roots, TDA, target root', '%tddft\n  NRoots    10       # number of excited states to compute\n  MaxDim    5        # Davidson subspace = MaxDim x NRoots\n  TDA       true     # Tamm-Dancoff Approximation\n  IRoot     1        # state of interest for gradient/relaxation\n  Triplets  false    # include triplet states\n  DoQuad    true     # quadrupole transition intensities\nend\n'),
    BlockTemplate('%cis ... end', 'CIS excited states', '%cis\n  NRoots    10       # number of CIS excited states\n  MaxDim    5        # Davidson subspace = MaxDim x NRoots\n  # MaxCore  2000\nend\n'),
    BlockTemplate('%rocis ... end', 'ROCIS excited states (XAS/XES)', '%rocis\n  NRoots    10       # number of excited states\n  MaxDim    5        # Davidson subspace = MaxDim x NRoots\n  DoQuad    true     # quadrupole intensities (for XAS/XES)\n  # DoCD    true     # circular dichroism\n  # DoCIS   true     # include CIS correction\nend\n'),
    BlockTemplate('%mrci ... end', 'MRCI/ACPF/AQCC/CEPA reference space', '%mrci\n  CIType    MRCI          # MRCI / ACPF / AQCC / CEPA\n  newblock  1  *          # spin multiplicity block\n    refs cas(2,2) end     # reference space: (N_el, N_orb)\n    nroots  5\n  end\nend\n'),
    BlockTemplate('%casscf ... end', 'CASSCF active space and roots', '%casscf\n  Nel    2       # number of active electrons\n  Norb   2       # number of active orbitals\n  Mult   1       # spin multiplicity (1=singlet, 2=doublet, 3=triplet)\n  nroots 5       # number of roots per multiplicity\n  # Weights = 1,1,1,1,1   # state-average weights\nend\n'),
    BlockTemplate('%mdci ... end', 'DLPNO thresholds (TCutPNO/TCutPairs/TCutMKN)', '%mdci\n  TCutPNO   1e-7   # TightPNO: 1e-7, NormalPNO: 3.3e-7, LoosePNO: 1e-6\n  TCutPairs 1e-5   # TightPNO: 1e-5, NormalPNO: 1e-4,  LoosePNO: 1e-3\n  TCutMKN   1e-4   # TightPNO: 1e-4, NormalPNO: 1e-3,  LoosePNO: 1e-3\nend\n'),
    BlockTemplate('%neb ... end', 'NEB product geometry and images', '%neb\n  Product        "product.xyz"   # REQUIRED: xyz file of product geometry\n  NImages        8               # images between endpoints (6–12 typical)\n  # SpringConst  0.01            # spring constant in Eh/Bohr²\n  # Opt_Method   LBFGS           # LBFGS / VPO / FIRE\n  # Interpolation IDPP           # IDPP / linear / XTB0 / XTB1 / XTB2\n  # MaxIter      500             # max NEB cycles\n  # Free_End     false           # relax product endpoint\n  # PrintLevel   1               # 0–4 verbosity\nend\n'),
    BlockTemplate('%md ... end', 'Molecular dynamics timestep and thermostat', '%md\n  Timestep    0.5_fs   # integration step\n  Initvel     300_K    # Maxwell-Boltzmann velocities\n  Thermostat  NHC 300_K Timecon 10.0_fs\n  Run         2000     # 1000 fs\nend\n'),
    BlockTemplate('%docker ... end', 'Host-guest docking (GFN-xTB/FF)', '%docker\n  Guest "guest.xyz"          # guest structure file (charge/mult on comment line)\n  # DockLevel Normal          # Screening / Quick / Normal / Complete\n  # NRepeatGuest 1            # dock the guest this many times\n  # FixHost   true            # freeze the host geometry\nend\n', target='pre', min_version=OrcaVersion.V6),
    BlockTemplate('%solvator ... end', 'Explicit solvent placement (needs ALPB(solvent))', '%solvator\n  NSolv       3               # number of explicit solvent molecules\n  # ClusterMode Docking       # Docking (default) / Stochastic\n  # FixSolute false           # solute is frozen by default\n  # SolventFile "solvent.xyz" # custom solvent instead of ALPB library\nend\n', target='pre', min_version=OrcaVersion.V6),
    BlockTemplate('%method (GPU)', 'GPU acceleration for RIJK SCF (NVIDIA, Linux)', '%method\n  UseGPU true   # ORCA 7 GPU acceleration (cuEST); RIJK SCF only, not RIJ\n                # needs RI-JK in the route, e.g. ! PBE0 def2-SVP RI-JK\n                # range-separated hybrids give wrong energies with UseGPU\nend\n', target='pre', min_version=OrcaVersion.V7),
    BlockTemplate('%compound ... EndRun', 'Multi-step job (replaces $new_job)', '# Multi-step job (ORCA 6 %Compound replaces deprecated $new_job)\n%Compound\nNew_Step                              # --- Step 1: Geometry opt ---\n  ! B3LYP def2-SVP Opt TightSCF\n  * xyzfile 0 1 start.xyz\nStep_End\nRead_Geom(1);                         # geometry from step 1\n\nNew_Step                              # --- Step 2: Single-point ---\n  ! DLPNO-CCSD(T) def2-TZVP def2-TZVP/C TightSCF\nStep_End\nEnd\n', target='pre', min_version=OrcaVersion.V6),
    BlockTemplate('%basis ... end', 'Global and per-element basis overrides', '%basis\n  Basis      "def2-TZVP"               # global basis override\n  # AuxBasis "def2/J"                  # global auxiliary basis\n  # NewGTO  26 "def2-TZVP" end         # element-specific (Fe here)\n  # NewAuxGTO 26 "def2/J" end\nend\n'),
    BlockTemplate('%cpcm ... end', 'Continuum dielectric and refractive index', '%cpcm\n  Epsilon    80.4    # dielectric constant (80.4 = water, 37.5 = DMSO, 8.93 = DCM)\n  Refrac     1.33    # refractive index  (1.33 = water)\n  # SurfType Gaussian\nend\n'),
    BlockTemplate('%rel ... end', 'Relativistic Hamiltonian (DKH/ZORA)', '%rel\n  method DKH          # DKH / ZORA / ZORA-4\n  order  2            # 2 = DKH2 (standard)\n  # UseSOCS true      # spin-orbit for ZORA/DKH geometry opt\nend\n'),
    BlockTemplate('%mp2 ... end', 'MP2 RI approximation and density', '%mp2\n  RI          true      # RI approximation (faster, needs aux basis)\n  Density     relaxed   # relaxed / unrelaxed electron density\n  # RI_MP2_ALG 0        # 0=conventional, 1=semi-direct\nend\n'),
    BlockTemplate('DFT Grid (DefGrid2)', 'Integration grid preset keyword line', '! DefGrid2\n# Global integration grid preset, including COSX GridX.\n# Use DefGrid3 for a finer preset; no %dft block is needed.\n', target='pre', min_version=OrcaVersion.V5),
    BlockTemplate('%frag (BSSE/Counterpoise)', 'Fragment definition and ghost fragments', '# Counterpoise (BSSE) correction — fragment approach\n# Define fragments; run 3 jobs: dimer, ghost-frag-2, ghost-frag-1\n# This block goes after the coordinates.\n%frag\n  Definition\n    1 {0 1 2} end         # edit atom indices for fragment 1\n    2 {3 4 5} end         # edit atom indices for fragment 2\n  end\n  # For a monomer calculation, make the other fragment ghost atoms:\n  GhostFrags {2} end      # ORCA 7+: inside %frag (breaking move in 7.0)\nend\n\n# ORCA 6 and earlier: GhostFrags goes in %geom instead —\n# %geom\n#   GhostFrags {2} end\n# end\n', target='post'),
    BlockTemplate('%freq ... end', 'Thermochemistry temperature/pressure, VCD/ROA', '%freq\n  Temp        298.15   # K   — temperature for thermochemistry\n  Pressure    1.0      # atm — pressure for thermochemistry\n  # AnFreq    true     # analytical frequencies (if available)\n  # doVCD     true     # vibrational circular dichroism (needs AnFreq)\n  # doROA     true     # Raman optical activity (needs AnFreq)\n  # dx        0.005    # displacement step for NumFreq (Bohr)\n  # Central   true     # central differences (more accurate NumFreq)\nend\n'),
    BlockTemplate('%loc ... end', 'Orbital localization method', '%loc\n  LocMet  PipekMezey   # PipekMezey / FB (Foster-Boys) / IAOIBO / NEWBOYS\n  OCC     true         # localise occupied orbitals\n  # VIRT   true        # localise virtual orbitals\nend\n'),
    BlockTemplate('%irc ... end', 'IRC steps, initial Hessian, direction', '%irc\n  MaxIter       100          # max IRC steps per direction (default 20)\n  # InitHess    read         # read initial Hessian from file (or Calc_anfreq / Calc_numfreq)\n  # Hess_Filename "ts.hess"  # Hessian file, used with InitHess read\n  # Direction   both         # both (default) / forward / backward / down\n  # Method      LQA          # LQA (default) / Morokuma\n  # Follow_CoordType MassWeighted  # Cartesian (default); mass-weighted new in ORCA 7\n  # Printlevel  1            # verbosity\nend\n# Convergence presets are simple keywords: LooseIRC / NormalIRC (= IRC) /\n# TightIRC / VeryTightIRC (ORCA 7+).\n'),
    BlockTemplate('%moist ... end', 'MOIST solvation cavity, continuum model, pressure', '%moist\n  Cavity    svdw        # svdw (default) / isodensity / cfc / iswig / svdw_mt / cfc_mt\n  PCMType   iefpcm      # cpcm / cosmo / iefpcm / ssvpe / lpb / slic / nonlocal / dpcm\n  %solvent\n    Name    "water"     # solvent name (or Epsilon / Refrac for a custom solvent)\n  end\n  # Do_PV       true    # pressure-volume work\n  # Do_GOSTSHYP true    # GOSTSHYP pressure model\n  # Pressure    1.0     # GPa, for pV and GOSTSHYP\nend\n# A %moist block switches MOIST on; do not combine with SMD or a %cpcm block.\n', target='pre', min_version=OrcaVersion.V7),
    BlockTemplate('%goat ... end', 'GOAT conformer search iterations and workers', '%goat\n  MaxGlobalIter 100     # global iterations (default 100)\n  # MaxIter     128     # max geom-opt iterations per worker\n  # NWorkers    auto    # default auto; or a number, multiple of 4\n  # MaxCoresOpt 32      # max cores for the very first optimization\n  # GFNUphill   gfnff   # uphill method: gfnff / gfn2xtb / gfn1xtb / gfn0xtb\n  # FreezeBonds false   # lift uphill bond freeze (default true)\nend\n', target='pre', min_version=OrcaVersion.V6),
    BlockTemplate('%dhs ... end', 'DHS saddle-point search product structure', '%dhs\n  Product   "product.xyz"  # REQUIRED: xyz file of product geometry\n  # PrintLevel 1           # 1 = normal, up to 4 = detailed\n  # MaxIter    -1          # <0 = automatic (distance-based)\n  # StepSize   0.40        # bohr (default)\n  # FineStepSize 0.05      # bohr (default)\n  # DispType   IDPP        # IDPP (default) / Linear\nend\n# Pair with !DHS (TS candidate only) or !DHS-TS (then TS optimization).\n', target='pre', min_version=OrcaVersion.V7),
    BlockTemplate('%nbo ... end', 'NBO analysis keylists (external NBO6/7)', '%nbo\n  NBOKEYLIST = "$NBO NBO NPA AONBO=C ARCHIVE $END"  # same as !NBO\n  # DELKEYLIST = "$DEL LEWIS DELETE 1 ELEMENT 3 11 $END"  # deletions (SCF only)\nend\n# Needs the stand-alone NBO6/NBO7 executable: set NBOEXE=/full/path/to/nbo7.\n', target='post'),
    BlockTemplate('%symmetry ... end', 'Point-group recognition and symmetry cleanup', '%symmetry\n  SymThresh       1e-4    # vertex identity threshold in a.u. (default 1e-4;\n                          # try 1e-3 / 1e-2 if the detected group is too low)\n  # CleanUpGradient true  # project out non-totally-symmetric gradient parts\n  # SymRelaxOpt     true  # re-determine point group each opt step (default true)\n  # PointGroup      "C2v" # skip recognition; molecule must be oriented to suit\nend\n# The block itself switches symmetry on; UseSymmetry false switches it off.\n'),
    BlockTemplate('%xtb ... end', 'xtb solvation (ALPB/ddCOSMO/CPCM-X) and run options', '%xtb\n  DoALPB      true        # ALPB solvation in the xtb run\n  ALPBSolvent "water"     # ALPB solvent name\n  # DoDDCOSMO   true      # ddCOSMO instead (DDCOSMOSolvent / Epsilon)\n  # DoCPCMX     true      # CPCM-X instead (CPCMXSolvent)\n  # Accuracy    1.0       # xtb --acc accuracy\n  # ETemp       300       # electronic temperature\nend\n# External xtb >= 6.7.1 as otool_xtb; or use !ALPB(solvent) etc. directly.\n'),
    BlockTemplate('%vpt2 ... end', 'VPT2 anharmonic frequencies and property averaging', '%vpt2\n  VPT2              On      # do a VPT2 analysis, same as !VPT2\n  AnharmDisp        0.05    # anharmonic displacement factor (default 0.05)\n  # FermiThreshold  10.0    # cm-1, de-perturb diverging Fermi terms\n  # MinFreqThreshold 1.0    # cm-1, discard small-frequency contributions\n  # AvgProp         NMR     # average properties: NMR / ATensor / JCouplings / GTensor\n  # PrintLevel      0       # VPT2 print level, 4 being maximum\nend\n# Analytical-Hessian methods only; tight geometry + ExtremeSCF recommended.\n'),
    BlockTemplate('%mecp ... end', 'MECP surface-crossing optimization (PES2 settings)', '%mecp\n  Mult 3          # spin multiplicity of the second surface (PES2);\n                  # PES1 multiplicity goes in the coordinate line\n  # SurfCrossNumFreq true  # effective-Hessian / normal-mode check\n  # MoInp    "pes2.gbw"    # MO input file for PES2\n  # BrokenSym 1,1          # broken-symmetry guess for PES2\nend\n# Pair with !SurfCrossOpt in the route.\n'),
    BlockTemplate('%conical ... end', 'Conical-intersection optimization method', '%conical\n  Method Gradient_Projection  # GP (default with NACMEs) / GP_NoNACME / UBP\n  # ETol 1e-4                 # energy-difference threshold (default 1e-4)\nend\n# Pair with !CI-OPT; select states via %tddft IRoot / JRoot.\n'),
    BlockTemplate('%eda ... end', 'ETS-NOCV energy decomposition analysis', '%eda\n  Frag1 "BP86 TZVP"   # fragment 1 method/basis (no !; not inherited)\n  Frag2 "BP86 TZVP"   # fragment 2 method/basis\n  # Frag1_C 0         # fragment 1 charge (default 0)\n  # Frag1_M 1         # fragment 1 multiplicity (default 1)\n  # Frag2_C 0\n  # Frag2_M 1\n  # BSSE    True      # fragments in full adduct basis (ORCA 7; default True)\nend\n# Pair with !EDA; define fragments by atom labels Li(1) / H(2) in the\n# coordinates or a %frag Definition block after the coordinates.\n', target='post'),
    BlockTemplate('%esd ... end', 'Excited-state dynamics spectra (ABS/FLUOR)', '%esd\n  ESDFLAG    ABS              # ABS (absorption) or FLUOR (fluorescence)\n  GSHESSIAN  "gs.hess"        # ground-state Hessian file\n  ESHESSIAN  "es.hess"        # excited-state Hessian file\n  HESSFLAG   VG               # VG (Vertical Gradient) or AHAS / AH\n  DOHT       true             # Herzberg-Teller correction\n  # STATES   0,1             # ground→excited transition to plot\nend\n'),
)
