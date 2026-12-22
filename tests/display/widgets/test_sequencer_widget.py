#
# This file is part of the PyMeasure package.
#
# Copyright (c) 2013-2026 PyMeasure Developers
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#

import codecs
from pathlib import Path
from typing import Any

import pytest

from pymeasure.display.Qt import QtCore, QtGui, QtWidgets
from pymeasure.display.widgets import sequencer_widget
from pymeasure.display.widgets.sequencer_widget import (
    ComboBoxDelegate,
    SequenceDialog,
    SequencerWidget,
)
from pymeasure.experiment import FloatParameter, Procedure


class _FakeProcedure(Procedure):
    DATA_COLUMNS = []


class _FakeParent(QtWidgets.QWidget):
    """Minimal parent implementing the SequencerParent interface."""

    procedure_class: type[Procedure] = _FakeProcedure
    displays: list[str] = []

    def make_procedure(self) -> Procedure:
        return _FakeProcedure()

    def queue(self, procedure: Procedure | None = None) -> None:
        self.queued = procedure


class _NonAsciiProcedure(Procedure):
    current = FloatParameter("Current (µA)")
    angle = FloatParameter("Winkel für 測定 (°)")

    DATA_COLUMNS = []


NON_ASCII_SEQUENCE = '- "Current (µA)", "[1, 2]"\n-- "Winkel für 測定 (°)", "[3]"'


@pytest.fixture
def non_ascii_widget(qtbot):
    parent = _FakeParent()
    parent.procedure_class = _NonAsciiProcedure
    qtbot.addWidget(parent)
    widget = SequencerWidget(inputs=["current", "angle"], parent=parent)
    qtbot.addWidget(widget)
    return widget


def test_save_and_load_non_ascii_sequence(non_ascii_widget, monkeypatch, tmp_path):
    source = tmp_path / "source.txt"
    source.write_text(NON_ASCII_SEQUENCE, encoding="utf-8-sig")
    saved = tmp_path / "saved.txt"

    class _FakeDialog:
        def __init__(self, save=False):
            pass

        def exec(self):
            return True

        def selectedFiles(self):
            return [str(saved)]

    monkeypatch.setattr(sequencer_widget, "SequenceDialog", _FakeDialog)

    non_ascii_widget.load_sequence(filename=str(source))
    non_ascii_widget.save_sequence()

    assert saved.read_bytes().startswith(codecs.BOM_UTF8)
    assert saved.read_text(encoding="utf-8-sig") == NON_ASCII_SEQUENCE


@pytest.mark.parametrize(
    ("name", "encoding"),
    [
        ("Current (µA)", "cp1252"),
        ("偏压", "gbk"),  # these bytes are valid UTF-8 as well
    ],
)
def test_read_sequence_file_in_locale_encoding(monkeypatch, tmp_path, name, encoding):
    """Files saved by older versions remain readable."""
    sequence = f'- "{name}", "[1, 2]"'
    path = tmp_path / "old.txt"
    path.write_text(sequence, encoding=encoding)
    read_text = Path.read_text
    # Emulate a computer with that locale encoding, which is used for `encoding=None`.
    locale_encoding = encoding
    monkeypatch.setattr(
        Path,
        "read_text",
        lambda self, encoding=None: read_text(self, encoding=encoding or locale_encoding),
    )

    assert sequencer_widget._read_sequence_file(str(path)).read() == sequence


def test_preview_non_ascii_sequence(qtbot, tmp_path):
    path = tmp_path / "sequence.txt"
    path.write_text(NON_ASCII_SEQUENCE, encoding="utf-8-sig")
    dialog = SequenceDialog()
    qtbot.addWidget(dialog)

    dialog.update_preview(str(path))

    model = dialog.preview_param.model()
    assert model is not None
    assert model.data(model.index(0, 1)) == "Current (µA)"


def test_fake_parent_constructs(qtbot):
    """A parent implementing the protocol is accepted."""
    parent = _FakeParent()
    qtbot.addWidget(parent)

    widget = SequencerWidget(parent=parent)
    qtbot.addWidget(widget)

    assert widget._parent is parent


def test_plain_qwidget_parent_rejected(qtbot):
    """A plain QWidget does not implement SequencerParent and is rejected at runtime."""
    # Annotated as Any so this exercises the runtime guard without a static type error;
    # the static rejection of a plain QWidget is covered by pyright.
    plain_parent: Any = QtWidgets.QWidget()
    qtbot.addWidget(plain_parent)

    with pytest.raises(TypeError, match="make_procedure"):
        SequencerWidget(parent=plain_parent)


def test_non_qwidget_parent_rejected():
    """An object implementing the protocol but not a QWidget is rejected at runtime."""

    class _ProtocolOnlyParent:
        procedure_class: type[Procedure] = _FakeProcedure
        displays: list[str] = []

        def make_procedure(self) -> Procedure:
            return _FakeProcedure()

        def queue(self, procedure: Procedure | None = None) -> None:
            pass

    with pytest.raises(TypeError, match="must be a QWidget"):
        SequencerWidget(parent=_ProtocolOnlyParent())


def test_combobox_delegate_materializes_choices(qtbot):
    """An iterable of choices is materialized, so its values survive iteration."""
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    choices = (choice for choice in ["a", "b"])

    delegate = ComboBoxDelegate(parent, choices)

    assert delegate.items == ["a", "b"]


def test_combobox_delegate_reuses_choices_across_editors(qtbot):
    """Every editor receives all choices, even from a single-pass iterable."""
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    choices = (choice for choice in ["a", "b"])
    delegate = ComboBoxDelegate(parent, choices)
    index = QtCore.QModelIndex()
    option = QtWidgets.QStyleOptionViewItem()

    first_editor = delegate.createEditor(parent, option, index)
    second_editor = delegate.createEditor(parent, option, index)

    for editor in (first_editor, second_editor):
        assert [editor.itemText(i) for i in range(editor.count())] == ["a", "b"]


def test_combobox_delegate_set_editor_data_uses_materialized_items(qtbot):
    """The current cell value is selected after the choices have been consumed."""
    parent = QtWidgets.QWidget()
    qtbot.addWidget(parent)
    choices = (choice for choice in ["a", "b"])
    delegate = ComboBoxDelegate(parent, choices)
    model = QtGui.QStandardItemModel(1, 1)
    model.setData(model.index(0, 0), "b")
    index = model.index(0, 0)

    editor = delegate.createEditor(parent, QtWidgets.QStyleOptionViewItem(), index)
    delegate.setEditorData(editor, index)

    assert editor.currentText() == "b"
