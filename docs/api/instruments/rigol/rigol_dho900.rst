#########################
Rigol DHO900 oscilloscope
#########################

.. currentmodule:: pymeasure.instruments.rigol.rigol_dho900

Driver for the Rigol DHO900 series 12-bit digital oscilloscopes
(:class:`RigolDHO914`, :class:`RigolDHO924`, :class:`RigolDHO914S`, and
:class:`RigolDHO924S`). The ``S`` variants include a built-in 25 MHz arbitrary
function generator (AFG) exposed via :class:`DHO900AFGChannel`.

.. note::

    Logic Analyzer functionality (digital channels ``D0``--``D15``) is
    currently not implemented in this driver.

Quick start
===========

The oscilloscope can be connected over USB-TMC or raw TCP/IP socket (port 5555).
Replace the serial number or IP address with the one for your instrument:

.. code-block:: python

    from pymeasure.instruments.rigol import RigolDHO924S

    # USB-TMC connection
    resource = "USB0::6833::1100::DHO9S262302180::0::INSTR"
    # Or raw TCP/IP socket connection (port 5555)
    # resource = "TCPIP::192.168.1.24::5555::SOCKET"

    with RigolDHO924S(resource) as scope:
        # Configure analog channel 1
        scope.ch_1.display_enabled = True
        scope.ch_1.coupling = "DC"
        scope.ch_1.probe = 10
        scope.ch_1.scale = 0.5  # V/div

        # Auto-configure and acquire a waveform
        scope.autoset()
        time_axis, voltage = scope.get_waveform(channel=1)

Memory depth and waveform acquisition
=====================================

Use :attr:`~RigolDHO900.acquisition_memory_depth` to configure the number of
waveform points stored per trigger (``"AUTO"`` or discrete values up to
50 Mpts with 1 channel, 25 Mpts with 2 channels, or 10 Mpts with 3--4
channels). Setting ``"AUTO"`` lets the oscilloscope choose the depth
automatically based on the active channels and sample rate.

By default, :meth:`~pymeasure.instruments.rigol.DHOBase.get_waveform` uses
``mode="NORM"`` and returns 1,000 screen points even while running. To read
the full internal memory capture, call
:meth:`~pymeasure.instruments.rigol.DHOBase.stop` first and pass
``mode="MAX"`` or ``mode="RAW"``:

.. code-block:: python

    scope.run()
    t, v = scope.get_waveform(channel=1)  # NORM mode: 1,000 screen points

    scope.acquisition_memory_depth = "AUTO"  # e.g. 625.00 kpts shown on screen
    scope.stop()
    t, v = scope.get_waveform(channel=1, mode="MAX")  # 625,000 memory points

Supported ``mode`` values for :meth:`~pymeasure.instruments.rigol.DHOBase.get_waveform`:

- ``"NORM"``: Reads the 1,000 waveform points currently displayed on screen
  (works in both Run and Stop states).
- ``"MAX"``: Reads the full waveform stored in internal memory when stopped
  (on the instrument itself, ``MAX`` falls back to screen data while running).
- ``"RAW"``: Reads the full waveform directly from internal memory (only
  valid in the Stop state).

Because :meth:`~pymeasure.instruments.rigol.DHOBase.get_waveform` requires the
oscilloscope to be stopped before reading in either ``"MAX"`` or ``"RAW"``
mode, both modes return the same full-memory waveform data in this driver.

API reference
=============

.. autoclass:: RigolDHO900
    :members:
    :show-inheritance:
    :inherited-members: Instrument, CommonBase
    :exclude-members: WaveformPreamble

.. autoclass:: RigolDHO914
    :members:
    :show-inheritance:

.. autoclass:: RigolDHO924
    :members:
    :show-inheritance:

.. autoclass:: RigolDHO914S
    :members:
    :show-inheritance:

.. autoclass:: RigolDHO924S
    :members:
    :show-inheritance:

.. autoclass:: DHO900Channel
    :members:
    :show-inheritance:
    :inherited-members: Channel, CommonBase

.. autoclass:: DHO900AFGChannel
    :members:
    :show-inheritance:
