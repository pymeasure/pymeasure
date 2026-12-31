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
from io import StringIO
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


@pytest.fixture
def set_locale_encoding(monkeypatch):
    """Emulate a computer with another locale encoding."""
    read_text = Path.read_text

    def set_encoding(locale_encoding):
        monkeypatch.setattr(
            Path,
            "read_text",
            lambda self, encoding: read_text(
                self, encoding=locale_encoding if encoding == "locale" else encoding
            ),
        )

    return set_encoding


@pytest.fixture
def saved(monkeypatch, tmp_path):
    """Path of the file which is selected in the dialog."""
    path = tmp_path / "saved.txt"

    class _FakeDialog:
        def __init__(self, save=False, names=()):
            pass

        def exec(self):
            return True

        def selectedFiles(self):
            return [str(path)]

    monkeypatch.setattr(sequencer_widget, "SequenceDialog", _FakeDialog)
    return path


def test_save_and_load_non_ascii_sequence(non_ascii_widget, saved, tmp_path):
    source = tmp_path / "source.txt"
    source.write_text(NON_ASCII_SEQUENCE, encoding="utf-8-sig")

    non_ascii_widget.load_sequence(filename=str(source))
    non_ascii_widget.save_sequence()

    assert saved.read_bytes().startswith(codecs.BOM_UTF8)
    assert saved.read_text(encoding="utf-8-sig") == NON_ASCII_SEQUENCE


def test_save_ascii_sequence_without_bom(qtbot, saved):
    """Older versions cannot read a file with a BOM on every computer."""
    parent = _FakeParent()
    parent.procedure_class = type("P", (_FakeProcedure,), {"voltage": FloatParameter("Voltage")})
    qtbot.addWidget(parent)
    widget = SequencerWidget(inputs=["voltage"], parent=parent)
    qtbot.addWidget(widget)
    source = saved.with_name("source.txt")
    source.write_bytes(b'- "Voltage", "[1, 2]"')

    widget.load_sequence(filename=str(source))
    widget.save_sequence()

    assert saved.read_bytes() == source.read_bytes()


@pytest.mark.parametrize(
    ("name", "encoding"),
    [
        ("Current (µA)", "cp1252"),
        ("偏压", "gbk"),  # these bytes are valid UTF-8 as well
    ],
)
def test_read_sequence_file_in_locale_encoding(set_locale_encoding, tmp_path, name, encoding):
    """Files saved by older versions remain readable."""
    sequence = f'- "Voltage", "[1, 2]"\n-- "{name}", "[3]"'
    path = tmp_path / "old.txt"
    path.write_text(sequence, encoding=encoding)
    set_locale_encoding(encoding)

    text = sequencer_widget._read_sequence_file(str(path), ["Voltage", name]).read()

    assert text == sequence


@pytest.mark.parametrize(
    ("sequence", "encoding", "locale_encoding"),
    [
        # "ÂµA" in cp1252 has the same bytes as "µA" in UTF-8.
        ('- "Größe", "[1, 2]"\n-- "ÂµA", "[3]"', "cp1252", "cp1252"),
        ('- "Sample", "[\'試料\']"', "utf-8", "cp932"),
    ],
)
def test_read_sequence_file_in_other_encoding(
    set_locale_encoding, tmp_path, sequence, encoding, locale_encoding
):
    """The other encoding is used if the file cannot be decoded with the first one."""
    path = tmp_path / "old.txt"
    path.write_text(sequence, encoding=encoding)
    set_locale_encoding(locale_encoding)

    text = sequencer_widget._read_sequence_file(str(path), ["Sample", "µA"]).read()

    assert text == sequence


def test_load_utf8_sequence_without_bom(
    non_ascii_widget, set_locale_encoding, monkeypatch, tmp_path
):
    """Older versions saved in UTF-8 without a BOM, if this was the default of Python."""
    path = tmp_path / "old.txt"
    path.write_text(NON_ASCII_SEQUENCE, encoding="utf-8")
    set_locale_encoding("cp1252")
    previews = []

    class _Dialog(SequenceDialog):
        def exec(self):
            self.update_preview(str(path))
            model = self.preview_param.model()
            assert model is not None
            previews.append(model.data(model.index(0, 1)))
            return True

        def selectedFiles(self):
            return [str(path)]

    monkeypatch.setattr(sequencer_widget, "SequenceDialog", _Dialog)

    non_ascii_widget.load_sequence()

    assert previews == ["Current (µA)"]
    loaded = StringIO()
    non_ascii_widget.data.save(loaded)
    assert loaded.getvalue() == NON_ASCII_SEQUENCE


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
