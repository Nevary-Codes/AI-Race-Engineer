import numpy as np

import numpy as np

import numpy as np

def piecewise_degradation(lap_times):
    lap_times = np.array(lap_times)

    if len(lap_times) < 6:
        return {
            "warmup_loss": 0.0,
            "stable_deg": 0.0,
            "cliff_loss": 0.0
        }

    stable_slice = lap_times[2:-2]

    if len(stable_slice) < 2:
        stable_deg = 0.0
    else:
        stable_deg = np.polyfit(
            np.arange(len(stable_slice)),
            stable_slice,
            1
        )[0]

    # 🚨 Clamp degradation (tyres never improve)
    stable_deg = max(0.0, stable_deg)

    return {
        "warmup_loss": 0.0,
        "stable_deg": stable_deg,
        "cliff_loss": 0.0
    }

def compound_delta(stints):
    compound_perf = {}

    for compound in stints["Compound"].dropna().unique():
        laps = stints[
            (stints["Compound"] == compound) &
            (stints["LapTime"].notna())
        ]
        if len(laps) > 0:
            compound_perf[compound] = laps["LapTime"].mean()

    return compound_perf