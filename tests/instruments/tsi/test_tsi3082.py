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

from pymeasure.instruments.tsi import TSI3082
from pymeasure.instruments.tsi.tsi3082 import ClassifierErrors, DetectorErrors, ScanParameters
from pymeasure.test import expected_protocol


@pytest.mark.parametrize("name, command, reply, value", (
    ("control_mode", "CONTROL", "OPEN", "OPEN"),
    ("polarity_positive_enabled", "HVPOL", "0", False),
    ("polarity_positive_enabled", "HVPOL", "1", True),
    ("detector_high_flow", "DETINFLOW", "1", True),
    ("gpio_output_0", "GPIODIGOUT0", "0", False),
    ("gpio_output_1", "GPIODIGOUT1", "1", True),
))
def test_mapped_controls(name, command, reply, value):
    with expected_protocol(
        TSI3082,
        [(f"WS{command} {reply}", "PARAMETER SENT"),
         (f"RS{command}", f"{reply}")],
    ) as inst:
        setattr(inst, name, value)
        assert getattr(inst, name) == value


@pytest.mark.parametrize("name, command, value", (
    ("sheath_flow_setpoint", "SHFLOW", 3),
    ("voltage_setpoint", "HV", 500),
    ("particle_diameter", "PARTICLEDIAM", 100),
    ("tube_length", "TUBELENGTH", 25),
))
def test_numeric_controls(name, command, value):
    with expected_protocol(
        TSI3082,
        [(f"WS{command} {value}", f"{value}.0"),
         (f"RS{command}", f"{value}.0")],
    ) as inst:
        setattr(inst, name, value)
        assert getattr(inst, name) == value


def test_scan_parameters():
    parameters = ScanParameters(20, 500, 10000, 500, 1000, 13.1, 9456, -1)
    message = "20,500,10000,500,1000,13.1,9456,-1"
    with expected_protocol(
        TSI3082,
        [(f"WSSCANPARAM {message}", "PARAMETER SENT"),
         ("RSSCANPARAM", f"{message}")],
    ) as inst:
        inst.scan_parameters = parameters
        assert inst.scan_parameters == parameters


def test_scan_parameters_out_of_range():
    with expected_protocol(TSI3082, []) as inst, pytest.raises(ValueError):
        inst.scan_parameters = (20, 500, 10000, 500, 1000, 13.1, 20000, -1)


def test_timeout_is_configurable():
    with expected_protocol(TSI3082, [], timeout=10000) as inst:
        assert inst.adapter is not None


def test_error_reply_on_write():
    with (
        expected_protocol(TSI3082, [("WSSHFLOW 3", "ERROR")]) as inst,
        pytest.raises(ValueError),
    ):
        inst.sheath_flow_setpoint = 3


def test_error_reply_on_read():
    with expected_protocol(TSI3082, [("RMHV", "ERROR")]) as inst, pytest.raises(ValueError):
        _ = inst.voltage


@pytest.mark.parametrize("method, command", (
    ("start_scan", "DOSCAN"),
    ("abort_scan", "DOABORTSCAN"),
))
def test_actions(method, command):
    with expected_protocol(TSI3082, [(command, "OK")]) as inst:
        assert getattr(inst, method)() == "OK"


def test_action_error():
    with expected_protocol(TSI3082, [("DOSCAN", "ERROR")]) as inst, pytest.raises(ValueError):
        inst.start_scan()


def test_id():
    with expected_protocol(
        TSI3082,
        [("RDMN", "3082"), ("RDSN", "30821311001"), ("RDBS", "1.4")],
    ) as inst:
        assert inst.id == "TSI 3082, s/n 30821311001, fw 1.4"


def test_error_flags():
    with expected_protocol(
        TSI3082,
        [("RMERRORS", "16"), ("RMDETERRORS", "512")],
    ) as inst:
        assert inst.errors == ClassifierErrors.NO_DMA
        assert inst.detector_errors == DetectorErrors.LIQUID_LEVEL


def test_error_messages():
    with expected_protocol(
        TSI3082,
        [("RMERRORS", "16"), ("RMDETERRORS", "512")],
    ) as inst:
        assert inst.error_messages == ["No DMA detected", "Detector: Liquid level"]
