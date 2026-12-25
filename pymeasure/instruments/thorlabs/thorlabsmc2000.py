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
import re
from dataclasses import dataclass

from pymeasure.instruments import Instrument
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

# Names of the reference modes, in the order of their index in the device.
_IN_SINGLE = ("internal", "external")
_IN_DUAL = ("internal outer", "internal inner", "external outer", "external inner")
_OUT_SINGLE = ("target", "actual")
_OUT_DUAL = ("target", "outer", "inner")
_OUT_HARMONIC = ("target", "outer", "inner", "sum", "difference")


@dataclass(frozen=True)
class Blade:
    """Properties of a chopper blade, which depend on the chopper model."""

    index: int
    frequency_range: tuple[float, float]
    reference_inputs: tuple[str, ...] = _IN_SINGLE
    reference_outputs: tuple[str, ...] = _OUT_SINGLE


class ThorlabsMC2000Base(Instrument):
    """Common base class of the Thorlabs MC2000 and MC2000B optical choppers.

    Use :class:`ThorlabsMC2000` or :class:`ThorlabsMC2000B` instead.

    The valid frequencies and reference modes depend on the blade.
    They are updated whenever :attr:`blade` is read or set, so read it after changing the blade
    on the front panel.

    While the chopper is running, only :attr:`frequency_setpoint`, :attr:`phase` and, for the
    MC2000, the harmonics can be changed.

    :param adapter: A string or integer resource name, or an adapter.
    :param str name: The name of the chopper.
    :param \\**kwargs: Keyword arguments for the adapter.
    """

    #: Blades by name, defined by each model.
    BLADES: dict[str, Blade] = {}
    _is_b_model = False

    def __init__(self, adapter, name="Thorlabs MC2000 optical chopper", **kwargs):
        # Defaults per interface, such that VISAAdapter picks the ones of the actual connection.
        # A serial-to-Ethernet bridge is a TCP/IP connection, but needs the same terminations.
        for interface in ("asrl", "tcpip"):
            kwargs[interface] = {
                "write_termination": "\r",
                "read_termination": ">",
                **kwargs.get(interface, {}),
            }
        kwargs["asrl"].setdefault("baud_rate", 115200)
        super().__init__(adapter, name, **kwargs)
        self.adapter.flush_read_buffer()
        identification = self.id
        # The same blade has a different index in both models.
        if ("MC2000B" in identification) != self._is_b_model:
            raise ValueError(
                f"{type(self).__name__} does not support the connected device '{identification}'."
            )
        _ = self.blade  # reading it adjusts the valid values

    def read(self, **kwargs) -> str:
        """Read a reply, without the echo of the command and the prompt.

        :raises ValueError: if the device refused the command.
        """
        # The MC2000 ends its identification with the control character "\x01".
        lines = [line.strip() for line in re.split(r"[\x00-\x1f]", super().read(**kwargs))]
        lines = [line for line in lines if line]
        if lines and re.fullmatch(r"[a-z]+(\?|=.*)", lines[0]):
            del lines[0]
        reply = "\n".join(lines)
        if "error" in reply.lower():
            raise ValueError(f"The chopper refused the command: '{reply}'.")
        return reply

    def check_set_errors(self) -> list:
        """Read the prompt after setting a property.

        :raises ValueError: if the device refused the value.
        """
        self.read()
        return []

    def shutdown(self) -> None:
        """Stop the wheel and shut down the instrument."""
        self.enabled = False
        super().shutdown()

    id = Instrument.measurement(
        "id?",
        """Get the model and the firmware version (str).""",
        cast=str,
        separator="\n",  # the default comma or a space could split it
    )

    enabled = Instrument.control(
        "enable?",
        "enable=%d",
        """Control whether the wheel is running (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        check_set_errors=True,
    )

    frequency_setpoint = Instrument.control(
        "freq?",
        "freq=%g",
        """Control the setpoint of the internal reference frequency in Hz
        (float, strictly in the range of the current blade).

        For blades with two frequencies, it applies to the outer slots,
        unless :attr:`reference_input` selects the inner ones.

        The MC2000 only accepts whole numbers of Hz.
        Changing the :attr:`blade` does not change the frequency, so set it afterwards.""",
        validator=strict_range,
        values=(1, 10000),
        check_set_errors=True,
        dynamic=True,
    )

    external_frequency = Instrument.measurement(
        "input?",
        """Measure the frequency of the external reference in Hz (float).""",
    )

    phase = Instrument.control(
        "phase?",
        "phase=%d",
        """Control the phase in degrees (int, strictly from 0 to 360).""",
        validator=strict_range,
        values=(0, 360),
        cast=int,
        check_set_errors=True,
    )

    harmonic_multiplier = Instrument.control(
        "nharmonic?",
        "nharmonic=%d",
        """Control the multiplier N of the external reference (int, strictly from 1 to 15).

        The wheel follows N / D times the reference, see :attr:`harmonic_divider`.""",
        validator=strict_range,
        values=(1, 15),
        cast=int,
        check_set_errors=True,
    )

    harmonic_divider = Instrument.control(
        "dharmonic?",
        "dharmonic=%d",
        """Control the divider D of the external reference (int, strictly from 1 to 15).""",
        validator=strict_range,
        values=(1, 15),
        cast=int,
        check_set_errors=True,
    )

    reference_input = Instrument.control(
        "ref?",
        "ref=%d",
        """Control the reference which the wheel follows
        (str, strictly in the :code:`reference_inputs` of the current blade).""",
        validator=strict_discrete_set,
        values={name: i for i, name in enumerate(_IN_SINGLE)},
        map_values=True,
        check_set_errors=True,
        dynamic=True,
    )

    reference_output = Instrument.control(
        "output?",
        "output=%d",
        """Control the signal on the reference output
        (str, strictly in the :code:`reference_outputs` of the current blade).""",
        validator=strict_discrete_set,
        values={name: i for i, name in enumerate(_OUT_SINGLE)},
        map_values=True,
        check_set_errors=True,
        dynamic=True,
    )

    display_intensity = Instrument.control(
        "intensity?",
        "intensity=%d",
        """Control the intensity of the display (int, strictly from 1 to 10).""",
        validator=strict_range,
        values=(1, 10),
        cast=int,
        check_set_errors=True,
    )

    _blade_index = Instrument.control(
        "blade?",
        "blade=%d",
        """Control the index of the blade (int).""",
        cast=int,
        check_set_errors=True,
    )

    @property
    def blade(self) -> str:
        """Control the blade type (str, strictly in :attr:`BLADES`).

        Changing the blade does not change the :attr:`frequency_setpoint`,
        which may then be outside the range of the new blade.
        """
        index = self._blade_index
        for name, blade in self.BLADES.items():
            if blade.index == index:
                break
        else:
            raise ValueError(f"Unknown blade index {index}.")
        self.frequency_setpoint_values = blade.frequency_range
        self.reference_input_values = {n: i for i, n in enumerate(blade.reference_inputs)}
        self.reference_output_values = {n: i for i, n in enumerate(blade.reference_outputs)}
        return name

    @blade.setter
    def blade(self, value: str) -> None:
        self._blade_index = self.BLADES[strict_discrete_set(value, self.BLADES)].index
        if (actual := self.blade) != value:
            raise ValueError(f"The blade is still {actual}. Is the wheel running?")


class ThorlabsMC2000(ThorlabsMC2000Base):
    """Thorlabs MC2000 optical chopper, discontinued in 2016.

    Its manual does not give the index of the reference outputs specific to the MC1F2 and MC1F57
    blades ("inner", "outer", "sum", "difference"), which are therefore not supported.
    """

    #: Blades by name. The MC1F57 is sold as MC2F57.
    BLADES = {
        "MC1F2": Blade(0, (1, 99)),
        "MC1F6": Blade(1, (1, 10000)),  # range not documented, the device checks it
        "MC1F10": Blade(2, (20, 1000)),
        "MC1F15": Blade(3, (30, 1500)),
        "MC1F30": Blade(4, (60, 3000)),
        "MC1F60": Blade(5, (120, 6000)),
        "MC1F100": Blade(6, (200, 10000)),
        "MC1F57": Blade(7, (14, 700)),
    }


class ThorlabsMC2000B(ThorlabsMC2000Base):
    """Thorlabs MC2000B optical chopper."""

    #: Blades by name.
    BLADES = {
        "MC1F2": Blade(0, (4, 200), _IN_DUAL, _OUT_DUAL),
        "MC1F10": Blade(1, (20, 1000)),
        "MC1F15": Blade(2, (30, 1500)),
        "MC1F30": Blade(3, (60, 3000)),
        "MC1F60": Blade(4, (120, 6000)),
        "MC1F100": Blade(5, (200, 10000)),
        "MC1F10HP": Blade(6, (20, 1000), _IN_DUAL, _OUT_DUAL),
        "MC1F2P10": Blade(7, (4, 200), _IN_DUAL, _OUT_DUAL),
        "MC1F6P10": Blade(8, (12, 600)),
        "MC1F10A": Blade(9, (20, 1000)),
        "MC2F330": Blade(10, (60, 3000), _IN_SINGLE, _OUT_HARMONIC),
        "MC2F47": Blade(11, (14, 700), _IN_SINGLE, _OUT_HARMONIC),
        "MC2F57B": Blade(12, (14, 700), _IN_SINGLE, _OUT_HARMONIC),
        "MC2F860": Blade(13, (120, 6000), _IN_SINGLE, _OUT_HARMONIC),
        "MC2F5360": Blade(14, (120, 6000), _IN_SINGLE, _OUT_HARMONIC),
    }
    _is_b_model = True

    def __init__(self, adapter, name="Thorlabs MC2000B optical chopper", **kwargs):
        super().__init__(adapter, name, **kwargs)

    output_frequency = Instrument.measurement(
        "refoutfreq?",
        """Measure the frequency of the reference output in Hz (float).

        With :attr:`reference_output` set to ``"actual"``, the output follows the sensor on the
        wheel, so this is the measured frequency of the wheel.""",
    )

    on_cycle = Instrument.control(
        "oncycle?",
        "oncycle=%d",
        """Control the duty cycle of the reference output in percent
        (int, strictly from 1 to 50). Only for the MC1F10A blade.""",
        validator=strict_range,
        values=(1, 50),
        cast=int,
        check_set_errors=True,
    )
