# WeAct RP2350B development breakout

*Written by Claude at Bob's direction.*

A development carrier for the WeAct Studio RP2350B core board (V1.0, 48 GPIOs).
**Status: first schematic draft. No PCB layout yet. Not built or tested.**

The schematic is in [weact_rp2350b_breakout.pdf](weact_rp2350b_breakout.pdf).

## Files

| File | What it is |
|---|---|
| `weact_rp2350b_breakout.kicad_sch` | Schematic (KiCad 7 format; KiCad 8/9 open it) |
| `weact_rp2350b_breakout.pdf` | The schematic as a PDF |
| `MCU_breakout.kicad_sym` | Project symbol library (CH224K) |
| `tools/make_schematic.py` | Generates the schematic. The netlist is defined there. |
| `tools/check_netlist.py` | Checks KiCad's exported netlist against what the generator intended |

The schematic is generated, so every connection is a net label on a pin rather
than a drawn wire. To regenerate and check it:

```sh
python3 tools/make_schematic.py
kicad-cli sch export netlist -o /tmp/net.net weact_rp2350b_breakout.kicad_sch
python3 tools/check_netlist.py /tmp/net.net
```

Once the design settles, the schematic can be tidied by hand in KiCad and the
generator retired.

## What's on the board

### Power

- **Input:** USB-C, with a CH224K USB-PD trigger. Jumper JP1 picks the requested
  voltage: 9, 12 or 15 V, or 20 V with no jumper. The CH224K reads the setting
  when the adapter is plugged in, so changing it means unplugging and plugging back in.
- **Protection:** a 3 A resettable fuse and an SMBJ22CA TVS diode right after the connector.
- **Regulators:** an AP63205 (5 V, 2 A) and an AP63203 (3.3 V, 2 A), both running
  from the PD voltage. Divider resistors on their EN pins keep them off below
  about 6.5 V, so **a 5 V-only adapter won't run the board.** Use a USB-C PD adapter.
- **PD OK LED:** lights when the PD contract is made and the 5 V rail is up.
- **VIN out (J2):** the raw PD voltage on a keyed JST-XH 2-pin connector in the
  power corner, for motor experiments and the like. It isn't brought to the GPIO
  rows, so a stray jumper can't put 12–20 V on a GPIO pin.

### POWER switch (SW1)

| Position | 3.3 V comes from | The WeAct's own LDO |
|---|---|---|
| **BOARD** | the AP63203 on the breakout | off (EN held low) |
| **WEACT USB** | the WeAct's LDO, powered from the WeAct's own USB-C | on |

The switch only drives enable pins, so no supply current goes through it. Its
two poles change together, so the breakout's 3.3 V regulator and the WeAct's
LDO can never both drive the 3.3 V rail.

WEACT USB mode lets you check that a breadboarded circuit runs from the WeAct's
USB alone. In that mode the WeAct's LDO supplies everything on the 3.3 V rail,
so keep the load within its rating (see open items below) and turn the LEDs off.

The 5 V rail always connects to the WeAct's 5V pin. The WeAct has a
reverse-blocking switch (its U2) between its USB VBUS and its 5 V net, so the
breakout can't back-feed your computer's USB port. **That protection depends on
the solder jumper beside the WeAct's U2 staying open.**

### GPIO access

- Sockets for the two 2×15 headers on the WeAct board, plus its 4-pin SWD header.
- For each bank of 8 GPIOs: a signal row (S), a 3.3 V row (V) and a ground row (G).
  The V rows are 3.3 V only; 5 V is on separate bus strips.
- Bus strips: one 5 V, one 3.3 V, two GND (10 pins each).
- Debug header (SWCLK, GND, SWDIO, in the Raspberry Pi debug-connector order).
- RUN / ADC VREF header.

### GPIO LEDs

Each GPIO drives an LED through a 74LVC244 buffer, so the LEDs don't load the
pins: each pin sees only the buffer's input leakage and a few picofarads.

- **SW2** powers all the LED banks. Turn it off to take the whole LED section's
  current off the 3.3 V rail.
- **SW3** powers the GP40–47 bank separately. Those are the RP2350B's ADC inputs,
  where a buffer input sitting at an analog voltage draws extra supply current
  and its LED glows dimly.
- LVC inputs tolerate being driven while their supply is off, so the switches
  can be off while the MCU is running.
- 1 kΩ from 3.3 V gives each LED about 1.3 mA.

## Open items

1. **Socket pin rows.** Which row of each WeAct header is inner and which is outer
   was read from photos. The spacing between the two headers is also still
   needed. Measure before PCB layout.
2. **WeAct LDO rating.** The marking on the WeAct's 3.3 V regulator (SOT-23-5,
   pins VIN, VSS, CE, NC, VOUT) couldn't be read from the photo. Its current
   rating sets how much WEACT USB mode can power.
3. **CH224K VBUS-pin resistor (R2, 10 kΩ).** The datasheet requires a series
   resistor but its text doesn't give a value. Check it against WCH's reference
   circuit before ordering.
4. **WeAct SWD header.** The board has five holes there; only four are labelled
   (3V3, DIO, CLK, GND).
5. **Back-feed in WEACT USB mode.** With no PD adapter plugged in, the 5 V rail
   (fed from the WeAct's USB) leaks back through the AP63205's internal high-side
   diode, so VIN and the VIN-out connector sit at about 4.4 V. It's harmless, and
   the EN divider keeps both regulators off.
6. **Parts.** LCSC numbers are filled in for the USB-C connector and the three
   ICs. The passives, LEDs, buffers, fuse, TVS and inductors will be picked from
   JLCPCB's basic-parts library at the BOM stage.
7. **CH224K footprint.** The ESSOP-10 (exposed pad) footprint
   `MCU_breakout:ESSOP-10_3.9x4.9mm_P1.0mm_EP` still needs to be made.

## Safety

The VIN-out connector carries whatever voltage the PD adapter supplies, up to
20 V at several amps. Treat it like a bench supply. Check the JP1 setting before
plugging in, and remember that no jumper means 20 V.
