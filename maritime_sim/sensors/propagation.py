"""First-order, parameterized free-space radar and seawater acoustic propagation."""

import math


def sound_speed(temperature_c=10.0, salinity_ppt=35.0, depth_m=10.0):
    """Mackenzie seawater sound-speed equation, m/s."""
    t, s, d = temperature_c, salinity_ppt, depth_m
    return (
        1448.96
        + 4.591 * t
        - 0.05304 * t * t
        + 0.0002374 * t**3
        + 1.34 * (s - 35)
        + 0.0163 * d
        + 1.675e-7 * d * d
        - 0.01025 * t * (s - 35)
        - 7.139e-13 * t * d**3
    )


def absorption_db_km(
    frequency_hz, temperature_c=10.0, salinity_ppt=35.0, depth_m=10.0, ph=8.0
):
    """Ainslie-McColm seawater absorption, dB/km, f in kHz."""
    f = frequency_hz / 1000.0
    t = temperature_c
    s = salinity_ppt
    d = depth_m / 1000
    f1 = 0.78 * math.sqrt(max(s, 0) / 35) * math.exp(t / 26)
    f2 = 42 * math.exp(t / 17)
    return (
        0.106 * f1 * f * f / (f1 * f1 + f * f) * math.exp((ph - 8) / 0.56)
        + 0.52
        * (1 + t / 43)
        * (s / 35)
        * f2
        * f
        * f
        / (f2 * f2 + f * f)
        * math.exp(-d / 6)
        + 0.00049 * f * f * math.exp(-(t / 27 + d / 17))
    )


def radar_snr_db(
    range_m,
    rcs_m2,
    frequency_hz=9.4e9,
    power_w=25,
    antenna_gain_dbi=30,
    bandwidth_hz=20e6,
    noise_figure_db=5,
    system_loss_db=6,
    temperature_k=290,
):
    """Monostatic radar equation divided by receiver thermal noise."""
    if range_m <= 0 or rcs_m2 <= 0:
        return -math.inf
    wavelength = 299792458 / frequency_hz
    gain = 10 ** (antenna_gain_dbi / 10)
    received = (
        power_w
        * gain
        * gain
        * wavelength
        * wavelength
        * rcs_m2
        / ((4 * math.pi) ** 3 * range_m**4 * 10 ** (system_loss_db / 10))
    )
    noise = 1.380649e-23 * temperature_k * bandwidth_hz * 10 ** (noise_figure_db / 10)
    return 10 * math.log10(max(received / noise, 1e-30))
