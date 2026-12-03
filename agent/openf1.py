"""
Small OpenF1 data layer (https://openf1.org).

Historical data (2023 onwards) is free and needs no login. The free tier is
rate limited, so every request goes through one shared throttle.
"""

import threading
import time
import unicodedata
from collections import deque

import numpy as np
import pandas as pd
import requests

BASE_URL = "https://api.openf1.org/v1"

# Free tier limits
MAX_PER_SECOND = 3
MAX_PER_MINUTE = 30
MAX_RETRIES = 4

# OpenF1 names for each session type. Sprint qualifying was also called
# "Sprint Shootout", so more than one name may need trying.
SESSION_NAMES = {
    "R": ("Race",),
    "Q": ("Qualifying",),
    "S": ("Sprint",),
    "SQ": ("Sprint Qualifying", "Sprint Shootout"),
    "FP1": ("Practice 1",),
    "FP2": ("Practice 2",),
    "FP3": ("Practice 3",),
}

RACE_SESSIONS = ("Race", "Sprint")

_request_times = deque()
_throttle_lock = threading.Lock()


class OpenF1Error(Exception):
    pass


def _throttle():
    """Blocks until another request fits within the free tier limits."""
    with _throttle_lock:
        while True:
            now = time.monotonic()
            while _request_times and now - _request_times[0] >= 60:
                _request_times.popleft()

            wait = 0
            if len(_request_times) >= MAX_PER_MINUTE:
                wait = 60 - (now - _request_times[0])
            elif len(_request_times) >= MAX_PER_SECOND:
                wait = 1 - (now - _request_times[-MAX_PER_SECOND])

            if wait <= 0:
                _request_times.append(now)
                return
            time.sleep(wait)


def _get(endpoint, **params):
    for attempt in range(MAX_RETRIES):
        _throttle()
        try:
            response = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=60)
        except requests.RequestException as e:
            error = str(e)
        else:
            if response.status_code == 200:
                return response.json()
            # OpenF1 answers 404 when a query matches nothing
            if response.status_code == 404:
                return []
            if response.status_code in (401, 403):
                raise OpenF1Error(
                    "OpenF1 refused the request. Live data needs a paid "
                    "subscription; try again after the session has finished."
                )
            error = f"HTTP {response.status_code}"
            if response.status_code != 429 and response.status_code < 500:
                break

        if attempt < MAX_RETRIES - 1:
            time.sleep(2 ** (attempt + 1))

    raise OpenF1Error(f"OpenF1 request '{endpoint}' failed: {error}")


def _normalise(text):
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).strip().lower()


def _find_meeting(year, grand_prix):
    meetings = [
        m for m in _get("meetings", year=year)
        if not m.get("is_cancelled") and "testing" not in m["meeting_name"].lower()
    ]
    query = _normalise(grand_prix)
    if not query:
        raise OpenF1Error("Please enter a Grand Prix name.")

    other_fields = ("country_name", "location", "circuit_short_name")
    # Strictest match first
    passes = (
        lambda m: query == _normalise(m["meeting_name"]),
        lambda m: any(query == _normalise(m[f]) for f in other_fields),
        lambda m: any(query in _normalise(m[f]) for f in ("meeting_name", *other_fields)),
    )

    for matches in passes:
        found = [m for m in meetings if matches(m)]
        if len(found) == 1:
            return found[0]
        if found:
            names = ", ".join(m["meeting_name"] for m in found)
            raise OpenF1Error(f"'{grand_prix}' matches several events: {names}. Be more specific.")

    names = ", ".join(m["meeting_name"] for m in meetings)
    raise OpenF1Error(f"No {year} event matches '{grand_prix}'. Available: {names or 'none'}")


def _to_datetime(values):
    return pd.to_datetime(values, utc=True, format="ISO8601")


def _non_green_periods(messages):
    """
    Turns race control messages into (start, end) periods during which the
    track was not fully green: yellow flags, safety car, VSC or red flag.
    """
    periods = []
    active = set()
    started = None

    for message in sorted(messages, key=lambda m: m["date"]):
        category = message.get("category")
        flag = message.get("flag")
        scope = message.get("scope")
        text = message.get("message") or ""

        if category == "SafetyCar" and "DEPLOYED" in text:
            active.add("safety_car")
        elif flag == "RED":
            active.add("red")
        elif flag in ("YELLOW", "DOUBLE YELLOW"):
            active.add(("yellow", message.get("sector")))
        elif flag == "CLEAR" and scope == "Sector":
            active.discard(("yellow", message.get("sector")))
        elif flag in ("CLEAR", "GREEN") and scope == "Track":
            active.clear()
        else:
            continue

        date = _to_datetime(message["date"])
        if active and started is None:
            started = date
        elif not active and started is not None:
            periods.append((started, date))
            started = None

    if started is not None:
        periods.append((started, pd.Timestamp.max.tz_localize("UTC")))

    return periods


def _build_laps(laps, stints, drivers, race_control, is_race):
    df = pd.DataFrame(laps).rename(columns={
        "driver_number": "DriverNumber",
        "lap_number": "LapNumber",
        "date_start": "LapStart",
        "lap_duration": "LapTime",
        "duration_sector_1": "Sector1Time",
        "duration_sector_2": "Sector2Time",
        "duration_sector_3": "Sector3Time",
        "is_pit_out_lap": "IsPitOutLap",
    })
    df = df.sort_values(["DriverNumber", "LapNumber"]).reset_index(drop=True)

    df["LapStart"] = _to_datetime(df["LapStart"])
    for column in ("LapTime", "Sector1Time", "Sector2Time", "Sector3Time"):
        df[column] = pd.to_numeric(df[column])
    df["IsPitOutLap"] = df["IsPitOutLap"].fillna(False).astype(bool)

    # A lap ends after its lap time, or when the next one starts
    next_start = df.groupby("DriverNumber")["LapStart"].shift(-1)
    df["LapEnd"] = (df["LapStart"] + pd.to_timedelta(df["LapTime"], unit="s")).fillna(next_start)
    previous_end = df.groupby("DriverNumber")["LapEnd"].shift(1)
    df["LapStart"] = df["LapStart"].fillna(previous_end)

    df["Driver"] = df["DriverNumber"].map({number: code for code, number in drivers.items()})

    df["Stint"] = np.nan
    df["Compound"] = None
    df["IsPitInLap"] = False
    last_stint = {}
    for stint in stints:
        number = stint["driver_number"]
        last_stint[number] = max(last_stint.get(number, 0), stint["stint_number"])

    for stint in sorted(stints, key=lambda s: (s["driver_number"], s["stint_number"])):
        if stint["lap_start"] is None or stint["lap_end"] is None:
            continue
        number = stint["driver_number"]
        of_driver = df["DriverNumber"] == number
        in_stint = of_driver & df["LapNumber"].between(stint["lap_start"], stint["lap_end"])
        df.loc[in_stint, "Stint"] = stint["stint_number"]
        df.loc[in_stint, "Compound"] = stint["compound"]

        # In a race the final stint ends at the flag, not in the pits
        if not is_race or stint["stint_number"] < last_stint[number]:
            df.loc[of_driver & (df["LapNumber"] == stint["lap_end"]), "IsPitInLap"] = True

    periods = _non_green_periods(race_control)
    df["IsTrackClear"] = [
        pd.notna(start) and pd.notna(end)
        and not any(start < p_end and end > p_start for p_start, p_end in periods)
        for start, end in zip(df["LapStart"], df["LapEnd"])
    ]

    return df


def _find_session(meeting_key, names):
    sessions = _get("sessions", meeting_key=meeting_key)
    return next((s for s in sessions if s["session_name"] in names), None)


def _text(value, decimals=None):
    """Formats a value for a table, using '-' when it is missing."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    if decimals is not None and isinstance(value, (int, float)):
        return f"{value:.{decimals}f}"
    return str(value)


def _number(value):
    """Drops a trailing .0 from whole numbers such as points."""
    return _text(int(value) if isinstance(value, float) and value.is_integer() else value)


def _status(result):
    for key, label in (("dsq", "DSQ"), ("dns", "DNS"), ("dnf", "DNF")):
        if result.get(key):
            return label
    return "-"


class Session:
    """A loaded session. Extra data is only downloaded when first needed."""

    def __init__(self, session_key, meeting_key, name, title, driver_info, laps):
        self.session_key = session_key
        self.meeting_key = meeting_key
        self.name = name  # "Race", "Qualifying", ...
        self.title = title
        self.driver_info = {d["driver_number"]: d for d in driver_info}
        self.drivers = {d["name_acronym"]: d["driver_number"] for d in driver_info}  # {"VER": 1, ...}
        self.laps = laps
        self._telemetry = {}
        self._cache = {}

    def _fetch(self, endpoint, session_key=None):
        key = (endpoint, session_key or self.session_key)
        if key not in self._cache:
            rows = _get(endpoint, session_key=key[1])
            if not rows:
                return []  # not cached, so it can appear later
            self._cache[key] = rows
        return self._cache[key]

    def _who(self, number):
        info = self.driver_info.get(number, {})
        return {
            "driver": info.get("name_acronym") or f"#{number}",
            "name": info.get("full_name") or "-",
            "team": info.get("team_name") or "-",
        }

    # ----- Results -----

    def results(self):
        rows = self._fetch("session_result")
        if not rows:
            raise OpenF1Error("No results are available for this session.")

        table = []
        for r in sorted(rows, key=lambda r: (r.get("position") is None, r.get("position") or 0)):
            row = {"position": _text(r.get("position")), **self._who(r["driver_number"])}
            row["laps"] = _text(r.get("number_of_laps"))
            duration, gap = r.get("duration"), r.get("gap_to_leader")

            if isinstance(duration, list):  # qualifying: one time per segment
                prefix = "SQ" if self.name.startswith("Sprint") else "Q"
                for i, value in enumerate(duration, 1):
                    row[f"{prefix}{i} (s)"] = _text(value, 3)
            else:
                if self.name in RACE_SESSIONS:
                    row["race_time (s)"] = _text(duration, 3)
                else:
                    row["best_lap (s)"] = _text(duration, 3)
                row["gap_to_leader (s)"] = _text(gap, 3)

            if self.name in RACE_SESSIONS:
                row["points"] = _number(r.get("points"))
            row["status"] = _status(r)
            table.append(row)

        return pd.DataFrame(table)

    # ----- Teams -----

    def teams(self):
        """{team name: {"colour": "#3671C6", "drivers": [driver info, ...]}}"""
        teams = {}
        for info in sorted(self.driver_info.values(), key=lambda d: (d.get("team_name") or "", d["driver_number"])):
            team = teams.setdefault(info.get("team_name") or "Unknown", {"colour": None, "drivers": []})
            if info.get("team_colour"):
                team["colour"] = f"#{info['team_colour']}"
            team["drivers"].append(info)
        return teams

    def find_team(self, query):
        wanted = _normalise(query)
        names = list(self.teams())
        found = [n for n in names if _normalise(n) == wanted] or [n for n in names if wanted in _normalise(n)]
        if len(found) != 1:
            raise ValueError(f"'{query}' does not match exactly one team. Teams in this session: {', '.join(names)}")
        return found[0]

    def team_roster(self, team=None):
        table = []
        for name, data in self.teams().items():
            if team and name != team:
                continue
            for d in data["drivers"]:
                table.append({
                    "team": name,
                    "team_colour": _text(data["colour"]),
                    "driver": _text(d.get("name_acronym")),
                    "name": _text(d.get("full_name")),
                    "number": _text(d["driver_number"]),
                    "nationality": _text(d.get("country_code")),
                })
        return pd.DataFrame(table)

    def team_performance(self, team):
        """The team's rows from the results, plus its points in this session."""
        results = self.results()
        results = results[results["team"] == team]
        points = None
        if self.name in RACE_SESSIONS:
            points = sum(
                r.get("points") or 0 for r in self._fetch("session_result")
                if self._who(r["driver_number"])["team"] == team
            )
        return results, points

    # ----- Championship -----

    def championship(self):
        """(driver standings, team standings) before and after this session."""
        if self.name not in RACE_SESSIONS:
            raise ValueError("Championship standings are only available for race and sprint sessions.")

        drivers = self._fetch("championship_drivers")
        teams = self._fetch("championship_teams")
        if not drivers and not teams:
            raise OpenF1Error("No championship data is available for this session.")

        def table(rows, label):
            return pd.DataFrame([{
                "position": _text(r.get("position_current")),
                **label(r),
                "points": _number(r.get("points_current")),
                "position_before": _text(r.get("position_start")),
                "points_before": _number(r.get("points_start")),
            } for r in sorted(rows, key=lambda r: r.get("position_current") or 999)])

        return (
            table(drivers, lambda r: self._who(r["driver_number"])),
            table(teams, lambda r: {"team": r["team_name"]}),
        )

    # ----- Starting grid -----

    def starting_grid(self):
        """
        Grid for a race or sprint, with places gained. When a qualifying
        session is loaded, the grid that came out of it.
        """
        source = {"Race": ("Qualifying",), "Sprint": SESSION_NAMES["SQ"]}.get(self.name)
        if source:
            session = _find_session(self.meeting_key, source)
            key = session["session_key"] if session else None
        elif self.name in ("Qualifying", *SESSION_NAMES["SQ"]):
            key = self.session_key
        else:
            raise ValueError("Practice sessions have no starting grid.")

        grid = self._fetch("starting_grid", key) if key else []
        if not grid:
            raise OpenF1Error("No starting grid is available for this event.")

        finish = {}
        if source:
            finish = {r["driver_number"]: r for r in self._fetch("session_result")}

        table = []
        for g in sorted(grid, key=lambda g: g["position"]):
            row = {"grid": _text(g["position"]), **self._who(g["driver_number"])}
            row["qualifying_lap (s)"] = _text(g.get("lap_duration"), 3)
            if source:
                result = finish.get(g["driver_number"], {})
                end = result.get("position")
                row["finish"] = _text(end)
                row["places_gained"] = f"{g['position'] - end:+d}" if end else "-"
                row["status"] = _status(result)
            table.append(row)
        return pd.DataFrame(table)

    # ----- Weather -----

    def weather(self, interval="10min"):
        """(summary, timeline) of the weather while cars were running."""
        rows = self._fetch("weather")
        if not rows:
            raise OpenF1Error("No weather data is available for this session.")

        df = pd.DataFrame(rows)
        df["date"] = _to_datetime(df["date"])
        running = df[df["date"].between(self.laps["LapStart"].min(), self.laps["LapEnd"].max())]
        df = (running if not running.empty else df).sort_values("date")

        columns = {
            "air_temperature": "air_temp (C)",
            "track_temperature": "track_temp (C)",
            "humidity": "humidity (%)",
            "wind_speed": "wind_speed (m/s)",
        }
        summary = pd.DataFrame([{
            "measure": label,
            "start": df[column].iloc[0],
            "end": df[column].iloc[-1],
            "min": df[column].min(),
            "max": df[column].max(),
        } for column, label in columns.items()])

        samples = df.set_index("date").resample(interval)
        timeline = samples[list(columns)].mean().round(1).rename(columns=columns)
        timeline["wind_direction (deg)"] = samples["wind_direction"].first()
        timeline["rain"] = samples["rainfall"].max().map(lambda v: "yes" if v > 0 else "no")
        timeline = timeline.dropna()
        timeline.insert(0, "time (UTC)", timeline.index.strftime("%H:%M"))
        return summary, timeline.reset_index(drop=True)

    # ----- Overtakes -----

    def _lap_at(self, number, date):
        laps = self.laps[(self.laps["DriverNumber"] == number) & (self.laps["LapStart"] <= date)]
        return int(laps["LapNumber"].max()) if not laps.empty else 1

    def overtakes(self, driver=None):
        """
        Every pass involving one driver or, without a driver, counts for all.
        Includes position changes caused by pit stops.
        """
        if self.name not in RACE_SESSIONS:
            raise ValueError("Overtake data is only available for race and sprint sessions.")
        rows = self._fetch("overtakes")
        if not rows:
            raise OpenF1Error("No overtake data is available for this session.")

        if not driver:
            counts = {number: [0, 0] for number in self.driver_info}
            for r in rows:
                counts.setdefault(r["overtaking_driver_number"], [0, 0])[0] += 1
                counts.setdefault(r["overtaken_driver_number"], [0, 0])[1] += 1
            table = [
                {**self._who(n), "passes_made": made, "times_passed": lost}
                for n, (made, lost) in counts.items()
            ]
            return pd.DataFrame(table).sort_values("passes_made", ascending=False)

        number = self.driver_number(driver)
        table = []
        for r in sorted(rows, key=lambda r: r["date"]):
            made = r["overtaking_driver_number"] == number
            if not made and r["overtaken_driver_number"] != number:
                continue
            other = r["overtaken_driver_number" if made else "overtaking_driver_number"]
            table.append({
                "lap": self._lap_at(number, _to_datetime(r["date"])),
                "event": "passed" if made else "was passed by",
                "other_driver": self._who(other)["driver"],
                # The position the overtaking driver took
                "position_contested": r["position"],
            })
        return pd.DataFrame(table)

    def driver_number(self, code):
        code = code.strip().upper()
        if code not in self.drivers:
            raise ValueError(f"Unknown driver '{code}'. In this session: {', '.join(sorted(self.drivers))}")
        return self.drivers[code]

    def driver_laps(self, code):
        laps = self.laps[self.laps["DriverNumber"] == self.driver_number(code)]
        if laps.empty:
            raise ValueError(f"No laps recorded for {code.upper()}.")
        return laps

    def car_data(self, code):
        number = self.driver_number(code)
        if number not in self._telemetry:
            rows = _get("car_data", session_key=self.session_key, driver_number=number)
            if not rows:
                raise OpenF1Error(f"No telemetry available for {code.upper()}.")
            df = pd.DataFrame(rows)[["date", "speed", "throttle", "brake"]]
            df["date"] = _to_datetime(df["date"])
            # Values outside the valid range (e.g. 104) are sensor noise
            df["throttle"] = df["throttle"].where(df["throttle"].between(0, 100))
            df["brake"] = df["brake"].map({0: 0, 100: 1})
            self._telemetry[number] = df.sort_values("date").reset_index(drop=True)
        return self._telemetry[number]

    def lap_telemetry(self, code, lap):
        """
        Telemetry for one lap (a row of self.laps) with an estimated Distance
        in metres, integrated from speed over time.
        """
        data = self.car_data(code)
        first = data["date"].searchsorted(lap["LapStart"])
        last = data["date"].searchsorted(lap["LapEnd"])
        samples = data.iloc[first:last]

        seconds = samples["date"].diff()
        if len(samples):
            seconds.iloc[0] = samples["date"].iloc[0] - lap["LapStart"]
        distance = (samples["speed"] / 3.6 * seconds.dt.total_seconds()).cumsum()

        return pd.DataFrame({
            "Distance": distance.astype(float),
            "Throttle": samples["throttle"],
            "Brake": samples["brake"],
        })


def load_session(year, grand_prix, session_type):
    meeting = _find_meeting(year, grand_prix)
    names = SESSION_NAMES[session_type]

    session = _find_session(meeting["meeting_key"], names)
    if not session:
        raise OpenF1Error(f"{year} {meeting['meeting_name']} has no {names[0]} session.")
    key, name = session["session_key"], session["session_name"]

    driver_info = _get("drivers", session_key=key)
    drivers = {d["name_acronym"]: d["driver_number"] for d in driver_info}
    laps = _get("laps", session_key=key)
    if not laps:
        raise OpenF1Error("No lap data available for this session yet.")

    return Session(
        session_key=key,
        meeting_key=meeting["meeting_key"],
        name=name,
        title=f"{year} {meeting['meeting_name']} - {name}",
        driver_info=driver_info,
        laps=_build_laps(
            laps,
            _get("stints", session_key=key),
            drivers,
            _get("race_control", session_key=key),
            is_race=name in RACE_SESSIONS,
        ),
    )
