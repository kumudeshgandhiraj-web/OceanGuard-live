# Satellite communication: design (Phase 4 groundwork)

Status: **prototype of the software layer only.** No satellite hardware or service is integrated or tested. Not a certified maritime safety device.

## Idea
GPS gives position but cannot download anything. Beyond mobile coverage, a boat needs a link that can carry a *very small* message. So the app does the heavy work ashore and sends a tiny **bulletin**.

```
Official data (INCOIS, IMD, ...)
        |
  Gateway (services/satellite.py)   builds one ~50-90 character bulletin per position
        |
  Relay: authorized satellite messaging service or SMS   (NOT built; needs a provider)
        |
  Boat device -> phone app (static/satcodec.js)   decodes, shows age, flags missing data
```

## What exists in this repo
- `services/satcodec.py` / `static/satcodec.js`: compact binary format with CRC-16, text form `OG1:...`. Python and JS decoders are tested against each other.
- `services/satellite.py` and `GET /api/sat/bulletin?lat=&lon=`: the gateway.
- App card "Satellite / low-signal bulletin": paste a received bulletin, see warnings, sea conditions, fishing zones, **issue time and age**, and the last saved bulletin when offline.
- Tests: `python tests/test_satcodec.py` (round trip, size budget, corruption, JS match).

## Safety rules built into the format
1. **"Could not check" is never shown as "no warnings".** Flags record whether each source was reachable.
2. **Age is always shown;** a warning appears after 6 hours (or if the phone clock is wrong).
3. **Corrupted or unknown messages are rejected** (checksum, version).
4. **Sample data stays labelled** through the whole chain.
5. The app **receives only**. Distress and SOS must use properly authorized, tested equipment (for example Distress Alert Transmitters or VHF), not this app.

## Open items (need real-world answers)
| Question | Who can answer |
| --- | --- |
| Which authorized service can deliver short messages to a boat, and at what price per message? (The project doc mentions Skylo/BSNL; verify current availability and terms.) | BSNL, Skylo, Coast Guard, fisheries department |
| Do boats already carry transponders or DATs under government schemes that could carry bulletins? | State fisheries departments, INCOIS |
| How does the device hand text to the phone app: Bluetooth, USB, or manual paste? | Chosen hardware vendor |
| Who may legally send safety bulletins to fishermen over such a channel? | INCOIS, IMD, Coast Guard |
| Message size and rate limits of the chosen service. The current bulletin is about 50-90 characters. | Provider documentation |

## Suggested steps
1. Agree with INCOIS/IMD that bulletins may be built from their data and who must approve wording.
2. Choose one pilot channel (satellite message or SMS) and measure cost, delay and delivery on land first.
3. Add a receive path in the app for that device (Bluetooth or serial) in place of manual paste.
4. Field-test with experienced fishermen and cooperatives before any safety use (Phase 5).
5. Reduce cost through shared devices in cooperatives and institutional support, without promising free satellite messages.

## Data in bulletins
Bulletins carry whatever the live sources return: cyclone alerts (GDACS) and sea conditions (Open-Meteo). Fishing zones are marked "not included" until INCOIS is connected.

## Not done
Satellite hardware integration, sending messages from the boat, and a bulletin schedule or push service.
