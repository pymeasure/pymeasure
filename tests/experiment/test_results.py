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

import os
import pickle
import tempfile
from unittest import mock

import numpy as np
import pandas as pd
import pytest
from data.procedure_for_testing import RandomProcedure

from pymeasure.experiment import BooleanParameter
from pymeasure.experiment.parameters import Metadata, Parameter
from pymeasure.experiment.procedure import Procedure, ProcedureStatus, UnknownProcedure
from pymeasure.experiment.results import CSVFormatter, Results
from pymeasure.units import ureg


def test_procedure():
    """ Ensure that the loaded test procedure is properly functioning
    """
    procedure = RandomProcedure()
    assert procedure.iterations == 100
    assert procedure.delay == 0.001
    assert hasattr(procedure, 'execute')


def test_csv_formatter_format_header():
    """Tests CSVFormatter.format_header() method."""
    columns = ['t', 'x', 'y', 'z', 'V']
    formatter = CSVFormatter(columns=columns)
    assert formatter.format_header() == 't,x,y,z,V'


class Test_csv_formatter_format:
    """Tests for CSVFormatter.format() value-rendering behavior."""

    def test_csv_formatter_format(self):
        """Tests CSVFormatter.format() method."""
        columns = ['t', 'x', 'y', 'z', 'V']
        formatter = CSVFormatter(columns=columns)
        data = {'t': 1, 'y': 2, 'z': 3.0, 'x': -1, 'V': 'abc'}
        assert formatter.format(data) == '1,-1,2,3.0,abc'

    @pytest.mark.parametrize("head, value, result",
                             (('index', 10, "10"),
                              ('length (m)', "50 cm", "0.5"),
                              ('voltage (V)', ureg.Quantity(-7, ureg.kV), "-7000.0"),
                              ('speed (m/s)', 15 * ureg.cm / ureg.s, "0.15"),
                              ('magnetic (T)', 7, "7"),
                              ('string', "abcdef", "abcdef"),
                              ('count', 9 * ureg.dimensionless, "9"),
                              ('boolean', True, "True"),
                              ('numpy (V)', np.float64(1.1), "1.1"),
                              ('boolean nan (V)', True, "nan"),
                              ))
    def test_unitful(self, head, value, result):
        """Test, whether units are appended correctly"""
        formatter = CSVFormatter(columns=[head])
        assert formatter.format({head: value}) == result

    def test_newly_unitful(self):
        """A unit inferred from the first value is recorded for subsequent rows."""
        formatter = CSVFormatter(columns=["count"])
        assert formatter.format({'count': 5 * ureg.km}) == "5000.0"
        assert formatter.units['count'] == ureg.m

    def test_no_newly_unitful(self):
        """Dimensionless quantities must not be registered as units."""
        formatter = CSVFormatter(columns=["count"])
        assert formatter.format({'count': 5 * ureg.dimensionless}) == "5"
        assert formatter.units.get('count') is None

    def test_unitful_erroneous(self):
        """Test, whether wrong units are rejected"""
        columns = ['index', 'length (m)', 'voltage (V)']
        formatter = CSVFormatter(columns=columns)
        formatter.units['index'] = ureg.km
        data = {'index': "10 stupid", 'length (m)': "50 cV", 'voltage (V)': True}
        assert formatter.format(data) == "nan,nan,nan"


def test_procedure_filestorage():
    """Pickled Results must round-trip the procedure without mutating class-level defaults."""
    assert RandomProcedure.iterations.value == 100
    procedure = RandomProcedure()
    procedure.iterations = 101
    fd, resultfile = tempfile.mkstemp()
    os.close(fd)
    os.unlink(resultfile)
    results = Results(procedure, resultfile)

    new_results = pickle.loads(pickle.dumps(results))
    assert hasattr(new_results, 'procedure')
    assert new_results.procedure.iterations == 101
    assert RandomProcedure.iterations.value == 100


class TestResults:
    """Regression tests for the Results class."""
    # TODO: add a full set of Results tests

    @mock.patch('pymeasure.experiment.results.open', mock.mock_open(), create=True)
    @mock.patch('os.path.exists', return_value=True)
    @mock.patch('os.path.getsize', return_value=0)
    @mock.patch('pymeasure.experiment.results.pd.read_csv')
    def test_regression_attr_data_when_up_to_date_should_retain_dtype(self,
                                                                      read_csv_mock,
                                                                      getsize_mock,
                                                                      path_exists_mock):
        """Re-reading a file with no new rows must not downgrade dtype to object."""
        procedure_mock = mock.MagicMock(spec=Procedure)
        result = Results(procedure_mock, 'test.csv')

        read_csv_mock.return_value = [pd.DataFrame(data={
            'A': [1, 2, 3, 4, 5, 6, 7],
            'B': [2, 3, 4, 5, 6, 7, 8]
        })]
        first_data = result.data

        # if no updates, read_csv returns a zero-row dataframe
        read_csv_mock.return_value = [pd.DataFrame(data={
            'A': [], 'B': []
        }, dtype=object)]
        second_data = result.data

        assert second_data.iloc[:, 0].dtype is not object
        assert first_data.iloc[:, 0].dtype is second_data.iloc[:, 0].dtype

    def test_regression_param_str_should_not_include_newlines(self, tmpdir):
        """Array-valued parameters must serialize to the header without embedded newlines."""
        class DummyProcedure(Procedure):
            par = Parameter('Generic Parameter with newline chars')
            DATA_COLUMNS = ['Foo', 'Bar', 'Baz']
        procedure = DummyProcedure()
        procedure.par = np.linspace(1, 100, 17)
        filename = os.path.join(str(tmpdir), 'header_linebreak_test.csv')
        result = Results(procedure, filename)
        result.reload()  # assert no error
        pd.read_csv(filename, comment="#")  # assert no error
        assert (result.parameters['par'].value == np.linspace(1, 100, 17)).all()

    def test_header_raises_value_error_for_malformed_procedure_repr(self, tmpdir):
        """A procedure class whose repr lacks the quoted name raises ValueError."""
        class UnquotedMeta(type):
            def __repr__(cls):
                return "<UnquotedProcedure>"

        class UnquotedProcedure(Procedure, metaclass=UnquotedMeta):
            DATA_COLUMNS = ["Foo"]

        procedure = RandomProcedure()
        results = Results(procedure, os.path.join(str(tmpdir), 'malformed_header.csv'))
        results.procedure_class = UnquotedProcedure
        with pytest.raises(ValueError, match="Could not determine the procedure name"):
            results.header()

    def test_file_descriptor_writes_header_and_skips_reload(self):
        """A reserved `mkstemp` descriptor is consumed to write the header,
        skipping the `os.path.exists` reload branch."""
        procedure = RandomProcedure()
        fd, path = tempfile.mkstemp(suffix=".csv")
        try:
            results = Results(procedure, path, file_descriptor=fd)
            # (a) the real data file remains on disk
            assert os.path.exists(path)
            # (b) its contents are exactly the header followed by the labels
            with open(path, encoding=Results.ENCODING) as f:
                contents = f.read()
            assert contents == results.header() + results.labels()
            # (c) the reload branch was skipped (procedure not marked FINISHED)
            assert results.procedure.status != ProcedureStatus.FINISHED
            # (d) no data has been loaded
            assert results._data is None
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_file_descriptor_none_creates_file_fresh(self, tmpdir):
        """The default (`file_descriptor=None`) path creates the file when it
        does not pre-exist."""
        procedure = RandomProcedure()
        filename = os.path.join(str(tmpdir), 'fresh_file.csv')
        assert not os.path.exists(filename)
        results = Results(procedure, filename)
        assert os.path.exists(filename)
        assert results._data is None
        with open(filename, encoding=Results.ENCODING) as f:
            contents = f.read()
        assert contents == results.header() + results.labels()

    def test_file_descriptor_closed_on_invalid_procedure(self):
        """A reserved descriptor is closed when the procedure check fails."""
        fd, path = tempfile.mkstemp()
        try:
            with pytest.raises(TypeError):
                Results("not a procedure", path, file_descriptor=fd)  # pyright: ignore[reportArgumentType]
            # os.close on an already-closed fd raises OSError, proving it was
            # closed by the constructor instead of leaking.
            with pytest.raises(OSError):
                os.close(fd)
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_file_descriptor_with_list_data_filename(self, tmpdir):
        """Write the header to the primary file and create secondary files with it.

        A reserved `mkstemp` descriptor is used for the primary data file.
        """
        procedure = RandomProcedure()
        fd, path = tempfile.mkstemp(suffix=".csv")
        secondary_path = os.path.join(str(tmpdir), 'secondary_file.csv')
        try:
            results = Results(procedure, [path, secondary_path], file_descriptor=fd)
            expected = results.header() + results.labels()
            # (a) the primary file was written via the reserved descriptor
            with open(path, encoding=Results.ENCODING) as f:
                assert f.read() == expected
            # (b) the secondary file was created with the same content
            assert os.path.exists(secondary_path)
            with open(secondary_path, encoding=Results.ENCODING) as f:
                assert f.read() == expected
            # (c) the reload branch was skipped (procedure not marked FINISHED)
            assert results.procedure.status != ProcedureStatus.FINISHED
            # (d) primary and secondary filenames are stored correctly
            assert results.data_filename == path
            assert results.data_filenames == [path, secondary_path]
        finally:
            for file in (path, secondary_path):
                if os.path.exists(file):
                    os.unlink(file)


class TestPandas3Numpy2Compat:
    """Tests verifying compatibility with pandas 3.0 and numpy 2.0."""

    @staticmethod
    def _write_rows(result, rows):
        """Append data rows directly to the results file."""
        with open(result.data_filename, 'a', encoding=Results.ENCODING) as f:
            f.writelines(result.format(row) + Results.LINE_BREAK for row in rows)

    def test_results_numeric_dtype_preserved_after_reload(self, tmpdir):
        """Numeric dtypes must be preserved after writing and reloading a Results file."""
        class DummyProcedure(Procedure):
            DATA_COLUMNS = ('x', 'y')

        procedure = DummyProcedure()
        filename = os.path.join(str(tmpdir), 'dtype_test.csv')
        result = Results(procedure, filename)

        self._write_rows(result, [{'x': float(i), 'y': float(i) * 2.5} for i in range(5)])
        result.reload()

        assert result.data is not None
        assert result.data['x'].dtype == np.float64
        assert result.data['y'].dtype == np.float64

    def test_results_numeric_dtype_preserved_after_incremental_read(self, tmpdir):
        """Numeric dtypes must not become object/str when reading new rows incrementally."""
        class DummyProcedure(Procedure):
            DATA_COLUMNS = ('x', 'y')

        procedure = DummyProcedure()
        filename = os.path.join(str(tmpdir), 'incremental_dtype_test.csv')
        result = Results(procedure, filename)

        self._write_rows(result, [{'x': float(i), 'y': float(i) * 1.5} for i in range(5)])
        first_data = result.data
        first_dtype = first_data['x'].dtype

        self._write_rows(result, [{'x': float(i), 'y': float(i) * 1.5} for i in range(5, 10)])
        second_data = result.data

        assert second_data is not None
        assert second_data['x'].dtype == first_dtype
        assert second_data['y'].dtype == first_dtype
        assert len(second_data) == 10  # type: ignore

    def test_results_concat_sort_false_preserves_column_order(self, tmpdir):
        """pd.concat with sort=False must preserve column order from DATA_COLUMNS."""
        class DummyProcedure(Procedure):
            DATA_COLUMNS = ('z', 'a', 'b')

        procedure = DummyProcedure()
        filename = os.path.join(str(tmpdir), 'column_order_test.csv')
        result = Results(procedure, filename)

        self._write_rows(result, [
            {'z': float(i), 'a': float(i + 1), 'b': float(i + 2)} for i in range(3)
        ])
        result.reload()

        assert result.data is not None
        assert list(result.data.columns) == ['z', 'a', 'b']

    def test_boolean_parameter_numpy_bool_(self):
        """BooleanParameter must accept np.bool_ values (numpy 2.0 replacement for np.bool)."""
        from pymeasure.experiment import BooleanParameter
        p = BooleanParameter('Test')
        p.value = np.bool_(True)
        assert p.value is True
        p.value = np.bool_(False)
        assert p.value is False

    def test_results_empty_file_returns_empty_dataframe(self, tmpdir):
        """An empty Results file must return an empty DataFrame without dtype errors."""
        class DummyProcedure(Procedure):
            DATA_COLUMNS = ('x', 'y')

        procedure = DummyProcedure()
        filename = os.path.join(str(tmpdir), 'empty_test.csv')
        result = Results(procedure, filename)

        data = result.data
        assert isinstance(data, pd.DataFrame)
        assert list(data.columns) == ['x', 'y']
        assert len(data) == 0


def test_parameter_reading():
    """Loading a Results CSV must round-trip all declared parameters from the header."""
    data_path = os.path.join(os.path.dirname(__file__), "data/results_for_testing_parameters.csv")
    test_string = "/test directory with space/test_filename.csv"
    iterations = 101
    delay = 0.0005
    seed = '54321'

    class DummyProcedure(RandomProcedure):
        check_false = BooleanParameter('checkbox False')
        check_true = BooleanParameter('checkbox True')
        check_dir = Parameter('Directory string')

    results = Results.load(data_path, procedure_class=DummyProcedure)

    # Check if all parameters are correctly read from file
    assert results.parameters["iterations"].value == iterations
    assert results.parameters["delay"].value == delay
    assert results.parameters["seed"].value == seed

    assert results.parameters["check_true"].value is True
    assert results.parameters["check_false"].value is False
    assert results.parameters["check_dir"].value == test_string


def test_parse_header_with_missing_parameter_and_none_default():
    """`parse_header` must not raise when a Parameter with `default=None`
    is missing from the header."""

    class _MissingParamProcedure(Procedure):
        present = Parameter('Present', default='set')
        absent = Parameter('Absent', default=None)
        DATA_COLUMNS = ('present', 'absent')

    header = "#Procedure: <test_results._MissingParamProcedure>\n#Parameters:\n#\tPresent: set"
    procedure = Results.parse_header(header, procedure_class=_MissingParamProcedure)
    assert procedure.present == 'set'
    assert procedure.absent is None


def test_parse_header_unknown_procedure_does_not_raise():
    """`parse_header` with an unimportable procedure returns an
    `UnknownProcedure` without raising."""

    class _UnimportableMarker(Procedure):
        DATA_COLUMNS = ('x',)

    header = (
        "#Procedure: <nonexistent.module.SomeProcedure>\n"
        "#Parameters:\n"
        "#\tIterations: 100\n"
        "#\tDelay: 0.001"
    )
    procedure = Results.parse_header(header)
    assert isinstance(procedure, UnknownProcedure)
    assert procedure.parameter_objects() == {}


@pytest.mark.parametrize("store_metadata", [False, True])
def test_load_keeps_parameters_and_metadata_with_the_same_label(tmp_path, store_metadata):
    """Loading a saved setting must not overwrite or invent a readback."""

    class RangeProcedure(Procedure):
        DATA_COLUMNS = ["signal"]
        requested = Parameter("Range", default="automatic")
        measured = Metadata("Range")

    procedure = RangeProcedure()
    procedure.requested = "high"
    procedure.measured = "low"
    filename = str(tmp_path / "results.csv")
    results = Results(procedure, filename)
    if store_metadata:
        results.store_metadata()

    loaded = Results.load(filename, procedure_class=RangeProcedure).procedure
    assert isinstance(loaded, RangeProcedure)
    assert loaded.requested == "high"
    assert loaded.measured == ("low" if store_metadata else None)
    assert loaded.metadata_objects()["measured"].evaluated is store_metadata


def test_parse_header_does_not_use_metadata_for_a_missing_parameter():
    """A setting added to a procedure after a run should keep its default."""

    class RangeProcedure(Procedure):
        requested = Parameter("Range", default="automatic")
        measured = Metadata("Range")

    header = "#Parameters:\n#Metadata:\n#\tRange: low"
    loaded = Results.parse_header(header, RangeProcedure)
    assert loaded.requested == "automatic"
    assert loaded.measured == "low"
