# Changelog

Compiled from the GitHub release notes, pull requests and git history. Dates
are those of the GitHub releases.

Bugs that produced wrong results without any visible error are marked
**Wrong results**, with the versions they affected and what to redo. Several
of them looked plausible on screen, so files and figures made with an affected
version are worth checking.

## 4.4.6 — 2026-12-29

### Fixed

- MoleditPy now knows when a structure has no bond orders, only single bonds from the
  distances: it no longer offers to optimize it with them, and its analysis takes the
  properties from the atoms.

## 4.4.5 — 2026-12-26

### Added

- `HF-3c` in the method list and in Search, for every ORCA version the builder can target (4 to 7). It could only be typed before.

### Fixed

- An input with `! HF-3c` opened with an empty method box, and with the basis set and dispersion boxes active although HF-3c brings its own. The keyword itself was kept in the input.

## 4.4.4 — 2026-12-24

What was fixed was checked by reading the inputs that the dialogs write and against the ORCA 6.1 manual; no input was run in ORCA.

### Wrong results

- **Wrong results: typing a method name switched settings off** (4.4.3 and earlier). Typing `PBE0` over `CAM-B3LYP` in the Keyword Builder removed the `%tddft` block, and typing `GFN1-XTB` over `XTB2` removed ALPB. r2SCAN0, r2SCANh, wB97X-3c and other newer functionals lost TD-DFT too. Settings now change only when the name is finished. Check for inputs that should be excited-state or solvated and are not.
- **Wrong results: builder values lost against a copy in the keyword box** (4.4.3 and earlier). With `nroots = 5` or a commented line in a typed `%tddft` block, a new number of roots was not used. Constraints with a comment, or several on one line, and a second scan stayed after "Clear All". The builder's value is now the only one, a commented setting is no longer read as active, and `%scf MaxIter 256` no longer changes the geometry limit. Check inputs made from routes with typed blocks.
- **Wrong results: `Def2/J` with ZORA, DKH or X2C** (4.4.3 and earlier). The manual says not to use it with them. The builder now writes `SARC/J` or `X2C/J`, also when an old route is applied again, and points out an orbital basis that is not made for the Hamiltonian. The size of the error is not known; redo relativistic RIJCOSX jobs whose input has `Def2/J`.
- **Wrong results: Search > `UKS` also wrote `BrokenSym 1,1`** (4.4.3 and earlier). `UKS` is now only `UKS`; `BrokenSym` is an entry of its own. Redo open-shell jobs that contain an unwanted `BrokenSym`.
- **Wrong results: the FOD box with other functionals** (4.4.3 and earlier). `! FOD` is a TPSS/def2-TZVP preset. For other functionals the builder now writes `%scf SmearTemp` with the temperature that belongs to their exact exchange (9000 K for B3LYP), and you can change it. For a functional whose exchange fraction is not known it asks for the temperature. Redo FOD analyses made with another functional.
- **Wrong results: a new constraint took its value from the old structure** when the molecule was replaced while the builder was open (4.4.3 and earlier). Compare the constraint values in such inputs with the coordinates.
- **Wrong results: `OptTS TightOpt` and `TightOpt OptH` reopened as a plain optimization** (4.4.3 and earlier). Changing the job to Freq or Single Point left a hidden `OptTS`. Check single points and frequency inputs derived from such a route.
- **Wrong results: a loaded or edited input lost its structure or settings** (4.4.3 and earlier). After Load and Reset/Refresh, `NewGTO` and `M=` behind the coordinates vanished, coordinates that could not be read were replaced by the molecule in the main window with the file's charge, `%coords` files got a second geometry, `%compound` files were taken apart, a `!QMMM` job became `QM/XTB`, and ONIOM or the internal format of the previous file stayed on. These parts are kept now. What cannot be kept is listed, and Reset/Refresh asks first. Check files that were changed after loading.
- **Wrong results: edited text kept an old structure without saying so** (4.4.3 and earlier). When you reopen text that you edited by hand and its atoms or coordinates are not those of the molecule, a note says it. The same check now covers atoms changed while the dialog was closed: constraint and QM atom numbers are pointed out, and the new charge of an ONIOM job goes to the whole system.
- **Wrong results: "Copy Job 1 coordinates" with Job 1 on an xyz file** copied the molecule in the main window (4.4.3 and earlier). The second job now names the same file. Check the geometry of such second jobs.
- **Wrong results: QM atoms written as `0-3 6` or `0:5` were ignored** and the old region was written (4.4.3 and earlier). Both forms are read now. Text that cannot be read gives a message and no QM region. Check the `QMATOMS` line of ONIOM inputs typed this way.
- **Wrong results: large charges** beyond ±10 and multiplicities above 10 were cut without a message (4.4.3 and earlier). Check inputs of such systems.

### Other fixes

- **Search**: `def2-TZVP/C`, `def2/J`, `def2/JK` and `AutoAux` no longer replace the orbital basis, and a chosen SCF or optimization threshold replaces the one that is ticked.
- **Reopened HF, RI-MP2 and DLPNO routes** keep RIJCOSX and `def2/J` and no longer get `RI AutoAux` besides.
- `MN15` is written as `LibXC(MN15)`, the only form in the manual. `ROCIS` is no longer in the method list; use the `%rocis` template.
- **Disable RI** writes only `NoRI`. A dispersion correction is switched off for `wB97M-V` and other functionals that have their own, and for wavefunction methods; one that is in a loaded wavefunction route is kept.
- GFN-xTB and GFN-FF are offered ALPB. CPCM and SMD, which are not for them, are greyed; a route that has one keeps it, with a warning.
- **Constraints**: a `Position` row cannot be scanned, and the Scan box unlocks its own row after others were removed.
- `MaxDim` in the `%tddft`, `%cis` and `%rocis` templates is 5; it is a factor of the number of roots, not a dimension.
- Headings such as `--- Pople ---` cannot be chosen as a basis.
- **Ghost and dummy atoms** from an XYZ file are written with their symbol (`H:`, `DA`) instead of `*`, which closes the coordinates. An atom without any symbol is refused with a message.
- **Second job**: an xyz name with a space is replaced as a whole, and a name filled in with "Auto" follows Save As.
- With ONIOM on, a comment on the first `!` line no longer hides the next ones.
- A dialog that belongs to the previous project keeps its own molecule.
- A `settings.json` that cannot be read is kept as `settings.json.unreadable` instead of being overwritten, so presets are not lost.

## 4.4.3 — 2026-12-23

- **Wrong results: settings on the first line of a block were deleted** (4.4.2 and earlier). `%cpcm smd true` followed by more lines was written as `%cpcm` without `smd true`, so the job was not an SMD job. `%tddft nroots 20`, `%casscf nel 6`, `%scf MaxIter 300`, `%geom inhess read`, `%geom Constraints` and `%geom Scan` lost their first setting in the same way. This happened to blocks typed or pasted in this layout, and to loaded files after Reset/Refresh. The text is kept now, also in the Keyword Builder and when an `end` stands behind the last setting. A value set in the builder, such as the number of roots, replaces the one in the block. Check inputs made this way, first of all `%cpcm` blocks that have `SMDsolvent` but no `smd true`, and `%tddft` blocks without `nroots`, and redo those jobs.
- **Wrong results: a molecule edited while the dialog is open** was saved and submitted with its old atoms, coordinates and charge, unless a control in the dialog was changed after the edit (4.4.2 and earlier). Save, Ctrl+S and Submit now read the molecule first, and the preview follows when you return to the dialog. Text that you edited by hand or loaded is kept. If the atoms changed after constraints, a scan, fragments or QM atoms were set, a note asks you to check the atom numbers. Compare files saved after an edit with the structure you meant.
- **Wrong results: the ONIOM total charge** came back as 0 when it was negative, and a total of 0 was not restored, after reopening the dialog or the project or after loading a file and Reset (4.3.0 to 4.4.2). Check `Charge_Total` in ONIOM inputs of charged systems. When you change the atoms while ONIOM is on, the new charge and multiplicity now go to the whole-system boxes and no longer to the QM region; the main boxes are read again when ONIOM is switched off.
- **Unlisted solvents**: a route with a solvent that is not in the list, such as `CPCM(Hexane)`, became `CPCM(Water) CPCM(Hexane)` after Apply in the Keyword Builder. The solvent is now added to the list and written once. A route that already has two solvent keywords keeps the last one, which is the one that was typed. Check inputs that contain two solvent keywords.
- **Fitting basis for RI-MP2, DLPNO, HFLD and double hybrids**: ORCA stops these jobs without a `/C` basis, and the builder did not write one. It now adds the one that belongs to the orbital basis (`def2-TZVP/C`), or `AutoAux` where the manual lists none. One that you gave yourself is kept, and "None" adds nothing. The default second job and the `%compound` template have `def2-TZVP/C` too; add it by hand to second jobs stored in your presets and projects.
- Submit sends nothing when the save dialog is cancelled; it used to send the file saved before.

## 4.4.2 — 2026-12-13

- **Global settings saved on main dialog close**: ORCA version and Auto Suffix changes now update the in-memory preference only and are written to `settings.json` once when the main dialog closes (Close button, Esc, window X, accept, or host document reset), rather than on every toggle or version switch. Preset save/delete and Save as Default still write immediately as explicit actions, and Builder Apply/Cancel does not write.

## 4.4.1 — 2026-12-13

- **GPU block template**: the Blocks tab gains a `%method (GPU)` template (`UseGPU true`, ORCA 7+, greyed below ORCA 7) for the cuEST GPU acceleration added in ORCA 7.0, with the RIJK-only and range-separated-hybrid caveats in the template comments.
- **More block templates**: the Blocks tab now also offers `%irc`, `%moist` (ORCA 7+), `%goat` (ORCA 6+), `%dhs` (ORCA 7+), `%nbo`, `%symmetry`, `%xtb`, `%vpt2`, `%mecp`, `%conical` and `%eda`, each with the manual-documented options commented in the template. Choosing the IRC job type in the builder appends the `%irc` template once, like NEB/MD. The `UseSym` / `NoUseSym` simple keywords join the Search catalog.
- **%frag template corrected for ORCA 7**: `GhostFrags` moved from `%geom` into the `%frag` block in ORCA 7.0 (a breaking change); the template now writes the ORCA 7 form and shows the pre-7 `%geom` form commented.

## 4.4.0 — 2026-12-13

- **ORCA version selector** at the top of the Keyword Builder (ORCA 7 / 6 / 5 / 4, default 7), remembered between sessions and stored with each preset. The Search tab shows the full catalog; keywords the selected version does not accept are greyed and labelled with their valid range (e.g. `Grid5` ORCA 4 only, `DEFGRID3` ORCA 5+, `GOAT` ORCA 6+, `COACH` ORCA 7+). Version-dependent controls re-offer their options: the Grid combo offers `Grid4`–`Grid6` for ORCA 4 and `defgrid1`–`3` from ORCA 5, `D4` is greyed below ORCA 5, and the PNO preset gains `NormalPNO/2026` / `TightPNO/2026` for ORCA 7. Switching version never drops a keyword already in the route: a selection the new version does not accept stays in the route as typed. Loading an existing input is unchanged — legacy keywords in it are kept whatever the selector says.
- **Keyword catalog brought up to ORCA 7**, with each keyword's valid version range recorded where the manuals document one: ORCA 4 grid keywords (`Grid4`–`Grid6`, `NoFinalGrid`) are back for ORCA 4; ORCA 5 additions (`DEFGRID1`–`3`, `D4`, `TRAH`/`NoTRAH`), ORCA 6 additions (`GOAT`, DOCKER keywords, `DELTASCF`, r2SCAN hybrids, `wB97X-3c`, `B3LYP-3c`, HGBS/vDZP/pcX/pcH/CRENBL basis sets) and ORCA 7 additions (`COACH`, `SKALA`, `PZ81`, `SURFF`, `g-xTB`, RIJK-MP2 family, `CSF-ROPT2`, `SmartSCF` family, `COSX26`, MOIST solvation keywords, IRC threshold presets, `DHS`/`DHS-TS`, pec/SIGMA/qavg-vSZPs/lcecp basis sets, and the `LibXC(NAME)` functional keywords) are tagged with the version that introduced them. Keywords no ORCA version accepts as simple input (`NoGrid`, `Hessian`, `SOMO`, `RI-J`, …) stay out.

- **Block templates moved into the Keyword Builder** as a new **Blocks** tab: the template list (now also `%docker` and `%solvator`, ORCA 6+) inserts into editable Pre-Coord / Post-Coord text boxes in the tab, synced with the main dialog's boxes on Apply and left unchanged on Cancel. Templates the selected ORCA version does not accept are greyed and labelled, like Search keywords, and templates are also searchable from the Search tab (Apply appends to the Pre-Coord box and shows the Blocks tab). Inserting a template only appends — edited block text is never overwritten — and the automatic %neb/%md blocks for NEB/MD job types are appended in the Blocks tab once when the job type is newly chosen in the builder, never duplicated over an edited block, and not re-added after deletion until the job type is chosen again.

- **Keyword catalog corrections** from a manual audit: `SCAN` is now `SCANfunc` (old inputs still load), the Gradient job type emits `EnGrad`, undocumented bare `HGBS`/`HGBSP`/`AHGBS`/`AHGBSP` and `CRENBL-ECP` are removed, the suffixed HGBS variants and the calendar `jul-`/`jun-`/`may-`/`apr-cc-pV(n+d)Z` basis sets carry their ORCA 6/5 tags, `LibXC(B5050LYP)` is added, `ADFT`/`XFit`/`RPAC` and `LibXC(CASE21)`/`LibXC(HSE06)` are ORCA 6 (not 7), `L-Opt`/`L-OptH` are untagged (present since ORCA 4.2), and `X2C`/`LC-PBE`/`r2SCAN`/`r2SCAN-3c`/`wB97X-D4` carry their introduction versions.

- **Builder state fixes**: a keyword parked by a version switch (grid, `D4`, `GOAT`, PNO/2026 presets) returns to its control when the version accepts it again and is superseded by a new selection in that control, so routes no longer gain a second grid keyword or an unremovable `D4`; `!Raman` is kept verbatim on ORCA 7 (the `%elprop Polar` form is used below 7); `LibXC(NAME)` routes reopen with the functional in the method combo; reopening with an empty route clears stale controls; loading a preset no longer overwrites the Global ORCA version; and the Search tab filters/recolors in place instead of rebuilding its table.

## 4.3.2 — 2026-12-10

- **Box selection** in the Assign QM Region dialog, as in the host's Move Selected Atoms. With **Box Selection: ON**, dragging a rectangle in the 3D view adds every atom inside it to the QM region; in Molecule mode it adds their whole molecules. Like the host's, a box only adds. A drag too small to be a box is ignored, so the region is kept. While box mode is on, the click picker is detached so that the press starting a drag is not taken as a click. Turning it off, or closing the dialog, restores the host's interactor style.

## 4.3.1 — 2026-12-10

- **ONIOM input checked against the ORCA 6.1 manual.** The QM region is now written as one brace group, `QMAtoms {0:1 3:8} end`, the form the manual uses. 4.3.0 wrote several groups (`QMATOMS {0:1} {3:8} END`), a form the manual never shows. If you made a multi-range ONIOM input with 4.3.0, regenerate it. Inputs with a contiguous QM region (one range) were already in the manual's form. Both forms still load.
- A custom QM2 method now has its own basis field, written as `QM2CUSTOMBASIS` (e.g. `"def2-SVP def2/J"`). The manual gives the method and the basis separately, and does not put the basis in `QM2CUSTOMMETHOD`.
- The QM region is picked in its own **Assign QM Region...** dialog. Picking and the "QM" labels in the 3D view are active only while that dialog is open, as in the host's Move Group dialog. The panel says plainly that you pick the QM (high-level) region, and that every other atom is QM2.
- **Color by Layer** colors the 3D view (QM red, QM2 blue) with the host's batch color API, and follows later picks. **Reset Colors** removes the colors, which are also removed when the dialog closes.
- The ONIOM panel moved to the bottom of the settings, just above Second Job.

## 4.3.0 — 2026-12-10

- ONIOM (QM/QM2): a new panel writes ORCA's two-layer subtractive ONIOM. The QM2 method goes on the `!` line as `QM/XTB`, `QM/HF-3C`, `QM/PM3` and the like, or as `QM/QM2` with a `QM2CUSTOMMETHOD`. The QM region goes into a `%qmmm` block as 0-based `QMATOMS` ranges, with the whole system's `Charge_Total` / `Mult_Total`. Loading such an input restores the panel.
- The QM region is picked in the 3D view. A click works as in the host's own dialogs: in Molecule mode it adds or removes the clicked atom's whole connected molecule (Move Group), and in Atom mode it adds or removes one atom (Move Selected Atoms). The indices can also be typed. Clicking empty space keeps the selection; Clear empties it.
- With ONIOM on, the Charge/Mult at the top are the QM region's. The whole-system values are taken from them when ONIOM is first switched on, and the panel shows the formal charge of the selected atoms as a check.
- The input carries a warning comment when ONIOM is on but no QM atoms are selected, and when the route asks for analytic `Freq` (ONIOM needs `NumFreq`).

## 4.2.0 — 2026-11-14

- L-OptH (hydrogen-only optimisation with the L-BFGS optimiser) added to the keyword search catalog. It has no control of its own and is written to the route as typed.
- The keyword set the generator writes was verified by running ORCA 6.1.1: OptH, ma-def2-QZVP, M062X, M06L, LC-PBE, the Pople names with the comma, TRAH, NoCOSX and the %elprop/%eprnmr block forms are accepted as written. Only ORCA 6.1.1 was run; older versions may accept some of what 6.1 refuses.

## 4.1.9 — 2026-11-14

- ma-def2-QZVP is back in the basis-set catalog. It exists in ORCA and was mistakenly removed in 4.1.6, so inputs that should have used it could not select it in 4.1.6 to 4.1.8.
- The standalone COSX checkbox is removed. COSX is not a route keyword on its own (NoCOSX is the switch), so a route built with it was one ORCA would not accept as written.

## 4.1.8 — 2026-11-14

- Optimize H Only writes the OptH keyword again. In 4.1.6 and 4.1.7 it wrote Opt with `%geom optimizehydrogens true` instead, on the reading that ORCA had no OptH keyword; the ORCA 6.1.1 check showed ORCA accepts OptH itself, although the 6.1 manual documents only L-OptH.

## 4.1.7 — 2026-11-14

- ALPB solvation now offers only the solvents ORCA actually has for ALPB. The list previously included solvents an ALPB run cannot use, so a generated input could name a solvent ORCA would refuse.

## 4.1.6 — 2026-11-14

- **Wrong results**, all versions before 4.1.6: properties that ORCA takes only as blocks were written as simple route keywords ORCA does not have. Raman and polarizability are now written as `%elprop`, hyperpolarizability likewise, and the g-tensor and zero-field splitting as `%eprnmr`. A route saved by an older version loads into the corrected form; a removed keyword with no replacement stays in the route as typed.
- Keyword audit against ORCA 6.1: the rest of the simple keywords the builder writes were checked the same way, and the audit is recorded in docs/INPUT_AUDIT.md.

## 4.1.5 — 2026-10-30

- The mouse wheel scrolls the settings dialogs again instead of changing the control under the pointer.

## 4.1.4 — 2026-10-26

- The Load Input button sits at the preview's top right, outside the preview box, instead of overlapping it.

## 4.1.3 — 2026-10-25

- Generated charge/multiplicity and resource settings are preserved across project save and reopen.
- Complex imported and edited input stays authoritative without replacing the project's molecule.
- Automatic file references chosen by Save As are preserved across regeneration and project reopening, and external XYZ filenames are kept in the project settings.
- Extreme numeric input is retained as text instead of overflowing the Qt or RDKit integer fields.
- Unsaved input editors from before a document reset are isolated from the new project state.
- Input files are written through staging, so a failed export leaves the existing file intact.

## 4.1.2 — 2026-10-24

- **Wrong results**: scientific input semantics are preserved across generation and reload. Details of an input the generator did not fully model could be altered when the input was regenerated or the project reopened, so the calculation that ran was not quite the one on screen.
- Zenodo archiving: native Zenodo drafts are preserved and a failed archive resumes the existing draft instead of starting over.

## 4.1.1 — 2026-10-23

- `.inp` files are registered for opening in MoleditPy and for drag and drop onto the main window.
- The original input text is preserved while conditions are recovered and the molecular structure displayed; formats are validated before opening.
- A cancelled or failed load no longer changes the current host file name.

## 4.1.0 — 2026-10-23

- Existing ORCA input files can be loaded from **Load Input File...** or **File > Import > ORCA Input...**, including when no molecule is loaded.
- Supported Cartesian and Z-matrix structures are displayed, and Job 1's resources, keywords, charge and multiplicity are recovered. External XYZ paths are relative to the input file. Additional jobs and unsupported commands remain in the original text.
- Imported or directly edited preview text is authoritative and is preserved through project save/reopen in a single optional `input_text` field. Redundant full text is not stored for normal generated previews, reverted edits, or right after **Reset/Refresh Preview**.
- **Recover Conditions from Text** refreshes the recovered fields and geometry; **Reset/Refresh Preview** explicitly switches back to form-based generation.
- Loading never writes the source input; explicit saves preserve the authoritative text and filenames.

## 4.0.0 — 2026-10-19

- Migrated to PySide6 for MoleditPy 5; supported MoleditPy versions are declared as 5.0.0 through 5.x.
- First-party code is licensed LGPL-3.0-or-later.

## 3.10.0 — 2026-09-24

- **Wrong results**, all versions before 3.10.0: rebuilding a route in the Keyword Builder dropped keywords and block lines it had no control for (among them D3, UKS, DefGrid3, RIJK, gCP, auxiliary bases, %moinp without MORead, %scf MaxIter and unmanaged blocks), and reopening the builder could resurrect keywords the user had deleted. The rebuilt route is now compared with the original and everything unmanaged is carried through verbatim.
- **Wrong results**, all versions before 3.10.0: a %tddft block without a TDA line was rewritten as "TDA false", where ORCA's own default is TDA on. The block now keeps ORCA's default.
- **Wrong results**, all versions before 3.10.0: a second job's `* xyzfile` default used the molecule's file name, so Job 2 read the starting structure. It now follows the saved .inp name, which is what ORCA writes Job 1's geometry to.
- Block consolidation reads % blocks the way ORCA does, through a new shared orca_blocks module: single-line directives (%base, %pointcharges, %compound, %id) have no `end`, known sub-blocks close on their own `end` whatever the indentation, and a `*` line inside a block is no longer taken as the coordinate section.
- Charge/multiplicity: ghost atoms are excluded from the parity check, and charge and multiplicity are recomputed when the molecule is edited while the dialog is open.
- Zenodo archiving no longer invents an "updated" date.

## 3.9.2 — 2026-09-24

- Plugin metadata aligned with the registry. No change to generated input.

## 3.9.1 — 2026-09-22

- Documentation: MoleditPy compatibility badge added to the README. No change to generated input.

## 3.9.0 — 2026-09-16

- The per-species basis treatment first offered for ghost atoms in 3.8.0 is extended to every atom species.

## 3.8.0 — 2026-09-16

- Each ghost symbol can choose its basis treatment. The bulk buttons are dropped from the Ghost Atoms box.

## 3.7.1 — 2026-08-19

- Escape asks before throwing away an edited input.

## 3.7.0 — 2026-08-19

- The Job Manager relay tag used by Submit to Cluster is configurable.
- Keyword Search tab: fixed desync bugs between the search results and the route being built.

## 3.6.1 — 2026-08-16

- Keyword Search: fixed the apply mappings and the filter, so a found keyword is written to the route in the form the catalog specifies.

## 3.6.0 — 2026-08-16

- New keyword Search tab: search the ORCA keyword catalog and apply entries to the route being built.
- Zenodo archiving: a retry survives a draft left behind by a failed run, and legacy licence ids are normalised before they are sent to Zenodo.

## 3.5.0 — 2026-08-06

- Optional "Submit to Cluster..." handoff: send the generated job to Job Manager.
- Releases are archived to Zenodo automatically when a release is published.

## 3.4.4 — 2026-07-30

- Z-matrix generation prefers non-collinear dihedral references, avoiding degenerate Z-matrices for near-linear arrangements.

## 3.4.3 — 2026-07-22

- Fixed a fatal crash in the syntax highlighter under PyQt6 (an unscoped enum), and a bug that could leave the preview blank.

## 3.4.2 — 2026-07-11

- Bug fixes ported from the Gaussian Input Generator Pro audit, a guard against a missing numpy, and coord_format presets.

## 3.4.1 — 2026-07-11

- Tabs reordered to put Job Type first.

## 3.4.0 — 2026-07-09

- **Wrong results**: %moinp could corrupt the generated input when % blocks were consolidated, so an input asking ORCA to read orbitals from a file did not always say so by the time it was written. Fixed.
- A document reset is deferred when closing the dialog is cancelled, instead of resetting under a dialog that stayed open.

## 3.3.4 — 2026-07-04

- The release package includes the README and LICENSE; mojibake in the README is fixed. No change to generated input.

## 3.3.3 — 2026-06-25

- NEB sub-panel with 10 variants, and xyzfile / no-coordinate input formats.

## 3.3.2 — 2026-06-25

- **Wrong results**: MOREAD was written on the route line. ORCA takes the orbitals file through the %moinp directive, so an input built with MOREAD did not read the file it named. It is written as %moinp now.

## 3.3.1 — 2026-06-25

- The Advanced tab is scrollable.

## 3.3.0 — 2026-06-25

- Expanded ORCA coverage: EnGrad, NumGrad and ESD job types, SlowConv, and properties; a %neb block template that is inserted automatically when a NEB job is chosen.
- Block templates: SCF guess, COSX, RI-SOMF(1X), KeepDens/KeepInts, %dft and %frag, with inline comments explaining each.
- BS-DFT, FOD, UNO/SOMO, OptRot, print level, NumHess and a %mp2 block.
- %pal and %maxcore are removed from the block insert menu; they are managed by the resource settings instead.

## 3.2.0 — 2026-06-25

- New job types: GOAT, NEB-CI, NEB-TS and MD, with a %md block template.
- New methods: EOM-CCSD, STEOM-CCSD and ROCIS.
- Second job ($new_job) support.
- Document state: the dialog shows the document title and a dirty flag, saves with Ctrl+S, and prompts on close when there are unsaved changes.
- Keyword corrections verified against ORCA's documentation: NoFinalGrid removed, ALPB guarded to the xTB methods it belongs to, the TDDFT tab guarded, the ROCIS block and CASSCF nroots corrected, and new functionals added. Dispersion is no longer offered for 3c and semi-empirical methods, where it does not apply.

## 3.1.0 — 2026-06-24

- Internal cleanup to align with the current plugin API. No change to generated input.

## 3.0.0 — 2026-06-20

- The dialog lifecycle uses the host's register_window/get_window API instead of injecting the dialog into the main window, and the supported MoleditPy version is declared.
- Contributing guide, code of conduct, security policy and issue templates added; releases are made through a GitHub Actions workflow from this version on.

## 2.4.5 — 2026-05-26

- 3D selection labels: the plugin's mixins implement the label display themselves, so the labels for atoms picked in the 3D view appear reliably.

## 2.4.4 — 2026-05-26

- 3D selection labels are routed through the plugin's mixin implementation.

## 2.4.3 — 2026-04-23

- Fixed a Def2/JK substring-matching bug in keyword handling, the default coordinate format not matching the combo box, and three bugs in the Keyword Builder.

## 2.4.2 — 2026-04-23

- Fixed a launch bug, and generated filenames gain an automatic suffix.

## 2.4.1 — 2026-04-23

- **Wrong results**: the invalid `Singlets` keyword is no longer written into the %tddft block. ORCA does not take it there, so TD-DFT inputs built with it were not the inputs they appeared to be.

## 2.4.0 — 2026-04-18

- Unsaved-changes guard: editing the input marks the project modified, and a project file is not saved on the plugin's behalf until the dialog or its settings have been used. Document reset is handled in full.

## 2.3.1 — 2026-04-15

- Templates no longer save charge or multiplicity, so a template cannot silently impose them on the next molecule.

## 2.3.0 — 2026-04-15

- New OptH job type (optimise hydrogens only).
- Fixed Opt/Freq keyword generation bugs.
- Automatic core detection uses physical cores and copes with psutil returning None.
- A test suite and GitHub CI are added.

## 2.2.1 — 2026-04-12

- Special atom labels from the XYZ Editor plugin (a unique name per atom, like "C:") are supported in both XYZ and Z-matrix output.

## 2.2.0 — 2026-04-11

- Internal hardening: missing attributes are guarded and silenced exceptions are logged instead. No change to generated input.

## 2.1.1 — 2026-04-06

- Current-file name detection simplified: unreliable fallback lookups were removed.

## 2.1.0 — 2026-04-04

- Relaxed surface scans generate an Opt route with a %geom Scan block instead of appending a Scan keyword to the route, which is the form ORCA expects; the constraint table's scan toggles were reworked with it.

## 2.0.0 — 2026-04-02

- Updated for MoleditPy 3.0.0.

## 1.0.3 — 2026-03-21

- Improved ORCA block spacing and nested block parsing in the generated input.

## 1.0.2 — 2026-03-21

- Fixed 3D atom selection in the Keyword Builder, which referenced the wrong tab widget.

## 1.0.1 — 2026-03-21

- Keyword generation cleaned up: redundant Opt and TightOpt keywords are pruned, duplicate keywords across merged % blocks (MaxIter, NRoots and others) are removed, and all % blocks are merged into one. TightOpt is the default optimisation convergence and is persisted.
- The Properties tab is renamed to Advanced and moved last; keyword syntax highlighting uses dark red.

## 1.0.0 — 2026-03-21

- First release. ORCA input generation with a live preview, a Keyword Builder with interactive constraints and scans built by picking atoms in the 3D view, presets that include charge and multiplicity, and the setup persisted in .pmeprj project files.
