#!/usr/bin/env python3
"""
SAME (Specific Area Message Encoding) AFSK encoder
==================================================
Produces real, decodable SAME data bursts for NOAA Weather Radio / EAS.

Encoding rules (47 CFR 11.31 / NOAA SAME specification):
  * binary "1" = 2083.3 Hz, binary "0" = 1562.5 Hz (mark / space)
  * 520.83 bits per second, ASCII sent least-significant bit first
  * every character is 10 bits: 1 start bit, 8 data bits LSB first,
    1 stop bit (NRZ), so the framing is 1xxxxxxxx0
  * 16 characters of 0xAB preamble before every message
  * the whole message is sent three times, one second apart

A "burst" is therefore: preamble + header text, repeated three times, with
1.0 s of silence between copies - exactly what a SAME decoder expects.
"""

import math
import struct

SAMPLE_RATE = 22050
MARK_HZ = 2083.3          # binary 1
SPACE_HZ = 1562.5         # binary 0
BAUD = 520.83
BITS_PER_CHAR = 10        # 1 start + 8 data + 1 stop
SAMPLES_PER_BIT = SAMPLE_RATE / BAUD     # ~42.336
START_BIT = 1
STOP_BIT = 0
VALID_ASCII_LOW = 0x20    # SAME characters are 7-bit printable ASCII
VALID_ASCII_HIGH = 0x7E
SAME_PREAMBLE_BYTE = 0xAB
SAME_PREAMBLE_BYTES = 16
BURST_REPEATS = 3
BURST_GAP_SEC = 1.0


def bits_for_byte(byte):
    """SAME character framing: start bit 1, 8 data bits LSB-first, stop bit 0.

    That is ten bits per character, "1xxxxxxxx0". The stop bit is a single 0
    (space) and the start bit a single 1 (mark), which is what lets a decoder
    find the character boundary on the wire.
    """
    if not 0 <= byte <= 0xFF:
        raise ValueError(f"byte out of range: {byte}")
    bits = [START_BIT]
    for i in range(8):
        bits.append((byte >> i) & 1)
    bits.append(STOP_BIT)
    return bits


# kept for callers that used the private name
_bits_for_byte = bits_for_byte


def text_to_bits(text):
    """ASCII text -> list of SAME bit values (start/stop framing included)."""
    bits = []
    for byte in text.encode("ascii", "replace"):
        bits.extend(_bits_for_byte(byte))
    return bits


def preamble_bits(count=SAME_PREAMBLE_BYTES):
    bits = []
    for _ in range(count):
        bits.extend(_bits_for_byte(SAME_PREAMBLE_BYTE))
    return bits


def bits_to_pcm(bits, rate=SAMPLE_RATE, amp=0.8):
    """Render bits as continuous-phase AFSK at exactly 520.83 bps.

    Bit boundaries fall on fractional sample positions, so every sample is
    placed by absolute time; the phase is continuous across mark/space
    changes, which is what a SAME decoder expects.
    """
    spb = rate / BAUD
    total = int(round(len(bits) * spb))
    phases = [0.0] * total
    freqs = [SPACE_HZ] * total
    for i in range(total):
        idx = int(i / spb)
        if idx >= len(bits):
            break
        freqs[i] = MARK_HZ if bits[idx] else SPACE_HZ
    out = bytearray()
    phase = 0.0
    for i in range(total):
        out.extend(struct.pack("<h", int(32767 * amp * math.sin(phase))))
        phase += 2 * math.pi * freqs[i] / rate
        if phase > 2 * math.pi:
            phase -= 2 * math.pi * int(phase / (2 * math.pi))
    return bytes(out)


def silence(seconds, rate=SAMPLE_RATE):
    return b"\x00\x00" * int(rate * seconds)


def check_header(header):
    """Validate and normalise a SAME header string.

    SAME headers are ASCII, start with ZCZC (alert) or NNNN (end of message)
    and end with a hyphen.
    """
    header = header.strip()
    if not header:
        raise ValueError("empty SAME header")
    if not (header.startswith("ZCZC") or header.startswith("NNNN")):
        raise ValueError(f"not a SAME header: {header!r}")
    if not header.endswith("-"):
        header += "-"
    try:
        header.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError("SAME header must be ASCII") from None
    return header


def message_bits(header, preamble=SAME_PREAMBLE_BYTES):
    """Preamble + header as one bit stream: a single burst copy."""
    return preamble_bits(preamble) + text_to_bits(check_header(header))


def copy_offsets(header, preamble=SAME_PREAMBLE_BYTES):
    """Bit offset of each of the three copies inside a burst, plus copy length."""
    msg_len = len(message_bits(header, preamble))
    gap_bits = int(round(BURST_GAP_SEC * BAUD))
    starts = [int(round(c * (msg_len + gap_bits))) for c in range(BURST_REPEATS)]
    return starts, msg_len


def same_burst(header, rate=SAMPLE_RATE, amp=0.8, trailing_gap=True):
    """One decodable SAME burst: preamble + header, repeated three times."""
    message = message_bits(header)
    pcm = bytearray()
    for i in range(BURST_REPEATS):
        pcm.extend(bits_to_pcm(message, rate=rate, amp=amp))
        # one second of silence after every copy, including the last, so the
        # following message starts on a clean bit boundary
        if trailing_gap or i != BURST_REPEATS - 1:
            pcm.extend(silence(BURST_GAP_SEC, rate))
    return bytes(pcm)


def same_preamble_only(repeats=1, rate=SAMPLE_RATE, amp=0.8):
    """Just the 0xAB preamble (used to lead an attention signal)."""
    bits = preamble_bits()
    pcm = bytearray()
    for _ in range(repeats):
        pcm.extend(bits_to_pcm(bits, rate=rate, amp=amp))
    return bytes(pcm)


def decode_bits_from_pcm(data, rate=SAMPLE_RATE):
    """Reference decoder used by the self-test: recover bits from PCM.

    Goertzel power at the two SAME tones over each bit window; the stronger
    tone wins. The Goertzel needs no alignment, which is what makes it
    robust against the fractional sample offsets in the burst.
    """
    total = len(data) // 2
    samples = struct.unpack("<%dh" % total, data[:total * 2])
    spb = rate / BAUD
    nbits = int(total / spb)

    def goertzel(win, freq):
        w = 2 * math.pi * freq / rate
        coeff = 2 * math.cos(w)
        s1 = s2 = 0.0
        for v in win:
            s0 = v + coeff * s1 - s2
            s2, s1 = s1, s0
        return abs(s1 * s1 + s2 * s2 - coeff * s1 * s2)

    bits = []
    for b in range(nbits):
        start = int(round(b * spb))
        end = min(total, int(round((b + 1) * spb)))
        win = samples[start:end]
        if len(win) < 8:
            continue
        pm = goertzel(win, MARK_HZ)
        ps = goertzel(win, SPACE_HZ)
        bits.append(1 if pm >= ps else 0)
    return bits


def decode_chars(bits, skip_preamble=True):
    """Walk start/data/stop framing and return (text, framing_errors).

    The 0xAB preamble decodes to printable ASCII too, so it is skipped by
    default: 16 characters of 0xAB come first in every burst copy. A
    character is accepted only when it has a 1 start bit, a 0 stop bit and a
    printable ASCII data byte; anything else is a framing error.
    """
    if skip_preamble:
        pre = len(preamble_bits())
        if bits[:pre] == preamble_bits():
            bits = bits[pre:]
    chars = []
    errors = 0
    i = 0
    while i + BITS_PER_CHAR <= len(bits):
        if bits[i] == START_BIT and bits[i + BITS_PER_CHAR - 1] == STOP_BIT:
            byte = 0
            for b in range(8):
                byte |= bits[i + 1 + b] << b
            if VALID_ASCII_LOW <= byte <= VALID_ASCII_HIGH:
                chars.append(chr(byte))
            else:
                errors += 1
            i += BITS_PER_CHAR
        else:
            errors += 1
            i += 1
    return "".join(chars), errors


def decode_text_from_bits(bits):
    """Text only, for callers that do not need the error count."""
    return decode_chars(bits)[0]


def verify_burst(header, rate=SAMPLE_RATE, amp=0.8):
    """Encode a burst and decode all three copies; report the details."""
    hdr = check_header(header)
    pcm = same_burst(hdr, rate=rate, amp=amp)
    bits = decode_bits_from_pcm(pcm, rate=rate)
    expected = message_bits(hdr)
    starts, msg_len = copy_offsets(hdr)
    copies = []
    for n, start in enumerate(starts, 1):
        window = bits[start:start + msg_len]
        text, framing_errors = decode_chars(window)
        bit_errors = sum(1 for i in range(min(len(expected), len(window)))
                         if expected[i] != window[i])
        copies.append({"copy": n, "text": text, "ok": text.strip() == hdr,
                       "bit_errors": bit_errors,
                       "framing_errors": framing_errors})
    return {
        "header": hdr,
        "seconds": len(pcm) / 2 / rate,
        "bits_per_copy": msg_len,
        "copies": copies,
        "ok": sum(1 for c in copies if c["ok"]) >= 2,
    }


def self_test(header="ZCZC-WXR-RWT-018127+1505-3301700-KLOT/NWS-"):
    """Encode a full three-copy burst and decode every copy back.

    Passes when at least two of the three copies decode to the exact header.
    """
    result = verify_burst(header)
    return result["ok"], " | ".join(c["text"] for c in result["copies"])


if __name__ == "__main__":
    import sys
    tests = [
        "ZCZC-WXR-RWT-018127+1505-3301700-KLOT/NWS-",
        "ZCZC-WXR-TOR-ILZ013-ILZ014+1505-3301700-KLOT/NWS-",
        "NNNN-",
    ]
    fails = 0
    for t in tests:
        ok, text = self_test(t)
        fails += 0 if ok else 1
        print(("PASS  " if ok else "FAIL  "), t)
        for part in text.split(" | "):
            print("        copy:", repr(part))
    sys.exit(1 if fails else 0)
