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

"""Opt-in hardware test: resets settings on the explicitly selected DSP7265."""

import pytest

from pymeasure.instruments.signalrecovery import DSP7265


def test_reset_restores_phase_and_preserves_communications(connected_device_address):
    instrument = DSP7265(connected_device_address)
    assert instrument.id == 7265
    # REFP. is the phase command in single-reference mode only.
    instrument.write("REFMODE 0")
    instrument.reference_phase = 45
    assert instrument.reference_phase == pytest.approx(45, abs=0.01)
    instrument.reset()
    # The ADF 1 defaults in the manual's Appendix E specify phase = 0 degrees.
    assert instrument.reference_phase == pytest.approx(0, abs=0.01)
    assert instrument.id == 7265
