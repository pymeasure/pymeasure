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

import pytest

from pymeasure.adapters.protocol import ProtocolAdapter
from pymeasure.instruments.keysight import Keysight34465A
from pymeasure.instruments.keysight.keysight34465a import MeasurementFunction
from pymeasure.test import expected_protocol

# SCPI choices below follow the manufacturer-authored Keysight Truevolt Series Operating and
# Service Guide, 34460-90901 Edition 7 (March 2020). PDF page numbers are one lower than the
# printed page labels in the supplied copy.
_NO_ERROR = ("SYST:ERR?", "0,No error")


def _checked_writes(*commands):
    """Return expected command/error-query pairs for writes accepted by the instrument."""
    return [pair for command in commands for pair in ((command, None), _NO_ERROR)]


@pytest.mark.parametrize(
    ("function", "range_", "command"),
    [
        (MeasurementFunction.DCV, 10.0, "CONF:VOLT:DC 10"),
        (MeasurementFunction.DCI, 10.0, "CONF:CURR:DC 10"),
        (MeasurementFunction.RES, 1000.0, "CONF:RES 1000"),
        (MeasurementFunction.FRES, 100.0, "CONF:FRES 100"),
        (MeasurementFunction.FREQ, None, "CONF:FREQ"),
        (MeasurementFunction.PER, None, "CONF:PER"),
        (MeasurementFunction.CONT, None, "CONF:CONT"),
        (MeasurementFunction.DIOD, None, "CONF:DIOD"),
    ],
)
def test_configure_functions(function, range_, command):
    # CONF function support and fixed ranges: manual PDF pp. 245-249 and 251.
    with expected_protocol(
        Keysight34465A, [(command, None), _NO_ERROR]
    ) as instrument:
        instrument.configure(function, range_=range_)


@pytest.mark.parametrize("function", ["unknown", "DCV", "dcv", None])
def test_configure_rejects_invalid_function_before_io(function):
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError):
            instrument.configure(function)
        assert instrument._expected_readings == 2


@pytest.mark.parametrize(
    ("function", "range_", "commands"),
    [
        ("CURR:DC", "auto", ["CONF:CURR:DC AUTO", "CURR:DC:ZERO:AUTO 1"]),
        ("FRES", "Auto", ["CONF:FRES AUTO", "RES:ZERO:AUTO 1"]),
    ],
)
def test_configure_resolves_native_enum_values_and_auto_range(function, range_, commands):
    with expected_protocol(Keysight34465A, _checked_writes(*commands)) as instrument:
        instrument.configure(function, range_=range_, autozero_enabled=True)


@pytest.mark.parametrize(
    ("kwargs", "commands"),
    [
        ({"range_": True}, ["CONF:VOLT:DC 1"]),
        ({"nplc": True}, ["CONF:VOLT:DC", "VOLT:DC:NPLC 1"]),
        ({"autozero_enabled": 1}, ["CONF:VOLT:DC", "VOLT:DC:ZERO:AUTO 1"]),
    ],
)
def test_configure_accepts_values_equal_to_allowed_members(kwargs, commands):
    with expected_protocol(Keysight34465A, _checked_writes(*commands)) as instrument:
        instrument._expected_readings = 2
        instrument.configure(MeasurementFunction.DCV, **kwargs)
        assert instrument._expected_readings is None


def test_configure_frequency_range_means_input_voltage_range():
    # The frequency/period range is an input-voltage range, manual PDF pp. 248 and 341-342.
    with expected_protocol(
        Keysight34465A,
        [
            ("CONF:FREQ", None),
            _NO_ERROR,
            ("FREQ:VOLT:RANG 10", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.configure(MeasurementFunction.FREQ, range_=10.0)


def test_configure_validates_before_write():
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError, match="does not support NPLC"):
            instrument.configure(MeasurementFunction.FREQ, range_=10.0, nplc=1.0)
        assert instrument._expected_readings == 2


def test_configure_rejects_fixed_range_for_continuity():
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError, match="does not support a selectable range"):
            instrument.configure(MeasurementFunction.CONT, range_=100.0)
        assert instrument._expected_readings == 2


def test_configure_rejects_auto_range_for_diode():
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError, match="does not support a selectable range"):
            instrument.configure(MeasurementFunction.DIOD, range_="AUTO")
        assert instrument._expected_readings == 2


def test_configure_dig_nplc_checks_installed_option_before_writing():
    # NPLC values below 0.02 require DIG, manual PDF pp. 328, 347, and 381.
    with expected_protocol(
        Keysight34465A,
        [
            ("*OPT?", "DIG"),
            ("CONF:VOLT:DC", None),
            _NO_ERROR,
            ("VOLT:DC:NPLC 0.001", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.configure(MeasurementFunction.DCV, nplc=0.001)


def test_four_wire_autozero_uses_two_wire_scpi_command():
    # The manual uses RES:ZERO:AUTO for 4-wire; it has no effect on 4-wire behavior (PDF p. 356).
    with expected_protocol(
        Keysight34465A,
        [
            ("CONF:FRES", None),
            _NO_ERROR,
            ("FRES:NPLC 1", None),
            _NO_ERROR,
            ("RES:ZERO:AUTO 1", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.configure(MeasurementFunction.FRES, nplc=1.0, autozero_enabled=True)


def test_configure_can_enable_autozero_with_fast_nplc():
    # The manual allows independent ZERO:AUTO and NPLC settings; see PDF pp. 331 and 384.
    with expected_protocol(
        Keysight34465A,
        [
            ("CONF:VOLT:DC", None),
            _NO_ERROR,
            ("VOLT:DC:NPLC 0.2", None),
            _NO_ERROR,
            ("VOLT:DC:ZERO:AUTO 1", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.configure(MeasurementFunction.DCV, nplc=0.2, autozero_enabled=True)


def test_configure_rejects_dig_nplc_without_option_before_writing():
    with expected_protocol(Keysight34465A, [("*OPT?", "0")]) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError, match="requires the optional DIG option"):
            instrument.configure(MeasurementFunction.DCV, nplc=0.001)
        assert instrument._expected_readings == 2


def test_set_internal_trigger_source_checks_dig_option():
    # INT is listed for the 34465A only with DIG, manual PDF p. 432.
    with expected_protocol(
        Keysight34465A,
        [
            ("*OPT?", "DIG"),
            ("TRIG:SOUR INT", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.set_trigger_source("int")


def test_set_trigger_source_raises_on_scpi_error():
    with expected_protocol(
        Keysight34465A,
        [
            ("TRIG:SOUR EXT", None),
            ("SYST:ERR?", '-222,"Data out of range"'),
            _NO_ERROR,
        ],
    ) as instrument, pytest.raises(RuntimeError, match="reported SCPI errors"):
        instrument.set_trigger_source("EXT")


def test_configure_stops_after_scpi_error():
    with expected_protocol(
        Keysight34465A,
        [
            ("CONF:VOLT:DC", None),
            ("SYST:ERR?", '-222,"Data out of range"'),
            _NO_ERROR,
        ],
    ) as instrument, pytest.raises(RuntimeError, match="reported SCPI errors"):
        instrument.configure(MeasurementFunction.DCV, nplc=1.0)


def test_arm_stops_after_init_scpi_error_without_fetching():
    with expected_protocol(
        Keysight34465A,
        [
            *_checked_writes(
                "ABOR", "TRIG:SOUR BUS", "SAMP:COUN 1", "TRIG:COUN 1", "TRIG:DEL:AUTO ON"
            ),
            ("INIT", None),
            ("SYST:ERR?", '-213,"Init ignored"'),
            _NO_ERROR,
        ],
    ) as instrument, pytest.raises(RuntimeError, match="reported SCPI errors"):
        instrument.arm(sample_count=1)


def test_frequency_input_voltage_range_property():
    with expected_protocol(
        Keysight34465A,
        [
            ("FREQ:VOLT:RANG?", "10"),
            ("FREQ:VOLT:RANG 10", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        assert instrument.frequency_input_voltage_range == 10.0
        instrument.frequency_input_voltage_range = 10.0


def test_configure_frequency_autorange():
    with expected_protocol(
        Keysight34465A,
        [
            ("CONF:PER", None),
            _NO_ERROR,
            ("FREQ:VOLT:RANG:AUTO ON", None),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.configure(MeasurementFunction.PER, range_="AUTO")


def test_voltage_range_and_autorange_properties():
    with expected_protocol(
        Keysight34465A,
        [
            ("VOLT:DC:RANG?", "10"),
            ("VOLT:DC:RANG 10", None),
            ("SYST:ERR?", "0,No error"),
            ("VOLT:DC:RANG:AUTO?", "1"),
            ("VOLT:DC:RANG:AUTO 0", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        assert instrument.voltage_range == 10.0
        instrument.voltage_range = 10.0
        assert instrument.voltage_autorange_enabled is True
        instrument.voltage_autorange_enabled = False


def test_current_and_resistance_fixed_ranges():
    with expected_protocol(
        Keysight34465A,
        [
            ("CURR:DC:RANG 3", None),
            ("SYST:ERR?", "0,No error"),
            ("RES:RANG 1000000", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        instrument.current_range = 3.0
        instrument.resistance_range = 1_000_000.0


@pytest.mark.parametrize(
    ("current_range", "reply", "command"),
    [
        (1e-6, "1e-6", "CURR:DC:RANG 0.000001"),
        (1e-5, "1e-5", "CURR:DC:RANG 0.00001"),
    ],
)
def test_current_microamp_ranges(current_range, reply, command):
    # Truevolt manual PDF p. 323 (printed p. 324) lists 1 uA and 10 uA DC sense ranges;
    # the separate CONF range table on PDF p. 246 starts at 100 uA and includes 10 A.
    with expected_protocol(
        Keysight34465A,
        [
            ("CURR:DC:RANG?", reply),
            (command, None),
            _NO_ERROR,
        ],
    ) as instrument:
        assert instrument.current_range == current_range
        instrument.current_range = current_range


def test_nplc_and_autozero_properties():
    # Resistance autozero uses RES:ZERO:AUTO for both RES and FRES; manual PDF p. 356.
    with expected_protocol(
        Keysight34465A,
        [
            ("VOLT:DC:NPLC?", "1"),
            ("VOLT:DC:NPLC 0.2", None),
            ("SYST:ERR?", "0,No error"),
            ("CURR:DC:NPLC 10", None),
            ("SYST:ERR?", "0,No error"),
            ("RES:NPLC 100", None),
            ("SYST:ERR?", "0,No error"),
            ("RES:ZERO:AUTO 0", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        assert instrument.voltage_nplc == 1.0
        instrument.voltage_nplc = 0.2
        instrument.current_nplc = 10.0
        instrument.resistance_nplc = 100.0
        instrument.resistance_autozero_enabled = False


def test_display_enable_property():
    with expected_protocol(
        Keysight34465A,
        [
            ("DISP:STAT?", "1"),
            ("DISP:STAT 0", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        assert instrument.display_enabled is True
        instrument.display_enabled = False


def test_trigger_controls_properties():
    with expected_protocol(
        Keysight34465A,
        [
            ("TRIG:SOUR?", "BUS"),
            ("TRIG:SOUR EXT", None),
            ("SYST:ERR?", "0,No error"),
            ("SAMP:COUN?", "4"),
            ("SAMP:COUN 5", None),
            ("SYST:ERR?", "0,No error"),
            ("TRIG:COUN?", "2"),
            ("TRIG:COUN 3", None),
            ("SYST:ERR?", "0,No error"),
            ("TRIG:DEL?", "1"),
            ("TRIG:DEL 0.5", None),
            ("SYST:ERR?", "0,No error"),
        ],
    ) as instrument:
        assert instrument.trigger_source == "BUS"
        instrument.trigger_source = "ext"
        assert instrument.sample_count == 4
        instrument.sample_count = 5
        assert instrument.trigger_count == 2
        instrument.trigger_count = 3
        assert instrument.trigger_delay == 1.0
        instrument.trigger_delay = 0.5


def test_measure_group_measure_resets_trigger_state():
    # INIT clears old memory and FETC? copies available readings; manual PDF pp. 201-202.
    # READ? is absent so each operation's source and counts stay explicit.
    sequence = []
    for count, response in ((1, "+1.25E+00"), (3, "-1E-3,+2E-3,9.9E37"), (1, "-4.5E-2")):
        sequence.extend(
            _checked_writes(
                "ABOR",
                "TRIG:SOUR IMM",
                f"SAMP:COUN {count}",
                "TRIG:COUN 1",
                "TRIG:DEL:AUTO ON",
                "INIT",
            )
        )
        sequence.extend(
            [("FORM:DATA ASC", None), _NO_ERROR, ("FETC?", response), _NO_ERROR]
        )

    with expected_protocol(Keysight34465A, sequence) as instrument:
        assert instrument.measure() == 1.25
        assert instrument.acquire(3) == [-0.001, 0.002, 9.9e37]
        assert instrument.measure() == -0.045


def test_acquire_one_returns_list():
    with expected_protocol(
        Keysight34465A,
        [
            *_checked_writes(
                "ABOR", "TRIG:SOUR IMM", "SAMP:COUN 1", "TRIG:COUN 1", "TRIG:DEL:AUTO ON", "INIT"
            ),
            ("FORM:DATA ASC", None),
            _NO_ERROR,
            ("FETC?", "+1E+2"),
            _NO_ERROR,
        ],
    ) as instrument:
        assert instrument.acquire(1) == [100.0]


@pytest.mark.parametrize("count", [50_000, 50_001, 2_000_000])
def test_arm_checks_mem_only_above_standard_capacity(count):
    protocol: list[tuple[str, str | None]] = []
    if count > 50_000:
        protocol.append(("*OPT?", "0,0,DIG,MEM"))
    protocol.extend(_checked_writes(
        "ABOR", "TRIG:SOUR BUS", f"SAMP:COUN {count}", "TRIG:COUN 1",
        "TRIG:DEL:AUTO ON", "INIT",
    ))
    with expected_protocol(Keysight34465A, protocol) as instrument:
        instrument.arm(count)
        assert instrument._expected_readings == count


@pytest.mark.parametrize("samples,triggers", [(50_001, 1), (25_001, 2), (2_000_001, 1)])
def test_arm_rejects_overflow_before_discarding_pending_readings(samples, triggers):
    protocol = [("*OPT?", "0,0,DIG,0")] if samples * triggers <= 2_000_000 else []
    with expected_protocol(Keysight34465A, protocol) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(ValueError, match="MEM|capacity"):
            instrument.arm(samples, triggers)
        assert instrument._expected_readings == 2


@pytest.mark.parametrize("reply", ["1", "1,2,3"])
def test_bus_fetch_rejects_wrong_count(reply):
    with expected_protocol(
        Keysight34465A,
        [
            *_checked_writes(
                "ABOR", "TRIG:SOUR BUS", "SAMP:COUN 2", "TRIG:COUN 1",
                "TRIG:DEL:AUTO ON", "INIT", "*TRG", "FORM:DATA ASC",
            ),
            ("FETC?", reply), _NO_ERROR,
        ],
    ) as instrument:
        instrument.arm(2)
        instrument.trigger()
        with pytest.raises(ConnectionError):
            instrument.fetch()


def test_bus_arm_trigger_fetch_order():
    # The manual's BUS example uses INIT, *TRG, FETC?; see PDF p. 202.
    with expected_protocol(
        Keysight34465A,
        [
            *_checked_writes(
                "ABOR", "TRIG:SOUR BUS", "SAMP:COUN 3", "TRIG:COUN 2", "TRIG:DEL 0.5", "INIT"
            ),
            *_checked_writes("*TRG", "*TRG"),
            ("FORM:DATA ASC", None),
            _NO_ERROR,
            ("FETC?", "+1E+1,-2E+1,+3E+1,+4E+1,+5E+1,+6E+1"),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.arm(sample_count=3, trigger_count=2, trigger_delay=0.5)
        instrument.trigger()
        instrument.trigger()
        assert instrument.fetch() == [10.0, -20.0, 30.0, 40.0, 50.0, 60.0]


def test_fetch_uses_ascii_and_does_not_retrigger():
    # FORM:DATA persists and controls FETC? encoding; manual PDF pp. 260-261.
    with expected_protocol(
        Keysight34465A,
        [("FORM:DATA ASC", None), _NO_ERROR, ("FETC?", "+1E+0,-2E+0"), _NO_ERROR],
    ) as instrument:
        assert instrument.fetch() == [1.0, -2.0]


@pytest.mark.parametrize("response", ["", "  ", "1.0,not-a-number", "1.0,", "NaN", "INF"])
def test_fetch_rejects_empty_or_malformed_reply(response):
    with (
        expected_protocol(
            Keysight34465A, [("FORM:DATA ASC", None), _NO_ERROR, ("FETC?", response), _NO_ERROR]
        ) as instrument,
        pytest.raises(ConnectionError),
    ):
        instrument.fetch()


def test_acquire_rejects_partial_result():
    with (
        expected_protocol(
            Keysight34465A,
            [
                *_checked_writes(
                    "ABOR",
                    "TRIG:SOUR IMM",
                    "SAMP:COUN 3",
                    "TRIG:COUN 1",
                    "TRIG:DEL:AUTO ON",
                    "INIT",
                ),
                ("FORM:DATA ASC", None),
                _NO_ERROR,
                ("FETC?", "1,2"),
                _NO_ERROR,
            ],
        ) as instrument,
        pytest.raises(ConnectionError, match="expected 3"),
    ):
        instrument.acquire(3)


def test_fetch_raises_reported_scpi_error():
    with (
        expected_protocol(
            Keysight34465A,
            [
                ("FORM:DATA ASC", None),
                _NO_ERROR,
                ("FETC?", ""),
                ("SYST:ERR?", '-230,"Data corrupt or stale"'),
                _NO_ERROR,
            ],
        ) as instrument,
        pytest.raises(RuntimeError, match="reported SCPI errors"),
    ):
        instrument.fetch()


@pytest.mark.parametrize("error", [OSError("transport failure"), TimeoutError("read timeout")])
def test_adapter_read_error_propagates(error):
    adapter = ProtocolAdapter(
        [
            ("FORM:DATA ASC", None),
            ("SYST:ERR?", "0,No error"),
            ("FETC?", "1"),
        ]
    )
    original_read = adapter._read

    def fail_fetch_read(**kwargs):
        if adapter._index == 3:
            raise error
        return original_read(**kwargs)

    adapter._read = fail_fetch_read
    instrument = Keysight34465A(adapter)

    with pytest.raises(type(error)) as raised:
        instrument.fetch()

    assert raised.value is error


@pytest.mark.parametrize(
    ("property_name", "value", "command"),
    [
        ("voltage_range", True, "VOLT:DC:RANG 1"),
        ("trigger_delay", False, "TRIG:DEL 0"),
        ("display_enabled", 1, "DISP:STAT 1"),
    ],
)
def test_control_accepts_values_equal_to_allowed_members(property_name, value, command):
    with expected_protocol(Keysight34465A, _checked_writes(command)) as instrument:
        setattr(instrument, property_name, value)


@pytest.mark.parametrize(
    ("delay", "command", "invalid_source"),
    [
        (0.12345678901234, "TRIG:DEL 0.123456789012", None),
        (1e-6, "TRIG:DEL 1e-06", None),
        (False, "TRIG:DEL 0", None),
        (3600.0, "TRIG:DEL 3600", None),
        (-0.1, None, None),
        (3600.1, None, None),
        pytest.param(None, None, "unknown", id="invalid-trigger-source"),
    ],
)
def test_trigger_delay_and_trigger_source_validation(delay, command, invalid_source):
    if command is None:
        with expected_protocol(Keysight34465A, []) as instrument:
            instrument._expected_readings = 2
            if invalid_source is not None:
                with pytest.raises(ValueError):
                    instrument.set_trigger_source(invalid_source)
            else:
                with pytest.raises(ValueError):
                    instrument.trigger_delay = delay
                with pytest.raises(ValueError):
                    instrument.arm(1, trigger_delay=delay)
                with pytest.raises(ValueError):
                    instrument.acquire(1, trigger_delay=delay)
            assert instrument._expected_readings == 2
        return

    with expected_protocol(
        Keysight34465A,
        [
            *_checked_writes(command),
            *_checked_writes(
                "ABOR", "TRIG:SOUR BUS", "SAMP:COUN 1", "TRIG:COUN 1", command, "INIT"
            ),
            *_checked_writes(
                "ABOR", "TRIG:SOUR IMM", "SAMP:COUN 1", "TRIG:COUN 1", command, "INIT"
            ),
            *_checked_writes("FORM:DATA ASC"),
            ("FETC?", "1"),
            _NO_ERROR,
        ],
    ) as instrument:
        instrument.trigger_delay = delay
        instrument.arm(1, trigger_delay=delay)
        assert instrument.acquire(1, trigger_delay=delay) == [1.0]


@pytest.mark.parametrize(
    ("method_name", "args", "kwargs", "error"),
    [
        ("configure", (MeasurementFunction.DCV,), {"range_": 0.5}, ValueError),
        ("configure", (MeasurementFunction.CONT,), {"range_": 100.0}, ValueError),
        ("configure", (MeasurementFunction.FREQ,), {"nplc": 1.0}, ValueError),
        ("configure", (MeasurementFunction.DCV,), {"nplc": 0.5}, ValueError),
        (
            "configure",
            (MeasurementFunction.DCV,),
            {"nplc": 0.001, "autozero_enabled": 2},
            ValueError,
        ),
        ("acquire", (True,), {}, TypeError),
        ("acquire", (2.0,), {}, TypeError),
        ("acquire", (2.5,), {}, TypeError),
        ("acquire", (50_001,), {}, ValueError),
        ("acquire", (10**400,), {}, ValueError),
        ("acquire", (2,), {"trigger_delay": float("nan")}, ValueError),
        ("arm", (2, 0), {}, ValueError),
        ("arm", (2,), {"trigger_delay": float("inf")}, ValueError),
        ("set_trigger_source", (1,), {}, ValueError),
    ],
)
def test_invalid_composite_arguments_do_not_write(method_name, args, kwargs, error):
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(error):
            getattr(instrument, method_name)(*args, **kwargs)
        assert instrument._expected_readings == 2


@pytest.mark.parametrize(
    ("property_name", "value", "error"),
    [
        ("voltage_range", 0.5, ValueError),
        ("sample_count", True, TypeError),
        ("sample_count", 1.5, TypeError),
        ("trigger_count", 0, ValueError),
        ("trigger_delay", float("nan"), ValueError),
        ("trigger_delay", float("inf"), ValueError),
        ("display_enabled", 2, ValueError),
        ("trigger_source", "INT", ValueError),
    ],
)
def test_invalid_control_values_do_not_write(property_name, value, error):
    with expected_protocol(Keysight34465A, []) as instrument:
        instrument._expected_readings = 2
        with pytest.raises(error):
            setattr(instrument, property_name, value)
        assert instrument._expected_readings == 2
