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

from unittest.mock import patch

import pytest
from pyvisa.constants import InterfaceType

from pymeasure.instruments.thorlabs import ThorlabsMC2000, ThorlabsMC2000B
from pymeasure.test import expected_protocol

# The format of the replies is the one of an MC2000 with firmware 3.08.
# The replies of the MC2000B are not recorded from a device.
MC2000_ID = "THORLABS MC2000 Optical Chopper vers 3.08"
MC2000B_ID = "THORLABS MC2000B 1.0"
MC2000_BLADE_INDEX = 2  # MC1F10
MC2000B_BLADE_INDEX = 6  # MC1F10HP


def get(command, value):
    return f"{command}?", f" {command}?\r{value}\r"


def put(command, value):
    return f"{command}={value}", f" {command}={value}\r"


def init(cls, blade=None):
    if cls is ThorlabsMC2000:
        identification, default = MC2000_ID + "\x01", MC2000_BLADE_INDEX
    else:
        identification, default = MC2000B_ID, MC2000B_BLADE_INDEX
    return [get("id", identification), get("blade", default if blade is None else blade)]


@pytest.fixture(params=(ThorlabsMC2000, ThorlabsMC2000B))
def cls(request):
    return request.param


def test_init(cls):
    with expected_protocol(cls, init(cls)):
        pass


@pytest.mark.parametrize("interface", ("asrl", "tcpip"))
@pytest.mark.parametrize(
    "kwargs, expected",
    (
        ({}, {"write_termination": "\r", "read_termination": ">"}),
        ({"timeout": 100}, {"timeout": 100}),
        ({"write_termination": "c"}, {"write_termination": "c", "read_termination": ">"}),
    ),
)
def test_connection_settings(cls, interface, kwargs, expected):
    replies = [reply for _, reply in init(cls)]
    # copy, because the constructor adds its defaults to the dictionaries
    kwargs = {k: dict(v) if isinstance(v, dict) else v for k, v in kwargs.items()}
    with patch("pyvisa.ResourceManager") as manager:
        manager.return_value.resource_info.return_value.interface_type = getattr(
            InterfaceType, interface
        )
        connect = manager.return_value.open_resource
        # the prompt is the read termination, so it is not part of the reply
        connect.return_value.read.side_effect = [reply.rstrip(">") for reply in replies]
        cls("resource", **kwargs)
    settings = connect.call_args.kwargs
    assert expected.items() <= settings.items()
    assert settings.get("baud_rate") == (115200 if interface == "asrl" else None)


@pytest.mark.parametrize("interface, read_termination", (("asrl", "a"), ("tcpip", "b")))
def test_termination_per_interface(cls, interface, read_termination):
    replies = [reply for _, reply in init(cls)]
    with patch("pyvisa.ResourceManager") as manager:
        manager.return_value.resource_info.return_value.interface_type = getattr(
            InterfaceType, interface
        )
        connect = manager.return_value.open_resource
        connect.return_value.read.side_effect = [reply.rstrip(">") for reply in replies]
        cls("resource", asrl={"read_termination": "a"}, tcpip={"read_termination": "b"})
    assert connect.call_args.kwargs["read_termination"] == read_termination


def test_shutdown_stops_wheel(cls):
    with expected_protocol(cls, [*init(cls), put("enable", 0)]) as inst:
        inst.shutdown()
        assert inst.isShutdown


def test_unknown_blade_raises(cls):
    with (
        pytest.raises(ValueError, match="Unknown blade index"),
        expected_protocol(cls, init(cls, 99)),
    ):
        pass


@pytest.mark.parametrize(
    "cls, expected", [(ThorlabsMC2000, MC2000_ID), (ThorlabsMC2000B, MC2000B_ID)]
)
def test_id(cls, expected):
    with expected_protocol(cls, [*init(cls), init(cls)[0]]) as inst:
        assert inst.id == expected


@pytest.mark.parametrize(
    "cls, other", [(ThorlabsMC2000, ThorlabsMC2000B), (ThorlabsMC2000B, ThorlabsMC2000)]
)
def test_wrong_model_raises(cls, other):
    with (
        pytest.raises(ValueError, match="does not support"),
        expected_protocol(cls, init(other)[:1]),
    ):
        pass


@pytest.mark.parametrize(
    "reply", ("100\r", "freq?\r100\r", " freq?\r\n100\r\n", "\nfreq?\r\r\n100\r\n\r\n")
)
def test_reply_formats(reply):
    with expected_protocol(ThorlabsMC2000, [*init(ThorlabsMC2000), ("freq?", reply)]) as inst:
        assert inst.frequency_setpoint == 100


@pytest.mark.parametrize(
    "name, command, value, raw",
    (
        ("enabled", "enable", True, 1),
        ("frequency_setpoint", "freq", 250, 250),
        ("phase", "phase", 90, 90),
        ("harmonic_multiplier", "nharmonic", 3, 3),
        ("harmonic_divider", "dharmonic", 2, 2),
        ("display_intensity", "intensity", 5, 5),
    ),
)
def test_common_controls(cls, name, command, value, raw):
    with expected_protocol(cls, [*init(cls), put(command, raw), get(command, raw)]) as inst:
        setattr(inst, name, value)
        assert getattr(inst, name) == value


def test_external_frequency(cls):
    with expected_protocol(cls, [*init(cls), get("input", 120)]) as inst:
        assert inst.external_frequency == 120


def test_refused_command_raises(cls):
    with (
        expected_protocol(
            cls, [*init(cls), ("freq=250", "freq=250\rCommand error CMD_NOT_DEFINED\n\r")]
        ) as inst,
        pytest.raises(ValueError, match="CMD_NOT_DEFINED"),
    ):
        inst.frequency_setpoint = 250


@pytest.mark.parametrize("cls, index", [(ThorlabsMC2000, 4), (ThorlabsMC2000B, 3)])
def test_blade_adjusts_frequency_range(cls, index):
    with expected_protocol(
        cls, [*init(cls), put("blade", index), get("blade", index), put("freq", 3000)]
    ) as inst:
        inst.blade = "MC1F30"
        inst.frequency_setpoint = 3000
        with pytest.raises(ValueError):
            inst.frequency_setpoint = 59


def test_mc1f10hp_frequency_range():
    with expected_protocol(
        ThorlabsMC2000B, [*init(ThorlabsMC2000B), put("freq", 1000)]
    ) as inst:
        inst.frequency_setpoint = 1000
        with pytest.raises(ValueError):
            inst.frequency_setpoint = 1001


def test_blade_not_changed_raises(cls):
    index = cls.BLADES["MC1F30"].index
    with (
        expected_protocol(cls, [*init(cls), put("blade", index), init(cls)[1]]) as inst,
        pytest.raises(ValueError, match="still"),
    ):
        inst.blade = "MC1F30"


@pytest.mark.parametrize("cls, count", [(ThorlabsMC2000, 8), (ThorlabsMC2000B, 15)])
def test_blade_indices(cls, count):
    assert [blade.index for blade in cls.BLADES.values()] == list(range(count))


@pytest.mark.parametrize(
    "cls, blade, name, raw",
    (
        (ThorlabsMC2000, 2, "external", 1),
        (ThorlabsMC2000B, 1, "external", 1),
        (ThorlabsMC2000B, 6, "external outer", 2),
    ),
)
def test_reference_input(cls, blade, name, raw):
    with expected_protocol(cls, [*init(cls, blade), put("ref", raw), get("ref", raw)]) as inst:
        inst.reference_input = name
        assert inst.reference_input == name


@pytest.mark.parametrize(
    "cls, blade, name, raw",
    (
        (ThorlabsMC2000, 2, "actual", 1),
        (ThorlabsMC2000B, 6, "inner", 2),
        (ThorlabsMC2000B, 10, "difference", 4),
    ),
)
def test_reference_output(cls, blade, name, raw):
    with expected_protocol(
        cls, [*init(cls, blade), put("output", raw), get("output", raw)]
    ) as inst:
        inst.reference_output = name
        assert inst.reference_output == name


def test_mc2000b_output_frequency():
    with expected_protocol(
        ThorlabsMC2000B, [*init(ThorlabsMC2000B), get("refoutfreq", 199)]
    ) as inst:
        assert inst.output_frequency == 199


def test_mc2000b_on_cycle():
    with expected_protocol(
        ThorlabsMC2000B, [*init(ThorlabsMC2000B, 9), put("oncycle", 25), get("oncycle", 25)]
    ) as inst:
        inst.on_cycle = 25
        assert inst.on_cycle == 25
