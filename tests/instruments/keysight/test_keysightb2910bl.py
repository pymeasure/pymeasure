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

import itertools
from unittest.mock import patch

import pytest

from pymeasure.adapters import ProtocolAdapter
from pymeasure.instruments.keysight.keysightb2910bl import (
    B2910BLReading,
    B2910BLSweepPoint,
    KeysightB2910BL,
    SweepShutdownError,
)
from pymeasure.test import expected_protocol

NO_ERROR = '0,"No error"'


def add_write(protocol, command):
    protocol.extend([(command, None), ("SYST:ERR?", NO_ERROR)])


def add_checked_query(protocol, command, response):
    protocol.extend([(command, response), ("SYST:ERR?", NO_ERROR)])


def add_interlock_query(protocol, response):
    add_checked_query(protocol, ":SYSTem:INTerlock:TRIPped?", response)


def add_config(protocol, mode, source_value, compliance, nplc=0.1, voltage_range=None,
               current_range=None):
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":ABORt:ALL (@1)")
    add_write(protocol, ":SOURce1:FUNCtion:SHAPe DC")
    add_write(protocol, ":SOURce1:VOLTage:MODE FIXed")
    add_write(protocol, ":SOURce1:CURRent:MODE FIXed")
    compliance_function = "CURRent" if mode == "VOLT" else "VOLTage"
    add_write(protocol, f":SENSe1:{compliance_function}:DC:PROTection:LEVel {compliance:g}")
    add_write(protocol, ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude 0")
    active_value_command = (
        ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?"
        if mode == "VOLT"
        else ":SENSe1:VOLTage:DC:PROTection:LEVel?"
    )
    active_value = "0" if mode == "VOLT" else f"{compliance:g}"
    add_checked_query(protocol, active_value_command, active_value)
    add_write(protocol, f":SOURce1:FUNCtion:MODE {mode}")
    add_checked_query(protocol, ":SOURce1:FUNCtion:MODE?", mode)
    add_checked_query(protocol, active_value_command, active_value)
    add_write(protocol, ":SOURce1:VOLTage:RANGe:AUTO 1")
    add_write(protocol, ":SOURce1:CURRent:RANGe:AUTO 1")
    source_function = "VOLTage" if mode == "VOLT" else "CURRent"
    add_write(
        protocol,
        f":SOURce1:{source_function}:LEVel:IMMediate:AMPLitude {source_value:g}",
    )
    add_write(
        protocol,
        f":SOURce1:{source_function}:LEVel:TRIGgered:AMPLitude {source_value:g}",
    )
    add_write(protocol, ':SENSe1:FUNCtion:ON "VOLT","CURR"')
    add_write(protocol, f":SENSe1:VOLTage:DC:RANGe:AUTO {int(voltage_range is None)}")
    if voltage_range is not None:
        add_write(protocol, f":SENSe1:VOLTage:DC:RANGe {voltage_range:g}")
    add_write(protocol, f":SENSe1:CURRent:DC:RANGe:AUTO {int(current_range is None)}")
    if current_range is not None:
        add_write(protocol, f":SENSe1:CURRent:DC:RANGe {current_range:g}")
    protocol.append((":SYSTem:LFRequency?", "50"))
    protocol.append(("SYST:ERR?", NO_ERROR))
    add_write(protocol, ":SENSe1:VOLTage:DC:APERture:AUTO 0")
    add_write(protocol, ":SENSe1:VOLTage:DC:NPLCycles:AUTO 0")
    add_write(protocol, f":SENSe1:VOLTage:DC:NPLCycles {nplc:g}")
    add_write(protocol, ":OUTPut1:ON:AUTO 0")
    add_write(protocol, ":OUTPut1:OFF:AUTO 0")
    for action in ("ACQuire", "TRANsient"):
        add_write(protocol, f":ARM1:{action}:COUNt 1")
        add_write(protocol, f":ARM1:{action}:SOURce AINT")
        add_write(protocol, f":TRIGger1:{action}:COUNt 1")
        add_write(protocol, f":TRIGger1:{action}:SOURce AINT")
        add_write(protocol, f":TRIGger1:{action}:DELay 0")


def add_prepare_read_point(protocol, mode, source_setting=0.0):
    add_write(protocol, ":OUTPut1:ON:AUTO 0")
    add_write(protocol, ":OUTPut1:OFF:AUTO 0")
    add_write(protocol, ":ABORt:ALL (@1)")
    add_write(protocol, ":SOURce1:FUNCtion:SHAPe DC")
    add_write(protocol, ":SOURce1:VOLTage:MODE FIXed")
    add_write(protocol, ":SOURce1:CURRent:MODE FIXed")
    add_write(protocol, ':SENSe1:FUNCtion:ON "VOLT","CURR"')
    for action in ("ACQuire", "TRANsient"):
        add_write(protocol, f":ARM1:{action}:COUNt 1")
        add_write(protocol, f":ARM1:{action}:SOURce AINT")
        add_write(protocol, f":TRIGger1:{action}:COUNt 1")
        add_write(protocol, f":TRIGger1:{action}:SOURce AINT")
        add_write(protocol, f":TRIGger1:{action}:DELay 0")
    add_write(protocol, ":FORMat:DATA ASCii")
    add_write(protocol, ":FORMat:ELEMents:SENSe VOLT,CURR,SOUR")
    add_checked_query(protocol, ":SOURce1:FUNCtion:MODE?", mode)
    source_function = "VOLTage" if mode == "VOLT" else "CURRent"
    add_checked_query(
        protocol,
        f":SOURce1:{source_function}:LEVel:IMMediate:AMPLitude?",
        f"{source_setting:g}",
    )
    add_write(
        protocol,
        f":SOURce1:{source_function}:LEVel:TRIGgered:AMPLitude {source_setting:g}",
    )


def add_read_point(
    protocol,
    mode,
    values="1.0,0.01,1.0",
    compliance="0",
    check_read=True,
    source_setting=0.0,
):
    add_prepare_read_point(protocol, mode, source_setting)
    protocol.append((":READ? (@1)", values))
    if check_read:
        protocol.append(("SYST:ERR?", NO_ERROR))
        trip_command = (
            ":SENSe1:CURRent:DC:PROTection:TRIPped?"
            if mode == "VOLT"
            else ":SENSe1:VOLTage:DC:PROTection:TRIPped?"
        )
        add_checked_query(protocol, trip_command, compliance)


def add_sweep_start(protocol, mode, first_point, compliance):
    add_config(protocol, mode, first_point, compliance)
    add_checked_query(protocol, ":SOURce1:FUNCtion:MODE?", mode)
    add_checked_query(
        protocol,
        ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?"
        if mode == "VOLT"
        else ":SENSe1:VOLTage:DC:PROTection:LEVel?",
        f"{first_point if mode == 'VOLT' else compliance:g}",
    )
    add_write(protocol, ":OUTPut1 1")


def add_sweep(protocol, mode, points, compliance, samples):
    add_sweep_start(protocol, mode, points[0], compliance)
    for index, (point, sample) in enumerate(zip(points, samples)):
        add_checked_query(protocol, ":OUTPut1?", "1")
        if index:
            source_function = "VOLTage" if mode == "VOLT" else "CURRent"
            add_write(
                protocol,
                f":SOURce1:{source_function}:LEVel:IMMediate:AMPLitude {point:g}",
            )
        add_read_point(protocol, mode, sample[0], sample[1], source_setting=point)
        add_checked_query(protocol, ":OUTPut1?", "1")
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")


class B2910BLStateAdapter(ProtocolAdapter):
    """Model B2910BL source state and record every SCPI command."""

    def __init__(self, mode, source_voltage, voltage_protection):
        super().__init__()
        self.mode = mode
        self.source_voltage = source_voltage
        self.source_current = 0.0
        self.voltage_protection = voltage_protection
        self.current_protection = 0.1
        self.output_enabled = False
        self.commands = []
        self.interlock_queries = 0
        self._response = None

    def _write(self, command, **kwargs):
        self.commands.append(command)
        header, _, parameter = command.strip().partition(" ")
        header = header.upper()
        parameter = parameter.strip()
        if header == ":SYSTEM:INTERLOCK:TRIPPED?":
            self.interlock_queries += 1
            self._response = "1"
        elif header.endswith("?"):
            self._response = self._query(header)
        else:
            self._apply(header, parameter)
            self._response = None

    def _read(self, **kwargs):
        if self._response is None:
            raise AssertionError(f"Unexpected read after {self.commands[-1]!r}.")
        response = self._response
        self._response = None
        return response

    def _query(self, header):
        responses = {
            ":OUTPUT1?": "1" if self.output_enabled else "0",
            ":SOURCE1:FUNCTION:MODE?": self.mode,
            ":SOURCE1:VOLTAGE:LEVEL:IMMEDIATE:AMPLITUDE?": f"{self.source_voltage:g}",
            ":SENSE1:VOLTAGE:DC:PROTECTION:LEVEL?": f"{self.voltage_protection:g}",
            ":SENSE1:CURRENT:DC:PROTECTION:LEVEL?": f"{self.current_protection:g}",
            ":SYSTEM:LFREQUENCY?": "50",
            "SYST:ERR?": NO_ERROR,
        }
        try:
            return responses[header]
        except KeyError:
            raise AssertionError(f"Unexpected query {header!r}.") from None

    def _apply(self, header, parameter):
        if header == ":OUTPUT1":
            self.output_enabled = parameter.upper() in {"1", "ON"}
        elif header == ":SOURCE1:FUNCTION:MODE":
            self.mode = parameter.upper()
        elif header == ":SOURCE1:VOLTAGE:LEVEL:IMMEDIATE:AMPLITUDE":
            self.source_voltage = float(parameter)
        elif header == ":SOURCE1:CURRENT:LEVEL:IMMEDIATE:AMPLITUDE":
            self.source_current = float(parameter)
        elif header == ":SENSE1:VOLTAGE:DC:PROTECTION:LEVEL":
            self.voltage_protection = float(parameter)
        elif header == ":SENSE1:CURRENT:DC:PROTECTION:LEVEL":
            self.current_protection = float(parameter)


def test_constructor_has_only_explicit_channel_one_and_no_traffic():
    with expected_protocol(KeysightB2910BL, []) as instrument:
        assert instrument.ch1.id == 1
        assert instrument.ch1.parent is instrument


@pytest.mark.parametrize(
    "attribute,value,error_type",
    [
        ("source_voltage", True, TypeError),
        ("source_current", float("nan"), ValueError),
        ("current_limit", float("inf"), ValueError),
        ("source_voltage_range", 6.0, ValueError),
    ],
)
def test_invalid_raw_properties_do_not_write(attribute, value, error_type):
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(error_type):
        setattr(instrument.ch1, attribute, value)


def test_boolean_control_rejects_integer_values_without_writing():
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(TypeError):
        instrument.ch1.output_enabled = 1


def test_source_mode_boolean_ranges_measurement_and_compliance_properties():
    protocol = [
        (":SOURce1:FUNCtion:MODE?", "VOLT"),
        ("SYST:ERR?", NO_ERROR),
        (":SENSe1:VOLTage:DC:PROTection:LEVel?", "2"),
        ("SYST:ERR?", NO_ERROR),
        (":SOURce1:FUNCtion:MODE CURR", None),
        ("SYST:ERR?", NO_ERROR),
        (":OUTPut1?", "0"),
        ("SYST:ERR?", NO_ERROR),
        (":SOURce1:FUNCtion:MODE?", "CURR"),
        ("SYST:ERR?", NO_ERROR),
        (":SENSe1:VOLTage:DC:PROTection:LEVel?", "2"),
        ("SYST:ERR?", NO_ERROR),
        (":OUTPut1 1", None),
        ("SYST:ERR?", NO_ERROR),
        (":SENSe1:CURRent:DC:RANGe?", "1.0"),
        ("SYST:ERR?", NO_ERROR),
        (":SENSe1:VOLTage:DC:PROTection:TRIPped?", "1"),
        ("SYST:ERR?", NO_ERROR),
        (":SENSe1:VOLTage:DC:NPLCycles?", "0.25"),
        ("SYST:ERR?", NO_ERROR),
    ]
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        assert instrument.ch1.source_mode == "VOLT"
        instrument.ch1.source_mode = "curr"
        assert instrument.ch1.output_enabled is False
        instrument.ch1.output_enabled = True
        assert instrument.ch1.current_range == 1.0
        assert instrument.ch1.voltage_compliance_tripped is True
        assert instrument.ch1.nplc == 0.25


@pytest.mark.parametrize(
    "attribute,value,command,frequency",
    [
        ("source_voltage", 1.25, ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude 1.25", None),
        ("source_current", -0.05, ":SOURce1:CURRent:LEVel:IMMediate:AMPLitude -0.05", None),
        ("voltage_limit", 5.0, ":SENSe1:VOLTage:DC:PROTection:LEVel 5", None),
        ("current_limit", 0.001, ":SENSe1:CURRent:DC:PROTection:LEVel 0.001", None),
        ("output_enabled", False, ":OUTPut1 0", None),
        ("source_voltage_range", 2.0, ":SOURce1:VOLTage:RANGe 2", None),
        ("source_current_range", 0.001, ":SOURce1:CURRent:RANGe 0.001", None),
        ("source_voltage_autorange", False, ":SOURce1:VOLTage:RANGe:AUTO 0", None),
        ("source_current_autorange", True, ":SOURce1:CURRent:RANGe:AUTO 1", None),
        ("voltage_range", 20.0, ":SENSe1:VOLTage:DC:RANGe 20", None),
        ("current_range", 1e-6, ":SENSe1:CURRent:DC:RANGe 1e-06", None),
        ("voltage_autorange", False, ":SENSe1:VOLTage:DC:RANGe:AUTO 0", None),
        ("current_autorange", True, ":SENSe1:CURRent:DC:RANGe:AUTO 1", None),
        ("nplc", 0.1, ":SENSe1:VOLTage:DC:NPLCycles 0.1", "60"),
        ("nplc_autorange_enabled", False, ":SENSe1:VOLTage:DC:NPLCycles:AUTO 0", None),
        ("aperture_autorange_enabled", False, ":SENSe1:VOLTage:DC:APERture:AUTO 0", None),
        ("remote_sense_enabled", True, ":SENSe1:REMote 1", None),
        ("auto_output_on_enabled", False, ":OUTPut1:ON:AUTO 0", None),
        ("auto_output_off_enabled", False, ":OUTPut1:OFF:AUTO 0", None),
        ("output_off_mode", "hiz", ":OUTPut1:OFF:MODE HIZ", None),
    ],
)
def test_channel_property_controls_use_native_scpi(attribute, value, command, frequency):
    protocol = []
    if frequency is not None:
        protocol.append((":SYSTem:LFRequency?", frequency))
        if attribute == "nplc":
            protocol.append(("SYST:ERR?", NO_ERROR))
            add_write(protocol, ":SENSe1:VOLTage:DC:APERture:AUTO 0")
            add_write(protocol, ":SENSe1:VOLTage:DC:NPLCycles:AUTO 0")
    add_write(protocol, command)
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        setattr(instrument.ch1, attribute, value)


def test_nplc_setter_validates_native_frequency_before_disabling_automatic_modes():
    protocol = [
        (":SYSTem:LFRequency?", "60"),
        ("SYST:ERR?", NO_ERROR),
    ]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        ValueError, match="outside the native range"
    ):
        instrument.ch1.nplc = 0.0004


@pytest.mark.parametrize(
    "attribute,command",
    [
        ("voltage_compliance_tripped", ":SENSe1:VOLTage:DC:PROTection:TRIPped?"),
        ("current_compliance_tripped", ":SENSe1:CURRent:DC:PROTection:TRIPped?"),
    ],
)
def test_compliance_trip_properties_strictly_parse_nr1(attribute, command):
    protocol = [(command, "0"), ("SYST:ERR?", NO_ERROR)]
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        assert getattr(instrument.ch1, attribute) is False


@pytest.mark.parametrize(
    "attribute,command",
    [
        ("output_enabled", ":OUTPut1?"),
        ("source_voltage_autorange", ":SOURce1:VOLTage:RANGe:AUTO?"),
        ("current_compliance_tripped", ":SENSe1:CURRent:DC:PROTection:TRIPped?"),
    ],
)
def test_boolean_properties_reject_multiple_response_fields(attribute, command):
    protocol = [(command, "0,1"), ("SYST:ERR?", NO_ERROR)]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        ValueError, match="one NR1 boolean"
    ):
        getattr(instrument.ch1, attribute)


@pytest.mark.parametrize(
    "attribute,command,response,expected",
    [
        ("voltage", ":MEASure:VOLTage:DC? (@1)", "-2.5E-01", -0.25),
        ("current", ":MEASure:CURRent:DC? (@1)", "+4.2E-06", 4.2e-6),
    ],
)
def test_native_voltage_and_current_measurement_properties(
    attribute, command, response, expected
):
    protocol = []
    add_write(protocol, ":FORMat:DATA ASCii")
    add_checked_query(protocol, command, response)
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        assert getattr(instrument.ch1, attribute) == expected


def test_configure_voltage_uses_native_commands_and_leaves_output_off():
    protocol = []
    add_config(protocol, "VOLT", 20.0, 1.0, 0.1, None, 1.0)
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        instrument.ch1.configure_voltage(20, 1, current_range=1.0)


def test_configure_current_uses_voltage_compliance_and_fixed_source():
    protocol = []
    add_config(protocol, "CURR", -0.02, 10.0, 0.1, 2.0, None)
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        instrument.ch1.configure_current(-0.02, 10.0, voltage_range=2.0)


@pytest.mark.parametrize(
    ("mode", "source_value", "compliance", "voltage_range", "current_range"),
    [
        ("VOLT", 20.0, 1.0, None, 1.0),
        ("CURR", -0.02, 10.0, 2.0, None),
    ],
)
def test_configure_enables_source_autoranges_before_levels(
    mode, source_value, compliance, voltage_range, current_range, monkeypatch
):
    protocol = []
    add_config(
        protocol,
        mode,
        source_value,
        compliance,
        0.1,
        voltage_range,
        current_range,
    )
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        channel = instrument.ch1
        commands = []
        original_write = channel._write_checked

        def record_write(command):
            commands.append(command)
            original_write(command)

        monkeypatch.setattr(channel, "_write_checked", record_write)
        if mode == "VOLT":
            channel.configure_voltage(
                source_value,
                compliance,
                current_range=current_range if current_range is not None else "AUTO",
            )
        else:
            channel.configure_current(
                source_value,
                compliance,
                voltage_range=voltage_range if voltage_range is not None else "AUTO",
            )

    source_function = "VOLTage" if mode == "VOLT" else "CURRent"
    source_mode_command = f":SOURce1:FUNCtion:MODE {mode}"
    voltage_zero_command = ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude 0"
    level_commands = [
        f":SOURce1:{source_function}:LEVel:IMMediate:AMPLitude {source_value:g}",
        f":SOURce1:{source_function}:LEVel:TRIGgered:AMPLitude {source_value:g}",
    ]
    autorange_commands = [
        ":SOURce1:VOLTage:RANGe:AUTO 1",
        ":SOURce1:CURRent:RANGe:AUTO 1",
    ]
    compliance_command = (
        f":SENSe1:CURRent:DC:PROTection:LEVel {compliance:g}"
        if mode == "VOLT"
        else f":SENSe1:VOLTage:DC:PROTection:LEVel {compliance:g}"
    )

    assert commands.index(":OUTPut1 0") < commands.index(compliance_command)
    assert commands.index(compliance_command) < commands.index(voltage_zero_command)
    assert commands.index(voltage_zero_command) < commands.index(source_mode_command)
    assert commands.index(source_mode_command) < min(
        commands.index(command) for command in autorange_commands
    )
    assert max(commands.index(command) for command in autorange_commands) < min(
        commands.index(command) for command in level_commands
    )
    assert commands.count(source_mode_command) == 1


@pytest.mark.parametrize(
    ("stale_mode", "stale_voltage", "stale_voltage_protection"),
    [
        ("VOLT", 100.0, 0.1),
        ("CURR", 0.0, 100.0),
    ],
)
@pytest.mark.parametrize(
    ("mode", "source_value", "compliance"),
    [
        ("VOLT", 0.1, 100e-6),
        ("CURR", 1e-6, 0.1),
    ],
)
def test_configure_replaces_stale_high_state_before_source_autorange(
    stale_mode,
    stale_voltage,
    stale_voltage_protection,
    mode,
    source_value,
    compliance,
):
    adapter = B2910BLStateAdapter(stale_mode, stale_voltage, stale_voltage_protection)
    with KeysightB2910BL(adapter) as instrument:
        if mode == "VOLT":
            instrument.ch1.configure_voltage(source_value, compliance)
        else:
            instrument.ch1.configure_current(source_value, compliance)

    assert adapter.interlock_queries == 0
    assert adapter.output_enabled is False
    assert adapter.mode == mode
    if mode == "VOLT":
        assert adapter.source_voltage == source_value
        assert adapter.current_protection == compliance
    else:
        assert adapter.source_current == source_value
        assert adapter.voltage_protection == compliance

    zero_command = ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude 0"
    mode_command = f":SOURce1:FUNCtion:MODE {mode}"
    autorange_commands = (
        ":SOURce1:VOLTage:RANGe:AUTO 1",
        ":SOURce1:CURRent:RANGe:AUTO 1",
    )
    assert adapter.commands.index(zero_command) < adapter.commands.index(mode_command)
    assert adapter.commands.index(mode_command) < min(
        adapter.commands.index(command) for command in autorange_commands
    )


@pytest.mark.parametrize(
    "args,error_type",
    [
        ((50.0, 0.2), ValueError),
        ((float("nan"), 0.01), ValueError),
        ((True, 0.01), TypeError),
        ((1.0, float("inf")), ValueError),
    ],
)
def test_invalid_configuration_is_rejected_before_first_write(args, error_type):
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(error_type):
        instrument.ch1.configure_voltage(*args)


@pytest.mark.parametrize(
    ("configure_method", "args"),
    [
        ("configure_voltage", (50.0, 0.05)),
        ("configure_current", (1e-6, 50.0)),
    ],
)
def test_high_voltage_configuration_requires_closed_interlock_before_writing(
    configure_method, args
):
    protocol = []
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":ABORt:ALL (@1)")
    add_interlock_query(protocol, "1")
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        getattr(instrument.ch1, configure_method)(*args)


@pytest.mark.parametrize(
    "attribute,value,protocol",
    [
        (
            "source_voltage",
            50.0,
            [(":SYSTem:INTerlock:TRIPped?", "1"), ("SYST:ERR?", NO_ERROR)],
        ),
        (
            "voltage_limit",
            50.0,
            [(":SYSTem:INTerlock:TRIPped?", "1"), ("SYST:ERR?", NO_ERROR)],
        ),
        (
            "source_voltage_autorange",
            True,
            [
                (":SOURce1:FUNCtion:MODE?", "VOLT"),
                ("SYST:ERR?", NO_ERROR),
                (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "50"),
                ("SYST:ERR?", NO_ERROR),
                (":SYSTem:INTerlock:TRIPped?", "1"),
                ("SYST:ERR?", NO_ERROR),
            ],
        ),
        (
            "output_enabled",
            True,
            [
                (":SOURce1:FUNCtion:MODE?", "VOLT"),
                ("SYST:ERR?", NO_ERROR),
                (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "50"),
                ("SYST:ERR?", NO_ERROR),
                (":SYSTem:INTerlock:TRIPped?", "1"),
                ("SYST:ERR?", NO_ERROR),
            ],
        ),
    ],
)
def test_raw_high_voltage_controls_block_before_write_when_interlock_is_open(
    attribute, value, protocol
):
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        setattr(instrument.ch1, attribute, value)


_SHORT_SCPI = {
    "amplitude": "AMPL",
    "function": "FUNC",
    "immediate": "IMM",
    "level": "LEV",
    "nplc": "NPLC",
    "output": "OUTP",
    "protection": "PROT",
    "range": "RANG",
    "sense": "SENS",
    "source": "SOUR",
    "state": "STAT",
    "triggered": "TRIG",
    "voltage": "VOLT",
}
_FULL_SCPI = {
    "amplitude": "AMPLITUDE",
    "function": "FUNCTION",
    "immediate": "IMMEDIATE",
    "level": "LEVEL",
    "nplc": "NPLCycles",
    "output": "OUTPut",
    "protection": "PROTection",
    "range": "RANGe",
    "sense": "SENSe",
    "source": "SOURce",
    "state": "STATe",
    "triggered": "TRIGgered",
    "voltage": "VOLTage",
}
_ACTIVE_VOLTAGE_QUERIES = (
    (":SOURce1:FUNCtion:MODE?", "VOLT"),
    (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "100"),
)
_SOURCE_MODE_QUERIES = (
    (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "100"),
)
_LOW_ACTIVE_VOLTAGE_QUERIES = (
    (":SOURce1:FUNCtion:MODE?", "VOLT"),
    (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "1"),
)
_LOW_SOURCE_MODE_QUERIES = (
    (":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "1"),
)
_CURRENT_MODE_VOLTAGE_QUERIES = (
    (":SENSe1:VOLTage:DC:PROTection:LEVel?", "100"),
)


def _source_header(parts, nodes, channel):
    prefix = "" if channel is None else f"{parts['source']}{channel}:"
    return f":{prefix}{':'.join(nodes)}"


def _sense_header(parts, nodes, channel):
    suffix = "" if channel is None else channel
    return f":{parts['sense']}{suffix}:{':'.join(nodes)}"


def _source_level_commands(parts):
    for channel, level, immediate, amplitude in itertools.product(
        (None, "", "1"), (False, True), (False, True), (False, True)
    ):
        nodes = [parts["voltage"]]
        if level:
            nodes.append(parts["level"])
        if immediate:
            nodes.append(parts["immediate"])
        if amplitude:
            nodes.append(parts["amplitude"])
        yield f"{_source_header(parts, nodes, channel)} 100"


def _source_triggered_commands(parts):
    for channel, level, amplitude in itertools.product(
        (None, "", "1"), (False, True), (False, True)
    ):
        nodes = [parts["voltage"]]
        if level:
            nodes.append(parts["level"])
        nodes.append(parts["triggered"])
        if amplitude:
            nodes.append(parts["amplitude"])
        yield f"{_source_header(parts, nodes, channel)} 100"


def _source_range_commands(parts):
    for channel in (None, "", "1"):
        nodes = [parts["voltage"], parts["range"]]
        yield f"{_source_header(parts, nodes, channel)} 100"


def _source_autorange_commands(parts):
    for channel in (None, "", "1"):
        nodes = [parts["voltage"], parts["range"], "AUTO"]
        yield f"{_source_header(parts, nodes, channel)} ON"


def _source_mode_commands(parts):
    for channel in (None, "", "1"):
        nodes = [parts["function"], "MODE"]
        yield f"{_source_header(parts, nodes, channel)} VOLT"


def _sense_protection_commands(parts):
    for channel, dc, level, both in itertools.product(
        (None, "1"), (False, True), (False, True), (False, True)
    ):
        nodes = [parts["voltage"]]
        if dc:
            nodes.append("DC")
        nodes.append(parts["protection"])
        if level:
            nodes.append(parts["level"])
        if both:
            nodes.append("BOTH")
        yield f"{_sense_header(parts, nodes, channel)} 100"


def _output_commands(parts):
    for channel, state in itertools.product((None, "1"), (False, True)):
        suffix = "" if channel is None else channel
        header = f"{parts['output']}{suffix}"
        if state:
            header += f":{parts['state']}"
        yield f":{header} ON"


def _nplc_commands(parts):
    for channel, dc in itertools.product((None, "1"), (False, True)):
        nodes = [parts["voltage"]]
        if dc:
            nodes.append("DC")
        nodes.append(parts["nplc"])
        yield _sense_header(parts, nodes, channel)


def _documented_high_voltage_commands():
    commands = []
    for parts in (_SHORT_SCPI, _FULL_SCPI):
        commands.extend((command, ()) for command in _source_level_commands(parts))
        commands.extend(
            (command, ()) for command in _source_triggered_commands(parts)
        )
        commands.extend(
            (command, ()) for command in _sense_protection_commands(parts)
        )
        commands.extend((command, ()) for command in _source_range_commands(parts))
        commands.extend(
            (command, _ACTIVE_VOLTAGE_QUERIES)
            for command in _source_autorange_commands(parts)
        )
        commands.extend(
            (command, _SOURCE_MODE_QUERIES)
            for command in _source_mode_commands(parts)
        )
        commands.extend(
            (command, _ACTIVE_VOLTAGE_QUERIES)
            for command in _output_commands(parts)
        )
    return tuple(commands)


_DOCUMENTED_HIGH_VOLTAGE_COMMANDS = _documented_high_voltage_commands()
_DOCUMENTED_NPLC_COMMANDS = tuple(
    command for parts in (_SHORT_SCPI, _FULL_SCPI) for command in _nplc_commands(parts)
)


@pytest.mark.parametrize(
    "interlock_response,forwards",
    [pytest.param("1", False, id="open"), pytest.param("0", True, id="closed")],
)
@pytest.mark.parametrize(("command", "queries"), _DOCUMENTED_HIGH_VOLTAGE_COMMANDS)
def test_documented_high_voltage_header_combinations_apply_existing_guards(
    command, queries, interlock_response, forwards
):
    protocol = []
    for query, response in queries:
        add_checked_query(protocol, query, response)
    add_interlock_query(protocol, interlock_response)
    if forwards:
        protocol.append((command, None))

    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        if forwards:
            instrument.ch1.write(command)
        else:
            with pytest.raises(RuntimeError, match="interlock reports open"):
                instrument.ch1.write(command)


@pytest.mark.parametrize(
    ("command", "queries"),
    [
        ("sour:volt 100", ()),
        ("Volt:Imm 100", ()),
        ("sens:volt:prot 100", ()),
        ("outp:stat on", _ACTIVE_VOLTAGE_QUERIES),
        ("func:mode volt", _SOURCE_MODE_QUERIES),
        ("volt:rang:auto on", _ACTIVE_VOLTAGE_QUERIES),
    ],
)
def test_documented_headers_ignore_case_and_optional_leading_colon(command, queries):
    protocol = []
    for query, response in queries:
        add_checked_query(protocol, query, response)
    add_interlock_query(protocol, "1")
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        instrument.ch1.write(command)


@pytest.mark.parametrize(
    ("command", "forwarded"),
    [
        (":SOUR:VOLT 1.5", None),
        ("SOURCE:VOLTAGE:LEVEL:IMMEDIATE:AMPLITUDE -2.5", None),
        (":VOLT:TRIG 1.0", None),
        ("SENS:VOLT:DC:PROT:LEV:BOTH 30", None),
        ("SOUR:VOLT:RANG 20", None),
        (":VOLT:RANG:AUTO 0", None),
        ("OUTP:STAT OFF", None),
        (":Sour{ch}:Volt:Lev 1.5", ":Sour1:Volt:Lev 1.5"),
    ],
)
def test_safe_low_voltage_headers_forward_rendered_command_unchanged(
    command, forwarded
):
    expected = command if forwarded is None else forwarded
    with expected_protocol(KeysightB2910BL, [(expected, None)]) as instrument:
        instrument.ch1.write(command)


@pytest.mark.parametrize(
    ("command", "queries"),
    [
        ("OUTP:STAT ON", _LOW_ACTIVE_VOLTAGE_QUERIES),
        ("FUNC:MODE VOLT", _LOW_SOURCE_MODE_QUERIES),
        (":SOUR1:FUNC:MODE VOLTage", _LOW_SOURCE_MODE_QUERIES),
        ("VOLT:RANG:AUTO ON", _LOW_ACTIVE_VOLTAGE_QUERIES),
    ],
)
def test_guard_queries_allow_safe_abbreviated_commands_to_forward(command, queries):
    protocol: list[tuple[str, str | None]] = []
    for query, response in queries:
        add_checked_query(protocol, query, response)
    protocol.append((command, None))
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        instrument.ch1.write(command)


@pytest.mark.parametrize(
    ("command", "queries"),
    [
        ("FUNC:MODE CURR", _CURRENT_MODE_VOLTAGE_QUERIES),
        (":FUNC:MODE CURRent", _CURRENT_MODE_VOLTAGE_QUERIES),
        (
            "OUTP:STAT ON",
            ((":SOURce1:FUNCtion:MODE?", "CURR"),) + _CURRENT_MODE_VOLTAGE_QUERIES,
        ),
    ],
)
def test_abbreviated_current_mode_headers_use_voltage_compliance_guard(command, queries):
    protocol = []
    for query, response in queries:
        add_checked_query(protocol, query, response)
    add_interlock_query(protocol, "1")
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        instrument.ch1.write(command)


@pytest.mark.parametrize("command", _DOCUMENTED_NPLC_COMMANDS)
def test_documented_nplc_headers_use_existing_checks_and_forward(command):
    command_with_value = f"{command} 0.1"
    protocol: list[tuple[str, str | None]] = [
        (":SYSTem:LFRequency?", "60"),
        ("SYST:ERR?", NO_ERROR),
    ]
    add_write(protocol, ":SENSe1:VOLTage:DC:APERture:AUTO 0")
    add_write(protocol, ":SENSe1:VOLTage:DC:NPLCycles:AUTO 0")
    protocol.append((command_with_value, None))
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        instrument.ch1.write(command_with_value)


@pytest.mark.parametrize("command", _DOCUMENTED_NPLC_COMMANDS)
def test_documented_nplc_headers_reject_before_forwarding(command):
    command_with_value = f"{command} 0.0004"
    protocol = [(":SYSTem:LFRequency?", "60"), ("SYST:ERR?", NO_ERROR)]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        ValueError, match="outside the native range"
    ):
        instrument.ch1.write(command_with_value)


@pytest.mark.parametrize(
    "command",
    [
        ":TRIG1:ACQ:COUN 1",
        ":SOU1:VOLT:LEV:IMM:AMPL 100",
        ":SOURC1:VOLT:LEV:IMM:AMPL 100",
        ":SOUR1:VOLTA:LEV:IMM:AMPL 100",
        ":SOURCE1X:VOLT:LEV:IMM:AMPL 100",
        ":OUTP1:STATX ON",
        ":SENS:VOLT:PROTX 100",
        ":VOLTAGE:LEVELX 100",
    ],
)
def test_unknown_or_malformed_headers_forward_unchanged(command):
    with expected_protocol(KeysightB2910BL, [(command, None)]) as instrument:
        instrument.ch1.write(command)


@pytest.mark.parametrize(
    ("command", "queries"),
    [
        (":SOUR:VOLT\t100", ()),
        ("OUTP:STAT\t  ON", _ACTIVE_VOLTAGE_QUERIES),
    ],
)
@pytest.mark.parametrize("interlock_open", [True, False], ids=["open", "closed"])
def test_tab_separated_channel_writes_check_the_interlock(command, queries, interlock_open):
    protocol = []
    for query, response in queries:
        add_checked_query(protocol, query, response)
    add_interlock_query(protocol, "1" if interlock_open else "0")
    if not interlock_open:
        protocol.append((command, None))

    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        if interlock_open:
            with pytest.raises(RuntimeError, match="interlock reports open"):
                instrument.ch1.write(command)
        else:
            instrument.ch1.write(command)


@pytest.mark.parametrize("separator", [";", "\r", "\n", "\r\n"])
def test_channel_write_rejects_multiple_commands_before_io(separator):
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(
        ValueError, match="single SCPI command"
    ):
        instrument.ch1.write(f"*CLS{separator}:OUTPut1 ON")


@pytest.mark.parametrize("voltage,current", [(21.0, 1.515), (210.0, 0.105), (-210.0, 0.105)])
def test_b2910bl_envelope_boundary_is_accepted(voltage, current):
    with expected_protocol(KeysightB2910BL, []) as instrument:
        instrument.ch1._validate_voltage_config(voltage, current, 0.1, "AUTO", "AUTO")


@pytest.mark.parametrize("voltage,current", [(21.0001, 0.1051), (210.0, 0.1051), (210.1, 0.01)])
def test_b2910bl_envelope_boundary_is_rejected(voltage, current):
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(ValueError):
        instrument.ch1._validate_voltage_config(voltage, current, 0.1, "AUTO", "AUTO")


def test_interlock_response_must_be_a_documented_nr1_value():
    protocol = []
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":ABORt:ALL (@1)")
    protocol.append((":SYSTem:INTerlock:TRIPped?", "2"))
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        ValueError, match="NR1 boolean"
    ):
        instrument.ch1.configure_voltage(50, 0.05)


def test_read_point_uses_one_paired_read_and_active_compliance_query():
    protocol = []
    add_read_point(
        protocol,
        "VOLT",
        "-1.25E+00,+3.5E-04,-1.2E+00",
        "1",
        source_setting=-1.2,
    )
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        reading = instrument.ch1.read_point()
    assert reading == B2910BLReading(-1.25, 3.5e-4, -1.2, True)


@pytest.mark.parametrize(
    "reply,error_type",
    [
        ("", ValueError),
        ("1,2", ValueError),
        ("1,2,3,4", ValueError),
        ("1,not-a-number,3", ValueError),
        ("1,nan,3", ValueError),
        ("+9.910000E+37,2,3", ValueError),
        ("1,+9.900000E+37,3", OverflowError),
        ("1,-9.900000E+37,3", OverflowError),
    ],
)
def test_read_point_rejects_missing_malformed_and_infinite_sentinels(reply, error_type):
    protocol = []
    add_read_point(protocol, "VOLT", reply, check_read=False)
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(error_type):
        instrument.ch1.read_point()


def test_read_point_uses_voltage_compliance_query_in_current_mode():
    protocol = []
    add_read_point(protocol, "CURR", "1,2,3", "0", source_setting=3.0)
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        reading = instrument.ch1.read_point()
    assert reading.compliance is False


@pytest.mark.parametrize(
    "points,mode,compliance,samples",
    [
        ([-1.0, 0.0, 1.0, 1.0], "VOLT", 0.01,
         [("-1,-0.1,-1", "0"), ("0,0,0", "0"), ("1,0.1,1", "0"), ("1,0.1,1", "1")]),
        ([0.2], "VOLT", 0.01, [("0.2,0.01,0.2", "0")]),
        ([0.02, 0.0, -0.02], "CURR", 10.0,
         [("1,0.02,0.02", "0"), ("0,0,0", "0"), ("-1,-0.02,-0.02", "1")]),
    ],
)
def test_host_stepped_sweeps_preserve_point_order_and_always_confirm_off(
    points, mode, compliance, samples
):
    protocol = []
    add_sweep(protocol, mode, points, compliance, samples)
    channel_sweep = "sweep_voltage" if mode == "VOLT" else "sweep_current"
    with expected_protocol(KeysightB2910BL, protocol) as instrument, patch(
        "pymeasure.instruments.keysight.keysightb2910bl.time.sleep"
    ) as sleep:
        results = getattr(instrument.ch1, channel_sweep)(points, compliance, settle=0.25)
    assert [point.requested_setpoint for point in results] == points
    assert all(isinstance(point, B2910BLSweepPoint) for point in results)
    assert [point.compliance for point in results] == [sample[1] == "1" for sample in samples]
    assert sleep.call_count == len(points)
    sleep.assert_called_with(0.25)


@pytest.mark.parametrize(
    "mode,points,compliance,sample",
    [
        ("VOLT", [0.1, 0.2], 0.01, "0.1,0.001,0.1"),
        ("CURR", [0.001, 0.002], 1.0, "1,0.001,0.001"),
    ],
)
def test_sweep_stops_when_output_is_off_before_a_point(mode, points, compliance, sample):
    protocol = []
    add_sweep_start(protocol, mode, points[0], compliance)
    add_checked_query(protocol, ":OUTPut1?", "1")
    add_read_point(protocol, mode, sample, "0", source_setting=points[0])
    add_checked_query(protocol, ":OUTPut1?", "1")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    channel_sweep = "sweep_voltage" if mode == "VOLT" else "sweep_current"
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="turned off before sweep point 2"
    ):
        getattr(instrument.ch1, channel_sweep)(points, compliance)


@pytest.mark.parametrize(
    "mode,points,compliance,sample",
    [
        ("VOLT", [0.1, 0.2], 0.01, "0.1,0.01,0.1"),
        ("CURR", [0.001, 0.002], 1.0, "1,0.001,0.001"),
    ],
)
def test_sweep_stops_when_protection_turns_output_off_after_a_read(
    mode, points, compliance, sample
):
    protocol = []
    add_sweep_start(protocol, mode, points[0], compliance)
    add_checked_query(protocol, ":OUTPut1?", "1")
    add_read_point(
        protocol,
        mode,
        sample,
        "1",
        source_setting=points[0],
    )
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    channel_sweep = "sweep_voltage" if mode == "VOLT" else "sweep_current"
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="turned off after sweep point 1"
    ):
        getattr(instrument.ch1, channel_sweep)(points, compliance)


def test_sweep_output_state_query_failure_still_requests_output_off():
    protocol = []
    add_sweep_start(protocol, "VOLT", 0.1, 0.01)
    output_state_index = len(protocol)
    protocol.append((":OUTPut1?", None))
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        adapter = instrument.adapter
        assert isinstance(adapter, ProtocolAdapter)
        original_read = adapter.read
        query_failed = False

        def fail_output_state_query_once(**kwargs):
            nonlocal query_failed
            if not query_failed and adapter._index == output_state_index + 1:
                query_failed = True
                raise TimeoutError("output-state query timeout")
            return original_read(**kwargs)

        with (
            patch.object(adapter, "read", fail_output_state_query_once),
            pytest.raises(TimeoutError, match="output-state query timeout"),
        ):
            instrument.ch1.sweep_voltage([0.1], 0.01)


@pytest.mark.parametrize(
    "points,kwargs,error_type",
    [
        ([], {}, ValueError),
        ([0.0, float("nan")], {}, ValueError),
        ([0.0, True], {}, TypeError),
        ([0.0, 211.0], {}, ValueError),
        ([0.0], {"nplc": 0.001}, ValueError),
        ([0.0], {"settle": -0.1}, ValueError),
        ([0.0], {"settle": float("inf")}, ValueError),
        ([0.0], {"voltage_range": 6.0}, ValueError),
    ],
)
def test_sweep_prevalidation_rejects_bad_input_without_writing(points, kwargs, error_type):
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(error_type):
        instrument.ch1.sweep_voltage(points, 0.01, **kwargs)


def test_sweep_bounds_consumption_of_an_infinite_iterable_before_writing():
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(
        ValueError, match="at most 100000"
    ):
        instrument.ch1.sweep_voltage(itertools.repeat(0.0), 0.01)


def test_sweep_prevalidates_every_point_envelope_before_writing():
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(
        ValueError, match="envelope"
    ):
        instrument.ch1.sweep_voltage([0.0, 22.0], 0.2)


def test_high_voltage_sweep_checks_interlock_before_source_configuration_and_cleans_up():
    protocol = []
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":ABORt:ALL (@1)")
    add_interlock_query(protocol, "1")
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        instrument.ch1.sweep_voltage([50.0], 0.05)


def test_later_high_voltage_sweep_point_checks_interlock_before_output_enable():
    protocol = []
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    add_write(protocol, ":ABORt:ALL (@1)")
    add_interlock_query(protocol, "1")
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="interlock reports open"
    ):
        instrument.ch1.sweep_voltage([0.1, 50.0], 0.05)


def test_sweep_does_not_continue_after_read_failure_and_preserves_shutdown_failure():
    protocol = []
    add_config(protocol, "VOLT", 0.1, 0.01)
    add_checked_query(protocol, ":SOURce1:FUNCtion:MODE?", "VOLT")
    add_checked_query(protocol, ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "0.1")
    add_write(protocol, ":OUTPut1 1")
    add_checked_query(protocol, ":OUTPut1?", "1")
    add_read_point(protocol, "VOLT", "malformed", check_read=False, source_setting=0.1)
    protocol.extend(
        [
            (":OUTPut1 0", None),
            ("SYST:ERR?", '-100,"Command error"'),
            ("SYST:ERR?", NO_ERROR),
            (":OUTPut1?", "0"),
            ("SYST:ERR?", NO_ERROR),
        ]
    )
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        SweepShutdownError
    ) as error:
        instrument.ch1.sweep_voltage([0.1, 0.2], 0.01)
    assert isinstance(error.value.scan_error, ValueError)
    assert "output-off request reported an error" in str(error.value.shutdown_error)


def test_sweep_transport_timeout_still_requests_and_verifies_output_off():
    protocol = []
    add_config(protocol, "VOLT", 0.1, 0.01)
    add_checked_query(protocol, ":SOURce1:FUNCtion:MODE?", "VOLT")
    add_checked_query(protocol, ":SOURce1:VOLTage:LEVel:IMMediate:AMPLitude?", "0.1")
    add_write(protocol, ":OUTPut1 1")
    add_checked_query(protocol, ":OUTPut1?", "1")
    add_prepare_read_point(protocol, "VOLT", source_setting=0.1)
    read_pair_index = len(protocol)
    protocol.append((":READ? (@1)", None))
    add_write(protocol, ":OUTPut1 0")
    add_checked_query(protocol, ":OUTPut1?", "0")
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        adapter = instrument.adapter
        assert isinstance(adapter, ProtocolAdapter)
        original_read = adapter.read
        timeout_used = False

        def fail_read_once(**kwargs):
            nonlocal timeout_used
            if not timeout_used and adapter._index == read_pair_index + 1:
                timeout_used = True
                raise TimeoutError("read timeout")
            return original_read(**kwargs)

        with (
            patch.object(adapter, "read", fail_read_once),
            pytest.raises(TimeoutError, match="read timeout"),
        ):
            instrument.ch1.sweep_voltage([0.1], 0.01)


@pytest.mark.parametrize(
    "reply",
    ["", "1,No error", "x,\"bad\"", "0,\"No error\" trailing"],
)
def test_error_queue_response_is_strictly_parsed(reply):
    with expected_protocol(KeysightB2910BL, [("SYST:ERR?", reply)]) as instrument, pytest.raises(
        ValueError
    ):
        instrument.check_errors()


def test_scpi_error_queue_is_actionable_on_a_property_set():
    protocol = [
        (":OUTPut1 0", None),
        ("SYST:ERR?", '-222,"Data out of range"'),
        ("SYST:ERR?", NO_ERROR),
    ]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(
        RuntimeError, match="-222: Data out of range"
    ):
        instrument.ch1.output_enabled = False


@pytest.mark.parametrize("attribute", ["voltage", "current"])
def test_ascii_setup_error_prevents_spot_measurement(attribute):
    protocol = [(":FORMat:DATA ASCii", None), ("SYST:ERR?", '-100,"Error"'),
                ("SYST:ERR?", NO_ERROR)]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(RuntimeError):
        getattr(instrument.ch1, attribute)


@pytest.mark.parametrize("action", ["ACQuire", "TRANsient"])
def test_delay_reset_error_stops_before_read(action):
    protocol = []
    add_prepare_read_point(protocol, "VOLT")
    stop = protocol.index((f":TRIGger1:{action}:DELay 0", None))
    protocol[stop + 1:] = [("SYST:ERR?", '-100,"Error"'), ("SYST:ERR?", NO_ERROR)]
    with expected_protocol(KeysightB2910BL, protocol) as instrument, pytest.raises(RuntimeError):
        instrument.ch1.read_point()


@pytest.mark.parametrize("suffix,sign", [("POS", 1), ("NEG", -1), ("POSitive", 1),
                                         ("LEVel:NEGative", -1)])
@pytest.mark.parametrize("level,tripped", [(42, None), (42.01, "1"), (100, "0")])
def test_polarity_specific_voltage_limits(suffix, sign, level, tripped):
    command = f":SENS1:VOLT:DC:PROT:{suffix}\t{sign * level}"
    protocol = []
    if tripped is not None:
        add_interlock_query(protocol, tripped)
    if tripped != "1":
        protocol.append((command, None))
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        if tripped == "1":
            with pytest.raises(RuntimeError, match="interlock"):
                instrument.ch1.write(command)
        else:
            instrument.ch1.write(command)


@pytest.mark.parametrize("function", ["VOLT:DC", "CURR", "CURRent:DC", "RES", "RESistance"])
@pytest.mark.parametrize("frequency,value,valid", [
    ("50", "0.0004", True), ("50", "100", True), ("50", "101", False),
    ("60", "0.0004", False), ("60", "0.00048", True), ("60", "120", True),
    ("60", "DEFault", True),
])
def test_fixed_nplc_all_sense_functions(function, frequency, value, valid):
    header = f":SENS1:{function}:NPLC"
    protocol = []
    if value == "DEFault":
        add_checked_query(protocol, f"{header}? DEFault", "0.1")
    add_checked_query(protocol, ":SYSTem:LFRequency?", frequency)
    if valid:
        add_write(protocol, ":SENSe1:VOLTage:DC:APERture:AUTO 0")
        add_write(protocol, ":SENSe1:VOLTage:DC:NPLCycles:AUTO 0")
        protocol.append((f"{header} {value}", None))
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        if valid:
            instrument.ch1.write(f"{header} {value}")
        else:
            with pytest.raises(ValueError, match="outside the native range"):
                instrument.ch1.write(f"{header} {value}")


@pytest.mark.parametrize("header,symbol,reply", [
    (":SOUR:VOLT", "DEF", "0"), (":VOLT:TRIG", "MINimum", "-100"),
    (":SENS:VOLT:PROT:POS", "MAX", "100"),
])
def test_symbolic_voltage_checked_before_forwarding(header, symbol, reply):
    protocol = []
    add_checked_query(protocol, f"{header}? {symbol}", reply)
    if reply == "0":
        protocol.append((f"{header} {symbol}", None))
    else:
        add_interlock_query(protocol, "1")
    with expected_protocol(KeysightB2910BL, protocol) as instrument:
        if reply == "0":
            instrument.ch1.write(f"{header} {symbol}")
        else:
            with pytest.raises(RuntimeError, match="interlock"):
                instrument.ch1.write(f"{header} {symbol}")


def test_invalid_symbolic_response_prevents_write():
    with (
        expected_protocol(KeysightB2910BL, [(":VOLT? MAX", "nan")]) as instrument,
        pytest.raises(ValueError, match="Non-finite"),
    ):
        instrument.ch1.write(":VOLT MAX")


def test_symbolic_range_has_no_native_parameterized_query():
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(ValueError):
        instrument.ch1.write(":VOLT:RANG MAX")


@pytest.mark.parametrize("command", [":SENS:RES:NPLC:AUTO 1", ":SENS:CURR:NPLC?"])
def test_fixed_nplc_guard_does_not_match_auto_or_query(command):
    with expected_protocol(KeysightB2910BL, [(command, None)]) as instrument:
        instrument.ch1.write(command)


def test_invalid_source_mode_not_forwarded():
    with expected_protocol(KeysightB2910BL, []) as instrument, pytest.raises(ValueError):
        instrument.ch1.write(":FUNC:MODE UNKNOWN")


@pytest.mark.parametrize("command", [":SENS:VOLT:PROT:NEG -100", ":VOLT:TRIG 100"])
def test_malformed_interlock_response_blocks_target_command(command):
    with (
        expected_protocol(KeysightB2910BL, [(":SYSTem:INTerlock:TRIPped?", "bad")]) as instrument,
        pytest.raises(ValueError),
    ):
        instrument.ch1.write(command)
