"""
Text workstation documents: the AWIPS header block, the product body, the
editor operations (wrap, reformat, insert, segments) and the dispatch
pipeline that hands a finished product to BMH and the LOTIEM feeds.

Files live in data/products:  <AFOSCMD>_<utcstamp>.txt / .json
"""

import json
import re
import textwrap
import uuid
from datetime import datetime
from pathlib import Path

from . import events, product_text, timeutil as tu
from .engine import Alert
from .config import DATA, FIPS_CODES, UGC_CODES, WFO

PRODUCT_DIR = DATA / "products"
PRODUCT_DIR.mkdir(parents=True, exist_ok=True)

HARD_BREAK = re.compile(r"(\$\$|&&|\.\.\.|\.)")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


# ── Header block ────────────────────────────────────────────────────────
class HeaderBlock:
    """AWIPS / WMO header for one product."""

    def __init__(self, ttaaii="WUUS53", cccc="KLOT", bbb="NOR", version="A",
                 wsfo="CHI", category="SVR", designator="LOT", addressee="ALL",
                 action="NEW", etn=8, created=None):
        self.ttaaii = ttaaii
        self.cccc = cccc
        self.bbb = bbb
        self.version = version
        self.wsfo = wsfo
        self.category = category
        self.designator = designator
        self.addressee = addressee
        self.action = action
        self.etn = int(etn)
        self.created = created or tu.central_time()

    @classmethod
    def from_category(cls, category, **kw):
        code = (category or "SVR")[:3].upper()
        kw.setdefault("ttaaii", events.WMO_PRODUCT.get(code, "WWUS53"))
        return cls(category=code, **kw)

    @property
    def awips_id(self):
        return f"{self.category}{self.designator}"

    @property
    def wmo_line(self):
        return (f"{self.ttaaii} {self.cccc} "
                f"{tu.to_central(self.created).astimezone(tu.UTC).strftime('%d%H%M')}")

    @property
    def afos_cmd(self):
        return f"{self.category}{self.designator}"

    def lines(self):
        return [
            "000",
            self.wmo_line,
            self.bbb,
            "",
            f"AFOS CMD: {self.afos_cmd}  ({self.category}{self.designator})",
            f"WMO TTAAii Header: {self.ttaaii}",
            f"CCCC: {self.cccc}",
            f"AWIPS ID: {self.awips_id}",
            f"BBB Version: {self.version}   BBB: {self.bbb}",
            f"WSFO ID: {self.wsfo}   Product Category: {self.category}   "
            f"Designator: {self.designator}   Addressee: {self.addressee}   "
            f"Action: {self.action}   ETN: {self.etn:04d}",
        ]

    def to_dict(self):
        return dict(self.__dict__,
                    created=tu.to_central(self.created).isoformat())


# ── Document ────────────────────────────────────────────────────────────
class ProductDocument:
    """The text being edited, its header block and its hazard segments."""

    def __init__(self, header=None, body="", title="New Text Message",
                 sid="WXJ75", operational=True):
        self.id = uuid.uuid4().hex[:10]
        self.header = header or HeaderBlock.from_category("SVR")
        self.body = body
        self.title = title
        self.sid = sid
        self.operational = operational
        self.segments = []
        self.locked = False
        self.auto_wrap = True
        self.wrap_width = 69
        self.created = tu.central_time()
        self.modified = self.created
        self.dispatched = False
        self.dispatched_to = []
        self.text_color = "#1a5276"
        self.zones = list(UGC_CODES[6:8]) if len(UGC_CODES) > 7 else ["INZ001"]

    def voice_text(self):
        """What VoiceText Paul reads for this product."""
        code = self.header.category[:3].upper()
        until = tu.fmt_time(tu.add_minutes(tu.central_time(),
                                           events.default_duration(code)))
        return product_text.spoken_from_document(self, until)

    # -- header / body ---------------------------------------------------
    @property
    def header_text(self):
        return "\n".join(self.header.lines())

    @property
    def full_text(self):
        parts = [self.header_text, "-" * 25]
        if self.body.strip():
            parts.append(self.body.rstrip())
        if self.segments:
            parts.append("\n".join("$$" for _ in self.segments))
            parts.extend(s for s in self.segments if s.strip())
        return "\n".join(parts)

    def product_id(self):
        return f"{self.header.afos_cmd}_{tu.utc_time():%Y%m%d_%H%M%S}"

    # -- operations ------------------------------------------------------
    def wrap(self, width=None):
        width = int(width or self.wrap_width)
        out = []
        for para in self.body.split("\n"):
            if not para.strip() or para.strip() in ("$$", "&&"):
                out.append(para)
                continue
            out.append(textwrap.fill(para, width=width, break_long_words=False,
                                     break_on_hyphens=False))
        self.body = "\n".join(out)
        return self.body

    def reformat(self, width=None):
        """Collapse whitespace and re-flow at sentence boundaries."""
        flat = re.sub(r"\s+", " ", self.body).strip()
        sentences = SENTENCE_END.split(flat)
        lines, cur = [], ""
        for s in sentences:
            if len(cur) + len(s) + 1 > (width or self.wrap_width) and cur:
                lines.append(cur)
                cur = s
            else:
                cur = f"{cur} {s}".strip()
        if cur:
            lines.append(cur)
        self.body = "\n".join(lines)
        return self.body

    def insert_block(self, kind):
        """Insert: IMPACT, CTAs or TCV."""
        blocks = {
            "IMPACT": ("IMPACT...Expect damage to roofs, siding, and trees. "
                       "Flying debris will be dangerous to those caught "
                       "without shelter."),
            "CTAs": ("PRECAUTIONARY/PREPAREDNESS ACTIONS...\n\n"
                     "For your protection move to an interior room on the "
                     "lowest floor of a building. Severe thunderstorms "
                     "produce damaging wind, large hail, and frequent "
                     "lightning."),
            "TCV": ("TIME...MOT...LOC 2215Z 245DEG 34KT 4145 8720"),
        }
        block = blocks.get(kind, "")
        self.body = (self.body.rstrip() + "\n\n" + block) if self.body else block
        return block

    def add_segment(self, text, kind="hazard"):
        self.segments.append(text)
        return len(self.segments) - 1

    def edit_segment(self, index, text):
        if 0 <= index < len(self.segments):
            self.segments[index] = text
            return True
        return False

    def remove_segment(self, index):
        if 0 <= index < len(self.segments):
            return self.segments.pop(index)
        return None

    def combine_segments(self, indexes=None):
        indexes = indexes or list(range(len(self.segments)))
        chosen = [self.segments[i] for i in indexes if 0 <= i < len(self.segments)]
        if not chosen:
            return ""
        merged = "\n\n".join(s.strip() for s in chosen)
        self.segments = [s for i, s in enumerate(self.segments)
                         if i not in indexes] + [merged]
        return merged

    # -- persistence -----------------------------------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "sid": self.sid,
            "operational": self.operational,
            "header": self.header.to_dict(),
            "body": self.body,
            "segments": self.segments,
            "created": self.created.isoformat(),
            "modified": self.modified.isoformat(),
            "dispatched": self.dispatched,
            "dispatched_to": self.dispatched_to,
        }

    def save(self, path=None):
        path = Path(path) if path else PRODUCT_DIR / f"{self.product_id()}.json"
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        txt = path.with_suffix(".txt")
        txt.write_text(self.full_text, encoding="utf-8")
        return txt, path


# ── Dispatch (LOTWPS -> LOTIEM -> BMH / feeds) ──────────────────────────
class Dispatcher:
    """Send a product out: BMH broadcast cycle, email, IEMBot, websites."""

    def __init__(self, engine=None, logger=None):
        self.engine = engine
        self.log = logger or (lambda m: None)
        self.sent = []

    def dispatch(self, doc, to_bmh=True, to_email=False, to_iembot=True,
                 to_websites=True, stations=None, interrupt=False):
        stations = stations or ["WXJ75", "KBB58"]
        targets = []
        if to_bmh:
            targets.append("BMH")
        if to_email:
            targets.append("Email")
        if to_iembot:
            targets.append("IEMBOT")
        if to_websites:
            targets.append("Websites & Outlets")
        txt, js = doc.save()
        doc.dispatched = True
        doc.dispatched_to = targets
        code = doc.header.category[:3].upper()
        record = {
            "id": doc.id, "product": doc.header.awips_id,
            "category": code, "action": doc.header.action,
            "title": doc.title, "time": tu.fmt_stamp(), "utc": tu.fmt_time_utc(),
            "targets": targets, "file": str(txt), "stations": stations,
            "interrupt": interrupt,
        }
        self.sent.append(record)
        # queue it on the transmitters so the broadcast cycle picks it up
        if to_bmh and self.engine:
            for sid in stations:
                tx = self.engine.transmitters.get(sid)
                if not tx:
                    continue
                alert = None
                if code in events.EVENTS:
                    alert = Alert(code, doc.zones, action=doc.header.action,
                                  product=code, sid=sid, etn=doc.header.etn,
                                  text=doc.voice_text())
                    tx.add_alert(alert)
                if interrupt and alert:
                    self.engine.transmit(sid, alert)
                else:
                    tx.queue.append((record["product"], txt))
        self.log(f"DISPATCH {record['product']} -> {', '.join(targets) or 'nowhere'}")
        return record

    def sent_alerts(self):
        return list(reversed(self.sent))
