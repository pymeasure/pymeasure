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

from __future__ import annotations

from unittest.mock import Mock

import pytest
from pyvisa.constants import StatusCode
from pyvisa.errors import InvalidSession, VisaIOError

from pymeasure.instruments.keithley import KeithleyDMM7510
from pymeasure.instruments.keithley.keithleydmm7510 import (
    DMM7510MeasurementError,
    DMM7510SCPIError,
)
from pymeasure.test import expected_protocol


def _error_ok() -> tuple[bytes, bytes]:
    return b":SYST:ERR:NEXT?", b'0,"No error"'


def _capacity(count: int = 100) -> list[tuple[bytes, bytes | None]]:
    return [(b':TRAC:POIN? "defbuffer1"', str(count).encode()), _error_ok()]


def _acquire_protocol(count: int, data: bytes) -> list[tuple[bytes, bytes | None]]:
    pairs: list[tuple[bytes, bytes | None]] = _capacity(max(count, 100))
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (f":SENS:COUN {count}".encode(), None),
        _error_ok(),
        (b':TRAC:TRIG "defbuffer1"', None),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', str(count).encode()),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', str(count).encode()),
        _error_ok(),
        (f':TRAC:DATA? 1, {count}, "defbuffer1", READ'.encode(), data),
        _error_ok(),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    return pairs


def _arm_protocol() -> list[tuple[bytes, bytes | None]]:
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 2", None),
        (b":SENS:TRIG:MEAS:STIM COMM", None),
        _error_ok(),
    ])
    return pairs


def test_constructor_is_silent_and_does_not_change_scpi_mode():
    with expected_protocol(KeithleyDMM7510, []):
        pass


@pytest.mark.parametrize(
    ("property_name", "doc_prefix"),
    [
        ("function", "Control the active function"),
        ("line_frequency", "Get the detected power-line frequency"),
        ("four_wire_offset_compensation", "Control four-wire offset compensation"),
        ("dry_circuit_enabled", "Control four-wire dry circuit"),
        ("terminal_selection", "Get FRONT or REAR terminal selection"),
        ("reading_buffer_count", "Get the current number of readings"),
        ("reading_buffer_capacity", "Get the current capacity"),
        ("current_range", "Control expected DC current magnitude"),
        ("four_wire_resistance_range", "Control expected four-wire resistance magnitude"),
        ("voltage_nplc", "Control DC voltage integration"),
        ("voltage_autozero_enabled", "Control whether DC voltage autozero is enabled"),
        ("display_brightness", "Control display brightness in percent"),
        ("current_nplc", "Control DC current integration"),
        ("resistance_nplc", "Control two-wire resistance integration"),
        ("four_wire_resistance_nplc", "Control four-wire resistance integration"),
        ("reading_count", "Control reading count"),
    ],
)
def test_property_docstring_describes_the_setting(property_name, doc_prefix):
    assert getattr(KeithleyDMM7510, property_name).__doc__.startswith(doc_prefix)


def test_function_property_maps_native_function_names():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FUNC?", b'"VOLT:DC"'),
            _error_ok(),
        ],
    ) as instrument:
        assert instrument.function == "DCV"


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (b'"VOLT"', "DCV"),
        (b'"VOLT:DC"', "DCV"),
        (b'"CURR"', "DCI"),
        (b'"CURR:DC"', "DCI"),
        (b'"RES"', "RES"),
        (b'"FRES"', "FRES"),
        (b'"FREQ"', "FREQ"),
        (b' "freq:volt" ', "FREQ"),
        (b'"PER"', "PER"),
        (b'"PER:VOLT"', "PER"),
        (b'"CONT"', "CONT"),
        (b'"DIOD"', "DIOD"),
    ],
)
def test_function_property_maps_supported_full_replies_and_aliases(reply, expected):
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FUNC?", reply),
            _error_ok(),
        ],
    ) as instrument:
        assert instrument.function == expected


@pytest.mark.parametrize(
    "reply",
    [
        b'"VOLT:AC"',
        b'"CURR:AC"',
        b'"FREQ:CURR"',
        b'"PER:CURR"',
        b'"VOLT:AC:FREQ"',
        b'"VOLT:DC:FREQ"',
        b'"VOLT:DC,CURR:DC"',
        b'"CAP"',
        b'"VOLT:DC',
        b'VOLT:DC"',
        b'""VOLT:DC""',
        b"",
        b'""',
    ],
)
def test_function_property_rejects_unsupported_full_replies(reply):
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FUNC?", reply),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError, match="Unsupported"):
        _ = instrument.function


def test_configure_uses_frequency_input_voltage_threshold_range():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':SENS:FUNC "FREQ"', None),
            (b":SENS:FREQ:THR:RANG:AUTO OFF", None),
            (b":SENS:FREQ:THR:RANG 90", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.configure("FREQ", range_=90)


@pytest.mark.parametrize(
    ("function", "range_value", "commands", "preflight"),
    [
        (
            "DCV",
            0.1,
            [
                (b':SENS:FUNC "VOLT"', None),
                (b":SENS:VOLT:RANG:AUTO OFF", None),
                (b":SENS:VOLT:RANG 0.1", None),
            ],
            [],
        ),
        (
            "RES",
            9_000,
            [
                (b':SENS:FUNC "RES"', None),
                (b":SENS:RES:RANG:AUTO OFF", None),
                (b":SENS:RES:RANG 9000", None),
            ],
            [],
        ),
        (
            "FRES",
            9_000,
            [
                (b':SENS:FUNC "FRES"', None),
                (b":SENS:FRES:RANG:AUTO OFF", None),
                (b":SENS:FRES:RANG 9000", None),
            ],
            [(b":SENS:FRES:DCIR?", b"OFF"), _error_ok()],
        ),
        (
            "PER",
            90,
            [
                (b':SENS:FUNC "PER"', None),
                (b":SENS:PER:THR:RANG:AUTO OFF", None),
                (b":SENS:PER:THR:RANG 90", None),
            ],
            [],
        ),
    ],
)
def test_configure_manual_ranges_use_expected_magnitude(function, range_value, commands, preflight):
    pairs = list(preflight) + commands + [_error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        instrument.configure(function, range_=range_value)


def test_voltage_range_property_preserves_expected_magnitude_precision():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (
                b":SENS:VOLT:RANG:AUTO OFF;:SENS:VOLT:RANG 10.000001",
                None,
            ),
            _error_ok(),
        ],
    ) as instrument:
        instrument.voltage_range = 10.000001


@pytest.mark.parametrize(
    ("value", "error_type"),
    [
        (True, TypeError),
        ("10", TypeError),
        (float("nan"), ValueError),
        (float("inf"), ValueError),
        (1001, ValueError),
    ],
)
def test_voltage_range_property_rejects_invalid_values_before_io(value, error_type):
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(error_type):
        instrument.voltage_range = value


@pytest.mark.parametrize(
    "kwargs",
    [
        {"range_": 1.0},
        {"nplc": 1.0},
        {"autozero": True},
    ],
)
@pytest.mark.parametrize("function", ["CONT", "DIOD"])
def test_fixed_range_functions_reject_unsupported_options_before_io(function, kwargs):
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(ValueError):
        instrument.configure(function, **kwargs)


@pytest.mark.parametrize(
    ("function", "kwargs"),
    [
        ("FREQ", {"nplc": 1.0}),
        ("FREQ", {"autozero": False}),
        ("PER", {"nplc": 1.0}),
        ("PER", {"autozero": "ONCE"}),
        ("DCV", {"range_": 0.1, "nplc": True}),
        ("DCI", {"range_": 1.0, "autozero": "YES"}),
        ("RES", {"range_": float("nan")}),
        ("FRES", {"nplc": float("inf")}),
    ],
)
def test_invalid_composite_configuration_has_no_hardware_writes(function, kwargs):
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
        (TypeError, ValueError)
    ):
        instrument.configure(function, **kwargs)


def test_unknown_function_is_rejected_before_io():
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
        ValueError, match="Unsupported function"
    ):
        instrument.configure("ACV")


def test_configure_requires_pending_acquisition_to_be_fetched_or_aborted():
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
        DMM7510MeasurementError, match="pending"
    ):
        instrument._pending_count = 2
        instrument._pending_mode = "bus_armed"
        instrument.configure("DCV")
    assert instrument._pending_count == 2
    assert instrument._pending_mode == "bus_armed"


def test_function_property_cannot_change_during_pending_acquisition():
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
        DMM7510MeasurementError, match="pending"
    ):
        instrument._pending_count = 2
        instrument._pending_mode = "bus_armed"
        instrument.function = "DCV"
    assert instrument._pending_count == 2
    assert instrument._pending_mode == "bus_armed"


def test_front_terminals_reject_expected_current_above_three_amps_before_writes():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":ROUT:TERM?", b"FRON"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="REAR"):
        instrument.configure("DCI", range_=9.0)


def test_rear_terminals_allow_ten_amp_range_and_disable_autorange():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":ROUT:TERM?", b"REAR"),
            _error_ok(),
            (b':SENS:FUNC "CURR"', None),
            (b":SENS:CURR:RANG:AUTO OFF", None),
            (b":SENS:CURR:RANG 9", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.configure("DCI", range_=9.0)


def test_current_range_property_checks_terminals_before_writing():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":ROUT:TERM?", b"FRONT"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="REAR"):
        instrument.current_range = 10.0


def test_configure_nplc_through_twelve_does_not_query_line_frequency():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':SENS:FUNC "VOLT"', None),
            (b":SENS:VOLT:RANG:AUTO ON", None),
            (b":SENS:VOLT:NPLC 12", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.configure("DCV", nplc=12)


def test_configure_rejects_nplc_above_twelve_at_fifty_hertz_before_write():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SYST:LFR?", b"50"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="50 Hz"):
        instrument.configure("DCV", nplc=12.1)


def test_configure_rejects_unsupported_nplc_when_line_frequency_is_ambiguous():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SYST:LFR?", b"400"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="60 Hz"):
        instrument.configure("DCV", nplc=13)


def test_configure_accepts_nplc_above_twelve_at_sixty_hertz_and_settles(monkeypatch):
    sleep = Mock()
    monkeypatch.setattr("pymeasure.instruments.keithley.keithleydmm7510.time.sleep", sleep)
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SYST:LFR?", b"60"),
            _error_ok(),
            (b':SENS:FUNC "VOLT"', None),
            (b":SENS:VOLT:RANG:AUTO ON", None),
            (b":SENS:VOLT:NPLC 12.5", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.configure("DCV", nplc=12.5)
    sleep.assert_called_once_with(0.2)


def test_autozero_once_is_synchronized_before_nplc(monkeypatch):
    sleep = Mock()
    monkeypatch.setattr("pymeasure.instruments.keithley.keithleydmm7510.time.sleep", sleep)
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':SENS:FUNC "VOLT"', None),
            (b":SENS:VOLT:RANG:AUTO ON", None),
            (b":SENS:AZER:ONCE", None),
            (b"*WAI", None),
            (b":SENS:VOLT:NPLC 0.5", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.configure("DCV", autozero="ONCE", nplc=0.5)
    sleep.assert_called_once_with(0.2)


def test_four_wire_range_rejects_dry_circuit_conflict_before_writes():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FRES:DCIR?", b"1"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="10 kΩ"):
        instrument.configure("FRES", range_=20_000)


def test_four_wire_range_rejects_offset_compensation_conflict_before_writes():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FRES:DCIR?", b"OFF"),
            _error_ok(),
            (b":SENS:FRES:OCOM?", b"ON"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(ValueError, match="100 kΩ"):
        instrument.configure("FRES", range_=200_000)


def test_offset_compensation_and_dry_circuit_controls():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:FRES:OCOM AUTO", None),
            _error_ok(),
            (b":SENS:FRES:RANG?", b"1000"),
            _error_ok(),
            (b":SENS:FRES:DCIR ON", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.four_wire_offset_compensation = "AUTO"
        instrument.dry_circuit_enabled = True


def test_boolean_autozero_property_uses_function_specific_command():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SENS:CURR:AZER:STAT ON", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.current_autozero_enabled = True


@pytest.mark.parametrize("value", [0, 1])
def test_boolean_configuration_property_rejects_integer_before_io(value):
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
        TypeError, match="bool values"
    ):
        instrument.voltage_autorange = value


@pytest.mark.parametrize(
    ("brightness", "scpi_state"),
    [
        (0, b"OFF"),
        (25, b"ON25"),
        (50, b"ON50"),
        (75, b"ON75"),
        (100, b"ON100"),
        (-1, b"BLACKOUT"),
    ],
)
class TestDisplayBrightness:
    def test_set_sends_the_native_state(self, brightness, scpi_state):
        with expected_protocol(
            KeithleyDMM7510,
            [(b":DISP:LIGHT:STAT " + scpi_state, None), _error_ok()],
        ) as instrument:
            instrument.display_brightness = brightness

    def test_get_returns_the_numeric_state(self, brightness, scpi_state):
        with expected_protocol(
            KeithleyDMM7510,
            [(b":DISP:LIGHT:STAT?", scpi_state), _error_ok()],
        ) as instrument:
            assert instrument.display_brightness == brightness


@pytest.mark.parametrize(
    ("value", "error_type"),
    [(30, ValueError), (-2, ValueError), (False, TypeError), ("ON50", TypeError)],
)
def test_display_brightness_rejects_invalid_values_before_io(value, error_type):
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(error_type):
        instrument.display_brightness = value


def test_reading_count_property_checks_capacity_before_writing():
    with expected_protocol(
        KeithleyDMM7510,
        _capacity(8)
        + [
            (b":SENS:COUN 8", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.reading_count = 8


def test_clear_buffer_aborts_and_clears_only_defbuffer1():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":ABOR", None),
            (b":SENS:TRIG:MEAS:STIM NONE", None),
            _error_ok(),
            (b':TRAC:CLE "defbuffer1"', None),
            _error_ok(),
        ],
    ) as instrument:
        instrument.clear_buffer()


def test_acquire_preserves_order_sign_scientific_values_and_overload():
    readings = b"-1.25E-3, 4.5e+2, 9.9e37"
    with expected_protocol(KeithleyDMM7510, _acquire_protocol(3, readings)) as instrument:
        assert instrument.acquire(3) == [-0.00125, 450.0, 9.9e37]


def test_single_after_group_restores_count_and_immediate_mode_across_functions():
    pairs = _acquire_protocol(2, b"1,2")
    pairs.extend([
        (b':SENS:FUNC "CURR"', None),
        (b":SENS:CURR:RANG:AUTO ON", None),
        _error_ok(),
    ])
    pairs.extend(_acquire_protocol(1, b"-0.25"))
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        assert instrument.acquire(2) == [1.0, 2.0]
        instrument.configure("DCI")
        assert instrument.measure() == -0.25


def test_count_one_group_returns_a_list():
    with expected_protocol(KeithleyDMM7510, _acquire_protocol(1, b"-0.5")) as instrument:
        assert instrument.acquire(1) == [-0.5]


def test_acquire_count_validation_precedes_capacity_query():
    invalid_counts = [True, 0, -1, 1.5, float("nan"), float("inf"), 1_000_001]
    for count in invalid_counts:
        with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(
            (TypeError, ValueError)
        ):
            instrument.acquire(count)


def test_acquire_rejects_count_above_actual_buffer_capacity_before_clearing():
    with expected_protocol(KeithleyDMM7510, _capacity(2)) as instrument, pytest.raises(
        ValueError, match="capacity 2"
    ):
        instrument.acquire(3)


def test_read_exact_buffer_rejects_partial_count_before_data_query():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':TRAC:ACT? "defbuffer1"', b"1"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError, match="Expected 2 readings"):
        instrument._read_exact_buffer(2)


def test_read_exact_buffer_rejects_excess_count_before_data_query():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':TRAC:ACT? "defbuffer1"', b"3"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError, match="found 3"):
        instrument._read_exact_buffer(2)


def test_read_exact_buffer_rejects_partial_data_response():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':TRAC:ACT? "defbuffer1"', b"3"),
            _error_ok(),
            (b':TRAC:DATA? 1, 3, "defbuffer1", READ', b"1.0,2.0"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError, match="received 2 values"):
        instrument._read_exact_buffer(3)


def test_read_exact_buffer_rejects_excess_data_response():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':TRAC:ACT? "defbuffer1"', b"2"),
            _error_ok(),
            (b':TRAC:DATA? 1, 2, "defbuffer1", READ', b"1.0,2.0,3.0"),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError, match="received 3 values"):
        instrument._read_exact_buffer(2)


@pytest.mark.parametrize("response", [b"", b"1,,2", b"1,broken", b"nan", b"inf"])
def test_read_exact_buffer_rejects_empty_malformed_or_nonfinite_data(response):
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b':TRAC:ACT? "defbuffer1"', b"1"),
            _error_ok(),
            (b':TRAC:DATA? 1, 1, "defbuffer1", READ', response),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510MeasurementError):
        instrument._read_exact_buffer(1)


def test_initiate_uses_simple_loop_and_fetch_waits_for_idle():
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 1", None),
        (b':TRIG:LOAD "SimpleLoop", 3, 0.001, "defbuffer1"', None),
        (b":INIT", None),
        _error_ok(),
        (b":TRIG:STAT?", b"IDLE;IDLE;9"),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"3"),
        _error_ok(),
        (b':TRAC:DATA? 1, 3, "defbuffer1", READ', b"1,2,3"),
        _error_ok(),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        instrument.initiate(3, delay=0.001)
        assert instrument.fetch() == [1.0, 2.0, 3.0]


def test_trigger_model_polling_accepts_running_then_idle(monkeypatch):
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic", lambda: 0.0
    )
    sleep = Mock()
    monkeypatch.setattr("pymeasure.instruments.keithley.keithleydmm7510.time.sleep", sleep)
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":TRIG:STAT?", b"RUNNING;WAITING;4"),
            _error_ok(),
            (b":TRIG:STAT?", b"IDLE;IDLE;9"),
            _error_ok(),
        ],
    ) as instrument:
        instrument._wait_for_trigger_model(2, 1.0)
    sleep.assert_called_once_with(0.05)


@pytest.mark.parametrize(
    "state",
    [
        "FAILED;FAILED;9",
        "ABORTED;IDLE;9",
        "EMPTY;EMPTY;0",
        "IDLE;IDLE",
        "IDLE;IDLE;block",
        "UNKNOWN;IDLE;0",
    ],
)
def test_trigger_model_failed_aborted_and_malformed_states_are_explicit(state):
    with expected_protocol(
        KeithleyDMM7510,
        [(b":TRIG:STAT?", state.encode()), _error_ok()],
    ) as instrument, pytest.raises(DMM7510MeasurementError):
        instrument._wait_for_trigger_model(1, 1.0)


def test_fetch_after_arm_does_not_trigger_and_disarms():
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 2", None),
        (b":SENS:TRIG:MEAS:STIM COMM", None),
        _error_ok(),
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    with expected_protocol(KeithleyDMM7510, pairs) as instrument, pytest.raises(
        DMM7510MeasurementError, match="has not been triggered"
    ):
        instrument.arm(2)
        instrument.fetch()


def test_bus_trigger_is_separate_from_arm_and_fetch():
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 2", None),
        (b":SENS:TRIG:MEAS:STIM COMM", None),
        _error_ok(),
        (b"*TRG", None),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"2"),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"2"),
        _error_ok(),
        (b':TRAC:DATA? 1, 2, "defbuffer1", READ', b"-2,3"),
        _error_ok(),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        instrument.arm(2)
        with pytest.raises(DMM7510MeasurementError, match="reading_count"):
            instrument.reading_count = 1
        assert (instrument._pending_mode, instrument._pending_count) == ("bus_armed", 2)
        instrument.trigger()
        assert instrument.fetch() == [-2.0, 3.0]


def test_single_after_bus_burst_disarms_stimulus_and_restores_count_one():
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 1", None),
        (b":SENS:TRIG:MEAS:STIM COMM", None),
        _error_ok(),
        (b"*TRG", None),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"1"),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"1"),
        _error_ok(),
        (b':TRAC:DATA? 1, 1, "defbuffer1", READ', b"0.5"),
        _error_ok(),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    pairs.extend(_acquire_protocol(1, b"0.75"))
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        instrument.arm(1)
        instrument.trigger()
        assert instrument.fetch() == [0.5]
        assert instrument.acquire(1) == [0.75]


def test_simple_loop_delay_validation_precedes_capacity_query():
    with expected_protocol(KeithleyDMM7510, []) as instrument, pytest.raises(ValueError):
        instrument.initiate(2, delay=1e-9)


def test_buffer_timeout_aborts_and_disables_stimulus(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic",
        lambda: now[0],
    )

    def advance(_seconds):
        now[0] = 1.0

    monkeypatch.setattr("pymeasure.instruments.keithley.keithleydmm7510.time.sleep", advance)
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 2", None),
        _error_ok(),
        (b':TRAC:TRIG "defbuffer1"', None),
        _error_ok(),
        (b':TRAC:ACT? "defbuffer1"', b"0"),
        _error_ok(),
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    with expected_protocol(KeithleyDMM7510, pairs) as instrument, pytest.raises(
        TimeoutError, match="2 DMM7510 readings"
    ):
        instrument.acquire(2, timeout=0.1)
    assert instrument._pending_count is None
    assert instrument._pending_mode is None


def test_abort_clears_local_acquisition_state():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":ABOR", None),
            (b":SENS:TRIG:MEAS:STIM NONE", None),
            _error_ok(),
        ],
    ) as instrument:
        instrument._pending_count = 5
        instrument._pending_mode = "simple_loop"
        instrument.abort()
        assert instrument._pending_count is None
        assert instrument._pending_mode is None


def test_reset_clears_local_acquisition_state():
    with expected_protocol(KeithleyDMM7510, [(b"*RST", None)]) as instrument:
        instrument._pending_count = 4
        instrument._pending_mode = "bus_armed"
        instrument.reset()
        assert instrument._pending_count is None
        assert instrument._pending_mode is None


def test_scpi_error_is_actionable_and_drained():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":DISP:LIGHT:STAT ON50", None),
            (b":SYST:ERR:NEXT?", b'-113,"Undefined header"'),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510SCPIError, match="-113: Undefined header"):
        instrument.display_brightness = 50


def test_scpi_error_disarms_pending_command_trigger_and_preserves_error():
    with expected_protocol(
        KeithleyDMM7510,
        [
            (b":SYST:ERR:NEXT?", b'-200,"Trigger model error"'),
            _error_ok(),
            (b":ABOR", None),
            (b":SENS:TRIG:MEAS:STIM NONE", None),
            _error_ok(),
        ],
    ) as instrument, pytest.raises(DMM7510SCPIError, match="-200: Trigger model error"):
        instrument._pending_count = 2
        instrument._pending_mode = "bus_armed"
        instrument.check_set_errors()
    assert instrument._pending_count is None
    assert instrument._pending_mode is None


def test_transport_error_is_not_hidden_by_abort_cleanup():
    with expected_protocol(KeithleyDMM7510, []) as instrument:
        instrument.adapter.write = Mock(side_effect=OSError("transport failed"))
        with pytest.raises(OSError, match="transport failed"):
            instrument.abort()


def test_property_query_transport_error_disarms_pending_acquisition():
    pairs = _capacity()
    pairs.extend([
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
        (b':DISP:BUFF:ACT "defbuffer1"', None),
        (b":FORM:DATA ASC", None),
        (b':TRAC:FILL:MODE ONCE, "defbuffer1"', None),
        (b':TRAC:CLE "defbuffer1"', None),
        (b":SENS:COUN 2", None),
        (b":SENS:TRIG:MEAS:STIM COMM", None),
        _error_ok(),
        (b":ABOR", None),
        (b":SENS:TRIG:MEAS:STIM NONE", None),
        _error_ok(),
    ])
    with expected_protocol(KeithleyDMM7510, pairs) as instrument:
        instrument.arm(2)

        original_ask = instrument.ask

        def fail_reading_count(command, query_delay=None):
            if command == ':TRAC:ACT? "defbuffer1"':
                raise OSError("transport failed")
            return original_ask(command, query_delay)

        instrument.ask = fail_reading_count
        with pytest.raises(OSError, match="transport failed"):
            _ = instrument.reading_buffer_count
    assert instrument._pending_count is None
    assert instrument._pending_mode is None


class TestPendingAcquisitionWriteFailure:
    @pytest.fixture(params=[
        pytest.param(("voltage_nplc", 1.5, ":SENS:VOLT:NPLC 1.5", True), id="nplc"),
        pytest.param(("display_brightness", 50, ":DISP:LIGHT:STAT ON50", False), id="display"),
    ])
    def failed_write(self, request):
        property_name, value, write_command, abort_fails = request.param
        pairs = _arm_protocol()
        pairs.extend([
            (write_command.encode(), None),
            (b":ABOR", None),
            (b":SENS:TRIG:MEAS:STIM NONE", None),
        ])
        if not abort_fails:
            pairs.append(_error_ok())

        original_error = OSError(f"{property_name} transport failed")
        with expected_protocol(KeithleyDMM7510, pairs) as instrument:
            instrument.arm(2)
            protocol_write = instrument.adapter.write

            def fail_writes(command, **kwargs):
                protocol_write(command, **kwargs)
                if command == write_command:
                    raise original_error
                if abort_fails and command == ":ABOR":
                    raise OSError("abort cleanup failed")

            instrument.adapter.write = fail_writes
            with pytest.raises(OSError) as error:
                setattr(instrument, property_name, value)

        return instrument, original_error, error.value

    def test_raises_the_original_transport_error(self, failed_write):
        _, original_error, raised_error = failed_write
        assert raised_error is original_error

    def test_clears_pending_acquisition_state(self, failed_write):
        instrument, _, _ = failed_write
        assert (instrument._pending_mode, instrument._pending_count) == (None, None)


@pytest.mark.parametrize("reply,terminal", [(b"FRON", "FRONT"), (b"FRONT", "FRONT"),
                                            (b"REAR", "REAR"), (b"OTHER", None)])
def test_terminal_reply(reply, terminal):
    with expected_protocol(KeithleyDMM7510, [(b":ROUT:TERM?", reply), _error_ok()]) as meter:
        if terminal is None:
            with pytest.raises(DMM7510MeasurementError):
                _ = meter.terminal_selection
        else:
            assert meter.terminal_selection == terminal


@pytest.mark.parametrize("name,command,reply", [
    ("voltage_range", b":SENS:VOLT:RANG?", b"10,20"),
    ("voltage_range", b":SENS:VOLT:RANG?", b"10,"),
    ("voltage_range", b":SENS:VOLT:RANG?", b"not-a-number"),
    ("voltage_range", b":SENS:VOLT:RANG?", b"nan"),
    ("resistance_range", b":SENS:RES:RANG?", b"inf"),
    ("frequency_threshold_range", b":SENS:FREQ:THR:RANG?", b""),
    ("period_threshold_range", b":SENS:PER:THR:RANG?", b"1,2"),
    ("function", b":SENS:FUNC?", b'"VOLT:DC'),
])
def test_bad_property_reply_disarms_pending_acquisition(name, command, reply):
    pairs = _arm_protocol() + [(command, reply), _error_ok(),
                               (b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None),
                               _error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter.arm(2)
        with pytest.raises(DMM7510MeasurementError):
            getattr(meter, name)
        assert (meter._pending_count, meter._pending_mode) == (None, None)
        with pytest.raises(DMM7510MeasurementError):
            meter.trigger()


@pytest.mark.parametrize("name,command,reply", [
    ("voltage_autorange", b":SENS:VOLT:RANG:AUTO?", b"ON,OFF"),
    ("display_brightness", b":DISP:LIGHT:STAT?", b"ON50,ON25"),
    ("display_brightness", b":DISP:LIGHT:STAT?", b""),
    ("voltage_autorange", b":SENS:VOLT:RANG:AUTO?", b"1,"),
])
def test_scalar_controls_reject_empty_or_extra_fields(name, command, reply):
    with (
        expected_protocol(KeithleyDMM7510, [(command, reply)]) as meter,
        pytest.raises(DMM7510MeasurementError),
    ):
        getattr(meter, name)


def test_valid_scalar_properties_keep_arm_state_and_types():
    pairs = _arm_protocol() + [
        (b":SENS:VOLT:RANG?", b"10"), _error_ok(),
        (b":SENS:VOLT:RANG:AUTO?", b"ON"), _error_ok(),
        (b":DISP:LIGHT:STAT?", b"ON50"), _error_ok(),
        (b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok(),
    ]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter.arm(2)
        assert isinstance(meter.voltage_range, float)
        assert meter.voltage_autorange is True
        assert meter.display_brightness == 50
        assert meter._pending_mode == "bus_armed"
        meter.abort()


@pytest.mark.parametrize("first,second", [
    (OSError("first"), None), (None, InvalidSession()),
    (VisaIOError(StatusCode.error_timeout), OSError("second")),
])
def test_abort_attempts_both_commands_and_retains_first_failure(first, second):
    with expected_protocol(KeithleyDMM7510, []) as meter:
        meter._pending_mode, meter._pending_count = "bus_armed", 2
        meter.write = Mock(side_effect=[first, second])
        with pytest.raises(type(first or second)) as error:
            meter.abort()
        assert error.value is (first or second)
        assert [c.args[0] for c in meter.write.call_args_list] == [
            ":ABOR", ":SENS:TRIG:MEAS:STIM NONE",
        ]
        assert meter._pending_mode is meter._pending_count is None


def test_cleanup_does_not_suppress_programming_errors():
    with expected_protocol(KeithleyDMM7510, []) as meter:
        meter._pending_mode = "bus_triggered"
        meter.write = Mock(side_effect=TypeError("bug"))
        with pytest.raises(TypeError, match="bug"):
            meter._cleanup_after_error()


@pytest.mark.parametrize("failure", [OSError(), InvalidSession(), DMM7510SCPIError("bad queue")])
def test_follow_up_error_does_not_hide_original_scpi_error(failure):
    with expected_protocol(KeithleyDMM7510, []) as meter:
        meter._pending_mode = "bus_armed"
        meter._drain_scpi_errors = Mock(side_effect=[[[-200, "original"]], failure])
        meter.write = Mock(side_effect=[OSError(), None])
        with pytest.raises(DMM7510SCPIError, match="original"):
            meter.check_get_errors()
        assert meter.write.call_count == 2
        assert meter._pending_mode is None


@pytest.mark.parametrize("mode", ["bus_triggered", "simple_loop"])
@pytest.mark.parametrize("late", [0.1, 1.0])
def test_late_completion_does_not_fetch_data(monkeypatch, mode, late):
    now = [0.0]
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic", lambda: now[0]
    )
    status = ((b":TRIG:STAT?", b"IDLE;IDLE;9") if mode == "simple_loop"
              else (b':TRAC:ACT? "defbuffer1"', b"2"))
    pairs = [status, _error_ok(), (b":ABOR", None),
             (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = mode, 2
        meter.adapter.timeout = 5000
        read = meter.adapter.read
        timeouts = []

        def delayed_read(**kwargs):
            timeouts.append(meter.adapter.timeout)
            now[0] = 0.04 if len(timeouts) == 1 else late
            return read(**kwargs)

        monkeypatch.setattr(meter.adapter, "read", delayed_read)
        with pytest.raises(TimeoutError, match="2 DMM7510 readings"):
            meter.fetch(timeout=0.1)
        assert timeouts[0] == 100
        assert 60 <= timeouts[1] <= 61
        assert timeouts[2] == meter.adapter.timeout == 5000
        assert meter._pending_mode is meter._pending_count is None


@pytest.mark.parametrize("original", [None, 3000, 10])
def test_poll_timeout_preserves_shorter_visa_limit_and_restores_before_cleanup(
    monkeypatch, original
):
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic", lambda: 0.0
    )
    pairs = [(b':TRAC:ACT? "defbuffer1"', None), (b":ABOR", None),
             (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = "bus_triggered", 2
        meter.adapter.timeout = original
        error = VisaIOError(StatusCode.error_timeout)
        read = meter.adapter.read
        observed = []

        def fail_once(**kwargs):
            observed.append(meter.adapter.timeout)
            if len(observed) == 1:
                raise error
            return read(**kwargs)

        monkeypatch.setattr(meter.adapter, "read", fail_once)
        with pytest.raises(VisaIOError if original == 10 else TimeoutError) as raised:
            meter.fetch(timeout=0.1)
        if original == 10:
            assert raised.value is error
        else:
            assert raised.value.__cause__ is error
        assert observed == [10 if original == 10 else 100, original]
        assert meter.adapter.timeout == original
        assert meter._pending_mode is None


def test_polling_without_adjustable_timeout_accepts_on_time_reply(monkeypatch):
    pairs = _acquire_protocol(2, b"1,2")
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        def unsupported(adapter):
            raise NotImplementedError

        monkeypatch.setattr(type(meter.adapter), "timeout", property(unsupported))
        assert meter.acquire(2) == [1.0, 2.0]


def test_idle_write_failure_does_not_issue_cleanup(monkeypatch):
    with expected_protocol(KeithleyDMM7510, []) as meter:
        write = Mock(side_effect=OSError("idle failure"))
        monkeypatch.setattr(meter.adapter, "write", write)
        with pytest.raises(OSError, match="idle failure"):
            meter.display_brightness = 50
        assert write.call_count == 1


def test_unknown_brightness_disarms_pending_acquisition():
    pairs = _arm_protocol() + [
        (b":DISP:LIGHT:STAT?", b"ON20"),
        (b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok(),
    ]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter.arm(2)
        with pytest.raises(DMM7510MeasurementError, match="brightness"):
            _ = meter.display_brightness
        with pytest.raises(DMM7510MeasurementError, match="arm"):
            meter.trigger()


def test_invalid_cleanup_bytes_keep_the_original_write_error(monkeypatch):
    pairs = [(b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None),
             (b":SYST:ERR:NEXT?", b"\xff")]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = "bus_armed", 2
        write = meter.adapter.write
        original = OSError("property write failed")

        def fail_property(command, **kwargs):
            if command.startswith(":DISP:LIGHT"):
                raise original
            write(command, **kwargs)

        monkeypatch.setattr(meter.adapter, "write", fail_property)
        with pytest.raises(OSError) as raised:
            meter.display_brightness = 50
        assert raised.value is original
        assert meter._pending_mode is meter._pending_count is None


@pytest.mark.parametrize("timeout", [1e7, 1e306])
def test_large_finite_timeout_keeps_visa_timeout_in_range(monkeypatch, timeout):
    with expected_protocol(KeithleyDMM7510, _acquire_protocol(2, b"1,2")) as meter:
        meter.adapter.timeout = None
        read = meter.adapter.read
        limits = []

        def record_timeout(**kwargs):
            if meter.adapter.timeout is not None:
                limits.append(meter.adapter.timeout)
            return read(**kwargs)

        monkeypatch.setattr(meter.adapter, "read", record_timeout)
        assert meter.acquire(2, timeout=timeout) == [1.0, 2.0]
        assert limits and max(limits) <= 0xFFFFFFFE
        assert meter.adapter.timeout is None


@pytest.mark.parametrize("original", [None, 50, 5000])
def test_poll_read_uses_only_the_budget_left_after_write(monkeypatch, original):
    now = [0.0]
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic", lambda: now[0]
    )
    with expected_protocol(KeithleyDMM7510, _acquire_protocol(2, b"1,2")) as meter:
        meter.adapter.timeout = original
        write, read = meter.adapter.write, meter.adapter.read
        limits = []

        def slow_write(command, **kwargs):
            write(command, **kwargs)
            if command.startswith(":TRAC:ACT?") and not limits:
                limits.append(meter.adapter.timeout)
                now[0] = 0.08

        def timed_read(**kwargs):
            if len(limits) == 1:
                limits.append(meter.adapter.timeout)
            return read(**kwargs)

        monkeypatch.setattr(meter.adapter, "write", slow_write)
        monkeypatch.setattr(meter.adapter, "read", timed_read)
        assert meter.acquire(2, timeout=0.1) == [1.0, 2.0]
        assert limits[0] == (50 if original == 50 else 100)
        assert 20 <= limits[1] <= 21
        assert meter.adapter.timeout == original


@pytest.mark.parametrize("read_fails", [True, False])
def test_poll_timeout_restore_failure_preserves_first_error(monkeypatch, read_fails):
    pairs = [(b':TRAC:ACT? "defbuffer1"', None if read_fails else b"2"),
             (b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = "bus_triggered", 2
        meter.adapter.timeout = 5000
        primary, restore = OSError("read failed"), InvalidSession()
        read = meter.adapter.read
        attempts = []

        def set_timeout(adapter, value):
            if value == 5000:
                raise restore
            adapter.connection.timeout = value

        def read_status(**kwargs):
            attempts.append(1)
            if read_fails and len(attempts) == 1:
                raise primary
            return read(**kwargs)

        monkeypatch.setattr(type(meter.adapter), "timeout", property(
            lambda adapter: adapter.connection.timeout, set_timeout
        ))
        monkeypatch.setattr(meter.adapter, "read", read_status)
        with pytest.raises(OSError if read_fails else InvalidSession) as raised:
            meter.fetch(timeout=0.1)
        assert raised.value is (primary if read_fails else restore)
        assert meter._pending_mode is meter._pending_count is None


@pytest.mark.parametrize("follow_up", [b'-201,"abort error"', b"\xff"])
def test_poll_error_drains_cleanup_queue_and_preserves_original(follow_up):
    pairs = [(b':TRAC:ACT? "defbuffer1"', b"2"), (b":SYST:ERR:NEXT?", b'-200,"poll error"'),
             _error_ok(), (b":ABOR", None), (b":SENS:TRIG:MEAS:STIM NONE", None),
             (b":SYST:ERR:NEXT?", follow_up)]
    if follow_up != b"\xff":
        pairs.append(_error_ok())
    pairs.extend(_acquire_protocol(2, b"1,2"))
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = "bus_triggered", 2
        with pytest.raises(DMM7510SCPIError, match="poll error") as raised:
            meter.fetch()
        if follow_up != b"\xff":
            assert "abort error" in str(raised.value)
        assert meter.acquire(2) == [1.0, 2.0]


def test_write_exhausting_poll_budget_skips_read_and_restores_timeout(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(
        "pymeasure.instruments.keithley.keithleydmm7510.time.monotonic", lambda: now[0]
    )
    pairs = [(b':TRAC:ACT? "defbuffer1"', None), (b":ABOR", None),
             (b":SENS:TRIG:MEAS:STIM NONE", None), _error_ok()]
    with expected_protocol(KeithleyDMM7510, pairs) as meter:
        meter._pending_mode, meter._pending_count = "bus_triggered", 2
        meter.adapter.timeout = 5000
        write = meter.adapter.write

        def expire_on_poll(command, **kwargs):
            write(command, **kwargs)
            if command.startswith(":TRAC:ACT?"):
                now[0] = 0.1
            else:
                assert meter.adapter.timeout == 5000

        monkeypatch.setattr(meter.adapter, "write", expire_on_poll)
        with pytest.raises(TimeoutError):
            meter.fetch(timeout=0.1)
        assert meter._pending_mode is meter._pending_count is None
