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

from pymeasure.instruments.agilent.agilent33220A import Agilent33220A
from pymeasure.test import expected_protocol


@pytest.mark.parametrize(
    "value, sent",
    [
        (200e-9, "2e-07"),  # documented minimum
        (1.5e-6, "1.5e-06"),
        (1e-3, "0.001"),
        (2e3, "2000"),  # documented maximum
    ],
)
def test_pulse_period_setter(value, sent):
    with expected_protocol(
        Agilent33220A,
        [(f"PULS:PER {sent}", None)],
    ) as inst:
        inst.pulse_period = value


@pytest.mark.parametrize(
    "value, sent",
    [
        (20e-9, "2e-08"),  # documented minimum
        (150e-9, "1.5e-07"),
        (2.5e-6, "2.5e-06"),
        (0.5, "0.5"),
    ],
)
def test_pulse_width_setter(value, sent):
    with expected_protocol(
        Agilent33220A,
        [(f"FUNC:PULS:WIDT {sent}", None)],
    ) as inst:
        inst.pulse_width = value
