import numpy as np
import pandas as pd
from config import DRY_COMPOUNDS, MIN_LAPS_FOR_DEG

def tyre_degradation(laps, driver):
    driver_laps = laps.pick_driver(driver)
    results = []

    for compound in DRY_COMPOUNDS:
        comp_laps = driver_laps[driver_laps["Compound"] == compound]

        if len(comp_laps) < MIN_LAPS_FOR_DEG:
            continue

        x = comp_laps["TyreLife"].values
        y = comp_laps["LapTime"].dt.total_seconds().values

        slope, intercept = np.polyfit(x, y, 1)

        results.append({
            "driver": driver,
            "compound": compound,
            "deg_rate_sec_per_lap": round(slope, 4),
            "laps_used": len(comp_laps),
            "best_lap": y.min(),
            "worst_lap": y.max()
        })

    return pd.DataFrame(results)