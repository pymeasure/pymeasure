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
from collections.abc import Iterable
from enum import IntFlag, StrEnum, auto

from pyvisa.constants import Parity, StopBits

from pymeasure.instruments import AdapterType, IEEE4882Mixin, Instrument
from pymeasure.instruments.validators import strict_discrete_set, strict_range

log = logging.getLogger(__name__)
log.addHandler(logging.NullHandler())

# Status and error registers (manual sec. 5.1.4.2.2 and 5.1.4.3) ------------------------------


class OperationStatus(IntFlag):
    """Bits of the operational status register (``OPST?``)."""

    COMPLIANCE = auto()
    RAMP_DONE = auto()
    PSH_STABLE = auto()


class HardwareError(IntFlag):
    """Bits of the hardware error register (first field of ``ERST?``). All are fatal."""

    TEMPERATURE_FAULT = auto()
    LOW_LINE_VOLTAGE = auto()
    OUTPUT_OVER_CURRENT = auto()
    OUTPUT_OVER_VOLTAGE = auto()
    OUTPUT_CONTROL_FAILURE = auto()
    DAC_PROCESSOR_NOT_RESPONDING = auto()


class OperationalError(IntFlag):
    """Bits of the operational error register (second field of ``ERST?``)."""

    CALIBRATION_ERROR = auto()
    EXTERNAL_CURRENT_PROGRAM_ERROR = auto()
    HIGH_LINE_VOLTAGE = auto()
    TEMPERATURE_HIGH = auto()
    REMOTE_INHIBIT_DETECTED = auto()
    MAGNET_QUENCH_DETECTED = auto()
    MAGNET_DISCHARGING_THROUGH_CROWBAR = auto()


class PSHError(IntFlag):
    """Bits of the persistent switch heater error register (third field of ``ERST?``).
    All are fatal."""

    OPEN_CIRCUIT = auto()
    SHORT_CIRCUIT = auto()


#: Operational errors that abort a ramp. All hardware errors and both PSH errors are fatal.
FATAL_OPERATIONAL_ERRORS = (
    OperationalError.REMOTE_INHIBIT_DETECTED
    | OperationalError.MAGNET_QUENCH_DETECTED
    | OperationalError.MAGNET_DISCHARGING_THROUGH_CROWBAR
)


class HeaterState(StrEnum):
    """State of the persistent switch heater as reported by ``PSH?``."""

    OFF = "off"
    ON = "on"
    WARMING = "warming"
    COOLING = "cooling"


_HEATER_STATE_CODES = {
    HeaterState.OFF: 0,
    HeaterState.ON: 1,
    HeaterState.WARMING: 2,
    HeaterState.COOLING: 3,
}


class MagnetFaultError(RuntimeError):
    """Raised when the supply reports a fatal hardware, operational or PSH error.

    :param message: Error message.
    :param errors: The active error flags (members of :class:`.HardwareError`,
        :class:`.OperationalError` and :class:`.PSHError`).
    """

    def __init__(self, message, errors=()):
        super().__init__(message)
        self.errors = list(errors)


def _is_fatal(error):
    """Whether a single error flag aborts operation: all hardware and PSH errors, and the
    operational errors in :data:`.FATAL_OPERATIONAL_ERRORS`."""
    if isinstance(error, OperationalError):
        return error in FATAL_OPERATIONAL_ERRORS
    return True


def _names(errors: Iterable[IntFlag]) -> str:
    """Comma-separated member names of single-bit error flags."""
    return ", ".join(str(error.name) for error in errors)


def _limits_validator(value, values):
    """Validate ``(current, voltage, rate)`` for ``LIMIT``, each against its range in
    ``values``; returns a tuple for the three-value command."""
    if len(value) != 3:
        raise ValueError(f"Expected (current, voltage, rate), got {value!r}")
    return tuple(strict_range(v, list(r)) for v, r in zip(value, values))


def heater_interlocked_range(value, values):
    """Validator for the field setpoint: ``values`` is ``None`` while the heater is not on."""
    if values is None:
        raise ValueError(
            "Persistent switch heater interlock: the heater is not on, refusing to "
            "change the field setpoint."
        )
    return strict_range(value, values)


class LakeShore625(IEEE4882Mixin, Instrument):
    """Lake Shore Model 625 superconducting magnet power supply.

    :param adapter: PyVISA resource name or adapter instance.
    :param name: Instrument name.
    :param field_limit: Largest absolute field setpoint the driver accepts, a positive number in
        the supply's field units; setpoints in ``[-field_limit, field_limit]`` are allowed. Set
        it to your magnet's rating; the default (6) is not a property of the supply.
    :param kwargs: Passed to :class:`~pymeasure.instruments.Instrument`. Serial settings
        (9600 baud, 7 data bits, odd parity, 1 stop bit) are applied only to ASRL resources.

    All field values (:attr:`field`, :attr:`field_setpoint`, ``field_limit`` and the arguments
    of :meth:`set_field_blocking`) are in the field units configured on the supply, tesla or
    kilogauss; check them with :attr:`field_units`.

    .. code-block:: python

        magnet = LakeShore625("ASRL3::INSTR")
        magnet.heater_enabled = True
        magnet.wait_for_heater(enabled=True)
        magnet.set_field_blocking(1.0)
    """

    #: Delay (s) between writing ``OPST?`` and reading it during a blocking ramp.
    ramp_status_query_delay = 0.5

    def __init__(
        self,
        adapter: AdapterType,
        name: str = "Lake Shore 625 magnet power supply",
        field_limit: float = 6.0,
        **kwargs,
    ):
        asrl = {"baud_rate": 9600, "data_bits": 7, "parity": Parity.odd, "stop_bits": StopBits.one}
        asrl.update(kwargs.pop("asrl", {}))
        kwargs.setdefault("write_termination", "\r\n")
        kwargs.setdefault("read_termination", "\r\n")
        kwargs.setdefault("timeout", 3000)
        if field_limit <= 0:
            raise ValueError(f"field_limit must be positive, got {field_limit!r}")
        super().__init__(adapter, name, asrl=asrl, **kwargs)
        self._field_range = [-field_limit, field_limit]
        self._field_setpoint_values = None  # locked until a PSH? query reports HeaterState.ON
        self._last_error_registers = None

    @property
    def options(self):
        """Get the device options; not supported, the Model 625 has no ``*OPT?`` command."""
        raise NotImplementedError("The LakeShore Model 625 does not implement *OPT?.")

    # Measurements -----------------------------------------------------------------------------

    current = Instrument.measurement("RDGI?", """Measure the output current in A.""")

    voltage = Instrument.measurement("RDGV?", """Measure the output voltage in V.""")

    field = Instrument.measurement(
        "RDGF?",
        """Measure the output field in the configured field units (field constant times output
        current).""",
    )

    field_units = Instrument.measurement(
        "FLDS?",
        """Get the field units and field constant as a tuple (``"T"`` or ``"kG"``, constant in
        field units per A). Set them on the supply's front panel.""",
        get_process_list=lambda v: ({0: "T", 1: "kG"}[int(v[0])], float(v[1])),
    )

    heater_parameters = Instrument.measurement(
        "PSHS?",
        """Get the persistent switch heater parameters [enabled, current in mA, delay in s].""",
        get_process_list=list,
    )

    error_status = Instrument.measurement(
        "ERST?",
        """Get the error registers as a tuple of :class:`.HardwareError`,
        :class:`.OperationalError` and :class:`.PSHError` flags.""",
        cast=int,
        get_process_list=lambda v: (HardwareError(v[0]), OperationalError(v[1]), PSHError(v[2])),
    )

    operation_status = Instrument.measurement(
        "OPST?",
        """Get the operational status register (:class:`.OperationStatus` flags).""",
        cast=int,
        get_process=OperationStatus,
    )

    # Controls ---------------------------------------------------------------------------------

    current_setpoint = Instrument.control(
        "SETI?",
        "SETI %g",
        """Control the output current setpoint in A (no heater interlock).""",
        validator=strict_range,
        values=[-60.1, 60.1],
        check_set_errors=True,
    )

    ramp_rate = Instrument.control(
        "RATE?",
        "RATE %g",
        """Control the output current ramp rate in A/s.""",
        validator=strict_range,
        values=[0.0001, 99.999],
        check_set_errors=True,
    )

    limits = Instrument.control(
        "LIMIT?",
        "LIMIT %g,%g,%g",
        """Control the output limits as a tuple (current limit in A, compliance voltage limit
        in V, ramp rate limit in A/s). All three values are set together.""",
        validator=_limits_validator,
        values=((0.0, 60.1), (0.1, 5.0), (0.0001, 99.999)),
        get_process_list=tuple,
        check_set_errors=True,
    )

    _field_setpoint = Instrument.control(
        "SETF?",
        "SETF %g",
        """Control the field setpoint without querying the heater; locked by the last known
        heater state.""",
        validator=heater_interlocked_range,
        values=None,
        dynamic=True,
        check_set_errors=True,
    )

    _heater_state = Instrument.measurement(
        "PSH?",
        """Get the persistent switch heater state without updating the interlock.""",
        values=_HEATER_STATE_CODES,
        map_values=True,
    )

    _heater_enabled = Instrument.setting(
        "PSH %d",
        """Set the persistent switch heater on or off without updating the interlock.""",
        validator=strict_discrete_set,
        values={True: 1, False: 0},
        map_values=True,
        check_set_errors=True,
    )

    @property
    def heater_state(self):
        """Get the persistent switch heater state (:class:`.HeaterState`: off, on, warming or
        cooling). Every read updates the field setpoint interlock, which is unlocked only while
        the state is :attr:`.HeaterState.ON`."""
        state = HeaterState(self._heater_state)
        self._field_setpoint_values = self._field_range if state == HeaterState.ON else None
        return state

    @property
    def heater_enabled(self):
        """Control whether the persistent switch heater is enabled (bool).

        Reading returns True while the heater is powered, i.e. in the states on and warming
        (see :attr:`heater_state` for the full state). Setting False locks the field setpoint
        immediately; setting True leaves it locked until :attr:`heater_state` reports
        :attr:`.HeaterState.ON`, use :meth:`wait_for_heater` for that.
        """
        return self.heater_state in (HeaterState.ON, HeaterState.WARMING)

    @heater_enabled.setter
    def heater_enabled(self, enabled):
        if not enabled:
            # Lock before writing: the error check after PSH 0 may raise.
            self._field_setpoint_values = None
        self._heater_enabled = enabled

    @property
    def field_setpoint(self):
        """Control the field setpoint in the configured field units. Every write first queries
        the heater (PSH?) and is refused unless the heater is on."""
        return self._field_setpoint

    @field_setpoint.setter
    def field_setpoint(self, value):
        self.heater_state  # noqa: B018  (refreshes the interlock)
        self._field_setpoint = value

    # Methods ----------------------------------------------------------------------------------

    def stop_ramp(self):
        """Stop the output ramp; the supply holds the present current within 2 s."""
        self.write("STOP")

    def check_errors(self):
        """Read the error registers (:attr:`error_status`) and log the active errors.

        Fatal errors (all :class:`.HardwareError` and :class:`.PSHError` bits and the
        operational errors in :data:`.FATAL_OPERATIONAL_ERRORS`) are logged and raised as
        :class:`.MagnetFaultError`. Non-fatal errors are logged as warnings, once per change of
        the error registers, so that polling during a ramp does not repeat them.

        Called after setting a property with ``check_set_errors=True``, i.e. after every
        command that changes the output.

        :returns: List of active error flags (one member per set bit).
        :raises MagnetFaultError: If a fatal error is active.
        """
        registers = self.error_status
        errors = [error for register in registers for error in register]
        fatal = [error for error in errors if _is_fatal(error)]
        if fatal:
            message = f"{self.name}: {_names(errors)}"
            log.error(message)
            raise MagnetFaultError(message, errors)
        if errors and registers != self._last_error_registers:
            log.warning("%s: %s", self.name, _names(errors))
        self._last_error_registers = registers
        return errors

    def wait_for_heater(self, enabled=True, timeout_s=None, poll_s=1.0):
        """Block until the heater has settled on or off and the switch is stable.

        Settled means :attr:`heater_state` is on (``enabled=True``) or off (``enabled=False``)
        and :attr:`operation_status` has :attr:`.OperationStatus.PSH_STABLE` set.

        :param enabled: True to wait for the heater to be on, False for off.
        :param timeout_s: Timeout in s; default is twice the heater delay (PSHS?) plus 10 s.
        :param poll_s: Polling interval in s.
        :raises TimeoutError: If the state is not reached in time.
        """
        strict_discrete_set(enabled, [True, False])
        target = HeaterState.ON if enabled else HeaterState.OFF
        if timeout_s is None:
            timeout_s = 2 * self.heater_parameters[2] + 10
        start = time.perf_counter()
        while True:
            if self.heater_state == target and OperationStatus.PSH_STABLE in self.operation_status:
                return
            if time.perf_counter() - start > timeout_s:
                raise TimeoutError(f"{self.name}: heater not {target} after {timeout_s} s")
            time.sleep(poll_s)

    def set_field_blocking(
        self, field, timeout_s=None, stall_s=30.0, min_poll=0.5, max_poll=10.0, tolerance=1e-3
    ):
        """Ramp to ``field`` and block until the ramp is done.

        The ramp is done when OPST? has ramp done and PSH stable set and the measured field is
        within ``tolerance`` of the target. The target is the setpoint the supply accepted, read
        back with SETF? after writing it. The polling interval is half the estimated time
        to the target, clamped to [``min_poll``, ``max_poll``]; ``min_poll`` is used while the
        ramp rate is unknown.

        :param field: Target field in the configured field units.
        :param timeout_s: Overall timeout in s, including waiting for a warming heater (None: no
            overall timeout; a warming heater then gets the :meth:`wait_for_heater` default).
        :param stall_s: Stop if the field has not moved by more than ``tolerance`` for this
            long. A ramp slower than about ``tolerance / stall_s`` (0.002 field units per
            minute with the defaults, i.e. 2 mT/min in tesla) is therefore treated as stalled
            and stopped; raise ``stall_s`` for slow ramps.
        :param min_poll: Shortest polling interval in s.
        :param max_poll: Longest polling interval in s.
        :param tolerance: Field tolerance in the configured field units.
        :raises MagnetFaultError: On a fatal error before or during the ramp (no STOP sent).
        :raises TimeoutError: On a stall or timeout during the ramp (after sending STOP), or if
            the timeout expires before the ramp starts (nothing sent).
        :raises ValueError: If the heater interlock or the field range refuses the setpoint.
        """
        start = time.perf_counter()
        self.check_errors()
        if self.heater_state == HeaterState.WARMING:
            remaining = None if timeout_s is None else timeout_s - (time.perf_counter() - start)
            self.wait_for_heater(True, timeout_s=remaining)
        start_field = self.field
        if timeout_s is not None and time.perf_counter() - start > timeout_s:
            raise TimeoutError(
                f"{self.name}: timeout of {timeout_s} s expired before the ramp started"
            )
        self.field_setpoint = field
        field = self._field_setpoint  # the setpoint as accepted (rounded) by the supply
        log.info("%s: ramping field from %g to %g", self.name, start_field, field)
        ramp_start = time.perf_counter()
        last_t, last_b = ramp_start, start_field
        progress_t, progress_b = ramp_start, start_field
        done = OperationStatus.RAMP_DONE | OperationStatus.PSH_STABLE
        while True:
            status = OperationStatus(
                int(self.ask("OPST?", query_delay=self.ramp_status_query_delay))
            )
            b = self.field
            t = time.perf_counter()
            self.check_errors()
            if done in status and abs(b - field) <= tolerance:
                log.info("%s: field ramp finished in %.2f s", self.name, t - ramp_start)
                return
            if abs(b - progress_b) > tolerance:
                progress_t, progress_b = t, b
            if timeout_s is not None and t - start > timeout_s:
                self.stop_ramp()
                raise TimeoutError(
                    f"{self.name}: field ramp timed out after {t - start:.1f} s "
                    f"at {b} (target {field})"
                )
            if t - progress_t > stall_s:
                self.stop_ramp()
                raise TimeoutError(
                    f"{self.name}: field ramp stalled at {b} for "
                    f"{t - progress_t:.1f} s (target {field})"
                )
            rate = abs(b - last_b) / (t - last_t) if t > last_t else 0.0
            if rate > 0:
                interval = min(max(0.5 * abs(field - b) / rate, min_poll), max_poll)
            else:
                interval = min_poll
            last_t, last_b = t, b
            time.sleep(interval)
