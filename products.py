"""
Regular broadcast program text for WXJ75 (Val paraiso) and KBB58 (Gary):
station IDs, time, observations, 7-day zone forecast, hazardous weather
outlook, climate summary, marine forecast and the readiness messages.

The weather numbers are SAMPLE DATA - the real products come from the LOT
server over the LOTWPS/LOTIEM link.  Wording follows the 2016-era NWR
broadcast format.
"""

from . import timeutil as tu
from .config import STATIONS, COUNTIES

STATION_TEXT = {
    "WXJ75": {
        "short": "W X J 75",
        "calls": "W X J 75",
        "township": "Porter Township",
        "area": ("Val paraiso, Chesterton, Portage, South Haven, Boone Grove, "
                 "Kouts, Hebron, and Porter County"),
        "counties": "Porter County, Indiana",
        "ugc": ["INZ001", "INZ002"],
    },
    "KBB58": {
        "short": "K B B 58",
        "calls": "K B B 58",
        "township": "Lake Township",
        "area": ("Gary, Merrillville, Schererville, Dyer, Saint John, Crown "
                 "Point, Hammond, and Lake County"),
        "counties": "Lake and Porter Counties, Indiana",
        "ugc": ["INZ001", "INZ002", "INZ003"],
    },
}

FREQ_WORDS = {"WXJ75": "one sixty two point four zero zero megahertz",
              "KBB58": "one sixty two point four two five megahertz"}

# ── Static message library ──────────────────────────────────────────────
STATIC = {
    "STATION_ID": (
        "This is NOAA Weather Radio station, {calls}, broadcasting weather "
        "information for {area}, operating twenty four hours a day, seven "
        "days a week, on a frequency of {freq}, from a transmitter in "
        "{township}. This station broadcasts severe weather warnings for "
        "{counties}. This broadcast originates from the National Weather "
        "Service forecast office in Chicago, Romeoville, Illinois. Visit us "
        "on the web at weather dot gov, slash, Chicago."),
    "SHORT_ID": (
        "You are listening to NOAA Weather Radio, {calls}, serving {area}."),
    "LONG_ID": (
        "This is NOAA Weather Radio, {calls}, broadcasting from {township}, "
        "on a frequency of {freq}. {calls} broadcasts weather information for "
        "{area}, twenty four hours a day, seven days a week, and originates "
        "from the National Weather Service forecast office in Chicago, "
        "Romeoville, Illinois."),
    "EMR_STATION_ID": (
        "This is NOAA Weather Radio, {calls}, in {township}. This station is "
        "operating on emergency power. Normal operations will resume as soon "
        "as commercial power is restored."),
    "SLGT_STATION_ID": (
        "This is NOAA Weather Radio, {calls}, in {township}. Severe weather "
        "is possible in the listening area. Stay tuned to this station for "
        "the latest forecasts and warnings."),
    "OFF_AIR": (
        "This NOAA Weather Radio station, {calls}, is temporarily off the air "
        "for scheduled maintenance. Normal broadcasts will resume as soon as "
        "possible. Please tune to an alternate weather radio broadcast, or "
        "visit weather dot gov, for the latest weather information. We "
        "apologize for the inconvenience."),
    "ADVANCE": (
        "The following message is transmitted at the request of the National "
        "Weather Service forecast office in Chicago, Romeoville, Illinois. "
        "This is an administrative message from the LOT weather processing "
        "system."),
    "PREPAREDNESS_ACTIONS": (
        "Now is the time to review your severe weather plan. Know where you "
        "will shelter in a tornado, and keep a battery operated NOAA Weather "
        "Radio, a flashlight, and fresh water on hand. A NOAA Weather Radio "
        "with the Specific Area Message Encoding feature, or S A M E, will "
        "alert you automatically for your county."),
    "SEVERE_MESSAGE": (
        "This is NOAA Weather Radio, {calls}, in {township}. Severe weather "
        "is occurring or forecast to occur in the listening area. Standard "
        "broadcasts are curtailed to bring you the latest severe weather "
        "information. Normal broadcasts will resume when the threat of "
        "severe weather has ended."),
    "CURRENT_TIME": (
        "The current time is, {time}, Central {std} Time."),
    "MARINE_NOTICE": (
        "Marine interests on southern Lake Michigan should monitor this "
        "station for Small Craft Advisories and Special Marine Warnings."),
}

MODE_SCRIPTS = {
    "General": ["@AUTO_ID", "CURRENT_TIME", "@PRODUCT:ZFPLOT",
                "@PRODUCT:OBS", "STATION_ID"],
    "Severe Weather": ["@AUTO_ID", "@SEVERE_ID", "@ACTIVE_ALERTS",
                       "@PRODUCT:AFDLOT", "STATION_ID"],
    "Severe Weather Possible": ["@AUTO_ID", "CURRENT_TIME", "@PRODUCT:HWO",
                                "STATION_ID"],
    "Winter Weather": ["@AUTO_ID", "CURRENT_TIME", "@PRODUCT:ZFPLOT",
                       "@PRODUCT:HWO", "STATION_ID"],
    "Flooding": ["@AUTO_ID", "CURRENT_TIME", "@PRODUCT:HWO",
                 "@PRODUCT:ZFPLOT", "STATION_ID"],
    "Zone Forecast": ["@AUTO_ID", "@PRODUCT:ZFPLOT", "STATION_ID"],
    "Station ID Only": ["STATION_ID"],
    "Current Time Only": ["CURRENT_TIME"],
    "Severe Weather and Alert Summary": ["@AUTO_ID", "@ACTIVE_ALERTS",
                                         "@PRODUCT:AFDLOT"],
    "Off the Air": ["OFF_AIR"],
}

BROADCAST_MODES = list(MODE_SCRIPTS)

STATIC_IDS = ["ADVANCE", "EMR_STATION_ID", "PREPAREDNESS_ACTIONS",
              "SLGT_STATION_ID", "OFF_AIR", "STATION_ID", "SHORT_ID",
              "LONG_ID", "SEVERE_MESSAGE", "CURRENT_TIME"]

PRODUCT_IDS = ["ZFPLOT", "AFDLOT", "HWO", "OBS", "CLIMATE", "MARINE", "SPS",
               "RWT", "RMT"]

SPECIAL_ENTRIES = ["@AUTO_ID", "@ACTIVE_ALERTS", "@SEVERE_DYNAMIC",
                   "@PRODUCT:ZFPLOT", "@PRODUCT:AFDLOT", "@AUTO_SEVERE_ID",
                   "@NEW_CON_ALERTS", "@CAN_EXP_ALERTS"]


def _meta(sid):
    m = dict(STATIONS[sid])
    m.update(STATION_TEXT[sid])
    m["freq"] = FREQ_WORDS.get(sid, m["freq"])
    return m


def _std(dt):
    return "Daylight" if dt.dst() else "Standard"


def static_message(mid, sid, dt=None):
    dt = tu.to_central(dt)
    meta = _meta(sid)
    meta.update(time=tu.speakable_time(dt), std=_std(dt))
    tmpl = STATIC.get(mid, "No message is defined for {mid}.")
    return tmpl.format(mid=mid, **meta)


# ── Products ────────────────────────────────────────────────────────────
def zone_forecast(sid, dt=None):
    dt = tu.to_central(dt)
    meta = _meta(sid)
    day_names = ["Tonight", "Sunday", "Sunday Night", "Monday", "Monday Night",
                 "Tuesday", "Tuesday Night", "Wednesday", "Wednesday Night",
                 "Thursday", "Thursday Night", "Friday", "Friday Night",
                 "Saturday", "Saturday Night"]
    bodies = [
        "Mostly cloudy. Lows in the upper 20s. Northwest winds around 5 miles "
        "per hour.",
        "Mostly sunny. Highs in the lower 40s. Southwest winds 5 to 10 miles "
        "per hour.",
        "Mostly clear. Lows around 30. Light and variable winds.",
        "Partly cloudy. Highs in the upper 40s. South winds 5 to 10 miles per "
        "hour.",
        "Partly cloudy. Lows in the mid 30s. South winds around 5 miles per "
        "hour.",
        "Mostly cloudy. A slight chance of rain in the afternoon. Highs in "
        "the lower 50s. Chance of precipitation 20 percent.",
        "Mostly cloudy. Lows in the upper 30s.",
        "Partly cloudy. Highs in the mid 50s.",
        "Partly cloudy. Lows around 40.",
        "Mostly cloudy. A chance of rain. Highs in the lower 50s. Chance of "
        "precipitation 40 percent.",
        "Mostly cloudy. A chance of rain in the evening. Lows in the mid 30s. "
        "Chance of precipitation 30 percent.",
        "Partly cloudy. Highs in the mid 40s.",
        "Mostly clear. Lows in the upper 20s.",
        "Sunny. Highs in the lower 40s.",
        "Partly cloudy. Lows in the upper 20s.",
    ]
    lines = [f"Here is your forecast for {meta['area']}. For late this afternoon, mostly cloudy. Temperatures around 50. South winds 5 to 10 miles per hour. For tonight, mostly cloudy. Not as cool. Nearly steady temperatures in the mid 40s. South winds 5 to 10 miles per hour. For Thursday, mostly cloudy. Highs in the upper 50s. Southwest winds around 10 miles per hour, becoming south in the afternoon. For Thursday night, a chance of rain after midnight. Rain late. Lows in the mid 40s. Southeast winds 5 to 10 miles per hour. Chance of precipitation near 100 percent. For Friday, rain in the morning, then a chance of showers in the afternoon. Highs around 60. Southeast winds 10 to 15 miles per hour, becoming southwest in the afternoon. Chance of precipitation near 100 percent. For Friday night, mostly cloudy. A slight chance of showers in the evening. Lows in the upper 40s. Southwest winds 5 to 10 miles per hour. Chance of precipitation 20 percent. For Saturday, cloudy. Highs in the mid 50s. For Saturday night, cloudy. Lows in the mid 40s. For Sunday, rain. Highs in the mid 50s. Chance of precipitation near 100 percent. For Sunday night, mostly cloudy. Rain, mainly in the evening. Lows around 40. Chance of precipitation 80 percent. For Monday, mostly cloudy. A chance of rain in the morning. Nearly steady temperatures in the lower 40s. Chance of precipitation 30 percent. For Monday night, partly cloudy. Lows in the lower 30s. For Tuesday, mostly sunny. Highs in the lower 40s. For Tuesday night, partly cloudy. Lows in the upper 20s. And for Wednesday, partly cloudy in the morning, then becoming mostly sunny. Highs in the mid 40s."]
    for name, body in zip(day_names, bodies):
        lines.append(f"{name}...{body}")
    lines.append("For the latest forecast, visit weather dot gov, slash, "
                 "Chicago.")
    return "\n".join(lines)


def area_forecast_discussion(sid, dt=None):
    dt = tu.to_central(dt)
    return (
        "Here are the Key Forecast Messages for northern and central Illinois, and northwest "
        "Indiana. Unseasonably mild temperatures are expected through the upcoming weekend. A "
        "period of rain is expected Thursday night into Friday morning, with lingering showers "
        "possible Friday afternoon. Another, potentially stronger, low pressure system will bring "
        "rain across the region Sunday and Sunday night.\n\n$$")


def hazardous_weather_outlook(sid, dt=None):
    dt = tu.to_central(dt)
    month = dt.month
    if month in (12, 1, 2):
        threat = ("snow and blowing snow, with a threat for icy roads and "
                  "wind chills below zero")
    elif month in (3, 4, 5):
        threat = ("severe thunderstorms, large hail, damaging wind, and "
                  "isolated tornadoes, along with late season snow")
    elif month in (6, 7, 8):
        threat = ("severe thunderstorms, damaging wind, large hail, isolated "
                  "tornadoes, and heat stress")
    else:
        threat = ("severe thunderstorms, damaging wind, and the first winter "
                  "storms of the season")
    meta = _meta(sid)
    return (
        "Hazardous Weather Outlook. National Weather Service Chicago, "
        f"Romeoville, Illinois. For {meta['counties']}.\n\n"
        f"Days one through seven...There is a threat for {threat}.\n\n"
        "Spotter information statement...Spotter activation is not expected "
        "at this time.\n\n$$")


def observations(sid, dt=None):
    dt = tu.to_central(dt)
    return (
        f"At {tu.speakable_time(dt)} at Val paraiso it was fair. "
        "The temperature was 54 degrees. The dew point was 43. And the "
        "relative humidity was 67 percent. The wind was, at 8 "
        "miles an hour. The pressure was 30 point 0 4 inches, and falling."
        "Elsewhere around the area. Romeoville, Illinois, it was fair, with the "
        "temperature of 44. Chicago O'Hare, it was fair, with the temperature of 44. "
        "Gary Airport, it was fair, with the temperature of 57. South Bend, "
        "it was partly cloudy, with the temperature of 38."
        "Once again, at Val paraiso Airport, it was 54 degrees, under "
        "mostly sunny skies.\n\n$$")


def climate_summary(sid, dt=None):
    dt = tu.to_central(dt)
    return (
        f"Climate summary for Chicago, Illinois, for {tu.fmt_date(dt)}. "
        "Normal high for this date is 39 degrees, normal low 26 degrees. "
        "Record high for this date is 65, set in 1998. Record low is minus 5, "
        "set in 1983.\n\n$$")


def marine_forecast(sid=None, dt=None):
    return (
        "Nearshore Marine Forecast for Lake Michigan, LMZ seven four zero "
        "through LMZ seven four three.\n\nRest of today...Southwest winds 10 "
        "to 15 knots. Waves 1 to 2 feet.\n\nTonight...West winds 10 to 15 "
        "knots becoming northwest. Waves 2 to 4 feet.\n\nA Small Craft "
        "Advisory may be needed later this week.\n\n$$")


def product_text(pid, sid, dt=None):
    pid = (pid or "").upper()
    dt = tu.to_central(dt)
    if pid in ("ZFPLOT", "ZFP"):
        return zone_forecast(sid, dt)
    if pid in ("AFDLOT", "AFD"):
        return area_forecast_discussion(sid, dt)
    if pid == "HWO":
        return hazardous_weather_outlook(sid, dt)
    if pid in ("OBS", "OBSERVATIONS"):
        return observations(sid, dt)
    if pid == "CLIMATE":
        return climate_summary(sid, dt)
    if pid == "MARINE":
        return marine_forecast(sid, dt)
    if pid in ("SPS", "NOW"):
        return static_message("SEVERE_MESSAGE", sid, dt)
    if pid in ("RWT", "RMT"):
        name = ("Required Weekly Test" if pid == "RWT"
                else "Required Monthly Test")
        return (f"This is a test of the {name} for {_meta(sid)['counties']}. "
                "This is only a test. If this had been an actual emergency, "
                "the attention signal you just heard would have been followed "
                "by official information, news, or instructions. This station "
                "serves as the primary entry point for emergency alerts in "
                f"{_meta(sid)['counties']}. This concludes this test.")
    return static_message("SHORT_ID", sid, dt)


# ── Cycle renderer ──────────────────────────────────────────────────────
def render_entry(entry, sid, mode="General", alerts=None, dt=None):
    """Turn a cycle entry id into the text VoiceText Paul reads."""
    dt = tu.to_central(dt)
    alerts = alerts or []
    if entry.startswith("@"):
        key = entry[1:]
        if key == "AUTO_ID":
            return (static_message("SHORT_ID", sid, dt) + " " +
                    static_message("CURRENT_TIME", sid, dt))
        if key == "AUTO_SEVERE_ID":
            return static_message("SLGT_STATION_ID", sid, dt)
        if key == "SEVERE_DYNAMIC":
            return static_message("SEVERE_MESSAGE", sid, dt)
        if key == "ACTIVE_ALERTS":
            return alerts_summary(sid, alerts, dt)
        if key == "NEW_CON_ALERTS":
            fresh = [a for a in alerts if a.get("action") in ("NEW", "CON")]
            return alerts_summary(sid, fresh, dt, "new or continued")
        if key == "CAN_EXP_ALERTS":
            gone = [a for a in alerts if a.get("action") in ("CAN", "EXP")]
            return alerts_summary(sid, gone, dt, "cancelled or expired")
        if key == "CURRENT_TIME":
            return static_message("CURRENT_TIME", sid, dt)
        if key.startswith("PRODUCT:"):
            return product_text(key.split(":", 1)[1], sid, dt)
        if key == "PRODUCT":
            return product_text("ZFPLOT", sid, dt)
        return static_message(key, sid, dt)
    if entry.upper() in STATIC:
        return static_message(entry.upper(), sid, dt)
    if entry.upper() in PRODUCT_IDS:
        return product_text(entry, sid, dt)
    return static_message("SHORT_ID", sid, dt)


def alerts_summary(sid, alerts, dt=None, prefix="active"):
    meta = _meta(sid)
    if not alerts:
        return ("There are no active watches, warnings, or advisories in "
                f"effect for {meta['counties']}.")
    parts = [f"Here is the {prefix} alert summary for {meta['counties']}."]
    for a in sorted(alerts, key=lambda x: x.get("priority", 5)):
        parts.append(f"A {a.get('name', a.get('event', 'weather alert'))} is "
                     f"in effect until {a.get('expires_spoken', 'further notice')}.")
    return " ".join(parts)


def alert_count_text(alerts):
    n = len([a for a in alerts if a.get("action") not in ("CAN", "EXP")])
    return f"There are {n} WarnGen events in effect."


def spoken_alert(sid, event_name, zones, until, cta=None, dt=None):
    """The voice message read after the SAME header and 1050 Hz tone."""
    meta = _meta(sid)
    zone_names = ", ".join(sorted({z for z in zones})) or meta["counties"]
    parts = [
        f"This is NOAA Weather Radio station, {meta['calls']}, in "
        f"{meta['township']}.",
        "The following message is transmitted at the request of the National "
        "Weather Service forecast office in Chicago, Romeoville, Illinois.",
        f"The National Weather Service in Chicago has issued a {event_name} "
        f"for {zone_names}, effective until {until}.",
    ]
    if cta:
        parts.append(cta)
    parts.append("Repeat...a "
                 f"{event_name} is in effect until {until}. Stay tuned to "
                 "this station for the latest information.")
    return "\n\n".join(parts)
