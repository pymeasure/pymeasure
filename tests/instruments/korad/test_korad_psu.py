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

from pymeasure.instruments.korad import (
    KA3003P,
    KA3005P,
    KA6003P,
    KA6005P,
    KD3005P,
    KD6005P,
    KoradPSU,
    KoradStatus,
)
from pymeasure.test import expected_protocol


def test_id():
    with expected_protocol(
        KA3005P, [("*IDN?", "KORAD KA3005P V6.1 SN:01680208")], write_delay=0
    ) as inst:
        assert inst.id == "KORAD KA3005P V6.1 SN:01680208"


@pytest.mark.parametrize("cls, name", [
    (KA6003P, "Korad KA6003P power supply"),
    (KoradPSU, "Korad power supply"),
])
def test_name(cls, name):
    with expected_protocol(cls, [], write_delay=0) as inst:
        assert inst.name == name


def test_voltage_setpoint():
    with expected_protocol(
        KA3005P, [("VSET1:12.35", None), ("VSET1?", "12.35")], write_delay=0
    ) as inst:
        inst.voltage_setpoint = 12.345
        assert inst.voltage_setpoint == 12.35


def test_current_limit():
    with expected_protocol(
        KA3005P, [("ISET1:0.250", None), ("ISET1?", "0.250")], write_delay=0
    ) as inst:
        inst.current_limit = 0.25
        assert inst.current_limit == 0.25


@pytest.mark.parametrize(
    "cls, max_voltage, max_current",
    [
        (KA3003P, 30, 3),
        (KA3005P, 30, 5),
        (KD3005P, 30, 5),
        (KA6003P, 60, 3),
        (KA6005P, 60, 5),
        (KD6005P, 60, 5),
    ],
)
def test_model_ranges(cls, max_voltage, max_current):
    with expected_protocol(
        cls,
        [(f"VSET1:{max_voltage:.2f}", None), (f"ISET1:{max_current:.3f}", None)],
        write_delay=0,
    ) as inst:
        inst.voltage_setpoint = max_voltage
        inst.current_limit = max_current
        with pytest.raises(ValueError):
            inst.voltage_setpoint = max_voltage + 0.01
        with pytest.raises(ValueError):
            inst.current_limit = max_current + 0.001
        with pytest.raises(ValueError):
            inst.current_limit = -0.1


def test_voltage():
    with expected_protocol(KA3005P, [("VOUT1?", "05.01")], write_delay=0) as inst:
        assert inst.voltage == 5.01


def test_current():
    with expected_protocol(KA3005P, [("IOUT1?", "0.123")], write_delay=0) as inst:
        assert inst.current == 0.123


def test_short_reply_raises():
    with (
        expected_protocol(KA3005P, [("VOUT1?", "05.0")], write_delay=0) as inst,
        pytest.raises(ConnectionError),
    ):
        _ = inst.voltage


def test_missing_status_byte_raises():
    with (
        expected_protocol(KA3005P, [("STATUS?", b"")], write_delay=0) as inst,
        pytest.raises(ConnectionError),
    ):
        _ = inst.status


def test_status():
    with expected_protocol(KA3005P, [("STATUS?", b"\x51")], write_delay=0) as inst:
        status = inst.status
        assert isinstance(status, KoradStatus)
        assert status == KoradStatus.OUTPUT | KoradStatus.BEEP | KoradStatus.CONSTANT_VOLTAGE
        assert KoradStatus.OVER_CURRENT_PROTECTION not in status


def test_status_keeps_unnamed_bits():
    with expected_protocol(KA3005P, [("STATUS?", b"\x12")], write_delay=0) as inst:
        status = inst.status
        assert status == 0x12
        assert KoradStatus.BEEP in status


@pytest.mark.parametrize("reply, enabled", [(b"\x51", True), (b"\x12", False)])
def test_output_enabled_get(reply, enabled):
    with expected_protocol(KA3005P, [("STATUS?", reply)], write_delay=0) as inst:
        assert inst.output_enabled is enabled


@pytest.mark.parametrize("enabled, command", [(True, "OUT1"), (False, "OUT0")])
def test_output_enabled_set(enabled, command):
    with expected_protocol(KA3005P, [(command, None)], write_delay=0) as inst:
        inst.output_enabled = enabled


@pytest.mark.parametrize("reply, cv", [(b"\x51", True), (b"\x50", False)])
def test_is_constant_voltage(reply, cv):
    with expected_protocol(KA3005P, [("STATUS?", reply)], write_delay=0) as inst:
        assert inst.is_constant_voltage is cv


@pytest.mark.parametrize(
    "prop, cmd",
    [
        ("over_current_protection_enabled", "OCP"),
        ("over_voltage_protection_enabled", "OVP"),
        ("beep_enabled", "BEEP"),
    ],
)
@pytest.mark.parametrize("enabled", [True, False])
def test_switches_set(prop, cmd, enabled):
    with expected_protocol(KA3005P, [(f"{cmd}{int(enabled)}", None)], write_delay=0) as inst:
        setattr(inst, prop, enabled)


@pytest.mark.parametrize(
    "prop, bit",
    [
        ("over_current_protection_enabled", KoradStatus.OVER_CURRENT_PROTECTION),
        ("over_voltage_protection_enabled", KoradStatus.OVER_VOLTAGE_PROTECTION),
        ("beep_enabled", KoradStatus.BEEP),
    ],
)
@pytest.mark.parametrize("enabled", [True, False])
def test_switches_get(prop, bit, enabled):
    reply = bytes([0x41 | (bit if enabled else 0)])
    with expected_protocol(KA3005P, [("STATUS?", reply)], write_delay=0) as inst:
        assert getattr(inst, prop) is enabled


def test_save_recall_setup():
    with expected_protocol(KA3005P, [("SAV3", None), ("RCL3", None)], write_delay=0) as inst:
        inst.save_setup(3)
        inst.recall_setup(3)


def test_recall_setup_invalid():
    with expected_protocol(KA3005P, [], write_delay=0) as inst, pytest.raises(ValueError):
        inst.recall_setup(6)


def test_shutdown():
    with expected_protocol(KA3005P, [("OUT0", None)], write_delay=0) as inst:
        inst.shutdown()
