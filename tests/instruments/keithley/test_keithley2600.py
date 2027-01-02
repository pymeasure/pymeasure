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

from pymeasure.instruments.keithley.keithley2600 import Keithley2600
from pymeasure.test import expected_protocol


@pytest.mark.parametrize("nplc, sent", [(0.001, "0.001"), (1, "1"), (5, "5"), (25, "25")])
def test_measure_nplc_setter(nplc, sent):
    with expected_protocol(
        Keithley2600,
        [(f"smua.measure.nplc={sent}", None)],
    ) as inst:
        inst.ChA.measure_nplc = nplc


@pytest.mark.parametrize(
    "reply, nplc", [("1.00000e+00", 1), ("5.00000e+00", 5), ("1.00000e-02", 0.01)]
)
def test_measure_nplc_getter(reply, nplc):
    with expected_protocol(
        Keithley2600,
        [("print(smub.measure.nplc)", reply)],
    ) as inst:
        assert inst.ChB.measure_nplc == nplc


@pytest.mark.parametrize(
    "attr, cmd",
    [
        ("source_current", "source.leveli"),
        ("compliance_current", "source.limiti"),
        ("source_current_range", "source.rangei"),
        ("current_range", "measure.rangei"),
    ],
)
@pytest.mark.parametrize(
    "value, sent",
    [(100e-9, "1e-07"), (1.5e-6, "1.5e-06"), (-123.456e-6, "-0.000123456"), (0.25, "0.25")],
)
def test_small_currents_are_not_rounded(attr, cmd, value, sent):
    with expected_protocol(
        Keithley2600,
        [(f"smua.{cmd}={sent}", None)],
    ) as inst:
        setattr(inst.ChA, attr, value)


@pytest.mark.parametrize(
    "attr, cmd",
    [
        ("source_voltage", "source.levelv"),
        ("compliance_voltage", "source.limitv"),
        ("source_voltage_range", "source.rangev"),
        ("voltage_range", "measure.rangev"),
    ],
)
@pytest.mark.parametrize("value, sent", [(2.5e-6, "2.5e-06"), (0.1, "0.1"), (-40, "-40")])
def test_small_voltages_are_not_rounded(attr, cmd, value, sent):
    with expected_protocol(
        Keithley2600,
        [(f"smua.{cmd}={sent}", None)],
    ) as inst:
        setattr(inst.ChA, attr, value)
