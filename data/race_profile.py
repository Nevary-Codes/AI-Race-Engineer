RACE_PROFILES = {
    "Monaco": {
        "enable_tyre_deg": False,
        "enable_sector_analysis": True
    },
    "Singapore": {
        "enable_tyre_deg": False,
        "enable_sector_analysis": True
    },
    "Bahrain": {
        "enable_tyre_deg": True,
        "enable_sector_analysis": True
    }
}

def get_race_profile(gp_name):
    return RACE_PROFILES.get(
        gp_name,
        {"enable_tyre_deg": True, "enable_sector_analysis": True}
    )