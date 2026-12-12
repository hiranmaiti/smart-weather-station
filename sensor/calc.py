"""Weather formulas (same as Part A design)."""
import math

P0_STD = 1013.25


def altitude_m(p_hpa, p0_hpa=P0_STD):
    return 44330.0 * (1.0 - (p_hpa / p0_hpa) ** (1.0 / 5.255))


def mslp_hpa(p_hpa, temp_c, elev_m):
    return p_hpa * (1.0 - (0.0065 * elev_m) / (temp_c + 0.0065 * elev_m + 273.15)) ** -5.257


def sat_vapour_hpa(temp_c):
    return 6.1094 * math.exp(17.625 * temp_c / (temp_c + 243.04))


def dew_point_c(temp_c, rh_pct):
    a, b = 17.625, 243.04
    rh_pct = max(min(rh_pct, 100.0), 0.1)
    g = math.log(rh_pct / 100.0) + a * temp_c / (b + temp_c)
    return b * g / (a - g)


def cloud_base_m(temp_c, dew_c):
    return 125.0 * (temp_c - dew_c)


def air_density(p_hpa, temp_c, rh_pct):
    rd, rv = 287.05, 461.5
    t_k = temp_c + 273.15
    pv = (rh_pct / 100.0) * sat_vapour_hpa(temp_c) * 100.0
    pd = p_hpa * 100.0 - pv
    return pd / (rd * t_k) + pv / (rv * t_k)


def correct_rh(rh_raw, t_raw, t_true):
    rh = rh_raw * sat_vapour_hpa(t_raw) / sat_vapour_hpa(t_true)
    return max(min(rh, 100.0), 0.0)


def correct_temp(t_sensor, t_cpu, factor):
    if factor <= 0:
        return t_sensor
    return t_sensor - (t_cpu - t_sensor) / factor


def tendency_label(delta_3h):
    if delta_3h is None:
        return "unknown"
    if delta_3h <= -1.6:
        return "falling"
    if delta_3h >= 1.6:
        return "rising"
    return "steady"


def tendency_rate(delta_3h):
    if delta_3h is None:
        return "unknown"
    d = abs(delta_3h)
    if d < 0.1:
        return "steady"
    if d <= 1.5:
        return "slow"
    if d <= 3.5:
        return "normal"
    if d <= 6.0:
        return "quick"
    return "very rapid"


ZAMBRETTI_TEXT = {
    1: "Settled fine", 2: "Fine weather", 3: "Fine, becoming less settled",
    4: "Fairly fine, showery later", 5: "Showery, becoming more unsettled",
    6: "Unsettled, rain later", 7: "Rain at times, worse later",
    8: "Rain at times, becoming very unsettled", 9: "Very unsettled, rain",
    10: "Settled fine", 11: "Fine weather", 12: "Fine, possibly showers",
    13: "Fairly fine, showers likely", 14: "Showery, bright intervals",
    15: "Changeable, some rain", 16: "Unsettled, rain at times",
    17: "Rain at frequent intervals", 18: "Very unsettled, rain",
    19: "Stormy, much rain",
    20: "Settled fine", 21: "Fine weather", 22: "Becoming fine",
    23: "Fairly fine, improving", 24: "Fairly fine, possibly showers early",
    25: "Showery early, improving", 26: "Changeable, mending",
    27: "Rather unsettled, clearing later", 28: "Unsettled, probably improving",
    29: "Unsettled, short fine intervals", 30: "Very unsettled, finer at times",
    31: "Stormy, possibly improving", 32: "Stormy, much rain",
}


def zambretti(mslp, delta_3h):
    trend = tendency_label(delta_3h)
    if trend == "falling":
        z = min(max(round(127 - 0.12 * mslp), 1), 9)
    elif trend == "rising":
        z = min(max(round(185 - 0.16 * mslp), 20), 32)
    else:
        z = min(max(round(144 - 0.13 * mslp), 10), 19)
    return {"code": int(z), "text": ZAMBRETTI_TEXT[int(z)], "trend": trend}
