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

from pymeasure.instruments.srs.sr860 import SR860
from pymeasure.test import expected_protocol


@pytest.mark.parametrize("value", (0, 1))
def test_timebase_getter(value):
    with expected_protocol(SR860, [("TBMODE?", f"{value}")]) as inst:
        assert inst.timebase == value


@pytest.mark.parametrize("value", (0, 1))
def test_timebase_setter(value):
    with expected_protocol(SR860, [(f"TBMODE {value}", None)]) as inst:
        inst.timebase = value


def test_front_panel_getter():
    with expected_protocol(SR860, [("DBLK?", "1")]) as inst:
        assert inst.front_panel == "1"


def test_front_panel_setter():
    with expected_protocol(SR860, [("DBLK 1", None)]) as inst:
        inst.front_panel = "1"


@pytest.mark.parametrize(("value", "command"), (
    (1e-9, "AUXV 0, 1e-09"),
    (1e-7, "AUXV 0, 1e-07"),
    (-1e-7, "AUXV 0, -1e-07"),
    (10.0, "AUXV 0, 10"),
))
def test_aux_out_small_values(value, command):
    """Verify that aux outputs transmit sub-microvolt values without truncation.

    Using %f would silently round values smaller than 1e-6 to zero.
    """
    with expected_protocol(
        SR860,
        [(command, None)],
    ) as inst:
        inst.aux_out_1 = value


@pytest.mark.parametrize("value", (0, 16))
def test_horizontal_time_div_getter(value):
    with expected_protocol(SR860, [("GSPD?", f"{value}")]) as inst:
        assert inst.horizontal_time_div == value


@pytest.mark.parametrize("value", (0, 15, 16))
def test_horizontal_time_div_setter(value):
    with expected_protocol(SR860, [(f"GSPD {value}", None)]) as inst:
        inst.horizontal_time_div = value


def test_horizontal_time_div_setter_rejects_17():
    with expected_protocol(SR860, []) as inst, pytest.raises(ValueError):
        inst.horizontal_time_div = 17


@pytest.mark.parametrize("value", (1, 99))
def test_harmonic_setter(value):
    with expected_protocol(SR860, [(f"Harm {value}", None)]) as inst:
        inst.harmonic = value


@pytest.mark.parametrize("value", (0, 100))
def test_harmonic_setter_rejects_out_of_range(value):
    with expected_protocol(SR860, []) as inst, pytest.raises(ValueError):
        inst.harmonic = value


@pytest.mark.parametrize("value", (1, 99))
def test_harmonicdual_setter(value):
    with expected_protocol(SR860, [(f"HARMDUAL {value}", None)]) as inst:
        inst.harmonicdual = value


@pytest.mark.parametrize("value", (0, 100))
def test_harmonicdual_setter_rejects_out_of_range(value):
    with expected_protocol(SR860, []) as inst, pytest.raises(ValueError):
        inst.harmonicdual = value
