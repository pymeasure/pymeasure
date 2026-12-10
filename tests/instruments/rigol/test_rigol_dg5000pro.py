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

from pymeasure.instruments.rigol import DG5000Pro
from pymeasure.test import expected_protocol


def test_init():
    with expected_protocol(
            DG5000Pro,
            [],
    ):
        pass  # Verify the expected communication.


def test_channel_1_amplitude_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT 1.000000', None)],
    ) as inst:
        inst.channel_1.amplitude = 1


def test_channel_1_amplitude_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT?', b'+1.000000200000000E+00\n')],
    ) as inst:
        assert inst.channel_1.amplitude == 1.0000002


def test_channel_1_frequency_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:FREQ 1000.000000', None)],
    ) as inst:
        inst.channel_1.frequency = 1000


def test_channel_1_frequency_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:FREQ?', b'+1.000000000000000E+03\n')],
    ) as inst:
        assert inst.channel_1.frequency == 1000.0


def test_channel_1_function_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:FUNC SIN', None)],
    ) as inst:
        inst.channel_1.function = 'SIN'


def test_channel_1_function_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:FUNC?', b'SIN\n')],
    ) as inst:
        assert inst.channel_1.function == 'SIN'


def test_channel_1_load_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':OUTP1:LOAD INF', None)],
    ) as inst:
        inst.channel_1.load = 'INF'


def test_channel_1_load_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':OUTP1:LOAD?', b'9.9E+37\n')],
    ) as inst:
        assert inst.channel_1.load == 9.9e+37


def test_channel_1_offset_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT:OFFS 1.000000', None)],
    ) as inst:
        inst.channel_1.offset = 1


def test_channel_1_offset_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT:OFFS?', b'+1.000000000000000E+00\n')],
    ) as inst:
        assert inst.channel_1.offset == 1.0


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':OUTP1 1', None)],
     True),
    ([(b':OUTP1 0', None)],
     False),
))
def test_channel_1_output_enabled_setter(comm_pairs, value):
    with expected_protocol(
            DG5000Pro,
            comm_pairs,
    ) as inst:
        inst.channel_1.output_enabled = value


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':OUTP1?', b'1 \n')],
     True),
    ([(b':OUTP1?', b'0 \n')],
     False),
))
def test_channel_1_output_enabled_getter(comm_pairs, value):
    with expected_protocol(
            DG5000Pro,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.output_enabled == value


def test_channel_1_phase_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PHAS 90.000000', None)],
    ) as inst:
        inst.channel_1.phase = 90


def test_channel_1_phase_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PHAS?', b'+9.000000000000000E+01\n')],
    ) as inst:
        assert inst.channel_1.phase == 90.0


def test_channel_1_psk_phase_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:PHAS 90.000000', None)],
    ) as inst:
        inst.channel_1.psk_phase = 90


def test_channel_1_psk_phase_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:PHAS?', b'+9.000000000000000E+01\n')],
    ) as inst:
        assert inst.channel_1.psk_phase == 90.0


def test_channel_1_psk_polarity_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:POL NEG', None)],
    ) as inst:
        inst.channel_1.psk_polarity = 'NEG'


def test_channel_1_psk_polarity_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:POL?', b'NEG\n')],
    ) as inst:
        assert inst.channel_1.psk_polarity == 'NEG'


def test_channel_1_psk_port_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:PORT REAR', None)],
    ) as inst:
        inst.channel_1.psk_port = 'REAR'


def test_channel_1_psk_port_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:PORT?', b'REAR\n')],
    ) as inst:
        assert inst.channel_1.psk_port == 'REAR'


def test_channel_1_psk_source_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:SOUR INT', None)],
    ) as inst:
        inst.channel_1.psk_source = 'INT'


def test_channel_1_psk_source_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:PSK:SOUR?', b'INT\n')],
    ) as inst:
        assert inst.channel_1.psk_source == 'INT'


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':SOUR1:PSK:STAT 1', None)],
     True),
    ([(b':SOUR1:PSK:STAT 0', None)],
     False),
))
def test_channel_1_psk_state_setter(comm_pairs, value):
    with expected_protocol(
            DG5000Pro,
            comm_pairs,
    ) as inst:
        inst.channel_1.psk_state = value


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':SOUR1:PSK:STAT?', b'1\n')],
     True),
    ([(b':SOUR1:PSK:STAT?', b'0\n')],
     False),
))
def test_channel_1_psk_state_getter(comm_pairs, value):
    with expected_protocol(
            DG5000Pro,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.psk_state == value


def test_channel_1_voltage_unit_setter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT:UNIT VPP', None)],
    ) as inst:
        inst.channel_1.voltage_unit = 'VPP'


def test_channel_1_voltage_unit_getter():
    with expected_protocol(
            DG5000Pro,
            [(b':SOUR1:VOLT:UNIT?', b'VPP\n')],
    ) as inst:
        assert inst.channel_1.voltage_unit == 'VPP'


def test_channel_1_load_setter_deprecated():
    with expected_protocol(
            DG5000Pro,
            [(b':OUTP1:LOAD infinity', None)],
    ) as inst:
        inst.channel_1.load = 'infinity'
