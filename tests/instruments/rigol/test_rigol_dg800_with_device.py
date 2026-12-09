#
# This file is part of the PyMeasure package.
#
# Copyright (c) 2013-2025 PyMeasure Developers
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

from pymeasure.instruments.rigol import DG800


@pytest.fixture(scope="module")
def rigoldg800(connected_device_address):
    instr = DG800(connected_device_address)
    return instr


def test_idn_responds(rigoldg800: DG800):
    response = rigoldg800.id
    assert isinstance(response, str)
    assert response
    print(f"Response: {response}")


def test_output_enabled(rigoldg800: DG800):
    response = rigoldg800.id
    assert isinstance(response, str)
    assert response
    print(f"Output enabled: {response}")


def test_50ohms(rigoldg800: DG800):
    rigoldg800.channel_2.load = 50
    assert rigoldg800.channel_2.load == pytest.approx(50)


def test_highZ(rigoldg800: DG800):
    rigoldg800.channel_1.load = "INF"
    assert rigoldg800.channel_1.load == pytest.approx(9.9e37)


def test_frequency(rigoldg800: DG800):
    rigoldg800.channel_1.frequency = 678.3
    assert rigoldg800.channel_1.frequency == pytest.approx(678.3)


def test_function(rigoldg800: DG800):
    rigoldg800.channel_1.function = "STAIRUP"
    assert rigoldg800.channel_1.function == "STAIRUP"


def test_wait_for_opc(rigoldg800: DG800):
    rigoldg800.wait_for_opc(5)
