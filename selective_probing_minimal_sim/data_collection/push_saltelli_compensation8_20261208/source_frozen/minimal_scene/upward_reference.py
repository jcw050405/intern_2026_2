"""Position-only compensation for an unchanged horizontal wrist orientation."""


def push_offset(progress_m, travel_m, rise_m):
    x = min(progress_m, travel_m)
    return x, rise_m * (x / travel_m)
