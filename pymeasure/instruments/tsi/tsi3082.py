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
from enum import IntFlag
from typing import NamedTuple

from pymeasure.instruments import Instrument
from pymeasure.instruments.validators import (
    strict_discrete_set,
    strict_range,
)

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())


class ClassifierErrors(IntFlag):
    """Bits of :attr:`TSI3082.errors` (manual Table C-2, RMERRORS)."""

    IMPACTOR_MISSING = 1 << 0
    IMPACTOR_UNEXPECTED = 1 << 2
    IMPACTOR_PRESSURE_HIGH = 1 << 3
    NO_DMA = 1 << 4
    SHEATH_FLOW_HIGH = 1 << 5
    HIGH_VOLTAGE_OUT_OF_RANGE = 1 << 6
    SELF_TEST_FAILED = 1 << 7
    CASE_TEMPERATURE = 1 << 8
    NEUTRALIZER_CONFLICT = 1 << 9
    XRAY_RUNTIME = 1 << 10
    CORRUPT_DETECTOR_DATA = 1 << 11
    ABSOLUTE_PRESSURE = 1 << 16
    BLOWER_OVERCURRENT = 1 << 18
    EFFICIENCY_FILE = 1 << 19
    CHARGE_CORRECTION_FILE = 1 << 20
    DATA_LOGGING = 1 << 21
    DETECTOR_FIRMWARE = 1 << 24
    SHEATH_FLOW_STABILIZING = 1 << 25


class DetectorErrors(IntFlag):
    """Bits of :attr:`TSI3082.detector_errors` (manual Table C-2, RMDETERRORS)."""

    ABSOLUTE_PRESSURE = 1 << 0
    WATER_SEPARATOR_TEMPERATURE = 1 << 1
    SATURATOR_TEMPERATURE = 1 << 2
    CONDENSER_TEMPERATURE = 1 << 3
    OPTICS_TEMPERATURE = 1 << 4
    GROWTH_TUBE_TEMPERATURE = 1 << 5
    INLET_FLOW_RATE = 1 << 6
    AEROSOL_FLOW_RATE = 1 << 7
    LASER_CURRENT = 1 << 8
    LIQUID_LEVEL = 1 << 9
    CONCENTRATION = 1 << 10
    INLET_TEMPERATURE = 1 << 11
    VACUUM_LEVEL = 1 << 12
    PULSE_HEIGHT = 1 << 13
    PHOTOMETRIC_MODE = 1 << 14
    NOZZLE_PRESSURE = 1 << 15


_CLASSIFIER_ERROR_TEXT = {
    ClassifierErrors.IMPACTOR_MISSING: "Impactor delta pressure > 5 cm H2O but no impactor present",
    ClassifierErrors.IMPACTOR_UNEXPECTED: (
        "Impactor delta pressure < 5 cm H2O but impactor is present"),
    ClassifierErrors.IMPACTOR_PRESSURE_HIGH: "Impactor dP > 9.75 kPa",
    ClassifierErrors.NO_DMA: "No DMA detected",
    ClassifierErrors.SHEATH_FLOW_HIGH: (
        "Sheath flow rate 2% greater than setpoint for longer than 30 s"),
    ClassifierErrors.HIGH_VOLTAGE_OUT_OF_RANGE: "High voltage outside range of setpoint",
    ClassifierErrors.SELF_TEST_FAILED: "Built-in self-test failed",
    ClassifierErrors.CASE_TEMPERATURE: "Case temperature > 50 °C or < 5 °C",
    ClassifierErrors.NEUTRALIZER_CONFLICT: "X-ray and radioactive neutralizer both installed",
    ClassifierErrors.XRAY_RUNTIME: "X-ray runtime hours too high",
    ClassifierErrors.CORRUPT_DETECTOR_DATA: "Corrupt detector data",
    ClassifierErrors.ABSOLUTE_PRESSURE: "Absolute pressure sensor < 17 kPa or > 128 kPa",
    ClassifierErrors.BLOWER_OVERCURRENT: "Blower over current",
    ClassifierErrors.EFFICIENCY_FILE: "Detector efficiency file missing or not monotonic",
    ClassifierErrors.CHARGE_CORRECTION_FILE: "Charge correction file missing",
    ClassifierErrors.DATA_LOGGING: "Data logging error",
    ClassifierErrors.DETECTOR_FIRMWARE: "Detector firmware not supported",
    ClassifierErrors.SHEATH_FLOW_STABILIZING: (
        "Sheath flow rate is stabilizing from a setpoint change"),
}


def _flag_texts(flags, texts):
    return [texts[flag] for flag in texts if flag in flags]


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
    after each write. The instrument answers ``ERROR`` if it does not understand the
    command or its parameter, which raises a :class:`ValueError`.

    :param adapter: pyvisa resource name or :class:`~pymeasure.adapters.Adapter`.
    :param name: instrument name.
    """

    def __init__(self, adapter, name="TSI 3082 Electrostatic Classifier", **kwargs):
        super().__init__(
            adapter,
            name,
            write_termination="\r",
            read_termination="\r\n",
            timeout=3000,
            **kwargs,
        )

    def read(self, **kwargs):
        """Read a reply.

        :raises ValueError: if the instrument replies ``ERROR``, i.e. it did not
            understand the command or its parameter.
        """
        reply = super().read(**kwargs)
        if reply.upper().startswith("ERROR"):
            raise ValueError(f"{self.name} rejected the command (invalid syntax or parameter)")
        return reply

    def check_set_errors(self):
        """Consume the reply to a write command, raising :class:`ValueError` on ``ERROR``.

        The 3082 echoes the accepted value (or ``PARAMETER SENT``).
        """
        reply = self.read()
        log.debug("%s write reply: %r", self.name, reply)
        return []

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

    polarity_positive_enabled = Instrument.control(
        "RSHVPOL", "WSHVPOL %d",
        """Control the high-voltage polarity (bool, True means positive, False negative).""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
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
        "RMERRORS", "Get the classifier errors (:class:`ClassifierErrors`).",
        cast=int, get_process=ClassifierErrors)
    detector_errors = Instrument.measurement(
        "RMDETERRORS", "Get the detector errors (:class:`DetectorErrors`).",
        cast=int, get_process=DetectorErrors)

    @property
    def error_messages(self):
        """Get the active classifier and detector errors as a list of strings."""
        classifier_errors = self.errors
        detector_errors = self.detector_errors
        return _flag_texts(classifier_errors, _CLASSIFIER_ERROR_TEXT) + [
            "Detector: " + flag.name.replace("_", " ").capitalize()
            for flag in DetectorErrors
            if flag in detector_errors
        ]

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def start_scan(self):
        """Start an SMPS scan (DOSCAN)."""
        self.write("DOSCAN")
        self.check_set_errors()

    def abort_scan(self):
        """Stop an SMPS scan (DOABORTSCAN)."""
        self.write("DOABORTSCAN")
        self.check_set_errors()
