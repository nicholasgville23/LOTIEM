"""
Event codes, hazards and the WarnGen hazard catalogue for WFO LOT
(Chicago/Romeoville, IL) and Northwest Indiana.
"""

# ── Product / event codes ───────────────────────────────────────────────
# code: (name, category, priority, default duration minutes)
EVENTS = {
    # Convective - Warnings
    "TOR": ("Tornado Warning", "Convective", 1, 45),
    "EWW": ("Extreme Wind Warning", "Convective", 1, 30),
    "SVR": ("Severe Thunderstorm Warning", "Convective", 1, 45),
    "SVS": ("Severe Weather Statement", "Convective", 3, 45),
    "SPS": ("Special Weather Statement", "Convective", 4, 60),
    # Hydrologic
    "FFW": ("Flash Flood Warning", "Hydrologic", 1, 90),
    "FFS": ("Flash Flood Statement", "Hydrologic", 3, 90),
    "FLW": ("Areal Flood Warning", "Hydrologic", 2, 240),
    "FLA": ("Areal Flood Advisory", "Hydrologic", 4, 240),
    "FLS": ("Areal Flood Statement", "Hydrologic", 3, 240),
    # Marine
    "SMW": ("Special Marine Warning", "Marine", 1, 60),
    "MWS": ("Marine Weather Statement", "Marine", 4, 90),
    # Other
    "SQW": ("Snow Squall Warning", "Other", 1, 45),
    "WSA": ("Winter Storm Watch", "Other", 2, 1440),
    "WSW": ("Winter Storm Warning", "Other", 1, 1440),
    "BZW": ("Blizzard Warning", "Other", 1, 1440),
    "NPW": ("High Wind Watch/Warning", "Other", 2, 720),
    "TOE": ("Tornado Emergency", "Convective", 0, 45),
    "FFE": ("Flash Flood Emergency", "Hydrologic", 0, 90),
    "SVA": ("Severe Thunderstorm Watch", "Convective", 2, 360),
    "RWT": ("Required Weekly Test", "Test", 9, 15),
    "RMT": ("Required Monthly Test", "Test", 9, 15),
    "DMO": ("Practice / Demo Warning", "Test", 9, 30),
    "ADR": ("Administrative Message", "Other", 5, 60),
}

CATEGORIES = {
    "Convective": ["TOR", "EWW", "SVR", "SVS", "SPS"],
    "Hydrologic": ["FFW", "FFS", "FLW", "FLA", "FLS"],
    "Marine": ["SMW", "MWS"],
    "Other": ["SQW", "WSA", "WSW", "BZW", "NPW", "ADR"],
    "Test": ["RWT", "RMT", "DMO"],
}

# The Product: list in the KLOT Text Editor / WarnGen
PRODUCT_LIST = [
    "TOR  Tornado Warning",
    "TOE  Tornado Emergency",
    "EWW  Extreme Wind Warning",
    "SVR  Severe Thunderstorm Warning",
    "SVS  Severe Weather Statement",
    "SPS  Special Weather Statement",
    "FFW  Flash Flood Warning",
    "FFE  Flash Flood Emergency",
    "FFS  Flash Flood Statement",
    "FLW  Areal Flood Warning",
    "FLA  Areal Flood Advisory",
    "FLS  Areal Flood Statement",
    "SMW  Special Marine Warning",
    "MWS  Marine Weather Statement",
    "SQW  Snow Squall Warning",
    "WSA  Winter Storm Watch",
    "WSW  Winter Storm Warning",
    "BZW  Blizzard Warning",
    "NPW  High Wind Watch/Warning",
    "SVA  Severe Thunderstorm Watch",
    "RWT  Required Weekly Test",
    "RMT  Required Monthly Test",
]

ACTIONS = ["NEW", "CON", "EXP", "CAN"]

# EAS / SAME uses a fixed event code table (47 CFR 11.31); these are the
# ones WFO LOT can originate.
EAS_EVENTS = {
    "TOR": "Tornado Warning",
    "TOE": "Tornado Emergency",
    "SVR": "Severe Thunderstorm Warning",
    "EWW": "Extreme Wind Warning",
    "FFW": "Flash Flood Warning",
    "FFE": "Flash Flood Emergency",
    "FLW": "Flood Warning",
    "FLS": "Flood Statement",
    "FAW": "Flood Watch",
    "WSW": "Winter Storm Warning",
    "BZW": "Blizzard Warning",
    "WSA": "Winter Storm Watch",
    "SQW": "Snow Squall Warning",
    "SMW": "Special Marine Warning",
    "SPS": "Special Weather Statement",
    "SVA": "Severe Thunderstorm Watch",
    "NPW": "High Wind Warning",
    "RWT": "Required Weekly Test",
    "RMT": "Required Monthly Test",
    "DMO": "Practice / Demo Warning",
    "ADR": "Administrative Message",
}

# ── Warning product identification (AWIPS) ──────────────────────────────
# AWIPS ID = 3 letter product + 4 char WFO  (SVRLOT, FFWLOT ...)
WMO_PRODUCT = {
    "TOR": "WFUS53", "TOE": "WFUS53", "SVR": "WUUS53", "EWW": "WUUS53",
    "SVS": "WWUS53", "SPS": "WWUS53", "FFW": "WGUS53", "FFE": "WGUS53",
    "FFS": "WGUS53", "FLW": "WGUS53", "FLA": "WGUS53", "FLS": "WGUS53",
    "SMW": "WHUS73", "MWS": "WHUS73", "SQW": "WWUS53", "WSA": "WWUS43",
    "WSW": "WWUS43", "BZW": "WWUS43", "NPW": "WWUS73", "SVA": "WWUS23",
    "RWT": "WOUS40", "RMT": "WOUS40",
}

AFOS_CMD = {
    "TOR": "TORLOT", "TOE": "TORLOT", "SVR": "SVRLOT", "EWW": "SVRLOT",
    "SVS": "SVRLOT", "SPS": "SPSLOT", "FFW": "FFWLOT", "FFE": "FFWLOT",
    "FFS": "FFWLOT", "FLW": "FLWLOT", "FLA": "FLWLOT", "FLS": "FLWLOT",
    "SMW": "SMWLOT", "MWS": "MWSLOT", "SQW": "SQWLOT", "WSA": "WSWLOT",
    "WSW": "WSWLOT", "BZW": "WSWLOT", "NPW": "NPWLOT", "SVA": "WSWLOT",
}

# ── WarnGen hazard catalogue (Basics / Hazard Details) ──────────────────
HAZARDS = {
    "TOR": {
        "name": "Tornado Warning",
        "source": "radar indicated rotation",
        "source_short": "RADAR INDICATED ROTATION",
        "calls": [
            "TAKE COVER NOW! Move to a basement or an interior room on the "
            "lowest floor of a sturdy building. Avoid windows. If you are "
            "outdoors, in a mobile home, or in a vehicle, move to the closest "
            "substantial shelter and protect yourself from flying debris.",
        ],
        "basics": "At {time}, a confirmed tornado was located near {loc}, "
                  "{mot}.",
    },
    "SVR": {
        "name": "Severe Thunderstorm Warning",
        "source": "radar indicated",
        "source_short": "RADAR INDICATED",
        "calls": [
            "For your protection move to an interior room on the lowest floor "
            "of a building. Severe thunderstorms produce damaging wind, large "
            "hail, and frequent lightning. Move outdoors objects inside.",
        ],
        "basics": "At {time}, a severe thunderstorm was located near {loc}, "
                  "{mot}.",
    },
    "FFW": {
        "name": "Flash Flood Warning",
        "source": "radar indicated heavy rain",
        "source_short": "RADAR INDICATED",
        "calls": [
            "Turn around, don't drown when encountering flooded roads. Most "
            "flood deaths occur in vehicles. Move to higher ground now. Act "
            "quickly to protect your life. Be especially cautious at night "
            "when it is harder to recognize the dangers of flooding.",
        ],
        "basics": "At {time}, Doppler radar indicated thunderstorms producing "
                  "heavy rain across the warned area. Between 1 and 2 inches "
                  "of rain have fallen. Flash flooding is ongoing or expected "
                  "to begin shortly. HAZARD...Flash flooding caused by "
                  "thunderstorms. SOURCE...Radar indicated.",
    },
    "SPS": {
        "name": "Special Weather Statement",
        "source": "radar indicated",
        "source_short": "RADAR INDICATED",
        "calls": [
            "If outdoors, consider seeking shelter inside a building. Torrential "
            "rainfall is occurring with these storms and may lead to localized "
            "flooding. Do not drive your vehicle through flooded roadways.",
        ],
        "basics": "At {time}, Doppler radar was tracking a strong thunderstorm "
                  "near {loc}, {mot}. Half inch hail and winds in excess of 40 "
                  "mph will be possible with this storm.",
    },
    "EWW": {
        "name": "Extreme Wind Warning",
        "source": "radar indicated",
        "source_short": "RADAR INDICATED",
        "calls": [
            "TAKE COVER NOW! Treat these imminent extreme winds as if a "
            "tornado was approaching and move immediately to the safe room in "
            "your home. If you are in a mobile home or outdoors, move to a "
            "nearby sturdy building. Do not stay in a vehicle.",
        ],
        "basics": "At {time}, an intense line of severe thunderstorms was "
                  "located along a line extending from near {loc}, {mot}. This "
                  "is an EXTREMELY DANGEROUS situation. Winds in excess of 80 "
                  "mph are expected.",
    },
    "SMW": {
        "name": "Special Marine Warning",
        "source": "radar indicated",
        "source_short": "RADAR INDICATED",
        "calls": [
            "Boaters should seek safe harbor immediately until these storms "
            "pass. Waterspouts can develop quickly and capsize small boats.",
        ],
        "basics": "At {time}, a severe thunderstorm was located near {loc}, "
                  "{mot}. HAZARD...Wind gusts to 40 knots and large hail.",
    },
    "SQW": {
        "name": "Snow Squall Warning",
        "source": "radar indicated",
        "source_short": "RADAR INDICATED",
        "calls": [
            "Slow down and use caution while traveling. Sudden whiteout "
            "conditions and icy roads are expected. Consider delaying travel.",
        ],
        "basics": "At {time}, a dangerous snow squall was located near {loc}, "
                  "{mot}. Visibilities will drop to near zero in heavy snow and "
                  "blowing snow.",
    },
}

# WarnGen city list / locations impacted (LOT county warning area)
CITIES = {
    "INZ001": ["Val paraiso", "Portage", "Chesterton", "South Haven",
               "Boone Grove", "Kouts", "Hebron"],
    "INZ002": ["Val paraiso", "Portage", "Chesterton", "Boone Grove"],
    "INZ003": ["Gary", "Merrillville", "Schererville", "Dyer", "St John",
               "Crown Point", "Hammond"],
    "ILZ013": ["Romeoville", "Bolingbrook", "Plainfield", "Naperville"],
    "ILZ014": ["Joliet", "Lockport", "New Lenox", "Mokena"],
    "ILZ104": ["Chicago", "Cicero", "Oak Park", "Berwyn"],
    "ILZ105": ["Waukegan", "Zion", "Gurnee", "Antioch"],
    "ILZ106": ["Elgin", "Aurora", "Dundee", "Schaumburg"],
}

LOCATIONS = [
    "4 miles west of Val paraiso",
    "5 miles south of Val paraiso",
    "Porter County Fairgrounds",
    "near Portage",
    "near Chesterton",
    "near Gary",
    "near Merrillville",
    "near Crown Point",
]

MOTIONS = [
    "moving east northeast at 40 mph",
    "moving east northeast at 45 mph",
    "moving northeast at 30 mph",
    "moving northwest at 35 mph",
    "moving east at 50 mph",
    "moving southeast at 30 mph",
]

UGC_ZONES = ["INZ001", "INZ002", "INZ003", "ILZ013", "ILZ014", "ILZ104",
             "ILZ105", "ILZ106"]

FIPS_FOR_ZONE = {
    "INZ001": "018127", "INZ002": "018127", "INZ003": "018089",
    "ILZ013": "017197", "ILZ014": "017197", "ILZ104": "017031",
    "ILZ105": "017097", "ILZ106": "017089",
}


def event_name(code):
    return EVENTS.get(code, (code, "", 5, 60))[0]


def priority(code):
    return EVENTS.get(code, ("", "", 5, 60))[2]


def default_duration(code):
    return EVENTS.get(code, ("", "", 5, 60))[3]


def fips_for(zones):
    out = []
    for z in zones:
        f = FIPS_FOR_ZONE.get(z)
        if f and f not in out:
            out.append(f)
    return out or ["018127"]
