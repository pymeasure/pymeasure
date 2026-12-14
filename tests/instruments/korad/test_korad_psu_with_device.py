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

# Tests with a connected device. They only read values or write back the present ones,
# the output state is not changed.
# Run with: pytest tests/instruments/korad/test_korad_psu_with_device.py \
#     --device-address "ASRL/dev/ttyACM0::INSTR"

import pytest

from pymeasure.instruments.korad import KA3005P, KoradStatus


@pytest.fixture(scope="module")
def psu(connected_device_address):
    instr = KA3005P(connected_device_address)
    yield instr
    instr.adapter.close()


def test_id(psu):
    assert psu.id.startswith(("KORAD", "TENMA", "RS", "VELLEMAN"))


def test_measurements(psu):
    assert 0 <= psu.voltage <= 31
    assert 0 <= psu.current <= 5.1


def test_status(psu):
    assert isinstance(psu.status, KoradStatus)
    assert 0 <= psu.status <= 255
    assert isinstance(psu.output_enabled, bool)


def test_rewrite_setpoints(psu):
    voltage = psu.voltage_setpoint
    current = psu.current_limit
    psu.voltage_setpoint = voltage
    psu.current_limit = current
    assert psu.voltage_setpoint == pytest.approx(voltage)
    assert psu.current_limit == pytest.approx(current)
