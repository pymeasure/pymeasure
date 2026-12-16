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
from pytest import raises

from pymeasure.instruments.signalrecovery.dsp7265 import DSP7265
from pymeasure.test import expected_protocol


@pytest.mark.parametrize("frequency", [
    .001,
    2.51e4,
    100,
])
def test_valid_frequency(frequency):
    with expected_protocol(
            DSP7265,
            [(b"OF. %g" % frequency, None)],
    ) as instr:
        instr.frequency = frequency


@pytest.mark.parametrize("frequency", [
    0,
    1e14,
])
def test_invalid_frequency(frequency):
    with raises(ValueError), expected_protocol(
            DSP7265,
            [(b"OF. %g" % frequency, None)],
    ) as instr:
        instr.frequency = frequency


def test_reset():
    with expected_protocol(DSP7265, [("ADF 1", None)]) as instrument:
        instrument.reset()
