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
from pymeasure.instruments.validators import strict_discrete_set

from .rigol_generator import (
    RigolGenerator,
    RigolGeneratorChannel,
)


class VoltageChannel(RigolGeneratorChannel):
    """Represents a voltage channel of the DG5000pro signal generator."""

    output_enabled_values = {True: "1", False: "0"}

    # Infinity/infinity is deprecated: use the short SCPI names
    load_values = [["INF", "Infinity", "infinity", "MIN", "MAX", "DEF"], [1, 10000]]

    frequency_values = (1e-6, 500e6)

    phase_values = (-360, 360)

    psk_port = Channel.control(
        ":SOUR{ch}:PSK:PORT?",
        ":SOUR{ch}:PSK:PORT %s",
        """Control Channel PSK Port (FRON/REAR).""",
        validator=strict_discrete_set,
        values={"FRON", "REAR"},
        cast=str
    )


class DG5000Pro(RigolGenerator):
    """Control the Rigol DG5000Pro waveform generator."""

    def __init__(self, adapter, name="DG5000Pro", **kwargs):
        super().__init__(adapter, name, **kwargs)

    channel_1 = Instrument.ChannelCreator(VoltageChannel, "1")
    channel_2 = Instrument.ChannelCreator(VoltageChannel, "2")
    channel_3 = Instrument.ChannelCreator(VoltageChannel, "3")
    channel_4 = Instrument.ChannelCreator(VoltageChannel, "4")
    channel_5 = Instrument.ChannelCreator(VoltageChannel, "5")
    channel_6 = Instrument.ChannelCreator(VoltageChannel, "6")
    channel_7 = Instrument.ChannelCreator(VoltageChannel, "7")
    channel_8 = Instrument.ChannelCreator(VoltageChannel, "8")
