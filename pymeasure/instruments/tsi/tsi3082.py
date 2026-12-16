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
from typing import NamedTuple

from pymeasure.instruments import Instrument
from pymeasure.instruments.validators import (
    strict_discrete_set,
    strict_range,
)

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


#: Meaning of the bits returned by :attr:`TSI3082.errors` (manual Table C-2, RMERRORS).
CLASSIFIER_ERRORS = {
    0: "Impactor delta pressure > 5 cm H2O but no impactor present",
    2: "Impactor delta pressure < 5 cm H2O but impactor is present",
    3: "Impactor dP > 9.75 kPa",
    4: "No DMA detected",
    5: "Sheath flow rate 2% greater than setpoint for longer than 30 s",
    6: "High voltage outside range of setpoint",
    7: "Built-in self-test failed",
    8: "Case temperature > 50 °C or < 5 °C",
    9: "X-ray and radioactive neutralizer both installed",
    10: "X-ray runtime hours too high",
    11: "Corrupt detector data",
    16: "Absolute pressure sensor < 17 kPa or > 128 kPa",
    18: "Blower over current",
    19: "Detector efficiency file missing or not monotonic",
    20: "Charge correction file missing",
    21: "Data logging error",
    24: "Detector firmware not supported",
    25: "Sheath flow rate is stabilizing from a setpoint change",
}

#: Meaning of the bits returned by :attr:`TSI3082.detector_errors` (RMDETERRORS).
DETECTOR_ERRORS = {
    0: "Absolute pressure",
    1: "Water separator temperature",
    2: "Saturator temperature",
    3: "Condenser temperature",
    4: "Optics temperature",
    5: "Growth tube temperature",
    6: "Inlet flow rate",
    7: "Aerosol flow rate",
    8: "Laser current",
    9: "Liquid level",
    10: "Concentration",
    11: "Inlet temperature",
    12: "Vacuum level",
    13: "Pulse height",
    14: "Photometric mode",
    15: "Nozzle pressure",
}


def _decode_bits(value, table):
    return [text for bit, text in table.items() if value >> bit & 1]


class ScanParameters(NamedTuple):
    """SMPS scan parameters, as read and written by :attr:`TSI3082.scan_parameters`."""
    #: time resolution in ms (fixed at 20 ms by the instrument)
    t_res: int
    #: time the voltage is held at ``v_min``, in ms (0 to 10000)
    t_low: int
    #: up-scan ramp time in ms (0 to 300000)
    t_up: int
    #: time the voltage is held at ``v_max``, in ms (0 to 10000)
    t_high: int
    #: down-scan ramp time in ms (0 to 300000)
    t_down: int
    #: starting DMA voltage in V
    v_min: float
    #: ending DMA voltage in V (up to 10000)
    v_max: float
    #: -1 = negative, 0 = no voltage, 1 = positive
    polarity: int


class TSI3082(Instrument):
    """TSI Electrostatic Classifier Model 3082 (also part of SMPS Model 3938).

    The 3082 is controlled over TCP port 3602, both through its Ethernet port and
    through its USB port (which appears on the computer as an RNDIS network
    interface). The instrument IP address is shown on
    *Setup > Device > Information*. With pyvisa-py, use a raw socket resource:

    .. code-block:: python

        from pymeasure.instruments.tsi import TSI3082

        dma = TSI3082("TCPIP::169.254.238.237::3602::SOCKET", visa_library="@py")
        print(dma.id)
        dma.control_mode = "OPEN"     # take remote control
        dma.sheath_flow_setpoint = 3.0
        dma.particle_diameter = 100   # nm
        print(dma.voltage, dma.sheath_flow, dma.error_messages)

    Replies end with ``\\r\\n``. A write command is answered with the value the
    instrument accepted (for example ``WSSHFLOW 3`` returns ``3.0``; the manual says
    ``PARAMETER SENT``, which is also accepted) or with ``ERROR``. That reply is read
    after each write, and :class:`ConnectionError` is raised on ``ERROR``.

    :param adapter: pyvisa resource name or :class:`~pymeasure.adapters.Adapter`.
    :param name: instrument name.
    """

    def __init__(self, adapter, name="TSI 3082 Electrostatic Classifier", **kwargs):
        kwargs.setdefault("write_termination", "\r")
        kwargs.setdefault("read_termination", "\n")
        kwargs.setdefault("timeout", 3000)
        super().__init__(adapter, name, **kwargs)

    # ------------------------------------------------------------------
    # Communication helpers
    # ------------------------------------------------------------------
    def read(self, **kwargs):
        """Read a reply without its surrounding whitespace (replies end with ``\\r\\n``).

        :raises ConnectionError: if the instrument replies ``ERROR``.
        """
        reply = super().read(**kwargs).strip()
        if reply.upper().startswith("ERROR"):
            raise ConnectionError(f"{self.name} replied ERROR")
        return reply

    def check_set_errors(self):
        """Consume the reply to a write command and raise on ``ERROR``.

        The 3082 echoes the accepted value (or ``PARAMETER SENT``); :meth:`read`
        raises :class:`ConnectionError` if the reply is ``ERROR``.
        """
        reply = self.read()
        log.debug("%s write reply: %r", self.name, reply)
        return []

    def _do(self, command):
        """Send a DO command and consume its reply (raises on ``ERROR``)."""
        self.write(command)
        return self.read()

    # ------------------------------------------------------------------
    # Identification
    # ------------------------------------------------------------------
    serial_number = Instrument.measurement("RDSN", "Get the serial number (str).", cast=str)
    model_number = Instrument.measurement("RDMN", "Get the model number (str).", cast=str)
    firmware_version = Instrument.measurement("RDBS", "Get the firmware build (str).", cast=str)
    mac_address = Instrument.measurement("RDMAC", "Get the Ethernet MAC address (str).",
                                         cast=str)

    @property
    def id(self):
        """Get the identification as ``"TSI <model>, s/n <serial>, fw <build>"``."""
        return f"TSI {self.model_number}, s/n {self.serial_number}, fw {self.firmware_version}"

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    control_mode = Instrument.control(
        "RSCONTROL", "WSCONTROL %s",
        """Control who controls the classifier (str strictly in ``OPEN``, ``AIM``, ``GUI``).

        ``OPEN`` is open (remote) control, ``AIM`` is TSI Aerosol Instrument Manager
        software control and ``GUI`` is front-panel control.""",
        validator=strict_discrete_set,
        values=["OPEN", "AIM", "GUI"],
        cast=str,
        check_set_errors=True,
    )

    polarity = Instrument.control(
        "RSHVPOL", "WSHVPOL %d",
        """Control the high-voltage polarity (str strictly in ``negative``, ``positive``).""",
        validator=strict_discrete_set,
        values={"negative": 0, "positive": 1},
        map_values=True,
        cast=int,
        check_set_errors=True,
    )

    sheath_flow_setpoint = Instrument.control(
        "RSSHFLOW", "WSSHFLOW %g",
        """Control the sheath flow setpoint in L/min (float strictly from 0 to 30).""",
        validator=strict_range,
        values=[0, 30],
        check_set_errors=True,
    )

    voltage_setpoint = Instrument.control(
        "RSHV", "WSHV %g",
        """Control the DMA high-voltage setpoint in V (float strictly from 0 to 10000).""",
        validator=strict_range,
        values=[0, 10000],
        check_set_errors=True,
    )

    particle_diameter = Instrument.control(
        "RSPARTICLEDIAM", "WSPARTICLEDIAM %g",
        """Control the classified particle diameter in nm (float strictly from 1 to 5000).""",
        validator=strict_range,
        values=[1, 5000],
        check_set_errors=True,
    )

    detector_high_flow = Instrument.control(
        "RSDETINFLOW", "WSDETINFLOW %d",
        """Control whether the detector inlet flow is high (bool, False means low flow).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=int,
        check_set_errors=True,
    )

    tube_length = Instrument.control(
        "RSTUBELENGTH", "WSTUBELENGTH %g",
        """Control the detector tube length in cm (float strictly from 0.1 to 100).

        This is the length of the tube between classifier and detector.""",
        validator=strict_range,
        values=[0.1, 100],
        check_set_errors=True,
    )

    gpio_output_0 = Instrument.control(
        "RSGPIODIGOUT0", "WSGPIODIGOUT0 %d",
        """Control GPIO digital output 0 (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=int,
        check_set_errors=True,
    )

    gpio_output_1 = Instrument.control(
        "RSGPIODIGOUT1", "WSGPIODIGOUT1 %d",
        """Control GPIO digital output 1 (bool).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        cast=int,
        check_set_errors=True,
    )

    @property
    def scan_parameters(self):
        """Control the SMPS scan parameters (:class:`ScanParameters`)."""
        v = self.values("RSSCANPARAM")
        return ScanParameters(
            int(v[0]), int(v[1]), int(v[2]), int(v[3]), int(v[4]),
            float(v[5]), float(v[6]), int(v[7]),
        )

    @scan_parameters.setter
    def scan_parameters(self, p):
        p = ScanParameters(*p)
        strict_range(p.t_low, [0, 10000])
        strict_range(p.t_up, [0, 300000])
        strict_range(p.t_high, [0, 10000])
        strict_range(p.t_down, [0, 300000])
        strict_range(p.v_min, [1, 10000])
        strict_range(p.v_max, [1, 10000])
        strict_discrete_set(p.polarity, [-1, 0, 1])
        self.write("WSSCANPARAM {},{},{},{},{},{:g},{:g},{}".format(*p))
        self.check_set_errors()

    # ------------------------------------------------------------------
    # Measurements
    # ------------------------------------------------------------------
    sheath_flow = Instrument.measurement("RMSHFLOW", "Measure the sheath flow in L/min (float).")
    voltage = Instrument.measurement("RMHV", "Measure the DMA high voltage in V (float).")
    sheath_temperature = Instrument.measurement(
        "RMSHTEMP", "Measure the sheath flow temperature in °C (float).")
    sheath_pressure = Instrument.measurement(
        "RMSHFAP", "Measure the sheath absolute pressure in kPa (float).")
    sheath_humidity = Instrument.measurement(
        "RMSHRH", "Measure the sheath relative humidity in % (float).")
    case_temperature = Instrument.measurement(
        "RMCASETEMP", "Measure the case temperature in °C (float).")
    impactor_pressure_drop = Instrument.measurement(
        "RMIMPDP", "Measure the impactor differential pressure in kPa (float).")
    impactor_flow = Instrument.measurement(
        "RMIMPFLOW", "Measure the impactor flow (float). Needs a 3082-compatible impactor.")

    status = Instrument.measurement("RMSTATUS", "Get the status bit field (int).", cast=int)
    errors = Instrument.measurement(
        "RMERRORS", "Get the classifier error bit field (int), see :attr:`error_messages`.",
        cast=int)
    detector_errors = Instrument.measurement(
        "RMDETERRORS", "Get the detector error bit field (int).", cast=int)

    @property
    def error_messages(self):
        """Get the active classifier and detector errors as a list of strings."""
        return (_decode_bits(self.errors, CLASSIFIER_ERRORS)
                + ["Detector: " + e for e in _decode_bits(self.detector_errors,
                                                          DETECTOR_ERRORS)])

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def start_scan(self):
        """Start an SMPS scan (DOSCAN)."""
        return self._do("DOSCAN")

    def abort_scan(self):
        """Stop an SMPS scan (DOABORTSCAN)."""
        return self._do("DOABORTSCAN")
