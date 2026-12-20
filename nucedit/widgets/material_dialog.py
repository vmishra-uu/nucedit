"""Insert-material dialog: pick a library material, set density/enrichment/library, preview, insert."""

from __future__ import annotations

import re
from typing import Optional

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QSpinBox, QVBoxLayout)

from nucedit.reference import materials as M


def detect_library(text: str, lang_id: str) -> str:
    """Most common ACE suffix already used in the document (e.g. '09c'), else a default."""
    found = re.findall(r"\b\d{4,6}\.(\d{2}c)\b", text)
    if found:
        return max(set(found), key=found.count)
    return "03c" if lang_id == "serpent" else "80c"


def next_mcnp_material(text: str) -> int:
    nums = [int(n) for n in re.findall(r"(?im)^\s{0,4}m(\d+)\s", text)]
    return (max(nums) + 1) if nums else 1


def next_scale_mixture(text: str) -> int:
    from nucedit.languages import BY_ID
    nums = [int(s.name) for s in BY_ID["scale"].symbols(text) if s.kind == "mixture" and s.name.isdigit()]
    return (max(nums) + 1) if nums else 1


class MaterialDialog(QDialog):
    def __init__(self, parent, lang_id: str, doc_text: str, preselect: Optional[str] = None,
                 name: Optional[str] = None, number: Optional[int] = None):
        super().__init__(parent)
        self.lang_id = lang_id
        self.setWindowTitle("Insert material from library")
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.mat = QComboBox()
        for m in sorted(M.MATERIALS, key=lambda m: (m.category, m.name)):
            self.mat.addItem(f"{m.name}   [{m.category}]", m.key)
        if preselect:
            i = self.mat.findData(preselect)
            if i >= 0:
                self.mat.setCurrentIndex(i)
        form.addRow("Material", self.mat)

        self.name = QLineEdit(name or "")
        self.number = QSpinBox()
        self.number.setRange(1, 99999999)
        self.number.setValue(number or (next_scale_mixture(doc_text) if lang_id == "scale" else next_mcnp_material(doc_text)))
        if lang_id == "mcnp":
            form.addRow("Material number", self.number)
        elif lang_id == "scale":
            form.addRow("Mixture number", self.number)
        else:
            form.addRow("Name / variable", self.name)

        self.density = QDoubleSpinBox()
        self.density.setDecimals(6)
        self.density.setRange(1e-8, 30)
        self.density.setSuffix(" g/cm³")
        form.addRow("Density", self.density)

        self.enrich_label = QLabel("Enrichment")
        self.enrich = QDoubleSpinBox()
        self.enrich.setDecimals(4)
        self.enrich.setRange(0, 100)
        form.addRow(self.enrich_label, self.enrich)

        row = QHBoxLayout()
        self.lib = QLineEdit(detect_library(doc_text, lang_id))
        self.lib.setMaximumWidth(80)
        self.endf8 = QCheckBox("Library has C-12/C-13 and O-18 (ENDF/B-VIII style)")
        self.endf8.setChecked(M.guess_endf8(self.lib.text()) or (lang_id == "scale" and "v8.0" in doc_text.lower()))
        if lang_id != "scale":
            row.addWidget(self.lib)
        row.addWidget(self.endf8)
        row.addStretch(1)
        if lang_id not in ("openmc_py",):
            form.addRow("Library suffix" if lang_id != "scale" else "Library", row)

        self.frac = QComboBox()
        self.frac.addItems(["mass fractions", "atom fractions"])
        if lang_id not in ("openmc_py", "scale"):
            form.addRow("Fractions", self.frac)

        srow = QHBoxLayout()
        self.tmp = QDoubleSpinBox()
        self.tmp.setRange(0, 5000)
        self.tmp.setSuffix(" K  (0 = omit)")
        self.burn = QCheckBox("burn 1")
        srow.addWidget(self.tmp)
        srow.addWidget(self.burn)
        srow.addStretch(1)
        if lang_id == "serpent":
            form.addRow("Serpent options", srow)
        elif lang_id == "scale":
            self.burn.hide()
            self.tmp.setSuffix(" K")
            self.tmp.setValue(293.0)
            form.addRow("Temperature", srow)

        lay.addLayout(form)
        self.source = QLabel("")
        self.source.setWordWrap(True)
        lay.addWidget(self.source)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        f = QFont("Menlo")
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.preview.setFont(f)
        lay.addWidget(self.preview, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Insert")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

        self.mat.currentIndexChanged.connect(self._material_changed)
        for w in (self.name, self.lib):
            w.textChanged.connect(self._update)
        self.lib.textChanged.connect(lambda t: self.endf8.setChecked(M.guess_endf8(t)))
        for w in (self.density, self.enrich, self.tmp, self.number):
            w.valueChanged.connect(self._update)
        for w in (self.endf8, self.burn):
            w.toggled.connect(self._update)
        self.frac.currentIndexChanged.connect(self._update)
        self._name_was_auto = not bool(name)
        self._material_changed()

    def material(self) -> M.MaterialDef:
        return M.BY_KEY[self.mat.currentData()]

    def _material_changed(self, *_):
        m = self.material()
        self.density.blockSignals(True)
        self.density.setValue(m.density)
        self.density.blockSignals(False)
        has = m.enrich is not None
        self.enrich_label.setVisible(has)
        self.enrich.setVisible(has)
        if has:
            self.enrich_label.setText(m.enrich[1])
            self.enrich.blockSignals(True)
            self.enrich.setValue(m.enrich[2])
            self.enrich.blockSignals(False)
        if self._name_was_auto:
            self.name.blockSignals(True)
            self.name.setText(m.key)
            self.name.blockSignals(False)
        self.burn.setChecked(m.category == "fuel")
        self.source.setText(f"<i>Source:</i> {m.source}" if m.source else "<i>Natural isotopic abundances; check density for your conditions.</i>")
        self._update()

    def text(self) -> str:
        m = self.material()
        enr = self.enrich.value() if m.enrich else None
        dens = self.density.value()
        if self.lang_id == "serpent":
            return M.render_serpent(m, self.name.text() or m.key, dens, self.lib.text(), enr, self.endf8.isChecked(),
                                    self.frac.currentIndex() == 0, self.tmp.value() or None, self.burn.isChecked())
        if self.lang_id == "scale":
            return M.render_scale(m, self.number.value(), dens, self.tmp.value() or 293.0, enr, self.endf8.isChecked())
        if self.lang_id == "mcnp":
            return M.render_mcnp(m, self.number.value(), dens, self.lib.text(), enr, self.endf8.isChecked(),
                                 self.frac.currentIndex() == 0)
        return M.render_openmc(m, self.name.text() or m.key, dens, enr)

    def _update(self, *_):
        self.preview.setPlainText(self.text())
