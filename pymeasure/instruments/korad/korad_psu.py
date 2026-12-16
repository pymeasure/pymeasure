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

from pymeasure.instruments import AdapterType, Instrument
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


class KoradStatus(IntFlag):
    """Bits of the status byte of Korad power supplies (see :attr:`KoradPSU.status`).

    Bits 1 to 3 are used by dual channel models (mode of channel 2, tracking) and are not named.
    All named bits were verified with a KA3005P, firmware V6.1.
    According to the sigrok driver, some Velleman models report the over voltage protection bit
    only while the output is enabled.
    """

    CONSTANT_VOLTAGE = 0x01  #: Set in constant voltage mode, cleared in constant current mode.
    BEEP = 0x10  #: Key beeper enabled.
    OVER_CURRENT_PROTECTION = 0x20  #: Over current protection enabled.
    OUTPUT = 0x40  #: Output enabled.
    OVER_VOLTAGE_PROTECTION = 0x80  #: Over voltage protection enabled.


class KoradPSU(Instrument):
    """Base class for single channel Korad programmable DC power supplies (KA and KD series).

    Subclasses for the individual models only set :attr:`max_voltage` and :attr:`max_current`.

    Via USB the device enumerates as a virtual COM port
    (``/dev/ttyACMx`` on Linux, ``COMx`` on Windows, VID:PID 0416:5011).
    The serial settings are fixed to 9600 baud, 8-N-1.

    The protocol has neither a write nor a read termination character.
    Therefore, all replies of fixed length are read with a known number of bytes.
    The device drops commands which follow each other too quickly,
    hence a minimum delay of :attr:`write_delay` seconds is kept between two commands.

    :param adapter: pyvisa resource name (e.g. ``"ASRL/dev/ttyACM0::INSTR"``) or adapter instance
    :param name: The name of the instrument, by default "Korad <model> power supply" for the
        model classes and "Korad power supply" for this base class.
    :param write_delay: Minimum time in seconds between two consecutive commands
        (same concept as in :class:`~pymeasure.instruments.eurotest.EurotestHPP120256`).
    :param kwargs: Any valid keyword argument for :class:`~pymeasure.instruments.Instrument`

    .. code-block:: python

        from pymeasure.instruments.korad import KA3005P

        psu = KA3005P("ASRL/dev/ttyACM0::INSTR")
        print(psu.id)
        psu.voltage_setpoint = 5.0   # V
        psu.current_limit = 0.1      # A
        psu.output_enabled = True
        print(psu.voltage, psu.current, psu.is_constant_voltage)
        psu.output_enabled = False
    """

    #: Maximum voltage setpoint of the model in V.
    max_voltage: float = 30
    #: Maximum current limit of the model in A.
    max_current: float = 5

    def __init__(
        self,
        adapter: AdapterType,
        name: str | None = None,
        write_delay: float = 0.05,
        **kwargs,
    ):
        if name is None:
            model = "" if type(self) is KoradPSU else f" {type(self).__name__}"
            name = f"Korad{model} power supply"
        kwargs.setdefault("timeout", 500)
        super().__init__(
            adapter,
            name,
            write_termination="",
            read_termination="",
            asrl={"baud_rate": 9600},
            **kwargs,
        )
        self.write_delay = write_delay
        self._last_write_time = 0.0
        self.voltage_setpoint_values = [0, self.max_voltage]
        self.current_limit_values = [0, self.max_current]

    def write(self, command: str, **kwargs) -> None:
        """Write a command to the instrument, keeping :attr:`write_delay` to the last one.

        Remaining bytes of a previous reply are discarded first, such that they cannot
        corrupt the reply to this command (some firmware versions send an additional byte).
        """
        wait = self.write_delay - (time.monotonic() - self._last_write_time)
        if wait > 0:
            time.sleep(wait)
        self.adapter.flush_read_buffer()
        super().write(command, **kwargs)
        self._last_write_time = time.monotonic()

    def read(self, reply_length: int = -1, as_byte: bool = False, **kwargs) -> str:
        """Read the reply of the instrument.

        :param reply_length: Number of bytes to read. -1 reads until timeout.
        :param as_byte: Interpret the single byte reply as integer and return its decimal
            representation (used for the binary status byte).
        :returns: The reply as a string.
        """
        reply = self.read_bytes(reply_length, **kwargs)
        if 0 <= reply_length != len(reply):
            raise ConnectionError(f"Expected {reply_length} bytes, got {reply!r}.")
        if as_byte:
            return str(reply[0])
        return reply.decode("ascii", errors="replace")

    def ask(self, command: str, query_delay: float | None = None, **kwargs) -> str:
        """Write a command to the instrument and return the read response.

        :param command: Command string to be sent to the instrument.
        :param query_delay: Delay between writing and reading in seconds.
        :param kwargs: Keyword arguments passed to :meth:`read`.
        :returns: String returned by the device.
        """
        self.write(command)
        self.wait_for(query_delay)
        return self.read(**kwargs)

    id = Instrument.measurement(
        "*IDN?",
        """Get the identification string, e.g. 'KORAD KA3005P V6.1 SN:01680208'.""",
        cast=str,
        separator=None,
        maxsplit=0,
    )

    voltage_setpoint = Instrument.control(
        "VSET1?",
        "VSET1:%.2f",
        """Control the voltage setpoint in V (float strictly from 0 to :attr:`max_voltage`).""",
        validator=strict_range,
        values=[0, 30],
        dynamic=True,
        values_kwargs={"reply_length": 5},
    )

    current_limit = Instrument.control(
        "ISET1?",
        "ISET1:%.3f",
        """Control the output current limit in A (float strictly from 0 to :attr:`max_current`).""",
        validator=strict_range,
        values=[0, 5],
        dynamic=True,
        values_kwargs={"reply_length": 5},
    )

    voltage = Instrument.measurement(
        "VOUT1?",
        """Measure the actual output voltage in V.""",
        values_kwargs={"reply_length": 5},
    )

    current = Instrument.measurement(
        "IOUT1?",
        """Measure the actual output current in A.""",
        values_kwargs={"reply_length": 5},
    )

    is_constant_voltage = Instrument.measurement(
        "STATUS?",
        """Get whether the supply regulates in constant voltage (True)
        or constant current (False) mode. Only meaningful while the output is enabled.""",
        cast=int,
        get_process=lambda v: KoradStatus.CONSTANT_VOLTAGE in KoradStatus(v),
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    status = Instrument.measurement(
        "STATUS?",
        """Get the status byte (:class:`KoradStatus`).

        Example: ``KoradStatus.OUTPUT in psu.status``.
        """,
        cast=int,
        get_process=KoradStatus,
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    output_enabled = Instrument.control(
        "STATUS?",
        "OUT%d",
        """Control whether the output is enabled (bool).""",
        validator=strict_discrete_set,
        values=[True, False],
        cast=int,
        get_process=lambda v: KoradStatus.OUTPUT in KoradStatus(v),
        set_process=int,
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    over_current_protection_enabled = Instrument.control(
        "STATUS?",
        "OCP%d",
        """Control the over current protection: if enabled (True), the output switches off
        when the current limit is reached instead of regulating the current (bool).""",
        validator=strict_discrete_set,
        values=[True, False],
        cast=int,
        get_process=lambda v: KoradStatus.OVER_CURRENT_PROTECTION in KoradStatus(v),
        set_process=int,
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    over_voltage_protection_enabled = Instrument.control(
        "STATUS?",
        "OVP%d",
        """Control the over voltage protection: if enabled (True), the output switches off
        when the voltage setpoint is exceeded (bool).""",
        validator=strict_discrete_set,
        values=[True, False],
        cast=int,
        get_process=lambda v: KoradStatus.OVER_VOLTAGE_PROTECTION in KoradStatus(v),
        set_process=int,
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    beep_enabled = Instrument.control(
        "STATUS?",
        "BEEP%d",
        """Control whether the key beeper is enabled (bool).""",
        validator=strict_discrete_set,
        values=[True, False],
        cast=int,
        get_process=lambda v: KoradStatus.BEEP in KoradStatus(v),
        set_process=int,
        values_kwargs={"reply_length": 1, "as_byte": True},
    )

    def save_setup(self, memory: int) -> None:
        """Save the present voltage setpoint and current limit to a memory slot.

        :param memory: Memory slot 1 to 5 (M1...M5 on the front panel).
        """
        memory = strict_discrete_set(memory, range(1, 6))
        self.write(f"SAV{memory}")

    def recall_setup(self, memory: int) -> None:
        """Recall voltage setpoint and current limit from a memory slot.

        :param memory: Memory slot 1 to 5 (M1...M5 on the front panel).
        """
        memory = strict_discrete_set(memory, range(1, 6))
        self.write(f"RCL{memory}")

    def shutdown(self) -> None:
        """Disable the output."""
        self.output_enabled = False
        super().shutdown()


class KA3003P(KoradPSU):
    """Represents the Korad KA3003P power supply (30 V, 3 A).

    Probably also compatible: Tenma 72-2535 and 72-2705.
    See :class:`KoradPSU` for details.
    """

    max_voltage = 30
    max_current = 3


class KA3005P(KoradPSU):
    """Represents the Korad KA3005P power supply (30 V, 5 A).

    Tested with firmware V6.1.
    Probably also compatible: Tenma 72-2540, Velleman PS3005D / LABPS3005D, RND 320-KA3005P.
    See :class:`KoradPSU` for details.
    """

    max_voltage = 30
    max_current = 5


class KD3005P(KoradPSU):
    """Represents the Korad KD3005P power supply (30 V, 5 A).

    Probably also compatible: Tenma 72-2710, RND 320-KD3005P.
    See :class:`KoradPSU` for details.
    """

    max_voltage = 30
    max_current = 5


class KA6003P(KoradPSU):
    """Represents the Korad KA6003P power supply (60 V, 3 A).

    Probably also compatible: Tenma 72-2550.
    See :class:`KoradPSU` for details.
    """

    max_voltage = 60
    max_current = 3


class KA6005P(KoradPSU):
    """Represents the Korad KA6005P power supply (60 V, 5 A).

    See :class:`KoradPSU` for details.
    """

    max_voltage = 60
    max_current = 5


class KD6005P(KoradPSU):
    """Represents the Korad KD6005P power supply (60 V, 5 A).

    See :class:`KoradPSU` for details.
    """

    max_voltage = 60
    max_current = 5
