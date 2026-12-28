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

import logging
import time
from enum import IntFlag
from typing import Literal, TypedDict, cast

import numpy as np

from pymeasure.instruments import Channel, Instrument
from pymeasure.instruments.common_base import cast_or_str
from pymeasure.instruments.generic_types import SCPIMixin
from pymeasure.instruments.instrument import AdapterType
from pymeasure.instruments.validators import (
    strict_discrete_set,
    strict_range,
)

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


class EventStatusByte(IntFlag):
    """Event Status Register (ESR) flags."""
    NONE = 0
    OPC = 1            # Bit 0: Operation Complete
    B1 = 2             # Bit 1: unused
    QYE = 4            # Bit 2: Query Error
    DDE = 8            # Bit 3: Device Specific Error
    EXE = 16           # Bit 4: Execution Error
    CME = 32           # Bit 5: Command Error
    B6 = 64            # Bit 6: unused
    PON = 128          # Bit 7: Power On


class StatusByte(IntFlag):
    """Status Byte (STB) flags."""
    NONE = 0
    B0 = 1             # Bit 0: unused
    B1 = 2             # Bit 1: unused
    ERR_QUEUE = 4      # Bit 2: Error(s) in Queue
    QDS = 8            # Bit 3: Questionable Data Summary
    MAV = 16           # Bit 4: Message Available
    SES = 32           # Bit 5: Standard Event Summary
    MSS = 64           # Bit 6: Master Summary Status
    OSR = 128          # Bit 7: Operation Status Register


class DHOBaseChannel(Channel):
    """A single analog input channel of the Rigol DHO series."""

    PROBE_ATTENUATIONS = [
        0.001, 0.002, 0.005,
        0.01, 0.02, 0.05,
        0.1, 0.2, 0.5,
        1, 2, 5, 10, 15, 20, 50,
        100, 150, 200, 500,
        1000, 1500, 2000, 5000,
        10000, 15000, 20000, 50000,
        ]

    display_enabled = Channel.control(
        ":CHAN{ch}:DISP?",
        ":CHAN{ch}:DISP %d",
        """Control whether the channel is displayed (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
    )

    coupling = Channel.control(
        ":CHAN{ch}:COUP?",
        ":CHAN{ch}:COUP %s",
        """Control the input coupling: ``"AC"``, ``"DC"``, or ``"GND"``.""",
        validator=strict_discrete_set,
        values=["AC", "DC", "GND"],
        cast=str,
    )

    bandwidth_limit = Channel.control(
        ":CHAN{ch}:BWL?",
        ":CHAN{ch}:BWL %s",
        """Control the bandwidth limit: ``"OFF"``, ``"20M"``, or
        ``"100M"``.""",
        validator=strict_discrete_set,
        values=["OFF", "20M", "100M"],
        cast=str,
    )

    scale = Channel.control(
        ":CHAN{ch}:SCAL?",
        ":CHAN{ch}:SCAL %g",
        """Control the vertical scale in V/div (float).

        Valid range: 500 µV/div - 10 V/div for a 1x probe.
        """,
        validator=strict_range,
        values=[500e-6, 10.0],
    )

    offset = Channel.control(
        ":CHAN{ch}:OFFS?",
        ":CHAN{ch}:OFFS %g",
        """Control the vertical offset in Volts (float).""",
    )

    probe = Channel.control(
        ":CHAN{ch}:PROB?",
        ":CHAN{ch}:PROB %g",
        f"""Control the probe attenuation ratio (float).

        Valid values: {PROBE_ATTENUATIONS}
        """,
        validator=strict_discrete_set,
        values=PROBE_ATTENUATIONS,
    )

    invert = Channel.control(
        ":CHAN{ch}:INV?",
        ":CHAN{ch}:INV %s",
        """Control whether the channel waveform is inverted (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
    )

    units = Channel.control(
        ":CHAN{ch}:UNIT?",
        ":CHAN{ch}:UNIT %s",
        """Control the unit of the vertical axis: ``"VOLT"``, ``"WATT"``,
        ``"AMP"``, or ``"UNKN"``.""",
        validator=strict_discrete_set,
        values=["VOLT", "WATT", "AMP", "UNKN"],
        cast=str,
    )

    label = Channel.control(
        ":CHAN{ch}:LAB:CONT?",
        ":CHAN{ch}:LAB:CONT %s",
        """Control the label content shown for the channel (string, max
        10 chars).""",
        cast=str,
    )

    label_enabled = Channel.control(
        ":CHAN{ch}:LAB:SHOW?",
        ":CHAN{ch}:LAB:SHOW %s",
        """Control whether the label is shown on screen (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
    )


class DHOBase(SCPIMixin, Instrument):
    """PyMeasure driver base class for the Rigol DHO series oscilloscopes."""

    name = "Rigol DHO"

    ch_1 = Instrument.ChannelCreator(DHOBaseChannel, 1)
    ch_2 = Instrument.ChannelCreator(DHOBaseChannel, 2)
    ch_3 = Instrument.ChannelCreator(DHOBaseChannel, 3)
    ch_4 = Instrument.ChannelCreator(DHOBaseChannel, 4)

    def __init__(self, adapter: AdapterType, name: str = "Rigol DHO", **kwargs):
        tcpip_defaults: dict = {"read_termination": "\n", "write_termination": "\n"}
        caller_tcpip = kwargs.pop("tcpip", None)
        if isinstance(caller_tcpip, dict):
            tcpip_defaults.update(caller_tcpip)
        super().__init__(
            adapter,
            name,
            tcpip=tcpip_defaults,
            **kwargs,
        )

    def wait_for_opc(self, timeout: float = 10) -> None:
        """Block until the oscilloscope reports operation complete."""
        deadline = time.monotonic() + timeout
        while True:
            if self.ask("*OPC?").strip() == "1":
                return
            if time.monotonic() > deadline:
                raise TimeoutError(f"wait_for_opc timed out after {timeout} s")
            time.sleep(0.1)

    def clear_status(self) -> None:
        """Clear the event status register (CLS)."""
        self.write("*CLS")

    status_byte = Instrument.measurement(
        "*STB?",
        """Get the status byte (STB, IntFlag).""",
        cast=lambda v: StatusByte(int(v))
    )

    event_status = Instrument.measurement(
        "*ESR?",
        """Get and clear the Standard Event Status Register (ESR, IntFlag).""",
        cast=lambda v: EventStatusByte(int(v))
    )

    # ================================================================== #
    #  ACQUISITION                                                        #
    # ================================================================== #

    acquisition_type = Instrument.control(
        ":ACQ:TYPE?",
        ":ACQ:TYPE %s",
        """Control the acquisition mode:

        * ``"NORM"``     - Normal (default)
        * ``"AVER"``     - Average
        * ``"PEAK"``     - Peak detect
        * ``"ULTR"``     - UltraAcquire (DHO-series specific)
        """,
        validator=strict_discrete_set,
        values=["NORM", "AVER", "PEAK", "ULTR"],
        cast=str,
    )

    acquisition_averages = Instrument.control(
        ":ACQ:AVER?",
        ":ACQ:AVER %d",
        """Control the number of averages (2 … 65536, powers of 2).""",
        validator=strict_discrete_set,
        values=[2**n for n in range(1, 17)],
        cast=int,
    )

    acquisition_memory_depth = Instrument.control(
        ":ACQ:MDEP?",
        ":ACQ:MDEP %s",
        """Control the memory depth per channel.

        Accepted values: ``"AUTO"``, 1000, 10000, 100000, 1000000,
        10000000, 25000000, 50000000, 100000000, 200000000.
        """,
        validator=strict_discrete_set,
        values=[
            "AUTO",
            1_000,
            10_000,
            100_000,
            1_000_000,
            10_000_000,
            25_000_000,
            50_000_000,
            100_000_000,
            200_000_000,
        ],
        set_process=lambda v: v if isinstance(v, str) else int(v),
        cast=cast_or_str(lambda v: int(float(v))),
    )

    sample_rate = Instrument.measurement(
        ":ACQ:SRAT?",
        """Get the current sample rate in Sa/s (float).""",
    )

    # ================================================================== #
    #  TIMEBASE                                                           #
    # ================================================================== #

    timebase_scale = Instrument.control(
        ":TIM:MAIN:SCAL?",
        ":TIM:MAIN:SCAL %g",
        """Control the horizontal (timebase) scale in s/div (float).

        Valid range: 1 ns/div - 1000 s/div.
        """,
        validator=strict_range,
        values=[1e-9, 1000.0],
    )

    timebase_offset = Instrument.control(
        ":TIM:MAIN:OFFS?",
        ":TIM:MAIN:OFFS %g",
        """Control the horizontal offset (trigger delay) in seconds
        (float).""",
    )

    timebase_mode = Instrument.control(
        ":TIM:MODE?",
        ":TIM:MODE %s",
        """Control the timebase mode: ``"MAIN"``, ``"XY"``, or ``"ROLL"``.""",
        validator=strict_discrete_set,
        values=["MAIN", "XY", "ROLL"],
        cast=str,
    )

    # ================================================================== #
    #  TRIGGER                                                            #
    # ================================================================== #

    trigger_mode = Instrument.control(
        ":TRIG:MODE?",
        ":TRIG:MODE %s",
        """Control the trigger mode: ``"EDGE"``, ``"PULS"``, ``"RUNT"``,
        ``"WIND"``, ``"NEDG"``, ``"SLOP"``, ``"VID"``, ``"PATT"``,
        ``"DEL"``, ``"TIM"``, ``"DUR"``, ``"SHOL"``,
        ``"RS232"``, ``"IIC"``, ``"SPI"``, ``"CAN"``, ``"LIN"``.""",
        validator=strict_discrete_set,
        values=[
            "EDGE",
            "PULS",
            "RUNT",
            "WIND",
            "NEDG",
            "SLOP",
            "VID",
            "PATT",
            "DEL",
            "TIM",
            "DUR",
            "SHOL",
            "RS232",
            "IIC",
            "SPI",
            "CAN",
            "LIN",
        ],
        cast=str,
    )

    trigger_sweep = Instrument.control(
        ":TRIG:SWE?",
        ":TRIG:SWE %s",
        """Control the trigger sweep mode: ``"AUTO"``, ``"NORM"``,
        or ``"SING"``.""",
        validator=strict_discrete_set,
        values=["AUTO", "NORM", "SING"],
        cast=str,
    )

    trigger_source = Instrument.control(
        ":TRIG:EDGE:SOUR?",
        ":TRIG:EDGE:SOUR %s",
        """Control the edge trigger source channel: ``"CHAN1"`` … ``"CHAN4"``,
        ``"AC"``, or ``"EXT"``.""",
        validator=strict_discrete_set,
        values=(["CHAN1", "CHAN2", "CHAN3", "CHAN4", "AC", "EXT"]),
        cast=str,
    )

    trigger_slope = Instrument.control(
        ":TRIG:EDGE:SLOP?",
        ":TRIG:EDGE:SLOP %s",
        """Control the edge trigger slope: ``"POS"`` (rising), ``"NEG"``
        (falling), or ``"RFAL"`` (either).""",
        validator=strict_discrete_set,
        values=["POS", "NEG", "RFAL"],
        cast=str,
    )

    trigger_level = Instrument.control(
        ":TRIG:EDGE:LEV?",
        ":TRIG:EDGE:LEV %g",
        """Control the trigger level in Volts (float).""",
    )

    trigger_coupling = Instrument.control(
        ":TRIG:COUP?",
        ":TRIG:COUP %s",
        """Control the trigger coupling: ``"AC"``, ``"DC"``, ``"LFR"``,
        or ``"HFR"``.""",
        validator=strict_discrete_set,
        values=["AC", "DC", "LFR", "HFR"],
        cast=str,
    )

    trigger_holdoff = Instrument.control(
        ":TRIG:HOLD?",
        ":TRIG:HOLD %g",
        """Control the trigger holdoff time in seconds (float).""",
    )

    @property
    def trigger_status(self) -> str:
        """Get the current trigger status string.

        Possible values: ``"TD"``, ``"WAIT"``, ``"RUN"``, ``"AUTO"``,
        ``"STOP"``.
        """
        return self.ask(":TRIG:STAT?").strip()

    # ================================================================== #
    #  RUN CONTROL                                                        #
    # ================================================================== #

    def run(self) -> None:
        """Start continuous acquisition."""
        self.write(":RUN")

    def stop(self) -> None:
        """Stop acquisition."""
        self.write(":STOP")

    def single(self) -> None:
        """Trigger a single acquisition."""
        self.write(":SING")

    def force_trigger(self) -> None:
        """Force a trigger event."""
        self.write(":TFOR")

    def autoset(self) -> None:
        """Execute AUTOSET to automatically configure timebase, channels, and
        trigger based on the input signals."""
        self.write(":AUTO")

    # ================================================================== #
    #  MEASUREMENTS                                                       #
    # ================================================================== #

    def measure(self, item: str, channel: int = 1) -> float:
        """Query a built-in automatic measurement.

        :param item: Measurement item string, e.g. ``"VMAX"``, ``"VMIN"``,
            ``"VPP"``, ``"VRMS"``, ``"VAVG"``, ``"PER"``, ``"FREQ"``,
            ``"RTIM"``, ``"FTIM"``, ``"NWID"``, ``"PWID"``, ``"PDUT"``,
            ``"NDUT"``.
        :param channel: Channel number 1-4.
        :returns: Measured value as float, or ``float("nan")`` if the
            measurement is not available.
        """
        result = self.ask(f":MEAS:ITEM? {item},CHAN{channel}").strip()
        try:
            value = float(result)
        except ValueError:
            return float("nan")
        # Rigol scopes return 9.9e37 when a measurement is invalid/not ready.
        if abs(value) >= 9.9e37:
            return float("nan")
        return value

    def clear_measurements(self) -> None:
        """Remove all displayed measurements."""
        self.write(":MEAS:CLE:ALL")

    # ================================================================== #
    #  CURSOR                                                             #
    # ================================================================== #

    cursor_mode = Instrument.control(
        ":CURS:MODE?",
        ":CURS:MODE %s",
        """Control the cursor mode: ``"OFF"``, ``"MAN"``, ``"TRAC"``,
        or ``"XY"``.""",
        validator=strict_discrete_set,
        values=["OFF", "MAN", "TRAC", "XY"],
        cast=str,
    )

    # ================================================================== #
    #  DISPLAY                                                            #
    # ================================================================== #

    def clear_screen(self) -> None:
        """Clear the waveform display area."""
        self.write(":DISP:CLE")

    display_type_vector_enabled = Instrument.control(
        ":DISP:TYPE?",
        ":DISP:TYPE %s",
        """Control the waveform display type: ``True`` for Vector or
        ``False`` for Dots.""",
        validator=strict_discrete_set,
        values={True: "VECT", False: "DOTS"},
        map_values=True,
    )

    display_grading_time = Instrument.control(
        ":DISP:GRAD:TIME?",
        ":DISP:GRAD:TIME %s",
        """Control the persistence time: ``"MIN"``, ``"0.1"``, ``"0.5"``,
        ``"1"``, ``"5"``, ``"10"``, or ``"INF"``.""",
        validator=strict_discrete_set,
        values=["MIN", "0.1", "0.5", "1", "5", "10", "INF"],
        cast=str,
    )

    # ================================================================== #
    #  WAVEFORM DOWNLOAD                                                  #
    # ================================================================== #

    def _set_waveform_source(self, channel: int) -> None:
        """Set the waveform source to the given channel number (1-4)."""
        self.write(f":WAV:SOUR CHAN{channel}")

    class WaveformPreamble(TypedDict):
        format: str | float
        type: str | float
        points: int
        count: int
        xincrement: float
        xorigin: float
        xreference: int
        yincrement: float
        yorigin: float
        yreference: int

    def get_waveform_preamble(self, channel: int = 1) -> WaveformPreamble:
        """Get the waveform preamble for *channel* as a dict.

        The preamble encodes scaling information needed to convert raw
        samples to physical units.

        :param channel: Channel number 1-4.
        :returns: dict with keys ``format``, ``type``, ``points``,
            ``count``, ``xincrement``, ``xorigin``, ``xreference``,
            ``yincrement``, ``yorigin``, ``yreference``.
        """
        self._set_waveform_source(channel)
        raw = self.ask(":WAV:PRE?").strip()
        parts = raw.split(",")
        pre2 = DHOBase.WaveformPreamble(
            format=cast_or_str(float)(parts[0]),
            type=cast_or_str(float)(parts[1]),
            points=int(float(parts[2])),
            count=int(float(parts[3])),
            xincrement=float(parts[4]),
            xorigin=float(parts[5]),
            xreference=int(float(parts[6])),
            yincrement=float(parts[7]),
            yorigin=float(parts[8]),
            yreference=int(float(parts[9]))
        )
        return pre2

    def get_waveform(
        self,
        channel: Literal[1, 2, 3, 4] = 1,
        mode: Literal["NORM", "MAX", "RAW"] = "NORM",
        fmt: Literal["BYTE", "WORD"] = "BYTE",
    ) -> tuple[np.ndarray, np.ndarray]:
        """Download a waveform from the oscilloscope.

        For ``"MAX"`` and ``"RAW"`` mode, the scope needs to be stopped
        before reading.

        :param channel: Channel number 1-4.
        :param mode: Waveform mode:

            * ``"NORM"``   - points shown on screen (up to 1000)
            * ``"MAX"``    - all points in memory (up to full memory depth)
            * ``"RAW"``    - raw ADC samples from memory

        :param fmt: Data format: ``"BYTE"`` (8-bit unsigned) or
            ``"WORD"`` (16-bit unsigned, higher precision).
        :returns: Tuple ``(time_array, voltage_array)`` where both arrays
            are :class:`numpy.ndarray` with the time axis in seconds and
            the voltage axis in Volts.
        """

        if fmt not in ("BYTE", "WORD"):
            raise ValueError(f"fmt must be 'BYTE' or 'WORD', got '{fmt}'")
        if mode not in ("NORM", "MAX", "RAW"):
            raise ValueError(
                f"mode must be 'NORM', 'MAX', or 'RAW', got '{mode}'")

        if mode in ("MAX", "RAW"):
            chunk_size = 125_000 if fmt == "WORD" else 250_000
        else:
            chunk_size = 1000
        dtype = "H" if fmt == "WORD" else "B"

        # Check status for MAX/RAW mode
        was_running = self.trigger_status != "STOP"
        if mode in ("MAX", "RAW") and was_running:
            raise RuntimeError(f"Scope must be in STOP state to acquire data in {mode} mode!")

        self._set_waveform_source(channel)
        self.write(f":WAV:MODE {mode}")
        self.write(f":WAV:FORM {fmt}")

        pre = self.get_waveform_preamble(channel)

        if mode in ("MAX", "RAW"):
            try:
                n_total = int(float(self.ask(":ACQ:MDEP?")))
            except (ValueError, TypeError):
                n_total = pre["points"]
        else:
            n_total = pre["points"]

        all_samples = []
        if mode in ("MAX", "RAW"):
            start = 1
            while start <= n_total:
                stop = min(start + chunk_size - 1, n_total)
                self.write(f":WAV:STAR {start}")
                self.write(f":WAV:STOP {stop}")
                self.write(":WAV:DATA?")
                header = self.read_bytes(2)
                n_digits = int(chr(header[1]))
                n_data_bytes = int(self.read_bytes(n_digits))
                raw = self.read_bytes(n_data_bytes)
                self.read_bytes(1)  # trailing terminator
                chunk_samples = np.frombuffer(raw, dtype=np.dtype(f"<{dtype}"))
                if len(chunk_samples) == 0:
                    raise RuntimeError(
                        f"Incomplete waveform transfer: received {start - 1} of {n_total} samples."
                    )
                all_samples.append(chunk_samples)
                start += len(chunk_samples)
        else:
            self.write(":WAV:STAR 1")
            self.write(f":WAV:STOP {min(n_total, chunk_size)}")
            self.write(":WAV:DATA?")
            header = self.read_bytes(2)
            n_digits = int(chr(header[1]))
            n_data_bytes = int(self.read_bytes(n_digits))
            raw = self.read_bytes(n_data_bytes)
            self.read_bytes(1)  # trailing terminator
            all_samples.append(
                np.frombuffer(raw, dtype=np.dtype(f"<{dtype}")))

        samples = np.concatenate(all_samples)
        voltage = ((samples - pre["yorigin"] - pre["yreference"])
                   * pre["yincrement"])
        t = cast(np.ndarray, np.arange(len(samples)) * pre["xincrement"] + pre["xorigin"])
        return t, voltage

    def get_waveform_ascii(self, channel: int = 1) -> tuple[np.ndarray, np.ndarray]:
        """Download a waveform in ASCII format.

        Uses ``"NORM"`` mode, returning up to 1000 points shown on screen.
        For full memory depth use :meth:`get_waveform` with ``mode="MAX"``
        or ``mode="RAW"``.

        :param channel: Channel number 1-4.
        :returns: Tuple ``(time_array, voltage_array)`` where both arrays
            are :class:`numpy.ndarray` with the time axis in seconds and
            the voltage axis in Volts.
        """
        self._set_waveform_source(channel)
        self.write(":WAV:MODE NORM")
        self.write(":WAV:FORM ASC")

        pre = self.get_waveform_preamble(channel)
        self.write(":WAV:STAR 1")
        self.write(f":WAV:STOP {pre['points']}")
        raw = self.ask(":WAV:DATA?").strip()

        # ASCII response may start with a '#' block header or plain CSV
        if raw.startswith("#"):
            n_digits = int(raw[1])
            raw = raw[2 + n_digits:]

        voltage = np.array([float(v) for v in raw.split(",") if v])
        t = np.arange(len(voltage)) * pre["xincrement"] + pre["xorigin"]
        return t, voltage
