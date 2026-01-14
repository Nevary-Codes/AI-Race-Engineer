def clean_laps(laps):
    laps = laps.sort_values("LapNumber")

    # Remove in/out laps
    # laps = laps.drop(columns=["PitInLap", "PitOutLap"], errors="ignore")

    # Green flag only
    laps = laps[laps["TrackStatus"] == "1"]

    # Drop missing critical data
    laps = laps.dropna(
        subset=["LapTime", "Sector1Time", "Sector2Time", "Sector3Time"]
    )

    return laps