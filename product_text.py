"""
AWIPS / NWS product text builders: WMO + AWIPS headers, WarnGen warnings,
WatchGen watches, the Text Editor document and the SAME header for them.
"""

from . import events, timeutil as tu
from .config import WFO, WFO_CITY, WFO_NAME
from . import products
from .products import STATIC, _meta, static_message

HEADER_RULE = "-" * 25


def wmo_header(product, dt=None, cccc="KLOT", bbb="NOR", ttaaii=None):
    """TTAAii CCCC DDHHMM [BBB]"""
    dt = tu.to_central(dt)
    tt = ttaaii or events.WMO_PRODUCT.get(product, "WWUS53")
    return f"{tt} {cccc} {dt.strftime('%d%H%M')}"


def awips_id(product):
    return f"{product}{WFO}"


def awips_header_block(product, dt=None, cccc="KLOT", bbb="NOR",
                       ttaaii=None, wsfo="CHI", designator="LOT",
                       addressee="ALL", action="NEW"):
    dt = tu.to_central(dt)
    tt = ttaaii or events.WMO_PRODUCT.get(product, "WWUS53")
    return "\n".join([
        "000",
        f"{tt} {cccc} {dt.strftime('%d%H%M')}",
        bbb,
        "",
        f"AFOS CMD: {events.AFOS_CMD.get(product, product + 'LOT')}",
        f"WMO TTAAii Header: {tt}",
        f"CCCC: {cccc}",
        f"AWIPS ID: {awips_id(product)}",
        f"WSFO ID: {wsfo}    Product Designator: {designator}    "
        f"Addressee: {addressee}    Action: {action}",
    ])


def ugc_line(zones, action="NEW", until_utc=None):
    """INZ001-INZ002- until 1200 UTC."""
    z = "-".join(zones)
    tail = f" until {until_utc.strftime('%d%H%MZ')}" if until_utc else ""
    return f"{z}-{tail}"


def lat_lon_line(polygon):
    if not polygon:
        return "LAT...LON 4145 8720 4135 8720 4135 8705 4145 8705"
    pts = []
    for lat, lon in polygon:
        pts.append(f"{abs(lat)*100:.0f} {abs(lon)*100:.0f}")
    return "LAT...LON " + " ".join(pts)


def build_warning(product, zones=None, dt=None, duration=None, action="NEW",
                  etn=8, loc=None, motion=None, source=None, cities=None,
                  polygon=None, calls_to_action=None, hazard_details=None,
                  cta=True):
    """WarnGen product text (AWIPS header, UGC, basics, hazard, pathcast)."""
    dt = tu.to_central(dt)
    code = (product or "SVR")[:3].upper()
    haz = events.HAZARDS.get(code, events.HAZARDS["SVR"])
    name = events.event_name(code)
    zones = zones or ["INZ001", "INZ002"]
    duration = int(duration or events.default_duration(code))
    until = tu.add_minutes(dt, duration)
    loc = loc or events.LOCATIONS[0]
    motion = motion or events.MOTIONS[0]
    source = source or haz["source"]
    details = hazard_details or (
        "HAZARD...60 mph wind gusts and quarter size hail. "
        "SOURCE...Radar indicated. IMPACT...Expect damage to roofs, siding, "
        "and trees.")
    city_list = cities or events.CITIES.get(zones[0], events.CITIES["INZ001"])
    calls = calls_to_action or haz["calls"][0]
    tt = events.WMO_PRODUCT.get(code, "WWUS53")
    awips = awips_id(code)

    lines = [
        "000",
        wmo_header(code, dt),
        "NOR",
        "",
        ugc_line(zones, action, until),
        f"{awips}-{etn:04d}" if code not in ("SPS",) else awips,
        "",
        f"{tu.fmt_product_time(dt)}",
        "",
        f"{name.upper()}",
        "",
        f"The National Weather Service in {WFO_CITY.split('/')[0].strip()} "
        f"has issued a {name} for",
        "",
        f"{', '.join(zones)}",
        "",
        lat_lon_line(polygon),
        "",
        haz["basics"].format(time=tu.fmt_time(dt), loc=loc, mot=motion),
        "",
        f"{details}",
        "",
        "Locations impacted include...",
        ", ".join(city_list) + ".",
        "",
    ]
    if cta:
        lines += ["PRECAUTIONARY/PREPAREDNESS ACTIONS...", "", calls, "", "&&"]
    lines += [
        "",
        "LAT...LON " + " ".join(f"{abs(a)*100:.0f} {abs(b)*100:.0f}"
                                for a, b in (polygon or [(41.45, -87.20),
                                                         (41.35, -87.20),
                                                         (41.35, -87.05),
                                                         (41.45, -87.05)])),
        "",
        f"TIME...MOT...LOC {dt.strftime('%d%H%M')}Z "
        f"4145 8720 {motion.split()[-2]}",
        "",
        "$$",
        "",
        f"EAS CODE: {code}   UGC: {','.join(zones)}   ETN: {etn:04d}",
        f"Source: {source}",
    ]
    return "\n".join(lines)


def build_watch(product, zones=None, dt=None, duration=None, action="NEW",
                etn=8):
    """WatchGen product text."""
    dt = tu.to_central(dt)
    code = (product or "SVA")[:3].upper()
    name = events.event_name(code)
    zones = zones or ["INZ001", "INZ002", "INZ003"]
    until = tu.add_minutes(dt, duration or events.default_duration(code))
    return "\n".join([
        "000",
        wmo_header(code, dt),
        "NOR",
        "",
        ugc_line(zones, action, until),
        f"{awips_id(code)}-{etn:04d}",
        "",
        tu.fmt_product_time(dt),
        "",
        name.upper(),
        "",
        f"The National Weather Service in {WFO_CITY.split('/')[0].strip()} "
        f"has issued a {name} for",
        "",
        ", ".join(zones),
        "",
        f"Conditions are favorable for hazardous weather across "
        f"{', '.join(zones)}, in effect until {tu.fmt_time(until)}.",
        "",
        "PRECAUTIONARY/PREPAREDNESS ACTIONS...",
        "",
        "Review your severe weather plan and be ready to act. Stay tuned to "
        "NOAA Weather Radio for the latest forecasts and warnings.",
        "",
        "&&",
        "",
        "$$",
        f"EAS CODE: {code}   UGC: {','.join(zones)}   ETN: {etn:04d}",
    ])


def build_svs(product, zones=None, dt=None, duration=None, action="CON",
              etn=8, loc=None, motion=None):
    """Severe Weather Statement / follow-up (SVS, FFS, FLS, MWS)."""
    dt = tu.to_central(dt)
    code = (product or "SVS")[:3].upper()
    zones = zones or ["INZ001", "INZ002"]
    until = tu.add_minutes(dt, duration or 45)
    return "\n".join([
        "000",
        wmo_header(code, dt),
        "NOR",
        "",
        ugc_line(zones, action, until),
        f"{awips_id(code)}-{etn:04d}",
        "",
        tu.fmt_product_time(dt),
        "",
        f"{events.event_name(code).upper()}",
        "",
        "..." + ("the warning is continued" if action == "CON"
                 else "the warning is cancelled" if action == "CAN"
                 else "the warning has expired") + "...",
        "",
        f"The National Weather Service in Chicago continues the "
        f"{events.event_name(code)} for {', '.join(zones)} until "
        f"{tu.fmt_time(until)}.",
        "",
        f"At {tu.fmt_time(dt)}, radar indicated the storm was near "
        f"{loc or events.LOCATIONS[0]}, {motion or events.MOTIONS[0]}.",
        "",
        "PRECAUTIONARY/PREPAREDNESS ACTIONS...",
        "",
        events.HAZARDS.get("SVR", events.HAZARDS["SVR"])["calls"][0],
        "",
        "&&",
        "",
        "$$",
    ])


def build_sps(zones=None, dt=None, duration=60):
    dt = tu.to_central(dt)
    return build_warning("SPS", zones=zones, dt=dt, duration=duration,
                         cta=True)


def build_plain_statement(title, body, product="SPS", dt=None):
    dt = tu.to_central(dt)
    return "\n".join(["000", wmo_header(product, dt), "NOR", "",
                      tu.fmt_product_time(dt), "", title.upper(), "", body,
                      "", "$$"])


def same_header_for(code, zones, duration_minutes=None, action="NEW",
                    station="KLOT/NWS-", now=None):
    """ZCZC line for a warning (EAS table code, 15 minute purge steps)."""
    dur = int(duration_minutes or events.default_duration(code))
    fips = events.fips_for(zones)
    eas_code = code if code in events.EAS_EVENTS else "SPS"
    from . import audio
    return audio.build_same_header(eas_code, fips, purge_minutes=dur,
                                   station=station)


def default_text_document(product="SVR", zones=None, dt=None):
    """What the Text Editor opens with (blue product text)."""
    dt = tu.to_central(dt)
    code = (product or "SVR")[:3].upper()
    header = awips_header_block(code, dt)
    body = build_warning(code, zones=zones, dt=dt)
    return header + "\n" + HEADER_RULE + "\n" + body


def compose_body(sid, kind, **kw):
    """Text for the 'New Text Message' / Compose & Dispatch window."""
    dt = kw.pop("dt", None)
    if kind == "station_id":
        return static_message("STATION_ID", sid, dt)
    if kind == "time":
        return static_message("CURRENT_TIME", sid, dt)
    if kind == "preparedness":
        return static_message("PREPAREDNESS_ACTIONS", sid, dt)
    if kind == "off_air":
        return static_message("OFF_AIR", sid, dt)
    if kind in STATIC:
        return static_message(kind, sid, dt)
    return ""


def afos_header_line(product, dt=None):
    return f"{events.WMO_PRODUCT.get(product, 'WWUS53')} KLOT " \
           f"{tu.to_central(dt).strftime('%d%H%M')}"


def spoken_from_document(doc, until):
    """Voice message text for a dispatched document."""
    code = doc.header.category[:3].upper()
    name = events.event_name(code)
    haz = events.HAZARDS.get(code, {})
    cta = (haz.get("calls") or [None])[0]
    return products.spoken_alert(doc.sid, name, doc.zones, until, cta)
