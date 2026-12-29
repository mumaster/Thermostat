# Ketel-ESP32: design

Second device of the iThermostat project. Written 2026-11-08 and **approved by the user on 2026-11-08**. No firmware written yet; the next step is an implementation plan.
Lines marked **(my call)** were proposed by Claude and not discussed separately; check them while reading.

## Why

The wall screen (`woonkamer-scherm.yaml`, LilyGO T5-4.7 S3) has a target temperature knob, but nothing acts on it.
This device sits at the boiler, talks OpenTherm to it, and makes the boiler heat the living room to the screen's target.
It replaces the Remeha iSense thermostat.

## Goals

- Modulating control: the ESP picks the flow-water temperature the boiler should make. The boiler does not just switch on and off.
- Heating keeps working without Home Assistant (HA). HA only watches and can steer.
- Safe behaviour when contact with the screen is lost (see "Fallback").
- Flow and return pipe temperatures measured, logged in HA, and usable for a return-temperature limiter.
- Prepared for Zigbee radiator knobs later: HA can add heat demand for other rooms.
- Heating status goes back to the screen (flame icon, "no contact" notice).
- Heating can be switched off on purpose with the knob ("Uit" below 15), for summer or holidays.

## Non-goals (for this step)

- Weather-compensated heating curve (stooklijn). Possible later with HA's outdoor temperature.
- Zigbee knobs and the HA automations that use them.
- How the flame and "no contact" look on the screen. That gets its own mockup round, as usual for screen changes.
- Hot tap water control. The boiler keeps its own tap-water settings.
- A printed enclosure for the boiler box. A stock project box or a later print is fine.

## Anti-goals (failure even if it "works")

- The boiler heating at full power because the ESP froze, rebooted or lost contact.
- No hot tap water because of this device.
- Basic heating that depends on HA.
- Any change inside the boiler beyond the thermostat terminals.
- No way back: the iSense stays in a drawer as the rollback.

## Hardware

| Part | Detail |
|---|---|
| Boiler | Remeha Avanta 28c, combi (heating + tap water), condensing ("HR 107"). Supports OpenTherm (currently runs the iSense). |
| Microcontroller | "NodeMCU ESP-32S" 38-pin dev board, ESP-WROOM-32-type module (no PSRAM), CP2102 USB, USB-C. Pin labels on the back checked from the user's photo. |
| OpenTherm interface | DomoticX "Opentherm module MASTER V2": PC817 optocouplers (isolated), 3.3 V logic. Terminals 3V3, GND, IN, OUT, OT1, OT2. |
| Pipe sensors | 2× LilyGO waterproof DS18B20 on one 1-Wire bus, one 4.7 kΩ pull-up. |
| Power | One 2-port 5 V USB adapter, at least 2.4 A total, in the free socket next to the boiler. Port 1: ESP (USB-C). Port 2: old thermostat wire down to the wall screen. |

## Wiring and pins

ESPHome's `in_pin` is the ESP input, wired to the adapter's **IN**. `out_pin` is the ESP output, wired to the adapter's **OUT**. This adapter is labelled from the ESP's side (confirmed on the boiler, 2026-12-29); wired the other way round, the boiler never replies.

| From | To (ESP32 pin, board label) | Note |
|---|---|---|
| Adapter IN | GPIO18 (P18) | ESPHome `in_pin` |
| Adapter OUT | GPIO19 (P19) | ESPHome `out_pin` |
| Adapter GND | GND (pin next to P19) | |
| Adapter 3V3 | 3V3 (other row, antenna-end corner) | |
| Adapter OT1/OT2 | Boiler OpenTherm terminals | Where the iSense wire is now. Either polarity works. |
| DS18B20 data (yellow/white, both) | GPIO23 (P23) | 4.7 kΩ between GPIO23 and 3V3 |
| DS18B20 red / black (both) | 3V3 / GND | |

Why these pins: none is a strapping pin (0, 2, 5, 12, 15), a flash pin (6–11) or input-only (34–39), and 16/17 are left free.
GND, P19 and P18 sit next to each other, so the adapter wiring is short. P23 sits next to a GND pin.

Sensor placement: one sensor on the heating flow pipe (aanvoer), one on the return pipe (retour), close under the boiler.
Use heat paste, cable ties, and foam pipe insulation over the sensor.
The pipes under the boiler also include gas and tap water, so identify the flow and return pipes together with the user before fitting.

## Installation and power

1. Pull the boiler's plug before opening its front panel (230 V inside).
2. Disconnect the iSense wire from the boiler's OpenTherm terminals. Connect OT1/OT2 of the adapter there with a short 2-wire cable. Look up the terminal numbers in the Avanta manual.
3. The ESP and adapter go in a small box on the wall next to the boiler, not inside the boiler casing.
4. The old thermostat wire is now the screen's power line: at the boiler end it goes to USB port 2 (5 V and GND), and at the wall to the T5's 5 V and GND, with a 100 µF / 16 V capacitor across it at the screen. Mark + and −. Never connect this wire to the boiler terminals again while it carries 5 V.
5. Measure the voltage at the screen while Wi-Fi is busy. If it drops below about 4.6 V, send 12 V down the wire instead and step it down to 5 V at the screen **(my call: threshold and the 12 V fallback)**.

## Firmware (ESPHome)

- New file `ketel-esp32.yaml` in the project folder, device name `ketel-esp32` **(my call)**. Same Wi-Fi, encrypted API and OTA setup as the screen, using `secrets.yaml` (new secret: `packet_transport_key`; the user adds it, never printed or committed).
- Both devices on the same, current ESPHome version. The screen was last built with 2026.6.5; check that `packet_transport` and `opentherm` exist in the version used and upgrade both if needed.
- Entity names in Dutch, like the screen.

### OpenTherm

- The official ESPHome `opentherm` component: hub with `in_pin: GPIO18`, `out_pin: GPIO19`, `ch_enable: true`, `dhw_enable: true`.
- Turn on `sync_mode` if the log shows many invalid boiler replies. The docs mention 1-Wire sensors as a common cause.
- Boiler setpoint: the `t_set` control setpoint, written in °C by the device's own logic (below), not driven straight by the PID. Use the opentherm `number` platform, or the `output` platform with a known min/max mapping. **Left to the builder.**
- Read from the boiler: `t_boiler` (flow), `t_ret` (return, if the Avanta reports it), `rel_mod_level`, `ch_pressure`, `t_dhw`, and binary `flame_on`, `ch_active`, `dhw_active`, `fault_indication`. The Avanta is older; first run logs which values it actually answers, and unanswered ones are removed.

### Pipe sensors

- `one_wire` (GPIO23) + `dallas_temp`, update every 30 s **(my call)**. Sensors named "Aanvoer leiding" and "Retour leiding" **(my call)**, identified by address on first boot (warm one pipe or hold one sensor).
- Template sensor "Delta T" = flow − return.

### Link with the screen (no HA needed)

ESPHome `packet_transport` over `udp`, encrypted with the shared key, `rolling_code_enable: true` on both providers and `ping_pong_enable: true` on both consumers. UDP broadcast on the home LAN **(my call; unicast to fixed IPs is the alternative)**.

| Direction | Values |
|---|---|
| Screen → ketel | Room temperature (BME280), target temperature (template sensor mirroring the "Gewenste temperatuur" number, because packet_transport can't share numbers) |
| Ketel → screen | `flame_on`, `ch_active`, link status, control mode (normal / holding / off) |

- The ketel tracks when it last received a valid room temperature and target. The ping-pong `status` binary sensor is an extra signal, not the only one.
- On the screen, the flame shows only when `ch_active` and `flame_on` are both true. `flame_on` alone can mean tap water.

### Who sets the target

The screen's "Gewenste temperatuur" number stays the one source of the living-room target. HA changes the target by writing that number on the screen, not by setting the ketel's climate target. The ketel's climate entity shows the target but doesn't accept a different one **(my call; keeps the screen and the boiler from disagreeing)**.

**Switching heating off on purpose (summer, holiday): decided by the user.** One step below 15 on the knob means "Uit". The screen shows "Uit" instead of "Gewenst …". HA switches off the same way, by setting the screen's number to that step.
- The screen number gets one extra step below 15 (for example 14.5) that means Uit. The screen sends it like any other target **(my call: how it's encoded)**.
- Uit on the ketel: heating setpoint 0 and no heating demand. Tap water keeps working. The HA extra demand is ignored too, so Uit means the whole house is off **(my call)**.
- The screen already remembers its value across power cuts (`restore_value`), so Uit stays Uit after a reboot. That's on purpose, and visible on the screen.
- If contact is lost while set to Uit, the ketel stays off.

### Control logic

1. **Room loop:** ESPHome `pid` climate, "Woonkamer verwarming". Sensor = room temperature received from the screen. Target = target received from the screen. Starting values from the ESPHome example (kp 0.4, ki 0.004), then `climate.pid.autotune` on a cold day, then hand-tuning.
2. **Mapping:** PID output 0–100 % maps to a water temperature between a minimum (about 25 °C) and "Max aanvoertemperatuur" (number in HA, default 70 °C). 0 % means no heating demand (setpoint 0) **(my call: 25 °C and 70 °C)**.
3. **HA extra demand:** number "Extra warmtevraag" (°C water temperature, 0 = none), settable from HA. It counts only if HA wrote it in the last 15 minutes. HA has to resend it at least every 10 minutes. Until there are Zigbee knobs it stays 0.
4. **Combine:** requested water temperature = the higher of the room loop's result and a valid extra demand.
5. **Return limiter:** switch "Retourbegrenzer" (default **off**, value kept across reboots) and number "Max retourtemperatuur" (default 55 °C). When on and the return pipe is above the limit, lower the requested water temperature by 2 °C per °C above the limit, but never below 40 °C. The return value comes from the DS18B20, or from `t_ret` if the boiler reports it **(my call: 2 °C/°C and the 40 °C floor, to be tuned with data)**.
6. **Send:** the result goes to `t_set`. Tap water is never blocked.

### Fallback when contact with the screen is lost

"Lost" = no valid room temperature or target received for 3 minutes, or the room temperature is NaN **(my call: 3 minutes)**.

| Situation | Behaviour |
|---|---|
| HA down, screen reachable | Normal. Nothing changes. |
| Contact lost, first 60 minutes | Hold: keep sending the last requested water temperature, from just before contact was lost. PID paused. |
| Contact lost longer than 60 minutes | Off: setpoint 0, no heating demand. Tap water keeps working. A valid HA extra demand still counts. |
| Contact back | Back to normal at once. Reset the PID integral so it doesn't jump **(my call)**. |
| Ketel ESP dead or rebooting | The boiler gets no commands. Must be tested (see below). |

The mode shows in HA and is sent to the screen.

## Changes after the code review (2026-11-08)

The independent review of the firmware led to these additions. They tighten the rules above; none changes what the user decided.
- **Frozen room reading = lost.** A stuck BME280 keeps its last value. The screen now sends NaN after 3 min without a new reading, so the ketel holds instead of heating to the maximum forever.
- **No spike when contact comes back.** The PID's first output after a gap is ignored; the held value stays until a fresh output arrives (about 15 s).
- **The off state is latched.** After the 60-minute hold, the ketel stays off until a new packet from the screen arrives, so the 49.7-day `millis()` wrap can't bring the hold back. An expired HA extra demand also stays expired until HA writes again.
- **An extra demand below 25 °C counts as none.** Otherwise it would make the boiler fire at its own minimum.
- **"Uit" survives a ketel reboot**, kept in flash, even when the screen can't be reached.
- **Link status within about 2 minutes:** `ping_pong_recycle_time: 60s` on both devices. Each also shows the other's status ("Scherm verbinding" and "Ketel verbinding").
- **Restart if the OpenTherm hub fails** (internal timer error), but not within 5 minutes of boot.
- **Climate entity:** the PID climate is internal. HA shows the target as the "Gewenste temperatuur (scherm)" sensor. This is simpler than a climate entity that has to refuse target and mode changes.

## Tests before relying on it

- First run: the boiler answers, and the log shows which values it reports.
- Each fallback row above, timed: Wi-Fi off, screen unplugged, HA stopped.
- **ESP unplugged and ESP rebooting:** the boiler must stop heating, not go to full heat. The OpenTherm spec lets a boiler treat a low line with no messages for 5 s as "heat on". Watch the boiler for a few minutes in both cases.
  - Do this test first, right after the first successful OpenTherm contact, while the iSense is still on hand. Don't rely on the ketel ESP until it passes **(my call)**.
  - Pass: within 5 minutes of unplugging the USB, or during a reboot or OTA update, the boiler shows no heating demand and the burner doesn't start for heating. The ESP and the adapter share one USB supply, so "unplugged" covers both losing power together **(my call)**.
  - If it fails, first fix: add a resistor on GPIO19 that holds the adapter's OUT terminal (its transmit input) at the OpenTherm idle level while the ESP boots or has no power, after checking the adapter's circuit. ESPHome holds `out_pin` HIGH when idle, so this is most likely a **pull-up to 3V3** (check the adapter's polarity first). If that isn't enough, stop and decide with the user (relay in the OpenTherm loop, or a lower maximum flow temperature in the boiler's own menu) **(my call)**.
- Tap water works in every mode.
- The Avanta's own frost protection: check the boiler manual for how it behaves with no heating demand.
- Voltage at the screen under load (see Installation).

## Approaches considered

**How the heating is regulated**
- **A. Modulating PID on the ketel-ESP (chosen).** Steady temperature, fewer burner starts, better condensing. Works without HA. Needs tuning.
- B. On/off thermostat with a fixed water temperature. Simple, no tuning, but more overshoot and cycling, and it loses most of what OpenTherm offers.
- C. Regulation in HA (Versatile/Better Thermostat, as in the project manual). Dropped: heating would depend on HA.

**How the screen and the ketel talk**
- **Directly with ESPHome `packet_transport` over UDP (chosen).** Needs only the Wi-Fi router. HA stays optional.
- Only through HA (as in the project manual). Dropped: heating would depend on HA.
- ESP-NOW, which works even without the router. Not chosen: more complex, and losing the router is already covered by the fallback.

## Left to the builder

- Exact ESPHome structure for the control logic (template sensors, scripts or a lambda) and the choice of opentherm `number` vs `output` for `t_set`.
- PID update rate and sensor filtering (the PID runs on each new room temperature, which arrives with each packet).
- The ketel's API `reboot_timeout` (keep 0 s like the screen, so a missing HA never reboots it).
- Logging levels.
