# KLOT LOTIEM TEXT WORKSTATION v3

A Python 3.13 / Tk operational-style workstation for NOAA Weather Radio
broadcasts from **WFO LOT - Chicago/Romeoville, IL** and Northwest Indiana,
built on the LOTWPS (Distributing) and LOTIEM (Receiving) frameworks.

    RUN_KLOT_LOTIEM.bat        (or)   python klot_app.py

## Voices
* **VoiceText Paul** - `C:\Users\nicho\Downloads\nws-paul\nws-paul\bin\voicetext_paul.exe`
  (it always renders `input1.txt` -> `output.wav` in its own folder)
* **Microsoft David** and **Microsoft Zira** (SAPI 5, via System.Speech)

## Audio chain (EAS / NWR alert)
SAME AFSK header burst x3 (ZCZC, 11025 Hz, mode NWS) ->
1050 Hz attention tone (9 s) -> VoiceText Paul message or recorded WAV ->
EOM burst x3 (NNNN) -> resume the regular program (the station's mode).

The SAME encoder (`rsrc/same_afsk.py`) is verified by decoding its own
bursts back; `Maintenance -> Test SAME encoder` runs the self-test.
audioop was removed in 3.13 - `klot/audio.py` uses `audioop` / `audioop-lts`
when present and falls back to pure `struct`/`array` code.

## Transmitters
| Station | Location | Freq | IP | Channel |
|---|---|---|---|---|
| WXJ75 | Val paraiso, IN | 162.4 0 0 Megahertz MHz | 10.0.0.117:3000 | 1 |
| KBB58 | Gary, IN | 162.4 2 5 Megahertz MHz | 10.0.0.117:3000 | 2 |

## Windows
* **KLOT LOTIEM TEXT WORKSTATION** - product editor (blue product text),
  AWIPS header strip (AFOS Cmd / WMO TTAAii / CCCC / AWIPS ID / WarnGen),
  Product / Event / Basics / Hazard Details / Calls to Action, segments,
  WarnGen Tools (polygon, ETN, times), UTC clock, auto-wrap and lock text,
  database search with automatic IEM/VTEC matching, Live Voice Message.
* **BMH Menu** - DAC/transmitter status, process status, comms manager,
  transmitter group, monitor / microphone, broadcast action and hazard,
  active transmitters, network status check, slide on/off.
* **BMH Station Controller** - weather message, SAME/EAS builder,
  transmitter control, operational modes, active alerts, live queue and
  broadcast cycle, transmit time lamps.
* **WarnGen / WatchGen**, **CAVE D2D**, **KLOT Polygon Tool**,
  **HazServices**, **Broadcast Cycles**, **Sent Alerts**, **Settings**.

## Sample data
Forecast, observation and climate numbers are sample values: the real
products come from the LOT server over the LOTWPS/LOTIEM link.
