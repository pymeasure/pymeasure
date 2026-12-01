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

from pymeasure.instruments.parker import ParkerGV6
from pymeasure.test import expected_protocol


def test_init():
    with expected_protocol(
            ParkerGV6,
            [(b"ECHO0", None),
             (b"LH0", None),
             (b"MA1", None),
             (b"MC0", None),
             (b"AA1.0", None),
             (b"A1.0", None),
             (b"V3.0", None),
             ]):
        pass  # Verify the expected communication.


def test_reset_reapplies_defaults_before_enabling(monkeypatch):
    waits = []
    monkeypatch.setattr("pymeasure.instruments.parker.parkerGV6.sleep", waits.append)
    defaults = [
        (b"ECHO0", None),
        (b"LH0", None),
        (b"MA1", None),
        (b"MC0", None),
        (b"AA1.0", None),
        (b"A1.0", None),
        (b"V3.0", None),
    ]
    with expected_protocol(
        ParkerGV6, defaults + [(b"RESET", None)] + defaults + [(b"DRIVE1", None)]
    ) as instrument:
        instrument.reset()
    assert waits == [5]
