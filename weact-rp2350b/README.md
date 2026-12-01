# WeAct RP2350B development breakout

*Written by Claude at Bob's direction.*

A development carrier for the WeAct Studio RP2350B core board (V1.0, 48 GPIOs).
**Status: schematic draft and first PCB placement (100 × 100 mm, 2 layers). Not yet routed, built or tested.**

The schematic is in [weact_rp2350b_breakout.pdf](weact_rp2350b_breakout.pdf).

## Files

| File | What it is |
|---|---|
| `weact_rp2350b_breakout.kicad_sch` | Schematic (KiCad 7 format; KiCad 8/9 open it) |
| `weact_rp2350b_breakout.pdf` | The schematic as a PDF |
| `MCU_breakout.kicad_sym` | Project symbol library (CH224A) |
| `tools/make_schematic.py` | Generates the schematic. The netlist is defined there. |
| `tools/check_netlist.py` | Checks KiCad's exported netlist against what the generator intended |
| `weact_rp2350b_breakout.kicad_pcb` | Board: outline, footprints placed (Bob's rearrangement), nets assigned; unrouted. **This file is now the master for placement** |
| `MCU_breakout.pretty/` | Project footprint library (CH224A ESSOP-10) |
| `tools/make_pcb.py` | Generated the first placement from the netlist. Rerunning it would overwrite the hand placement, so don't, unless starting over |
| `tools/route.py` | 2-layer Freerouting attempt (superseded) |
| `tools/route4.py` | 4-layer routing: inner GND and 3V3 planes, fanout vias, fixed B.Cu GPIO lanes, Freerouting for the rest (work in progress) |
| `tools/relayout_leds.py` | One-off: re-netted and re-placed the LED buffers and resistor packs for the 74LVC541 |
| `tools/check_board.py` | Checks every pad on the board against the schematic netlist |

The schematic is generated, so every connection is a net label on a pin rather
than a drawn wire. To regenerate and check it:

```sh
python3 tools/make_schematic.py
kicad-cli sch export netlist -o /tmp/net.net weact_rp2350b_breakout.kicad_sch
python3 tools/check_netlist.py /tmp/net.net
```

Once the design settles, the schematic can be tidied by hand in KiCad and the
generator retired.

## Board layout

100 × 100 mm, two layers, M3 mounting holes in the corners, made to be
assembled by JLCPCB (all SMD parts on the top side; the through-hole headers,
sockets, switches and JST connector are hand-soldered).

- The WeAct board plugs in at the left edge, so its own USB-C connector is at
  the board edge. Its outline is on the silkscreen.
- GP24–47 come out along the top edge and GP0–23 along the bottom: for each
  GPIO a column of three male header pins (S, V = 3.3 V, G), with its number and
  its LED right beside the signal pin. The LED buffers and resistor packs sit
  between the LEDs and the WeAct sockets.
- Power (USB-C PD input on the right edge, CH224A, JP1, both regulators, VIN
  out) is in the top-right corner; the switches, debug and RUN/VREF headers, and
  the 5 V / 3.3 V / GND bus strips are on the right side below it.
- All GPIO and bus pins are male headers, for female Dupont jumpers.

## What's on the board

### Power

- **Input:** USB-C, with a WCH CH224A USB-PD trigger (WCH's recommended
  replacement for the CH224K; its VHV and VBUS pins are rated 32 V, so it needs no
  dropping resistors). It runs in single-resistor mode. A 120 kΩ resistor on CFG1
  always requests **20 V**; a jumper on JP1 adds a second resistor in parallel to
  pick a lower voltage:

  | JP1 jumper | Parallel resistor | Effective CFG1 resistance | Requested |
  |---|---|---|---|
  | none | — | 120 kΩ | 20 V |
  | 15 | 105 kΩ | 56 kΩ | 15 V |
  | 12 | 30 kΩ | 24 kΩ | 12 V |
  | 9 | 7.15 kΩ | 6.75 kΩ | 9 V |

  A missing jumper can't leave CFG1 open, and two jumpers at once only lower the
  resistance, which requests a lower voltage. The CH224A's 28 V setting (210 kΩ)
  can't be reached at all; 28 V would also need an eMarker resistor and a Type-C
  plug, which this board doesn't have. The setting is read when the adapter is
  plugged in.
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

Each GPIO drives an LED through a 74LVC541 buffer (flow-through pinout: inputs on one side, outputs on the other), so the LEDs don't load the
pins: each pin sees only the buffer's input leakage and a few picofarads.

- **SW2** powers all the LED banks. Turn it off to take the whole LED section's
  current off the 3.3 V rail.
- **SW3** powers the GP40–47 bank separately. Those are the RP2350B's ADC inputs,
  where a buffer input sitting at an analog voltage draws extra supply current
  and its LED glows dimly.
- LVC inputs tolerate being driven while their supply is off, so the switches
  can be off while the MCU is running.
- 1 kΩ from 3.3 V gives each LED about 1.3 mA.

## WeAct board geometry

Measured from WeAct's STEP model of the board (EasyEDA export, not included in
this repo). The row assignments were cross-checked against the square GND pads
in photos of the board. Coordinates are in mm, top view, with the
USB-C connector on the **left** and the origin at the top-left corner; the
photos in this project show the board rotated 180°.

- **Board:** 41.38 × 41.12 mm, 1.6 mm thick, corner radius about 1.1 mm.
- **Header holes:** 1.1 mm drill, on a 2.54 mm grid. Both headers have 15
  columns at x = 1.778 + 2.54·k (k = 0–14). The columns at k = 0 are the
  VBUS/5V column (GP0–24 header) and the GND column (GP25–47 header), both at
  the USB-C end.
  - GP25–47 header: outer row y = 1.524, inner row y = 4.064
  - GP0–24 header: inner row y = 37.084, outer row y = 39.624
  - The inner rows are 33.02 mm (13 × 2.54) apart, so all four rows sit on
    one 0.1" grid.
- **Header pins**, column k = 0 first:
  - GP0–24 outer: VBUS, GND, REF, GP1, GP3 … GP23
  - GP0–24 inner: 5V, GND, GP0, GP2 … GP24
  - GP25–47 outer: GND, GND, 3V3, RUN, GP46, GP44 … GP26
  - GP25–47 inner: GND, EN, 3V3, GP47, GP45 … GP25
- **SWD header:** four 1.1 mm holes at x = 31.09, 2.54 mm pitch: GND
  y = 24.845, CLK 27.385, DIO 29.925, 3V3 32.465. This header is **off** the
  main 0.1" grid in both x and y. The fifth circle in the photos isn't a
  through-hole in the model.

## Open items

1. **WeAct LDO rating.** The WeAct's 3.3 V regulator (SOT-23-5) is marked
   with the Microne logo and "J2ZV". Microne's "J2" prefix appears on the
   ME6217C33M5G, an 800 mA LDO with the same pinout (VIN, VSS, CE, NC, VOUT);
   the last two characters look like a lot code. Heat, not the 800 mA rating,
   is the real limit: from 5 V the LDO drops 1.7 V, and a SOT-23-5 runs very hot
   above about 0.35 W. Plan on about **200 mA** continuous from the 3.3 V rail
   in WEACT USB mode, counting the RP2350 itself.
2. **Back-feed in WEACT USB mode.** With no PD adapter plugged in, the 5 V rail
   (fed from the WeAct's USB) leaks back through the AP63205's internal high-side
   diode, so VIN and the VIN-out connector sit at about 4.4 V. It's harmless, and
   the EN divider keeps both regulators off.
3. **Parts.** LCSC numbers are filled in for the USB-C connector and the three
   ICs. The passives, LEDs, buffers, fuse, TVS and inductors will be picked from
   JLCPCB's basic-parts library at the BOM stage.
4. **CH224A footprint.** The ESSOP-10 (exposed pad) footprint
   `MCU_breakout:ESSOP-10_3.9x4.9mm_P1.0mm_EP` still needs to be made. WCH's
   package drawing doesn't dimension the exposed pad, so it will be taken from the
   LCSC/EasyEDA footprint for C42459160.

## Safety

The VIN-out connector carries whatever voltage the PD adapter supplies, up to
20 V at several amps. Treat it like a bench supply. Check the JP1 setting before
plugging in, and remember that no jumper means 20 V.
