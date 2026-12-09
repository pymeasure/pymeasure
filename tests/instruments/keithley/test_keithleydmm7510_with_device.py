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

from pymeasure.instruments.keithley import KeithleyDMM7510


@pytest.fixture(scope="module")
def dmm7510(connected_device_address):
    instrument = KeithleyDMM7510(connected_device_address)
    try:
        identity = instrument.id
        fields = [field.strip().upper() for field in identity.split(",")]
        assert fields[1:2] == ["MODEL DMM7510"], f"Unexpected device identity: {identity!r}"
        yield instrument
    finally:
        instrument.adapter.close()


def test_terminal_selection(dmm7510):
    assert dmm7510.terminal_selection in {"FRONT", "REAR"}


def test_reading_buffer_capacity(dmm7510):
    assert dmm7510.reading_buffer_capacity > 0


def test_reading_buffer_count(dmm7510):
    assert dmm7510.reading_buffer_count >= 0
