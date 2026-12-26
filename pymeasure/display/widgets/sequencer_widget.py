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
import logging
import os
from collections import ChainMap
from collections.abc import Generator, Iterable, Iterator, Sequence
from functools import partial
from inspect import signature
from io import StringIO
from pathlib import Path
from typing import Any, Protocol, cast, runtime_checkable

from ...experiment.procedure import Procedure
from ...experiment.sequencer import SequenceEvaluationError, SequenceHandler
from ..Qt import QtCore, QtGui, QtWidgets

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


def _read_sequence_file(filename: str, names: Iterable[str]) -> StringIO:
    """Read a sequence file.

    Files with a byte order mark (BOM) are UTF-8. Older versions saved the files without a BOM,
    either in the locale encoding or in UTF-8, depending on the computer and the Python version.
    These files are read as UTF-8 if they contain a non-ASCII parameter name in this encoding, and
    in the locale encoding otherwise. If the first encoding cannot decode the file, the other one
    is used.

    :param filename: Name of the file.
    :param names: Names of the parameters which can be used in the sequence.
    """
    path = Path(filename)
    data = path.read_bytes()
    if data.startswith(codecs.BOM_UTF8):
        return StringIO(path.read_text(encoding="utf-8-sig"))
    is_utf8 = any(f'"{name}"'.encode() in data for name in names if not name.isascii())
    first, second = ("utf-8", "locale") if is_utf8 else ("locale", "utf-8")
    try:
        return StringIO(path.read_text(encoding=first))
    except UnicodeDecodeError:
        return StringIO(path.read_text(encoding=second))


class SequencerTreeModel(QtCore.QAbstractItemModel):
    """ Model for sequencer data

        :param header: List of string representing header data
        :param data: data associated with the model
        :param parent: A QWidget that QT will give ownership of this Widget to.
    """

    def __init__(
        self,
        data: SequenceHandler,
        header: Sequence[str] = ("Level", "Parameter", "Sequence"),
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self.header = header
        self.root = data

    def add_node(self, parameter, parent=None):
        """ Add a row in the sequencer """
        if parent is None:
            parent = self.createIndex(-1, -1)

        idx = len(self.root.children(parent))
        parent_seq_item = parent.internalPointer()

        self.beginInsertRows(parent, idx, idx)
        seq_item, child_row = self.root.add_node(parameter, parent_seq_item)
        self.endInsertRows()
        return self.createIndex(child_row, 0, seq_item)

    def remove_node(self, index: QtCore.QModelIndex) -> QtCore.QModelIndex:
        """ Remove a row in the sequencer """

        children = self.rowCount(index)
        seq_item = index.internalPointer()
        # Remove children from last to first
        while (children > 0):
            child = children - 1
            children_seq_item = self.root.get_children(seq_item, child)
            self.remove_node(self.createIndex(child, 0, children_seq_item))
            children = self.rowCount(index)

        self.beginRemoveRows(index.parent(), index.row(), index.row())
        parent_seq_item, parent_row = self.root.remove_node(seq_item)
        self.endRemoveRows()
        return self.createIndex(parent_row, 0, parent_seq_item)

    def flags(self, index: QtCore.QModelIndex) -> QtCore.Qt.ItemFlag:
        """ Set the flags for the item at the given QModelIndex.

            Here, we just set all indexes to enabled, and selectable.
        """
        if not index.isValid():
            return_value = QtCore.Qt.ItemFlag.NoItemFlags
        else:
            return_value = QtCore.Qt.ItemFlag.ItemIsEnabled | \
                           QtCore.Qt.ItemFlag.ItemIsSelectable
            if index.column() >= 1:
                return_value |= QtCore.Qt.ItemFlag.ItemIsEditable
        return return_value

    def data(
        self, index: QtCore.QModelIndex, role: int = QtCore.Qt.ItemDataRole.DisplayRole
    ) -> None | str | QtCore.QObject:
        """Return the data to display for the given index and the given role.

        This method should not be called directly.
        This method is called implicitly by the QTreeView that is
        displaying us, as the way of finding out what to display where.
        """
        if not index.isValid() or role != QtCore.Qt.ItemDataRole.DisplayRole:
            return

        data = index.internalPointer()[index.column()]

        if not isinstance(data, QtCore.QObject):
            data = str(data)

        return data

    def index(
        self, row: int, column: int, parent: QtCore.QModelIndex | None = None
    ) -> QtCore.QModelIndex:
        """Return a QModelIndex instance pointing the row and column underneath the parent given.
        This method should not be called directly. This method is called implicitly by the
        QTreeView that is displaying us, as the way of finding out what to display where.
        """
        if not parent or not parent.isValid():
            parent_data = None
        else:
            parent_data = parent.internalPointer()

        seq_item = self.root.get_children(parent_data, row)
        child = seq_item
        if child is None:
            return QtCore.QModelIndex()
        return self.createIndex(row, column, child)

    def parent(self, index: QtCore.QModelIndex | None = None):
        """ Return the index of the parent of a given index. If index is not supplied,
        return an invalid QModelIndex.

        :param index: QModelIndex optional.
        :return:
        """

        if not index or not index.isValid():
            return QtCore.QModelIndex()

        child = index.internalPointer()
        parent, parent_row = self.root.get_parent(child)

        if parent is None:
            return QtCore.QModelIndex()

        index = self.createIndex(parent_row, 0, parent)
        return index

    def rowCount(self, parent: QtCore.QModelIndex | None = None) -> int:
        """Return the number of children of a given parent.

        If an invalid QModelIndex is supplied, return the number of children under the root.

        :param parent: QModelIndex
        """
        if parent is not None and parent.column() > 0:
            return 0

        if parent is None or not parent.isValid():
            parent = None
        else:
            parent = parent.internalPointer()

        rows = len(self.root.children(parent))
        return rows

    def columnCount(self, parent: QtCore.QModelIndex | None = None) -> int:
        """Return the number of columns in the model header.

        The parent parameter exists only to support the signature of QAbstractItemModel.
        """
        return len(self.header)

    def headerData(
        self,
        section: int,
        orientation: QtCore.Qt.Orientation,
        role: int = QtCore.Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        """Return the header data for the given section, orientation and role.

        This method should not be called directly.
        This method is called implicitly by the QTreeView that is displaying us,
        as the way of finding out what to display where.
        """
        if orientation == QtCore.Qt.Orientation.Horizontal and \
                role == QtCore.Qt.ItemDataRole.DisplayRole:
            return self.header[section]

    def setData(
        self, index: QtCore.QModelIndex, value, role: int = QtCore.Qt.ItemDataRole.EditRole
    ) -> bool:
        return_value = False
        if role == QtCore.Qt.ItemDataRole.EditRole:
            return_value = self.root.set_data(index.internalPointer(),
                                              index.row(),
                                              index.column(),
                                              value)
            if return_value:
                self.dataChanged.emit(index, index, [role])
        return return_value

    def visit_tree(
        self, parent: QtCore.QModelIndex | None
    ) -> Generator[QtCore.QModelIndex | Any, Any, None]:
        """Return a generator to enumerate all the nodes in the tree"""
        parent_data = None
        if parent:
            parent_data = parent.internalPointer()

        for row, child in enumerate(self.root.children(parent_data)):
            node = self.index(row, 0, parent)
            if node.isValid():
                yield node
                yield from self.visit_tree(node)

    def __iter__(self) -> Iterator[QtCore.QModelIndex | Any]:
        yield from self.visit_tree(None)

    def save(self, file_obj) -> None:
        self.root.save(file_obj)

    def load(self, file_obj, append: bool = False) -> None:
        # Since we are loading new data, following Qt documentation,
        # we call beginResetModel to inform that any previous data reported
        # from the model is now invalid and has to be queried for again.
        # This also means that the current item and any selected items will become invalid.
        self.beginResetModel()
        try:
            self.root.load(file_obj, append=append)
        except SequenceEvaluationError as e:
            log.error(f"Error during sequence loading: {e}")
        # Complete model reset operation
        self.endResetModel()


class ComboBoxDelegate(QtWidgets.QStyledItemDelegate):
    def __init__(self, owner: QtCore.QObject | None, choices: Iterable[str | None]) -> None:
        super().__init__(parent=owner)
        self.items = list(choices)

    def createEditor(
        self,
        parent: QtWidgets.QWidget | None,
        option: QtWidgets.QStyleOptionViewItem,
        index: QtCore.QModelIndex,
    ) -> QtWidgets.QComboBox:
        editor = QtWidgets.QComboBox(parent)
        editor.addItems(self.items)
        return editor

    def setEditorData(self, editor: QtWidgets.QWidget | None, index: QtCore.QModelIndex) -> None:
        if editor is None:
            return
        value = index.data(QtCore.Qt.ItemDataRole.DisplayRole)
        num = list(self.items).index(value)
        editor.setCurrentIndex(num)

    def setModelData(
        self,
        editor: QtWidgets.QWidget | None,
        model: QtCore.QAbstractItemModel | None,
        index: QtCore.QModelIndex,
    ) -> None:
        if editor is None or model is None:
            return
        value = editor.currentText()
        model.setData(index, value, QtCore.Qt.ItemDataRole.EditRole)

    def updateEditorGeometry(
        self,
        editor: QtWidgets.QWidget | None,
        option: QtWidgets.QStyleOptionViewItem,
        index: QtCore.QModelIndex,
    ) -> None:
        if editor is not None:
            editor.setGeometry(option.rect)


class ExpressionValidator(QtGui.QValidator):
    def validate(
        self, input_string: str | None, pos: int
    ) -> tuple[QtGui.QValidator.State, str, int]:
        if input_string is None:
            return (QtGui.QValidator.State.Invalid, "", pos)
        return_value = QtGui.QValidator.State.Acceptable
        try:
            SequenceHandler.eval_string(input_string, log_enabled=False)
        except SequenceEvaluationError:
            return_value = QtGui.QValidator.State.Intermediate
        return (return_value, input_string, pos)


class LineEditDelegate(QtWidgets.QStyledItemDelegate):
    def createEditor(
        self,
        parent: QtWidgets.QWidget | None,
        option: QtWidgets.QStyleOptionViewItem,
        index: QtCore.QModelIndex,
    ) -> QtWidgets.QLineEdit:
        editor = QtWidgets.QLineEdit(parent)
        editor.setValidator(ExpressionValidator())
        return editor

    def setEditorData(self, editor: QtWidgets.QWidget | None, index: QtCore.QModelIndex) -> None:
        value = index.data(QtCore.Qt.ItemDataRole.DisplayRole)
        if editor is not None:
            editor.setText(value)

    def setModelData(self, editor, model, index):
        value = editor.text()
        model.setData(index, value, QtCore.Qt.ItemDataRole.EditRole)

    def updateEditorGeometry(
        self,
        editor: QtWidgets.QWidget | None,
        option: QtWidgets.QStyleOptionViewItem,
        index: QtCore.QModelIndex,
    ) -> None:
        if editor is not None:
            editor.setGeometry(option.rect)


class SequencerTreeView(QtWidgets.QTreeView):

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent=parent)
        viewport = self.viewport()
        if viewport is None:
            raise RuntimeError("The sequencer tree has no viewport.")
        self.viewport_width = viewport.size().width()

    def save(self, filename=None) -> None:
        model = self.model()
        if model is None:
            raise RuntimeError("The sequencer has no model.")
        model.save(filename)

    def selectRow(self, index: QtCore.QModelIndex) -> None:
        selection_model = self.selectionModel()
        if selection_model is None:
            return
        selection_model.select(index, QtCore.QItemSelectionModel.SelectionFlag.Clear)
        if (model := self.model()) is not None:
            for column in range(model.columnCount(index)):
                idx = model.createIndex(index.row(), column, index.internalPointer())
                selection_model.select(idx, QtCore.QItemSelectionModel.SelectionFlag.Select)

    def activate_persistent_editor(self) -> None:
        model = self.model()
        if model is not None:
            for item in model:  # type: ignore
                index = model.index(item.row(), 1, model.parent(item))
                self.openPersistentEditor(index)

    def model(self) -> SequencerTreeModel | None:
        return cast(SequencerTreeModel | None, super().model())

    def setModel(self, model: SequencerTreeModel | None) -> None:  # pyright: ignore[reportIncompatibleMethodOverride]
        super().setModel(model)
        self.setColumnWidth(0, int(0.7 * self.viewport_width))
        self.setColumnWidth(1, int(0.9 * self.viewport_width))
        self.setColumnWidth(2, int(0.9 * self.viewport_width))
        if (model := self.model()) is not None:
            model.layoutChanged.connect(self.activate_persistent_editor)
            model.modelReset.connect(self.activate_persistent_editor)


class SequenceDialog(QtWidgets.QFileDialog):
    """
    Widget that displays a dialog box for loading or saving a sequence tree.

    It also shows a preview of sequence tree in the dialog box

    :param save: True if we are saving a file. Default False.
    """

    def __init__(
        self,
        save: bool = False,
        parent: QtWidgets.QWidget | None = None,
        names: Sequence[str] = (),
    ) -> None:
        """
        Generate a serialized form of the sequence tree

        :param save: True if we are saving a file. Default False.
        :param parent: Passed on to QtWidgets.QWidget. Default is None
        :param names: Names of the parameters, used to find the encoding of files of older versions.
        """
        super().__init__(parent)
        self.save = save
        self.names = names
        self.setOption(QtWidgets.QFileDialog.Option.DontUseNativeDialog, True)
        self._setup_ui()

    def _setup_ui(self) -> None:
        preview_tab = QtWidgets.QTabWidget()
        vbox = QtWidgets.QVBoxLayout()
        param_vbox = QtWidgets.QVBoxLayout()
        vbox_widget = QtWidgets.QWidget()
        param_vbox_widget = QtWidgets.QWidget()

        layout = self.layout()
        if layout is None:
            raise RuntimeError("The sequence dialog has no layout.")

        self.preview_param = SequencerTreeView(parent=self)
        triggers = QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        self.preview_param.setEditTriggers(triggers)
        param_vbox.addWidget(self.preview_param)
        vbox_widget.setLayout(vbox)
        param_vbox_widget.setLayout(param_vbox)
        preview_tab.addTab(param_vbox_widget, "Sequence Parameters")
        if not self.save:
            self.append_checkbox = QtWidgets.QCheckBox("Append to existing sequence")
            self.append_checkbox.setCheckState(QtCore.Qt.CheckState.Checked)
            layout.addWidget(self.append_checkbox)
            self.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFile)
        else:
            self.setAcceptMode(QtWidgets.QFileDialog.AcceptMode.AcceptSave)
            self.setFileMode(QtWidgets.QFileDialog.FileMode.AnyFile)
        layout.addWidget(preview_tab, 0, 5, 4, 1)  # type: ignore
        layout.setColumnStretch(5, 1)
        self.setMinimumSize(900, 500)
        self.resize(900, 500)
        self.currentChanged.connect(self.update_preview)

    def update_preview(self, filename: str) -> None:
        if not os.path.isdir(filename) and filename != '':
            data = SequenceHandler(file_obj=_read_sequence_file(filename, self.names))
            tree_model = SequencerTreeModel(data=data)
            self.preview_param.setModel(tree_model)
            self.preview_param.expandAll()


@runtime_checkable
class SequencerParent(Protocol):
    """Interface SequencerWidget requires from its parent window.

    The parent must also be a :class:`QWidget`. Any widget declaring these members qualifies,
    for example
    :class:`ManagedWindowBase<pymeasure.display.windows.managed_window.ManagedWindowBase>`.
    """

    procedure_class: type[Procedure]
    displays: list[str]

    def make_procedure(self) -> Procedure: ...
    def queue(self, procedure: Procedure | None = None) -> None: ...


class SequencerWidget(QtWidgets.QWidget):
    """
    Widget that allows to generate a sequence of measurements

    It allows sweeping parameters and moreover, one can write a simple text file to easily load a
    sequence. Sequences can also be saved

    Currently requires a queue function of the
    :class:`ManagedWindow<pymeasure.display.windows.managed_window.ManagedWindow>` to have a
    "procedure" argument.

    :param inputs: List of strings representing the parameters name
    :param parent: The parent window. Required: it must be a :class:`QWidget` that also
        implements :class:`SequencerParent` (providing the procedure and queue interfaces used
        by this widget), such as
        :class:`ManagedWindow<pymeasure.display.windows.managed_window.ManagedWindow>`.
    """

    def __init__(
        self,
        inputs=None,
        sequence_file: str | None = None,
        parent: SequencerParent | None = None,
    ) -> None:
        if parent is None:
            raise TypeError("The SequencerWidget requires a parent window.")
        if not isinstance(parent, QtWidgets.QWidget):
            raise TypeError("The parent must be a QWidget.")
        if not isinstance(parent, SequencerParent):
            raise TypeError(
                "The parent must implement the required interface: "
                "'make_procedure', 'queue', 'displays' and 'procedure_class'."
            )
        super().__init__(parent=parent)
        # The parent window provides the procedure and queue interfaces used below.
        self._parent = parent

        self._check_queue_signature()

        # if no explicit inputs are given, use the displayed parameters
        if inputs is not None:
            self._inputs = inputs
        else:
            self._inputs = self._parent.displays

        self._get_properties()
        self._setup_ui()
        self._layout()

        self.data = SequenceHandler(list(self.names_inv.keys()))
        self.tree.setModel(SequencerTreeModel(data=self.data))
        if sequence_file is not None:
            self.load_sequence(filename=sequence_file)

    def _check_queue_signature(self) -> None:
        """
        Check if the call signature of the implementation of the`ManagedWindow.queue`
        method accepts the `procedure` keyword argument, which is required for using
        the sequencer.
        """

        call_signature = signature(self._parent.queue)

        if 'procedure' not in call_signature.parameters:
            raise AttributeError(
                "The queue method of of the ManagedWindow does not accept the 'procedure'"
                "keyword argument. Accepting this keyword argument is required when using"
                "the 'SequencerWidget'."
            )

    def _get_properties(self) -> None:
        """
        Obtain the names of the input parameters.
        """

        parameter_objects = self._parent.procedure_class().parameter_objects()

        self.names = {key: parameter.name
                      for key, parameter
                      in parameter_objects.items()
                      if key in self._inputs}

        self.names_inv = {name: key for key, name in self.names.items()}
        self.names_choices = sorted(self.names_inv.keys())

    def _setup_ui(self) -> None:
        self.tree = SequencerTreeView(self)
        self.tree.setHeaderHidden(False)
        self.tree.setItemDelegateForColumn(1, ComboBoxDelegate(self, self.names_choices))
        self.tree.setItemDelegateForColumn(2, LineEditDelegate(self))
        self.load_seq_button = QtWidgets.QPushButton("Load sequence")
        self.load_seq_button.clicked.connect(self.load_sequence)
        self.load_seq_button.setToolTip("Load a sequence from a file.")

        self.save_seq_button = QtWidgets.QPushButton("Save sequence")
        self.save_seq_button.clicked.connect(self.save_sequence)
        self.save_seq_button.setToolTip("Save a sequence to a file.")

        self.queue_button = QtWidgets.QPushButton("Queue sequence")
        self.queue_button.clicked.connect(self.queue_sequence)

        self.add_root_item_btn = QtWidgets.QPushButton("Add root item")
        self.add_root_item_btn.clicked.connect(
            partial(self._add_tree_item, level=0)
        )

        self.add_tree_item_btn = QtWidgets.QPushButton("Add item")
        self.add_tree_item_btn.clicked.connect(self._add_tree_item)

        self.remove_tree_item_btn = QtWidgets.QPushButton("Remove item")
        self.remove_tree_item_btn.clicked.connect(self._remove_selected_tree_item)

    def _layout(self) -> None:

        btn_box = QtWidgets.QHBoxLayout()
        btn_box.addWidget(self.load_seq_button)
        btn_box.addWidget(self.save_seq_button)

        btn_box_2 = QtWidgets.QHBoxLayout()
        btn_box_2.addWidget(self.add_root_item_btn)
        btn_box_2.addWidget(self.add_tree_item_btn)
        btn_box_2.addWidget(self.remove_tree_item_btn)

        btn_box_3 = QtWidgets.QHBoxLayout()
        btn_box_3.addWidget(self.queue_button)

        vbox = QtWidgets.QVBoxLayout(self)
        vbox.setSpacing(6)
        vbox.addLayout(btn_box)
        vbox.addWidget(self.tree)
        vbox.addLayout(btn_box_2)
        vbox.addLayout(btn_box_3)
        self.setLayout(vbox)

    def _add_tree_item(self, *, level: int | None = None, parameter=None) -> None:
        """
        Add an item to the sequence tree. An item will be added as a child
        to the selected (existing) item, except when level is given.

        :param level: An integer value determining the level at which an
            item is added. If level is 0, a root item will be added.

        :param parameter: If given, the parameter field is pre-filled
        """

        selection_model = self.tree.selectionModel()
        selected = (
            selection_model.selection().indexes() if selection_model is not None else []
        )

        if len(selected) >= 1 and level != 0:
            parent = selected[0]
        else:
            parent = None

        if parameter is None:
            parameter = self.names_choices[0]

        model = self.tree.model()
        if model is None:
            return
        node_index = model.add_node(parameter=parameter, parent=parent)
        self.tree.openPersistentEditor(
            model.index(node_index.row(), 1, parent or QtCore.QModelIndex())
        )
        self.tree.expandAll()

        self.tree.selectRow(node_index)

    def _remove_selected_tree_item(self) -> None:
        """
        Remove the selected item (and any child items) from the sequence tree.
        """

        selection_model = self.tree.selectionModel()
        if selection_model is None:
            return
        selected = selection_model.selection().indexes()

        if len(selected) == 0:
            return

        model = self.tree.model()
        if model is None:
            raise RuntimeError("The sequencer has no model.")
        node_index = model.remove_node(selected[0])

        if node_index.isValid():
            self.tree.selectRow(node_index)

    def get_sequence(self) -> list[dict]:
        return self.data.parameters_sequence(self.names_inv)

    def queue_sequence(self) -> None:
        """
        Obtain a list of parameters from the sequence tree, enter these into
        procedures, and queue these procedures.
        """

        self.queue_button.setEnabled(False)

        try:
            sequence = self.get_sequence()
        except SequenceEvaluationError:
            log.error("Evaluation of one of the sequence strings went wrong, no sequence queued.")
        else:
            log.info(
                f"Queuing {len(sequence)} measurements based on the entered sequences."
            )

            for entry in sequence:
                QtWidgets.QApplication.processEvents()
                parameters = dict(ChainMap(*entry[::-1]))

                procedure = self._parent.make_procedure()
                procedure.set_parameters(parameters)
                self._parent.queue(procedure=procedure)

        finally:
            self.queue_button.setEnabled(True)

    def save_sequence(self) -> None:
        dialog = SequenceDialog(save=True, names=self.names_choices)
        if dialog.exec():
            filename = dialog.selectedFiles()[0]
            buffer = StringIO()
            self.tree.save(buffer)
            sequence = buffer.getvalue()
            # Without a BOM, older versions can read the file on every computer.
            encoding = "ascii" if sequence.isascii() else "utf-8-sig"
            with open(filename, 'w', encoding=encoding) as file_object:
                file_object.write(sequence)
            log.info(f'Saved sequence file {filename}')

    def load_sequence(self, *, filename: str | None = None) -> None:
        """
        Load a sequence from a .txt file.

        :param filename: Filename (string) of the to-be-loaded file.
        """
        append_flag = False

        if (filename is None) or (filename == ''):
            dialog = SequenceDialog(names=self.names_choices)
            if dialog.exec():
                append_flag = dialog.append_checkbox.checkState() == QtCore.Qt.CheckState.Checked
                filenames = dialog.selectedFiles()
                filename = filenames[0]
            else:
                return

        model = self.tree.model()
        if model is None:
            raise RuntimeError("The sequencer has no model.")
        model.load(_read_sequence_file(filename, self.names_choices), append=append_flag)
        self.tree.expandAll()
