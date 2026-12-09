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

from pymeasure.instruments.rigol import DG800
from pymeasure.test import expected_protocol


def test_init():
    with expected_protocol(
            DG800,
            [],
    ):
        pass  # Verify the expected communication.


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':OUTP1 OFF', None)],
     False),
    ([(b':OUTP1 ON', None)],
     True),
))
def test_channel_1_output_enabled_setter(comm_pairs, value):
    with expected_protocol(
            DG800,
            comm_pairs,
    ) as inst:
        inst.channel_1.output_enabled = value


def test_channel_1_output_enabled_getter():
    with expected_protocol(
            DG800,
            [(b':OUTP1?', b'OFF\n')],
    ) as inst:
        assert inst.channel_1.output_enabled is False


def test_channel_1_load():
    with expected_protocol(
            DG800,
            [(b':OUTP1:LOAD 44', None),
             (b':OUTP1:LOAD?', b'44.0'),
             (b':OUTP1:LOAD?', b'9.9e+37')],
    ) as inst:
        inst.channel_1.load = 44
        assert inst.channel_1.load == 44.0
        assert inst.channel_1.load == 9.9e+37


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':OUTP1:LOAD?', b'5.000000E+01\n')],
     50.0),
    ([(b':OUTP1:LOAD?', b'9.900000E+37\n')],
     9.9e+37),
))
def test_channel_1_load_getter(comm_pairs, value):
    with expected_protocol(
            DG800,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.load == value


def test_channel_1_polarity_n():
    with expected_protocol(
            DG800,
            [(b':OUTP1:POL NORMAL', None),
             (b':OUTP1:POL?', b'NORMAL')],
    ) as inst:
        inst.channel_1.polarity = "normal"
        assert inst.channel_1.polarity == "normal"


def test_channel_1_polarity_i():
    with expected_protocol(
            DG800,
            [(b':OUTP1:POL INVERTED', None),
             (b':OUTP1:POL?', b'INVERTED')],
    ) as inst:
        inst.channel_1.polarity = "inverted"
        assert inst.channel_1.polarity == "inverted"


def test_channel_1_sync_enabled():
    with expected_protocol(
            DG800,
            [(b':OUTP1:SYNC ON', None),
             (b':OUTP1:SYNC?', b'ON')],
    ) as inst:
        inst.channel_1.sync_enabled = True
        assert inst.channel_1.sync_enabled is True


def test_channel_1_sync_polarity():
    with expected_protocol(
            DG800,
            [(b':OUTP1:SYNC:POL POS', None),
             (b':OUTP1:SYNC:POL?', b'POS')],
    ) as inst:
        inst.channel_1.sync_polarity = "positive"
        assert inst.channel_1.sync_polarity == "positive"


def test_channel_1_frequency():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FREQ 384.400000', None),
             (b':SOUR1:FREQ?', b'11000')],
    ) as inst:
        inst.channel_1.frequency = 384.4
        assert inst.channel_1.frequency == 11e3


def test_channel_1_amplitude():
    with expected_protocol(
            DG800,
            [(b':SOUR1:VOLT 3.300000', None),
             (b':SOUR1:VOLT?', b'1.8')],
    ) as inst:
        inst.channel_1.amplitude = 3.3
        assert inst.channel_1.amplitude == 1.8


def test_channel_1_phase():
    with expected_protocol(
            DG800,
            [(b':SOUR1:PHAS 45.000000', None),
             (b':SOUR1:PHAS?', b'120')],
    ) as inst:
        inst.channel_1.phase = 45
        assert inst.channel_1.phase == 120


def test_channel_1_function():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC SIN', None),
             (b':SOUR1:FUNC?', b'STAIRUP')],
    ) as inst:
        inst.channel_1.function = 'SIN'
        assert inst.channel_1.function == 'STAIRUP'


def test_channel_1_offset():
    with expected_protocol(
            DG800,
            [(b':SOUR1:VOLT:OFFS 1.200000', None),
             (b':SOUR1:VOLT:OFFS?', b'0.5000')],
    ) as inst:
        inst.channel_1.offset = 1.2
        assert inst.channel_1.offset == 0.5


def test_channel_1_voltage_unit():
    with expected_protocol(
            DG800,
            [(b':SOUR1:VOLT:UNIT VRMS', None),
             (b':SOUR1:VOLT:UNIT?', b'VPP')],
    ) as inst:
        inst.channel_1.voltage_unit = 'VRMS'
        assert inst.channel_1.voltage_unit == 'VPP'


def test_channel_1_psk_state():
    with expected_protocol(
            DG800,
            [(b':SOUR1:PSK:STAT 1', None),
             (b':SOUR1:PSK:STAT?', b'1')],
    ) as inst:
        inst.channel_1.psk_state = True
        assert inst.channel_1.psk_state is True


def test_channel_1_psk_phase():
    with expected_protocol(
            DG800,
            [(b':SOUR1:PSK:PHAS 23.400000', None),
             (b':SOUR1:PSK:PHAS?', b'22.5000')],
    ) as inst:
        inst.channel_1.psk_phase = 23.4
        assert inst.channel_1.psk_phase == 22.5


def test_channel_1_psk_polarity():
    with expected_protocol(
            DG800,
            [(b':SOUR1:PSK:POL POS', None),
             (b':SOUR1:PSK:POL?', b'NEG')],
    ) as inst:
        inst.channel_1.psk_polarity = 'POS'
        assert inst.channel_1.psk_polarity == 'NEG'


def test_channel_1_psk_source():
    with expected_protocol(
            DG800,
            [(b':SOUR1:PSK:SOUR INT', None),
             (b':SOUR1:PSK:SOUR?', b'EXT')],
    ) as inst:
        inst.channel_1.psk_source = 'INT'
        assert inst.channel_1.psk_source == 'EXT'


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':SOUR1:APPL?', b'"SIN,5.000000E+02,1.000000E+00,0.000000E+00,0.000000E+00"\n')],
     ['"SIN', 500.0, 1.0, 0.0, '0.000000E+00"']),
    ([(b':SOUR1:APPL?', b'"SQU,5.000000E+02,1.000000E+00,0.000000E+00,0.000000E+00"\n')],
     ['"SQU', 500.0, 1.0, 0.0, '0.000000E+00"']),
    ([(b':SOUR1:APPL?', b'"RAMP,5.000000E+02,1.000000E+00,0.000000E+00,0.000000E+00"\n')],
     ['"RAMP', 500.0, 1.0, 0.0, '0.000000E+00"']),
    ([(b':SOUR1:APPL?', b'"NOISE,DEF,2.000000E+00,0.000000E+00,DEF"\n')],
     ['"NOISE', 'DEF', 2.0, 0.0, 'DEF"']),
    ([(b':SOUR1:APPL?', b'"DC,DEF,DEF,1.000000E+00"\n')],
     ['"DC', 'DEF', 'DEF', '1.000000E+00"']),
    ([(b':SOUR1:APPL?', b'"PULSE,5.000000E+01,1.000000E+00,0.000000E+00,0.000000E+00"\n')],
     ['"PULSE', 50.0, 1.0, 0.0, '0.000000E+00"']),
))
def test_channel_1_waveform_getter(comm_pairs, value):
    with expected_protocol(
            DG800,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.waveform == value


def test_channel_1_sine_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:SIN 500.000000,1.000000,0.000000,0.000000', None)],
    ) as inst:
        inst.channel_1.sine = (500, 1, 0, 0)


def test_channel_1_square_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:SQU 500.000000,1.000000,0.000000,0.000000', None)],
    ) as inst:
        inst.channel_1.square = (500, 1, 0, 0)


def test_channel_1_square_duty_cycle():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC:SQU:DCYC 45.000000', None),
             (b':SOUR1:FUNC:SQU:DCYC?', b'75.0')],
    ) as inst:
        inst.channel_1.square_duty_cycle = 45.0
        assert inst.channel_1.square_duty_cycle == 75


def test_channel_1_square_period():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC:SQU:PER 0.02', None),
             (b':SOUR1:FUNC:SQU:PER 1e-07', None),
             (b':SOUR1:FUNC:SQU:PER?', b'0.008')],
    ) as inst:
        inst.channel_1.square_period = 0.02
        inst.channel_1.square_period = 1e-7
        assert inst.channel_1.square_period == 8e-3


def test_channel_1_pulse_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:PULS 50.000000,1.000000,0.000000,0.000000', None)],
    ) as inst:
        inst.channel_1.pulse = (50, 1, 0, 0)


def test_channel_1_pulse_duty_cycle_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC:PULS:DCYC 0.100000', None)],
    ) as inst:
        inst.channel_1.pulse_duty_cycle = 0.1


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':SOUR1:FUNC:PULS:DCYC?', b'1.000000E-01\n')],
     0.1),
    ([(b':SOUR1:FUNC:PULS:DCYC?', b'5.000000E-01\n')],
     0.5),
))
def test_channel_1_pulse_duty_cycle_getter(comm_pairs, value):
    with expected_protocol(
            DG800,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.pulse_duty_cycle == value


def test_channel_1_pulse_width_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC:PULS:WIDT 0.0001', None)],
    ) as inst:
        inst.channel_1.pulse_width = 0.0001


@pytest.mark.parametrize("comm_pairs, value", (
    ([(b':SOUR1:FUNC:PULS:WIDT?', b'2.000000E-05\n')],
     2e-05),
    ([(b':SOUR1:FUNC:PULS:WIDT?', b'1.000000E-04\n')],
     0.0001),
))
def test_channel_1_pulse_width_getter(comm_pairs, value):
    with expected_protocol(
            DG800,
            comm_pairs,
    ) as inst:
        assert inst.channel_1.pulse_width == value


def test_channel_1_triangle_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:RAMP 500.000000,1.000000,0.000000,0.000000', None)],
    ) as inst:
        inst.channel_1.triangle = (500, 1, 0, 0)


def test_channel_1_noise_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:NOIS 2.000000,0.000000', None)],
    ) as inst:
        inst.channel_1.noise = (2, 0)


def test_channel_1_dc_setter():
    with expected_protocol(
            DG800,
            [(b':SOUR1:APPL:DC 1,1,1.000000', None)],
    ) as inst:
        inst.channel_1.dc = 1


def test_channel_1_shape_deprecated():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC SIN', None),
             (b':SOUR1:FUNC?', b'STAIRUP')],
    ) as inst:
        inst.channel_1.shape = 'SIN'
        assert inst.channel_1.shape == 'STAIRUP'


def test_channel_1_pulse_duty_cycle_setter_deprecated():
    with expected_protocol(
            DG800,
            [(b':SOUR1:FUNC:PULS:DCYC 0.100000', None)],
    ) as inst:
        inst.channel_1.duty_cycle = 0.1


def test_channel_1_high_impedance_setter_deprecated():
    with expected_protocol(
            DG800,
            [(b':OUTP1:IMP INF', None)],
    ) as inst:
        inst.channel_1.high_impedance = True
