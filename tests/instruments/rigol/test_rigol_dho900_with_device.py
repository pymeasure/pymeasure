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
"""Live hardware tests for Rigol DHO900S series oscilloscopes (DHO914S / DHO924S).

The ``scope`` fixture instantiates :class:`RigolDHO924S` and exercises the
built-in AFG channel, so an S-series model (DHO914S or DHO924S) is required.

Run against a connected instrument::

    pytest tests/instruments/rigol/test_rigol_dho900_with_device.py \
        --device-address "TCPIP0::192.168.1.100::5555::SOCKET"

To record real hardware communication and generate protocol tests using
:class:`pymeasure.generator.Generator`, set ``PYMEASURE_GENERATE_PROTOCOL=1``::

    PYMEASURE_GENERATE_PROTOCOL=1 pytest \
        tests/instruments/rigol/test_rigol_dho900_with_device.py \
        --device-address "TCPIP0::192.168.1.100::5555::SOCKET"

The generated protocol test file will be saved next to this file as
``test_rigol_dho900_generated.py`` for review.

Optionally connect a 10x CH1 probe to the front-panel 1 kHz / 3 Vpp
calibration output to run the calibration signal and waveform tests (the
fixture sets ``ch_1.probe = 10``). Those tests are skipped automatically if
no 1 kHz / 3 Vpp signal is detected on CH1.

Optionally connect a 10x CH2 probe to the built-in AFG output to run the
AFG loopback tests (the fixture sets ``ch_2.probe = 10``). Those tests are
skipped automatically if no AFG signal is detected on CH2.
"""

import math
import os
import time
from pathlib import Path

import numpy as np
import pytest

from pymeasure.generator import Generator
from pymeasure.instruments.rigol import RigolDHO924S

_GENERATING_PROTOCOL = os.environ.get("PYMEASURE_GENERATE_PROTOCOL") == "1"


@pytest.fixture(scope="module")
def scope(connected_device_address):
    """Connect to a real Rigol DHO924S; skip if --device-address is not given."""
    if _GENERATING_PROTOCOL:
        gen = Generator()
        instr = gen.instantiate(
            RigolDHO924S,
            connected_device_address,
            "rigol",
            adapter_kwargs={"timeout": 5000, "read_termination": "\n"},
        )
        gen.test_method("reset")
        yield instr
        output = Path(__file__).with_name("test_rigol_dho900_generated.py")
        gen.write_file(str(output))
    else:
        instr = RigolDHO924S(connected_device_address)
        instr.reset()
        instr.check_errors()  # Drain any pre-existing errors before tests run.

        orig_write = instr.write
        orig_read = instr.read
        checking = False
        last_query = None

        def _assert_no_errors(command):
            nonlocal checking
            checking = True
            try:
                errs = instr.check_errors()
                if errs:
                    raise AssertionError(f"Command {command!r} caused device errors: {errs}")
            finally:
                checking = False

        def checked_write(command, **kwargs):
            nonlocal last_query
            if not checking and last_query is not None:
                # A previous binary query (read via read_bytes) finished; check its errors
                # before issuing the next command.
                pending = last_query
                last_query = None
                _assert_no_errors(pending)
            orig_write(command, **kwargs)
            if checking:
                return
            header = command.strip().split()[0] if command.strip() else ""
            if header.endswith("?"):
                last_query = command
            else:
                _assert_no_errors(command)

        def checked_read(**kwargs):
            nonlocal last_query
            result = orig_read(**kwargs)
            if not checking and last_query is not None:
                cmd = last_query
                last_query = None
                _assert_no_errors(cmd)
            return result

        instr.write = checked_write
        instr.read = checked_read
        yield instr


# ================================================================== #
#  SYSTEM & IDENTIFICATION                                            #
# ================================================================== #


def test_id_and_version(scope):
    assert "DHO9" in scope.id
    assert isinstance(scope.version, str)
    assert len(scope.version) > 0


def test_beeper_and_lock(scope):
    orig_beep = scope.beeper
    scope.beeper = False
    assert scope.beeper is False
    scope.beeper = orig_beep

    scope.lock_fp_key = False
    assert scope.lock_fp_key is False


# ================================================================== #
#  DHO900 CHANNEL EXTENSIONS                                          #
# ================================================================== #


@pytest.mark.parametrize("ch_n", [1, 2, 3, 4])
def test_channel_bandwidth_limit(scope, ch_n):
    ch = getattr(scope, f"ch_{ch_n}")
    original = ch.bandwidth_limit
    ch.bandwidth_limit = "20M"
    assert ch.bandwidth_limit == "20M"
    ch.bandwidth_limit = "OFF"
    assert ch.bandwidth_limit == "OFF"
    ch.bandwidth_limit = original


@pytest.mark.parametrize("ch_n", [1, 2, 3, 4])
def test_channel_vernier(scope, ch_n):
    ch = getattr(scope, f"ch_{ch_n}")
    original = ch.vernier
    ch.vernier = True
    assert ch.vernier is True
    ch.vernier = False
    assert ch.vernier is False
    ch.vernier = original


def test_channel_position(scope):
    original = scope.ch_1.position
    scope.ch_1.position = 0.0
    assert scope.ch_1.position == pytest.approx(0.0, abs=1e-3)
    scope.ch_1.position = original


# ================================================================== #
#  ACQUISITION, TIMEBASE & TRIGGER EXTENSIONS                         #
# ================================================================== #


def test_acquisition_memory_depth(scope):
    original = scope.acquisition_memory_depth
    assert isinstance(original, int)

    scope.acquisition_memory_depth = 100_000
    depth_100k = scope.acquisition_memory_depth
    assert isinstance(depth_100k, int)
    assert depth_100k == 100_000

    scope.acquisition_memory_depth = 1_000
    depth_1k = scope.acquisition_memory_depth
    assert isinstance(depth_1k, int)
    assert depth_1k == 1_000

    scope.acquisition_memory_depth = "AUTO"
    depth_auto = scope.acquisition_memory_depth
    assert isinstance(depth_auto, int)
    assert depth_auto != 1_000

    scope.acquisition_memory_depth = original


def test_timebase_extensions(scope):
    orig_xy = scope.timebase_mode_xy
    scope.timebase_mode_xy = False
    assert scope.timebase_mode_xy is False
    scope.timebase_mode_xy = orig_xy

    orig_mode = scope.timebase_href_mode
    scope.timebase_href_mode = "CENT"
    assert scope.timebase_href_mode == "CENT"
    scope.timebase_href_mode = orig_mode

    orig_pos = scope.timebase_href_position
    scope.timebase_href_position = 0
    assert scope.timebase_href_position == 0
    scope.timebase_href_position = orig_pos


def test_trigger_pos(scope):
    assert isinstance(scope.trigger_pos, float)


# ================================================================== #
#  MEASUREMENTS EXTENSIONS                                            #
# ================================================================== #


def test_measurement_extensions(scope):
    orig_src = scope.measure_source
    scope.measure_source = "CHAN1"
    assert scope.measure_source == "CHAN1"
    scope.measure_source = orig_src

    orig_ams = scope.measure_all_of
    scope.measure_all_of = "OFF"
    assert scope.measure_all_of == "OFF"
    scope.measure_all_of = orig_ams

    orig_stat = scope.measure_statistic_enable
    scope.measure_statistic_enable = True
    assert scope.measure_statistic_enable is True
    scope.measure_statistic_reset()
    scope.measure_statistic_enable = orig_stat


# ================================================================== #
#  SCREEN CAPTURE                                                     #
# ================================================================== #


@pytest.mark.skipif(
    _GENERATING_PROTOCOL,
    reason="Binary screen capture is covered by dedicated protocol tests in test_rigol_dho900.py",
)
def test_capture_screen(scope, tmp_path):
    fn = tmp_path / "dho900_screen.png"
    try:
        scope.capture_screen(str(fn))
        assert scope.check_errors() == []
        assert fn.exists()
        data = fn.read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(data) > 100
    finally:
        fn.unlink(missing_ok=True)


# ================================================================== #
#  BUILT-IN AFG CHANNEL (DHO914S / DHO924S)                           #
# ================================================================== #


def test_afg_basic_waveform(scope):
    scope.afg.output_enabled = False
    assert scope.afg.output_enabled is False

    scope.afg.function = "SIN"
    assert scope.afg.function == "SIN"

    scope.afg.frequency = 1000.0
    assert scope.afg.frequency == pytest.approx(1000.0, rel=1e-3)

    scope.afg.phase = 0.0
    assert scope.afg.phase == pytest.approx(0.0, abs=1e-2)

    scope.afg.amplitude = 1.0
    assert scope.afg.amplitude == pytest.approx(1.0, rel=1e-2)

    scope.afg.offset = 0.0
    assert scope.afg.offset == pytest.approx(0.0, abs=1e-2)

    scope.afg.function = "SQU"
    scope.afg.square_duty_cycle = 50.0
    assert scope.afg.square_duty_cycle == pytest.approx(50.0, abs=1e-1)

    scope.afg.function = "RAMP"
    scope.afg.ramp_symmetry = 50.0
    assert scope.afg.ramp_symmetry == pytest.approx(50.0, abs=1e-1)

    scope.afg.function = "SIN"


def test_afg_modulation(scope):
    scope.afg.output_enabled = False
    scope.afg.function = "SIN"
    scope.afg.frequency = 10_000.0

    scope.afg.modulation_enabled = False
    assert scope.afg.modulation_enabled is False
    scope.afg.modulation_enabled = True
    assert scope.afg.modulation_enabled is True

    scope.afg.modulation_type = "AM"
    assert scope.afg.modulation_type == "AM"
    scope.afg.am_depth = 50.0
    assert scope.afg.am_depth == pytest.approx(50.0, abs=1e-1)
    scope.afg.am_frequency = 100.0
    assert scope.afg.am_frequency == pytest.approx(100.0, rel=1e-2)
    scope.afg.am_function = "SIN"
    assert scope.afg.am_function == "SIN"

    scope.afg.modulation_type = "FM"
    assert scope.afg.modulation_type == "FM"
    scope.afg.fm_deviation = 100.0
    assert scope.afg.fm_deviation == pytest.approx(100.0, rel=1e-2)
    scope.afg.fm_frequency = 100.0
    assert scope.afg.fm_frequency == pytest.approx(100.0, rel=1e-2)
    scope.afg.fm_function = "SIN"
    assert scope.afg.fm_function == "SIN"

    scope.afg.modulation_type = "PM"
    assert scope.afg.modulation_type == "PM"
    scope.afg.pm_deviation = 90.0
    assert scope.afg.pm_deviation == pytest.approx(90.0, abs=1e-1)
    scope.afg.pm_frequency = 100.0
    assert scope.afg.pm_frequency == pytest.approx(100.0, rel=1e-2)
    scope.afg.pm_function = "SIN"
    assert scope.afg.pm_function == "SIN"

    scope.afg.modulation_enabled = False


# ================================================================== #
#  CALIBRATION SIGNAL & WAVEFORM (OPTIONAL PROBE CONNECTION)          #
# ================================================================== #


def _measure_valid(scope, item, channel, retries=5, delay=0.2):
    """Query a measurement item, retrying briefly while the scope returns NaN/9.9e37."""
    val = float("nan")
    for _ in range(retries):
        val = scope.measure(item, channel=channel)
        if not math.isnan(val) and abs(val) < 1e37:
            return val
        time.sleep(delay)
    return val


@pytest.fixture(scope="module")
def cal_signal_scope(scope):
    """Ensure CH1 sees the front-panel 1 kHz / 3 Vpp calibration square wave.

    Skips dependent tests automatically if no calibration signal is detected
    or when recording protocol tests (waveform/NaN replay is covered by
    dedicated unit tests).
    """
    if _GENERATING_PROTOCOL:
        pytest.skip("Calibration signal tests are excluded from protocol generation")

    original_probe = scope.ch_1.probe
    scope.ch_1.probe = 10
    scope.ch_1.display_enabled = True
    scope.run()
    try:
        scope.autoset()
    except AssertionError as err:
        scope.ch_1.probe = original_probe
        if "-200" in str(err):
            pytest.skip("AUTOSET failed (-200); CH1 probe not connected to calibration output")
        raise
    time.sleep(2.0)

    vpp = _measure_valid(scope, "VPP", channel=1)
    freq = _measure_valid(scope, "FREQ", channel=1)
    if (
        math.isnan(vpp)
        or math.isnan(freq)
        or not (0.5 < vpp < 10.0)
        or not (500.0 < freq < 2000.0)
    ):
        scope.ch_1.probe = original_probe
        pytest.skip(
            "CH1 probe not connected to front-panel 1 kHz / 3 Vpp calibration output "
            f"(measured VPP={vpp}, FREQ={freq})"
        )
    yield scope
    scope.ch_1.probe = original_probe


def test_calibration_signal_measurements(cal_signal_scope):
    vpp = _measure_valid(cal_signal_scope, "VPP", channel=1)
    freq = _measure_valid(cal_signal_scope, "FREQ", channel=1)
    assert vpp == pytest.approx(3.0, rel=0.15)
    assert freq == pytest.approx(1000.0, rel=0.05)


def test_calibration_signal_waveform(cal_signal_scope):
    cal_signal_scope.stop()
    try:
        t_norm, v_norm = cal_signal_scope.get_waveform(channel=1, mode="NORM", fmt="BYTE")
        assert len(t_norm) == len(v_norm) == 1000
        assert (v_norm.max() - v_norm.min()) == pytest.approx(3.0, rel=0.25)

        t_raw, v_raw = cal_signal_scope.get_waveform(channel=1, mode="RAW", fmt="BYTE")
        assert len(t_raw) == len(v_raw)
        assert len(t_raw) > 1000
        assert (v_raw.max() - v_raw.min()) == pytest.approx(3.0, rel=0.25)
    finally:
        cal_signal_scope.run()


# ================================================================== #
#  AFG LOOPBACK TO CH2 (OPTIONAL PROBE CONNECTION)                    #
# ================================================================== #


@pytest.fixture(scope="module")
def afg_loopback_scope(scope):
    """Verify the built-in AFG output is connected to CH2 via a 10x probe.

    Skips dependent tests automatically if no 1 kHz AFG signal is detected on CH2
    or when recording protocol tests.
    """
    if _GENERATING_PROTOCOL:
        pytest.skip("AFG loopback tests are excluded from protocol generation")

    orig_probe = scope.ch_2.probe
    orig_disp = scope.ch_2.display_enabled
    orig_trig_src = scope.trigger_source

    try:
        scope.ch_2.probe = 10
        scope.ch_2.coupling = "DC"
        scope.ch_2.display_enabled = True
        scope.ch_2.scale = 1.0
        scope.ch_2.offset = 0.0
        scope.timebase_scale = 2e-4
        scope.trigger_source = "CHAN2"
        scope.trigger_level = 0.0
        scope.run()

        scope.afg.modulation_enabled = False
        scope.afg.function = "SIN"
        scope.afg.frequency = 1000.0
        scope.afg.amplitude = 2.0
        scope.afg.offset = 0.0
        scope.afg.phase = 0.0
        scope.afg.output_enabled = True
        time.sleep(0.8)

        vpp = _measure_valid(scope, "VPP", channel=2)
        freq = _measure_valid(scope, "FREQ", channel=2)
        if (
            math.isnan(vpp)
            or math.isnan(freq)
            or not (0.5 < vpp < 6.0)
            or not (800.0 < freq < 1200.0)
        ):
            pytest.skip(
                "AFG output not connected to CH2 via 10x probe "
                f"(measured VPP={vpp}, FREQ={freq})"
            )

        yield scope
    finally:
        # Always disable AFG output first before restoring remaining state.
        try:
            scope.afg.output_enabled = False
        finally:
            scope.afg.modulation_enabled = False
            scope.ch_2.probe = orig_probe
            scope.ch_2.display_enabled = orig_disp
            scope.trigger_source = orig_trig_src


def test_afg_loopback_output_and_basic_params(afg_loopback_scope):
    scope = afg_loopback_scope
    scope.afg.modulation_enabled = False
    scope.afg.function = "SIN"
    scope.afg.frequency = 1000.0
    scope.afg.amplitude = 1.0
    scope.afg.offset = 0.0
    scope.afg.phase = 90.0
    scope.afg.output_enabled = True
    scope.timebase_scale = 2e-4
    time.sleep(0.6)

    vpp_1v = _measure_valid(scope, "VPP", channel=2)
    freq_1k = _measure_valid(scope, "FREQ", channel=2)
    vavg_0 = _measure_valid(scope, "VAVG", channel=2)
    assert freq_1k == pytest.approx(1000.0, rel=0.05)

    scope.afg.amplitude = 2.0
    scope.afg.frequency = 5000.0
    scope.afg.offset = 0.5
    time.sleep(0.6)

    vpp_2v = _measure_valid(scope, "VPP", channel=2)
    freq_5k = _measure_valid(scope, "FREQ", channel=2)
    vavg_pos = _measure_valid(scope, "VAVG", channel=2)
    assert vpp_2v == pytest.approx(2.0 * vpp_1v, rel=0.15)
    assert freq_5k == pytest.approx(5000.0, rel=0.05)
    assert vavg_pos - vavg_0 > 0.3

    scope.afg.output_enabled = False
    time.sleep(0.6)
    vpp_off = scope.measure("VPP", channel=2)
    assert math.isnan(vpp_off) or vpp_off < 0.25 * vpp_1v
    scope.afg.output_enabled = True


def test_afg_loopback_waveforms(afg_loopback_scope):
    scope = afg_loopback_scope
    scope.afg.modulation_enabled = False
    scope.afg.frequency = 1000.0
    scope.afg.amplitude = 2.0
    scope.afg.offset = 0.0
    scope.afg.output_enabled = True
    scope.timebase_scale = 2e-4

    # Square wave + duty cycle
    scope.afg.function = "SQU"
    scope.afg.square_duty_cycle = 30.0
    time.sleep(0.6)
    pdut_low = _measure_valid(scope, "PDUT", channel=2)

    scope.afg.square_duty_cycle = 70.0
    time.sleep(0.6)
    pdut_high = _measure_valid(scope, "PDUT", channel=2)
    assert pdut_high > pdut_low * 1.8

    # Ramp wave + symmetry
    scope.afg.function = "RAMP"
    scope.afg.ramp_symmetry = 20.0
    time.sleep(0.6)
    rise_20 = _measure_valid(scope, "RTIM", channel=2)
    fall_20 = _measure_valid(scope, "FTIM", channel=2)
    assert rise_20 < fall_20

    scope.afg.ramp_symmetry = 80.0
    time.sleep(0.6)
    rise_80 = _measure_valid(scope, "RTIM", channel=2)
    fall_80 = _measure_valid(scope, "FTIM", channel=2)
    assert rise_80 > fall_80

    # DC offset
    scope.afg.function = "DC"
    scope.afg.offset = 1.0
    time.sleep(0.6)
    vavg_dc = _measure_valid(scope, "VAVG", channel=2)
    vpp_dc = _measure_valid(scope, "VPP", channel=2)
    assert vavg_dc > 0.5
    assert vpp_dc < 0.4

    # Noise
    scope.afg.function = "NOIS"
    scope.afg.amplitude = 2.0
    scope.afg.offset = 0.0
    time.sleep(0.6)
    vpp_noise = _measure_valid(scope, "VPP", channel=2)
    assert vpp_noise > 0.5


def _measure_period_spread(scope, channel):
    """Capture a NORM waveform and return peak-to-peak spread of rising zero-crossing periods."""
    scope.stop()
    try:
        t, v = scope.get_waveform(channel=channel, mode="NORM", fmt="BYTE")
    finally:
        scope.run()
    mid = 0.5 * (float(v.max()) + float(v.min()))
    crossings = np.where((v[:-1] < mid) & (v[1:] >= mid))[0]
    assert len(crossings) >= 4
    dt = float(t[1] - t[0])
    # Linearly interpolate sub-sample crossing times.
    frac = (mid - v[crossings]) / np.maximum(v[crossings + 1] - v[crossings], 1e-12)
    times = (crossings + frac) * dt
    periods = np.diff(times)
    return float(periods.max() - periods.min())


def test_afg_loopback_modulation(afg_loopback_scope):
    scope = afg_loopback_scope
    scope.afg.function = "SIN"
    scope.afg.frequency = 10_000.0
    scope.afg.amplitude = 2.0
    scope.afg.offset = 0.0
    scope.afg.output_enabled = True

    # Baseline unmodulated measurements
    scope.afg.modulation_enabled = False
    scope.timebase_scale = 2e-3
    time.sleep(0.6)
    vpp_base = _measure_valid(scope, "VPP", channel=2)
    vrms_base = _measure_valid(scope, "VRMS", channel=2)
    assert vpp_base > 0.5

    scope.timebase_scale = 2e-4
    time.sleep(0.6)
    period_spread_base = _measure_period_spread(scope, channel=2)

    scope.afg.modulation_enabled = True

    # AM: envelope modulation increases VPP/VRMS crest factor vs unmodulated sine
    scope.timebase_scale = 2e-3
    scope.afg.modulation_type = "AM"
    scope.afg.am_depth = 80.0
    scope.afg.am_frequency = 200.0
    scope.afg.am_function = "SIN"
    time.sleep(0.6)
    vpp_am = _measure_valid(scope, "VPP", channel=2)
    vrms_am = _measure_valid(scope, "VRMS", channel=2)
    assert vpp_am > 0.5
    assert (vpp_am / vrms_am) > (vpp_base / vrms_base) * 1.15

    # FM: frequency deviation widens instantaneous period spread vs unmodulated sine
    scope.timebase_scale = 2e-4
    scope.afg.modulation_type = "FM"
    scope.afg.fm_deviation = 2000.0
    scope.afg.fm_frequency = 500.0
    scope.afg.fm_function = "SIN"
    time.sleep(0.6)
    assert _measure_valid(scope, "VPP", channel=2) > 0.5
    assert _measure_period_spread(scope, channel=2) > period_spread_base * 2.0

    # PM: phase modulation widens instantaneous period spread vs unmodulated sine
    scope.afg.modulation_type = "PM"
    scope.afg.pm_deviation = 180.0
    scope.afg.pm_frequency = 500.0
    scope.afg.pm_function = "SIN"
    time.sleep(0.6)
    assert _measure_valid(scope, "VPP", channel=2) > 0.5
    assert _measure_period_spread(scope, channel=2) > period_spread_base * 2.0

    scope.afg.modulation_enabled = False
