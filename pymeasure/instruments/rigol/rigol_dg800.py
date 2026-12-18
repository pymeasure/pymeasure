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

from pymeasure.instruments import Channel, Instrument
from pymeasure.instruments.validators import truncated_discrete_set

from .rigol_generator import (
    RigolGenerator,
    RigolGeneratorChannel,
)


class VoltageChannel(RigolGeneratorChannel):
    """Represents a voltage channel of the DG800 signal generator."""

    # DG800/900 offers a plethora of values for FUNCtion. Newer generators
    # only offer basic patterns here and put the more exotic ones into a
    # separate call like FUNCtion:ADVance:ARB.
    # For now only a small extension of the many DG800 functions beyond the basic ones.
    function_values = {"SIN", "SQU", "RAMP", "PULS", "NOIS", "ARB", "HARM", "DC",
    "KAISER", "ROUNDPM", "SINC", "NEGRAMP", "ATTALT", "AMPALT", "STAIRDN", "STAIRUP",
    "STAIRUD", "CPULSE", "PPULSE", "NPULSE", "TRAPEZIA"}

    pulse_width_values = (16e-9, 1e6)

    square_period_values = (40e-9, 1e6)

    high_impedance = Channel.setting(
        ":OUTP{ch}:IMP %s",
        """Control the output impedance to be HighZ.
        This means displayed voltages will be internally converted to
        correspond that seen by an infinite load, not 50 Ohms.
        See p. 82 of the manual for more information.
        .. deprecated :: 0.17.0
        USE :meth: `load` instead.""",
        validator=truncated_discrete_set,
        values={True: "INF", False: "50"},
        map_values=True,
    )

    triangle = Channel.setting(
        ":SOUR{ch}:APPL:RAMP %f,%f,%f,%f",
        """
        Set the waveform generator to output a triangle wave of specified parameters
        :param int freq: The frequency of the wave in Hz
        :param float ampl: The peak to peak amplitude of the wave in V
        :param float offset: The DC offset of the wave in V
        :param float phase: The phase offset of the wave in degrees
        """,
    )

    noise = Channel.setting(
        ":SOUR{ch}:APPL:NOIS %f,%f",
        """
        Set the waveform generator to output noise of specified parameters
        :param ampl: (float) The peak to peak amplitude of the noise in V
        :param offset: (float) The DC offset of the noise in V
        """,
    )

    dc = Channel.setting(
        ":SOUR{ch}:APPL:DC 1,1,%f",
        """
        Set the waveform generator to output a DC voltage in V.
        """,
    )

    shape = Channel.control(
        ":SOUR{ch}:FUNC?",
        ":SOUR{ch}:FUNC %s",
        """Control the waveform type of the specified channel. (string)
        .. deprecated :: 0.17.0
        USE :meth: `function` instead.
        """,
        cast=str,
    )


class DG800(RigolGenerator):
    """Represents a Rigol DG800-series waveform generator
    and provides a high-level for interacting with the instrument

    The :class:`~pymeasure.instruments.rigol.DG800` driver supports the
    DG811, DG812, DG821, DG822, DG831, and DG832 models.
    It exposes voltage channels, and selected system and storage functions.

    Connection
    ==========

    Connect with any VISA resource supported by the generator.
    For example:

    .. code-block:: python

        from pymeasure.instruments.rigol import DG800

        fgen=DG800('USB0::0x1AB1::0x643::DG8A221200686::INSTR')

        try:
            print(fgen.id)
            print(fgen.channel_1.waveform)
            print(fgen.channel_1.load)
        finally:
            fgen.shutdown()
    """

    def __init__(self, adapter, name="DG800", **kwargs):
        super().__init__(adapter, name, **kwargs)

    channel_1 = Instrument.ChannelCreator(VoltageChannel, "1")
    channel_2 = Instrument.ChannelCreator(VoltageChannel, "2")
