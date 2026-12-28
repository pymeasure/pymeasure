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

import importlib.util
import logging
import os
import re
import sys
from datetime import datetime
from decimal import Decimal
from importlib import import_module
from string import Formatter
from typing import Any, TypeVar, cast, overload

import pandas as pd
import pint

from pymeasure.units import ureg

from .procedure import Procedure, ProcedureStatus, UnknownProcedure

P = TypeVar("P", bound=Procedure)

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


def replace_placeholders(
    string: str, procedure: Procedure, date_format: str = "%Y_%m_%d", time_format: str = "%H_%M_%S"
) -> str:
    """Replace placeholders in string with values from procedure parameters.

    Replaces the placeholders in the provided string with the values of the
    associated parameters, as provided by the procedure. This uses the standard
    python string.format syntax. Apart from the parameter in the procedure (which
    should be called by their full names) "date" and "time" are also added as optional
    placeholders.

    :param string:
        The string in which the placeholders are to be replaced. Python string.format
        syntax is used, e.g. "{Parameter Name}" to insert a FloatParameter called
        "Parameter Name", or "{Parameter Name:.2f}" to also specifically format the
        parameter.

    :param procedure:
        The procedure from which to get the parameter values.

    :param date_format:
        A string to represent how the additional placeholder "date" will be formatted.

    :param time_format:
        A string to represent how the additional placeholder "time" will be formatted.

    """
    now = datetime.now()

    parameters = procedure.placeholder_objects()
    placeholders = {param.name: param.value for param in parameters.values()}

    placeholders["date"] = now.strftime(date_format)
    placeholders["time"] = now.strftime(time_format)

    # Check keys against available parameters
    invalid_keys = [i[1] for i in Formatter().parse(string)
                    if i[1] is not None and i[1] not in placeholders]
    if invalid_keys:
        raise KeyError("The following placeholder-keys are not valid: '{}'; "
                       "valid keys are: '{}'.".format(
                           "', '".join(invalid_keys),
                           "', '".join(placeholders.keys())
                       ))

    return string.format(**placeholders)


def unique_filename(
    directory: os.PathLike | str,
    prefix: str = "DATA",
    suffix: str = "",
    ext: str = "csv",
    dated_folder: bool = False,
    index: bool = True,
    datetimeformat: str = "%Y-%m-%d",
    procedure: Procedure | None = None,
) -> str:
    """Return a unique filename based on the directory and prefix."""
    now = datetime.now()
    _directory = os.path.abspath(directory)

    if procedure is not None:
        prefix = replace_placeholders(prefix, procedure)
        suffix = replace_placeholders(suffix, procedure)

    if dated_folder:
        _directory = os.path.join(_directory, now.strftime('%Y-%m-%d'))
    if not os.path.exists(_directory):
        os.makedirs(_directory)
    if index:
        i = 1
        basename = f"{prefix}{now.strftime(datetimeformat)}"
        basepath = os.path.join(_directory, basename)
        filename = f"{basepath}_{i}{suffix}.{ext}"
        while os.path.exists(filename):
            i += 1
            filename = f"{basepath}_{i}{suffix}.{ext}"
    else:
        basename = f"{prefix}{now.strftime(datetimeformat)}{suffix}.{ext}"
        filename = os.path.join(_directory, basename)
    return filename


class CSVFormatter(logging.Formatter):
    """csv Formatter of data results for a given list of columns (=header).

    :param columns: list of column names.
    :param delimiter: delimiter between columns.
    """

    def __init__(self, columns: list[str], delimiter: str = ","):
        super().__init__()
        self.columns = columns
        self.units = Procedure.parse_columns(columns)
        self.delimiter = delimiter

    def format(self, record: dict[str, Any]) -> str:  # pyright: ignore[reportIncompatibleMethodOverride]
        """Formats a record as csv.

        :param record: record to format.
        :return: a string
        """
        line = []
        for x in self.columns:
            value = record.get(x, float("nan"))
            if isinstance(value, (float, int, Decimal)) and type(value) is not bool:
                line.append(f"{value}")
            else:
                units = self.units.get(x, None)
                if units is not None:
                    if isinstance(value, str):
                        try:
                            value = ureg.Quantity(value)
                        except pint.UndefinedUnitError:
                            log.warning(
                                f"Value {value} for column {x} cannot be parsed to"
                                f" unit {units}.")
                    if isinstance(value, pint.Quantity):
                        try:
                            line.append(f"{value.m_as(units)}")
                        except pint.DimensionalityError:
                            line.append("nan")
                            log.warning(
                                f"Value {value} for column {x} does not have the "
                                f"right unit {units}.")
                    elif isinstance(value, bool):
                        line.append("nan")
                        log.warning(
                            f"Boolean for column {x} does not have unit {units}.")
                    else:
                        line.append("nan")
                        log.warning(
                            f"Value {value} for column {x} does not have the right"
                            f" type for unit {units}.")
                else:
                    if isinstance(value, pint.Quantity):
                        if value.units == ureg.dimensionless:
                            line.append(f"{value.magnitude}")
                        else:
                            self.units[x] = value.to_base_units().units
                            line.append(f"{value.m_as(self.units[x])}")
                            log.info(f"Column {x} units was set to {self.units[x]}")
                    else:
                        line.append(f"{value}")
        return self.delimiter.join(line)

    def format_header(self) -> str:
        return self.delimiter.join(self.columns)


class Results:
    """The Results class provides a convenient interface to reading and
    writing data in connection with a :class:`.Procedure` object.

    :cvar COMMENT: The character used to identify a comment (default: #)
    :cvar DELIMITER: The character used to delimit the data (default: ,)
    :cvar LINE_BREAK: The character used for line breaks (default \\n)
    :cvar CHUNK_SIZE: The length of the data chuck that is read

    :param procedure: Procedure object
    :param data_filename: The data filename where the data is or should be
                          stored
    :param file_descriptor:
        An open file descriptor reserved by the caller (e.g. the result of
        :func:`tempfile.mkstemp`) for the primary data file. When provided,
        the header and labels are written directly to this descriptor via
        :func:`os.fdopen` and the ``os.path.exists`` reload branch is skipped.
        When ``data_filename`` is a list or tuple, the remaining (secondary)
        files also receive the header and labels. The descriptor is closed by
        this constructor; the file remains on disk. Defaults to ``None``,
        which creates files as needed or reloads if already existing.
    """
    _data: pd.DataFrame | None

    COMMENT = '#'
    DELIMITER = ','
    LINE_BREAK = "\n"
    CHUNK_SIZE = 1000
    ENCODING = "utf-8"

    def __init__(
        self,
        procedure: Procedure,
        data_filename: list[str] | tuple[str] | str,
        file_descriptor: int | None = None,
    ):
        if not isinstance(procedure, Procedure):
            # Close a caller-reserved descriptor before raising, so it does not leak.
            if file_descriptor is not None:
                os.close(file_descriptor)
            raise TypeError("Results require a Procedure object")
        self.procedure = procedure
        self.procedure_class = procedure.__class__
        self.parameters = procedure.parameter_objects()
        self._header_count = -1
        self._metadata_count = -1
        self._last_file_size = 0

        self.formatter = CSVFormatter(columns=self.procedure.DATA_COLUMNS)

        if isinstance(data_filename, (list, tuple)):
            data_filenames, data_filename = data_filename, data_filename[0]
        else:
            data_filenames = [data_filename]

        self.data_filename = data_filename
        self.data_filenames = data_filenames

        if file_descriptor is not None:
            with os.fdopen(file_descriptor, 'w', encoding=Results.ENCODING) as f:
                f.write(self.header())
                f.write(self.labels())
            # Secondary data files also need the header and labels.
            for filename in self.data_filenames:
                if filename == self.data_filename:
                    continue
                with open(filename, 'w', encoding=Results.ENCODING) as f:
                    f.write(self.header())
                    f.write(self.labels())
            self._data = None
        elif os.path.exists(data_filename):  # Assume header is already written
            self.reload()
            self.procedure.status = ProcedureStatus.FINISHED
            # TODO: Correctly store and retrieve status
        else:
            for filename in self.data_filenames:
                with open(filename, 'w', encoding=Results.ENCODING) as f:
                    f.write(self.header())
                    f.write(self.labels())
            self._data = None

    def __getstate__(self) -> dict[str, Any]:
        # Get all information needed to reconstruct procedure
        self._parameters = self.procedure.parameter_values()
        self._class = self.procedure.__class__.__name__
        module = sys.modules[self.procedure.__module__]
        self._package = module.__package__
        self._module = module.__name__
        self._file = module.__file__

        state = self.__dict__.copy()
        del state['procedure']
        del state['procedure_class']
        return state

    def __setstate__(self, state: dict[str, Any]) -> None:
        self.__dict__.update(state)

        # Restore the procedure
        spec = importlib.util.spec_from_file_location(self._module, self._file)
        if spec is None:
            raise ValueError(
                f"Specifications cannot be loaded for module '{self._module}' at '{self._file}'."
            )
        module = importlib.util.module_from_spec(spec)
        sys.modules[self._module] = module
        if spec.loader is not None:
            spec.loader.exec_module(module)
        cls = cast(type[Procedure], getattr(module, self._class))

        self.procedure = cls()
        self.procedure.set_parameters(self._parameters)

        self.procedure_class = cls

        del self._parameters
        del self._class
        del self._package
        del self._module
        del self._file

    def header(self) -> str:
        """Return a text header to accompany a datafile so that the procedure can be reconstructed.
        """
        h = []
        match = re.search("'(?P<name>[^']+)'", repr(self.procedure_class))
        if match is None:
            raise ValueError(
                "Could not determine the procedure name from "
                f"{self.procedure_class!r}."
            )
        procedure = match.group("name")
        h.append(f"Procedure: <{procedure}>")
        h.append("Parameters:")
        for parameter in self.parameters.values():
            h.append("\t{}: {}".format(parameter.name, str(
                parameter).encode("unicode_escape").decode("utf-8")))
        h.append("Data:")
        self._header_count = len(h)
        h = [Results.COMMENT + line for line in h]  # Comment each line
        return Results.LINE_BREAK.join(h) + Results.LINE_BREAK

    def labels(self) -> str:
        """Return the columns labels as a string to be written to the file."""
        return self.formatter.format_header() + Results.LINE_BREAK

    def format(self, data: dict[str, Any]) -> str:
        """ Return a formatted string containing the data to be written
        to a file.
        """
        return self.formatter.format(data)

    def parse(self, line: str) -> dict[str, str]:
        """Return a dictionary containing the data from the line."""
        data = {}
        items = line.split(Results.DELIMITER)
        for i, key in enumerate(self.procedure.DATA_COLUMNS):
            data[key] = items[i]
        return data

    def metadata(self) -> None | str:
        """Return a text header for the metadata to write into the datafile."""
        if not self.procedure.metadata_objects():
            return

        m = ["Metadata:"]
        for metadata in self.procedure.metadata_objects().values():
            value = str(metadata).encode("unicode_escape").decode("utf-8")
            m.append(f"\t{metadata.name}: {value}")

        self._metadata_count = len(m)
        m = [Results.COMMENT + line for line in m]  # Comment each line
        return Results.LINE_BREAK.join(m) + Results.LINE_BREAK

    def store_metadata(self) -> None:
        """Inserts the metadata header (if any) into the datafile."""
        c_header = self.metadata()
        if c_header is None:
            return

        for filename in self.data_filenames:
            with open(filename, 'r+', encoding=Results.ENCODING) as f:
                contents = f.readlines()
                contents.insert(self._header_count - 1, c_header)

                f.seek(0)
                f.writelines(contents)

        self._header_count += self._metadata_count

    @overload
    @staticmethod
    def parse_header(header: str, procedure_class: type[P]) -> P: ...

    @overload
    @staticmethod
    def parse_header(header: str, procedure_class: None = None) -> Procedure | UnknownProcedure: ...

    @staticmethod
    def parse_header(
        header: str, procedure_class: type[P] | None = None
    ) -> P | Procedure | UnknownProcedure:
        """Restore a procedure's parameters and metadata from their respective header sections."""

        header_list = header.split(Results.LINE_BREAK)
        procedure_module = None
        procedure_class_name = None
        parameters: dict[str, str] = {}
        metadata_values: dict[str, str] = {}
        section = parameters
        for line in header_list:
            if line.startswith(Results.COMMENT):
                line = line[1:]  # Uncomment
            else:
                raise ValueError("Parsing a header which contains "
                                 "uncommented sections")
            if line.startswith("Procedure"):
                regex = r"<(?:(?P<module>[^>]+)\.)?(?P<class>[^.>]+)>"
                search = re.search(regex, line)
                if search is not None:
                    procedure_module = search.group("module")
                    procedure_class_name = search.group("class")
            elif line == "Parameters:":
                section = parameters
            elif line == "Metadata:":
                section = metadata_values
            elif line.startswith("\t"):
                separator = ": "
                partitioned_line = line[1:].partition(separator)
                if partitioned_line[1] != separator:
                    raise ValueError(f"Error partitioning header line {line}.")
                else:
                    section[partitioned_line[0]] = partitioned_line[2]

        if procedure_class is not None:
            procedure = procedure_class()
        else:
            if procedure_class_name is None:
                raise ValueError("Header does not contain the Procedure class")
            try:
                procedure_module = import_module(procedure_module)  # type: ignore
                imported_procedure_class = cast(
                    type[Procedure], getattr(procedure_module, procedure_class_name)
                )
                procedure = imported_procedure_class()
            except ImportError:
                procedure = UnknownProcedure(parameters)
                log.warning("Unknown Procedure being used")

        # Fill the procedure with the parameters found
        for name, parameter in procedure.parameter_objects().items():
            if parameter.name in parameters:
                value = parameters[parameter.name]
                setattr(procedure, name, value)
            else:
                log.warning(
                    f"Parameter \"{parameter.name}\" not found when loading " +
                    f"'{procedure_class or procedure_class_name}', setting default value")
                setattr(procedure, name, parameter.default)

        # Fill the procedure with the metadata found
        for name, metadata in procedure.metadata_objects().items():
            if metadata.name in metadata_values:
                value = metadata_values[metadata.name]
                setattr(procedure, name, value)

                # Set the value in the metadata
                metadata.value = value
                metadata.evaluated = True

        return procedure

    @staticmethod
    def load(data_filename: str, procedure_class: type[Procedure] | None = None) -> "Results":
        """ Return a Results object with the associated Procedure object and
        data.
        """
        header = ""
        header_read = False
        header_count = 0
        with open(data_filename, encoding=Results.ENCODING) as f:
            while not header_read:
                line = f.readline()
                if line.startswith(Results.COMMENT):
                    header += line.strip('\t\v\n\r\f') + Results.LINE_BREAK
                    header_count += 1
                else:
                    header_read = True
        procedure = Results.parse_header(header[:-1], procedure_class)
        results = Results(procedure, data_filename)
        results._header_count = header_count
        return results

    @property
    def data(self) -> pd.DataFrame:
        # Need to update header count for correct referencing
        if self._header_count == -1:
            self._header_count = len(
                self.header()[-1].split(Results.LINE_BREAK))
        if self._data is None or len(self._data) == 0:
            # Data has not been read
            try:
                self.reload()
            except Exception:  # noqa: BLE001
                # Empty dataframe
                self._data = pd.DataFrame(columns=self.procedure.DATA_COLUMNS)  # pyright: ignore[reportArgumentType]  # pandas accepts list[str] at runtime
        else:  # Concatenate additional data, if any, to already loaded data
            # Get current filesize, if same as _last_file_size, return data
            try:
                current_size = os.path.getsize(self.data_filename)
            except OSError:
                return self._data
            if current_size == self._last_file_size:
                return self._data
            skiprows = len(self._data) + self._header_count
            chunks = pd.read_csv(  # type: ignore
                self.data_filename,
                comment=Results.COMMENT,
                header=0,
                names=self._data.columns,  # pyright: ignore[reportArgumentType]
                chunksize=Results.CHUNK_SIZE,
                skiprows=skiprows,
                iterator=True,
                encoding=Results.ENCODING,
            )
            try:
                tmp_frame = pd.concat(chunks, ignore_index=True, sort=False)
                # only append new data if there is any
                # if no new data, tmp_frame dtype is object, which override's
                # self._data's original dtype - this can cause problems plotting
                # (e.g. if trying to plot int data on a log axis)
                if len(tmp_frame) > 0:
                    self._data = pd.concat([self._data, tmp_frame],
                                           ignore_index=True, sort=False)
            except Exception:  # noqa: BLE001, S110
                pass  # All data is up to date
            # Update _last_file_size
            self._last_file_size = current_size
        return cast(pd.DataFrame, self._data)

    def reload(self) -> None:
        """ Perform a full reload of the file data, neglecting
        any changes in the comments.
        """
        chunks = pd.read_csv(
            self.data_filename,
            comment=Results.COMMENT,
            chunksize=Results.CHUNK_SIZE,
            iterator=True,
            encoding=Results.ENCODING,
        )
        try:
            self._data = pd.concat(chunks, ignore_index=True, sort=False)
        except Exception:  # noqa: BLE001
            self._data = chunks.read()

    def __repr__(self) -> str:
        return (f"<{self.__class__.__name__}(filename='{self.data_filename}',"
                f"procedure={self.procedure.__class__.__name__},"
                f"shape={self.data.shape if self.data is not None else ''})>")
