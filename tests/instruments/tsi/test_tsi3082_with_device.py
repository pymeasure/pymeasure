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

# Call with: pytest test_tsi3082_with_device.py --device-address "TCPIP::<ip>::3602::SOCKET"

import pytest

from pymeasure.instruments.tsi import TSI3082
from pymeasure.instruments.tsi.tsi3082 import ScanParameters


@pytest.fixture(scope="module")
def tsi3082(connected_device_address):
    instr = TSI3082(connected_device_address)
    yield instr
    instr.adapter.close()


def test_id(tsi3082):
    assert tsi3082.id.startswith("TSI 3082")


@pytest.mark.parametrize("name", (
    "sheath_flow",
    "voltage",
    "sheath_temperature",
    "sheath_pressure",
    "sheath_humidity",
    "case_temperature",
    "impactor_pressure_drop",
))
def test_measurements(tsi3082, name):
    assert isinstance(getattr(tsi3082, name), float)


def test_scan_parameters(tsi3082):
    assert isinstance(tsi3082.scan_parameters, ScanParameters)


def test_error_messages(tsi3082):
    assert isinstance(tsi3082.error_messages, list)


def test_tube_length(tsi3082):
    original = tsi3082.tube_length
    tsi3082.tube_length = original
    assert tsi3082.tube_length == original
