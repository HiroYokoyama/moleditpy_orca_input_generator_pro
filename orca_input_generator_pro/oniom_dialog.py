"""Non-modal dialog for assigning ONIOM layers by picking in the 3D view.

Picking is live only while this dialog is open, like the host's Move
Group / Move Selected Atoms dialogs: opening it attaches the picker to
the 3D view and labels the assigned atoms there; closing it detaches the
picker and removes the labels. The layer sets themselves belong to the
main dialog (*owner*), which also builds the input from them.
"""

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .mixins import Dialog3DPickingMixin

MODE_MOLECULE = "molecule"
MODE_ATOM = "atom"

# A drag smaller than this (pixels, both ways) is a click, not a box.
_MIN_BOX_PIXELS = 15


def atoms_in_box(positions, to_display, viewport):
    """Indices of atoms whose display position falls inside *viewport*.

    positions: (x, y, z) world coordinates per atom; to_display: maps a
    world point to display (x, y); viewport: (x0, y0, x1, y1) as PyVista's
    rectangle selection reports it. Returns None for a drag too small to
    be a box (the host treats that as a click).
    """
    x0, y0, x1, y1 = viewport
    x_min, x_max = min(x0, x1), max(x0, x1)
    y_min, y_max = min(y0, y1), max(y0, y1)
    if x_max - x_min < _MIN_BOX_PIXELS and y_max - y_min < _MIN_BOX_PIXELS:
        return None
    inside = []
    for idx, pos in enumerate(positions):
        dx, dy = to_display(pos)
        if x_min <= dx <= x_max and y_min <= dy <= y_max:
            inside.append(idx)
    return inside


class OniomLayerDialog(Dialog3DPickingMixin, QDialog):
    """Assign the QM region (ORCA's high level) by clicking atoms."""

    def __init__(self, owner, main_window):
        # The mixin precedes QDialog so that its eventFilter is the one Qt
        # calls; it takes no parent, so both initialisers run explicitly.
        QDialog.__init__(self, owner)
        Dialog3DPickingMixin.__init__(self)
        self.owner = owner
        self.main_window = main_window
        self.setWindowTitle("Assign ONIOM QM Region")
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.Tool)

        layout = QVBoxLayout(self)
        self.instructions = QLabel(
            "Click atoms in the 3D view to add them to the QM region (the "
            "high-level layer, written to QMAtoms); clicking atoms already in "
            "it returns them to QM2. Every atom you do not pick is QM2. "
            "Molecule mode works like Move Group (the whole connected "
            "molecule), Atom mode like Move Selected Atoms (one atom). "
            "Clicking empty space keeps the selection."
        )
        self.instructions.setWordWrap(True)
        layout.addWidget(self.instructions)

        form = QFormLayout()
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Molecule (connected group)", "Atom (single atom)"])
        form.addRow("Pick mode:", self.mode_combo)
        self.target_combo = QComboBox()
        self.target_combo.addItems(["QM"])
        form.addRow("Assign to:", self.target_combo)
        self.target_label = form.labelForField(self.target_combo)
        layout.addLayout(form)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        self.box_btn = QPushButton("Box Selection: OFF")
        self.box_btn.setCheckable(True)
        self.box_btn.setToolTip(
            "Drag a rectangle in the 3D view to add every atom inside it to "
            "the QM region (in Molecule mode, their whole molecules), as "
            "in the host's Move Selected Atoms. Turn it off to rotate the "
            "view or click atoms again."
        )
        self.box_btn.toggled.connect(self.toggle_box_selection)
        buttons.addWidget(self.box_btn)
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setToolTip("Return every atom to QM2.")
        self.clear_btn.clicked.connect(self._on_clear)
        buttons.addWidget(self.clear_btn)
        buttons.addStretch()
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.close)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)

        self._original_style = None
        self.resize(420, 230)
        self.refresh()

    # The picking mixin reads self.mol; the owner keeps the live molecule.
    @property
    def mol(self):
        self.owner._resolve_live_mol()
        return self.owner.mol

    def target_layer(self):
        if self.owner._oniom_three_layer() and self.target_combo.currentIndex() == 1:
            return "M"
        return "H"

    def pick_mode(self):
        return MODE_MOLECULE if self.mode_combo.currentIndex() == 0 else MODE_ATOM

    def on_atom_picked(self, atom_idx):
        self.owner.oniom_apply_pick(atom_idx, self.pick_mode(), self.target_layer())

    def clear_selection(self):
        """A click on empty space (called by the picking mixin). Like the
        host's Move Group dialog, it keeps the layers: Clear empties them."""

    # --- box selection (as in the host's Move Selected Atoms) -------------

    def _plotter(self):
        v3d = getattr(self.main_window, "view_3d_manager", None)
        return getattr(v3d, "plotter", None) if v3d is not None else None

    def toggle_box_selection(self, checked):
        plotter = self._plotter()
        if plotter is None or getattr(plotter, "interactor", None) is None:
            if checked:
                self.box_btn.setChecked(False)
            return
        interactor = plotter.interactor
        if checked:
            self.box_btn.setText("Box Selection: ON")
            # The click picker would take the press that starts the drag.
            if self.picking_enabled:
                interactor.removeEventFilter(self)
            if self._original_style is None:
                self._original_style = interactor.GetInteractorStyle()
            plotter.enable_rectangle_picking(
                callback=self.on_rectangle_picked,
                show_message=False,
                start=True,
                color="red",
            )
        else:
            self.box_btn.setText("Box Selection: OFF")
            try:
                plotter.disable_picking()
            except Exception as exc:
                logging.warning("disable rectangle picking failed: %s", exc)
            if self._original_style is not None:
                # Through PyVista's bookkeeping, so its update_style()
                # re-asserts the host's style instead of RubberBandPick.
                try:
                    plotter.iren.style = self._original_style
                except AttributeError:
                    interactor.SetInteractorStyle(self._original_style)
                self._original_style = None
            if self.picking_enabled:
                interactor.installEventFilter(self)

    def on_rectangle_picked(self, selection):
        """PyVista rectangle-selection callback: add the boxed atoms."""
        viewport = getattr(selection, "viewport", None)
        v3d = getattr(self.main_window, "view_3d_manager", None)
        plotter = self._plotter()
        positions = getattr(v3d, "atom_positions_3d", None)
        if viewport is None or plotter is None or positions is None:
            return
        renderer = plotter.renderer

        def to_display(pos):
            renderer.SetWorldPoint(float(pos[0]), float(pos[1]), float(pos[2]), 1.0)
            renderer.WorldToDisplay()
            point = renderer.GetDisplayPoint()
            return point[0], point[1]

        inside = atoms_in_box(positions, to_display, viewport)
        if inside:
            self.owner.oniom_assign_box(inside, self.pick_mode(), self.target_layer())

    def _on_clear(self):
        self.owner._on_oniom_clear()

    def refresh(self):
        """Mirror the owner's state: target choice, status and labels."""
        three = self.owner._oniom_three_layer()
        self.target_combo.setVisible(three)
        if self.target_label is not None:
            self.target_label.setVisible(three)
        if not three and self.target_combo.currentIndex() != 0:
            self.target_combo.setCurrentIndex(0)
        self.status_label.setText(self.owner.oniom_summary_label.text())
        if not self.picking_enabled:
            return
        try:
            labels = self.owner.oniom_layer_labels()
            if labels:
                self.show_atom_labels_for(labels)
            else:
                self.clear_selection_labels()
        except Exception as exc:
            logging.warning("ONIOM atom labels failed: %s", exc)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.picking_enabled:
            self.owner._resolve_live_mol()
            self.enable_picking()
        self.refresh()

    def hideEvent(self, event):
        # Every way out (Close, Esc, the title-bar X, the owner closing)
        # hides the dialog, so the picker is detached and the host's
        # interactor style restored here.
        if self.box_btn.isChecked():
            self.box_btn.setChecked(False)
        self.disable_picking()
        super().hideEvent(event)
