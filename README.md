# WeAct RP2350B development breakout

*Written by Claude at Bob's direction.*

A development carrier for the WeAct Studio RP2350B core board (V1.0, 48 GPIOs),
in the style of the ESP32 breakout boards sold on AliExpress: a socket for the
module, every GPIO brought out with power and ground beside it, a status LED per
pin, and a proper power supply. It's designed in KiCad, to be made and assembled
by JLCPCB.

**Status: release candidate 1.** A fully routed 200 × 200 mm, 4-layer board that
passes KiCad's DRC, with its fabrication files checked (see Fabrication files).
Not yet built or tested.

The schematic is in [weact_rp2350b_breakout.pdf](weact_rp2350b_breakout.pdf).

## Files

| File | What it is |
|---|---|
| `weact_rp2350b_breakout.kicad_sch` | Schematic (KiCad 7 format; later versions open it): the index page, which opens the four sheets below |
| `power.kicad_sch`, `weact_gpio.kicad_sch`, `leds.kicad_sch`, `buttons_buses_pots.kicad_sch` | The schematic's sheets: power; WeAct sockets and GPIO headers; GPIO LEDs; buttons, buses and pots |
| `weact_rp2350b_breakout.pdf` | The schematic as a PDF (five A3 pages) |
| `MCU_breakout.kicad_sym` | Project symbol library (CH224A) |
| `tools/make_schematic.py` | Generates the schematic. The netlist is defined there. |
| `tools/check_netlist.py` | Checks KiCad's exported netlist against what the generator intended |
| `weact_rp2350b_breakout.kicad_pcb` | The routed board |
| `MCU_breakout.pretty/` | Project footprint library (CH224A ESSOP-10; 3425 polyfuse; PTV09/3296W combination pot) |
| `tools/make_pcb.py` | Generates the placement and the proto grids from the netlist |
| `tools/relayout_leds.py` | Nets and orients the 74LVC541 buffers and resistor packs |
| `tools/route4.py` | `prep`: 4 layers, inner GND and 3.3 V planes, fanout vias, fixed B.Cu GPIO lanes. `pour`: GND pours on both outer layers |
| `tools/channels.py` | Routes the LED channels (lane → buffer → resistor pack → LED), buffer power vias, and the LED supply zones |
| `tools/gridroute.py` | Grid (A*) router for everything still unconnected: power corner, switches, debug headers, bus strips |
| `tools/route.py` | Old 2-layer Freerouting attempt (superseded) |
| `tools/fix_vias.py` | Replaces any via the DRC reports as joined on one layer only with a short track |
| `tools/silk_labels.py` | Function labels: PD voltage jumper, slide switches, VIN OUT, PD OK, and the SWD (J6) and RUN / VREF (J7) headers |
| `tools/silk_tidy.py` | Silkscreen clean-up: hides references the board's labels already cover, one outline per S/V/G bank, moves colliding references |
| `tools/center_on_sheet.py` | Centres the board on an A3 sheet and puts the drill/place and grid origins at its top-left corner, so coordinates still read 0–200 mm. `--home` moves it back to (0, 0) for the other scripts |
| `tools/make_bom.py` | JLCPCB assembly BOM (`bom_jlcpcb.csv`, SMD parts) and the hand-soldered through-hole list (`bom_jlcpcb_hand_solder.csv`) |
| `tools/jp1_exclusive.py` | One-shot rewiring of JP1 so CFG1 is on a single pin with the 9/12/15 V pins around it (only one voltage can be jumpered); swaps R1 and R3 to reuse the existing tracks |
| `tools/power_vias.py` | Stitches 3–4 vias in parallel at each layer change on the fused power path (F1 to Q2, Q1 to VIN OUT), so no single via carries the full load current |
| `tools/check_board.py` | Checks every pad on the board against the schematic netlist, that every connected schematic pin has a pad, and that the board has no extra footprints; exits 1 on any mismatch |

The board is rebuilt from scratch in this order:

```sh
python3 tools/make_pcb.py
python3 tools/relayout_leds.py
python3 tools/check_board.py
python3 tools/route4.py prep
python3 tools/channels.py
python3 tools/gridroute.py      # about 10 minutes
python3 tools/route4.py pour
python3 tools/fix_vias.py
python3 tools/power_vias.py
python3 tools/jp1_exclusive.py
python3 tools/silk_labels.py
python3 tools/silk_tidy.py
python3 tools/center_on_sheet.py
```

Stop if any step exits nonzero. The router (`gridroute.py`) works on scratch
copies and writes its output board only once every connection is routed. The
output is the input file unless a second path is given, so a successful run
replaces the input; a failed one leaves it untouched, saves a separate
`-incomplete` board for inspection and exits 1. The last two board edits
were made to the accepted board and are kept as scripts: on a fresh rebuild,
`power_vias.py` finds the power path's layer changes itself (the new routing
puts them in different places), and `jp1_exclusive.py` has nothing to do,
because `make_pcb.py` now builds JP1 that way.

Besides KiCad 7, the scripts need Python 3 with `numpy`, `scipy` and
`matplotlib` (the router uses them). `make_schematic.py` writes the schematic
files only when run directly; the checkers and `make_pcb.py` just read its
netlist, and `check_netlist.py` and `check_board.py` exit 1 if they find a
problem.

Hand edits to the board would be lost by a rebuild, so once the layout is
accepted, the board file becomes the master and these scripts are retired.

**The scripts need KiCad 7.** They were written for, and only run against,
KiCad 7.0's `pcbnew` Python module and `kicad-cli` (7.0.11 here). Later KiCad
versions are phasing that Python interface out, so the board scripts may not
run there. The project files themselves don't depend on the version: KiCad 10
opens them and produces the same board (see Fabrication files), and anyone can
take the design on from there by hand. Only regenerating it from these scripts
needs KiCad 7, and every past KiCad release is still downloadable from
kicad.org.

The schematic is generated, on A3 sheets: an index page and one sheet per
section. Most connections are global net labels on pins rather than drawn
wires, so a net crosses sheets by name and keeps that name on the board. The exception is the power section, which is drawn with
wires so its logic can be followed: USB-C through the fuse and the PD sink
switch to VIN_PD (with the CH224A's PG line and the PD OK LED), the JP1
voltage-select resistors, both bucks with D51 and the 3.3 V feedback divider,
and the POWER switch SW1. To regenerate and
check it:

```sh
python3 tools/make_schematic.py
kicad-cli sch export netlist -o /tmp/net.net weact_rp2350b_breakout.kicad_sch
python3 tools/check_netlist.py /tmp/net.net
```

Once the design settles, the schematic can be tidied by hand in KiCad and the
generator retired.

## Board layout

200 × 200 mm, four layers, M3 mounting holes in the corners, made to be
assembled by JLCPCB (all SMD parts on the top side; the through-hole headers,
sockets, switches and JST connector are hand-soldered).

- **Layers:** top signals; inner 1 a solid GND plane; inner 2 the 3.3 V plane
  (with cut-outs for the two switched LED supplies); bottom signals plus a GND
  pour. The top also gets a GND pour.
- **Power path:** the fused input runs on 1.2 mm tracks and changes layers
  twice, from F1 to Q2 and from Q1 toward VIN OUT. Each layer change uses a
  cluster of 0.3 mm vias in parallel (four at three of them, three beside Q2,
  where space is tight) rather than a single via, so no via carries the full
  load current.
- The WeAct board plugs in at the left, so its own USB-C connector is at the
  board edge. Its outline is on the silkscreen.
- GP24–47 come out along the top-left and GP0–23 along the bottom-left: for
  each GPIO a column of three male header pins (S, V = 3.3 V, G), with its
  number and its LED right beside the signal pin. The LED buffers and resistor
  packs sit between the LEDs and the WeAct sockets.
- Power (USB-C PD input on the right edge, CH224A, JP1, both regulators) is in
  the top-right corner. Below it are VIN out, the 5 V / 3.3 V / GND bus strips
  and the three switches. The debug and RUN/VREF headers are just right of the
  WeAct.
- **Prototyping area:** a plated-through grid on 0.1" pitch in the middle, about
  70 × 122 mm (28 × 49 holes), with a 3.3 V and a GND row along its top edge and
  a GND and a 5 V row along its bottom edge; the other holes are unconnected.
- **Signal buses:** the lower grid (49 × 14 holes, along the bottom edge) has
  the same rails, but its ten inner rows are each joined end to end as buses
  B1–B10, like the rails of a breadboard. Each bus starts at a pin of the bus
  header (J31) at the MCU end, so any GPIO's S pin can be jumpered onto any
  bus. B1 and B2 are also the I²C bus to the OLED docks: **B1 = SDA, B2 =
  SCL**, with 4.7 kΩ pull-ups to 3.3 V.
- **SPI header:** buses B3–B5 are also an SPI bus, **B3 = MISO (the RP2350's
  RX), B4 = MOSI (TX), B5 = SCK**, brought with 3.3 V and GND to a shrouded
  2×5 box header (J40), for SPI displays and other off-board devices. The box
  header's notch keys the cable; you'll make a cable to suit each device. J40
  stands upright just left of the bus header, pin 1 at the bottom right, so
  its MISO, MOSI and SCK pins sit level with B3, B4 and B5 and reach them on
  short straight traces. (That's why the order runs MISO, MOSI, SCK down the
  buses.) Its other four signals, **CS and A1–A3, are not bussed**: each goes
  only to its own pin of a 4-pin header (J41, pins CS, A1, A2, A3) in the
  strip between the GPIO headers and the bus grid, where the jumpers from the
  GPIOs are short. You jumper in the chip select and whatever else the device
  needs (D/C, reset, an interrupt). B6 stays a plain bus. A second SPI device
  can pick SCK, MOSI and MISO off the bus rows and take its CS from another
  GPIO.

  | J40 pin | Signal | | J40 pin | Signal |
  |---|---|---|---|---|
  | 1 | 3.3 V | | 2 | GND |
  | 3 | SCK (B5) | | 4 | A1 (J41) |
  | 5 | MOSI (B4) | | 6 | A2 (J41) |
  | 7 | MISO (B3) | | 8 | A3 (J41) |
  | 9 | CS (J41) | | 10 | GND |

  The supply pin is 3.3 V only; a device that needs 5 V can take it from the
  bus strips through one of A1–A3.
- **Pushbuttons:** ten, in a column between the GPIO blocks and the middle grid,
  with their header (J30, pins 1–10) below the debug headers.
- **OLED docks:** bottom right, below the bus strips (see below).
- **Potentiometers:** six locations along the top edge, above the middle grid
  (see below).
- All GPIO and bus pins are male headers, for female Dupont jumpers.
- The PD input path (connector → fuse → regulators and VIN out) is routed
  1.2 mm wide wherever it fits; it narrows to 0.6–0.8 mm only for a few
  millimetres at the USB-C connector's pads. 5 V is 0.6 mm.

## What's on the board

### Power

- **Input:** USB-C, with a WCH CH224A USB-PD trigger (WCH's recommended
  replacement for the CH224K; its VHV and VBUS pins are rated 32 V, so it needs no
  dropping resistors). It runs in single-resistor mode. A 120 kΩ resistor on CFG1
  always requests **20 V**; a jumper on JP1 adds a second resistor in parallel to
  pick a lower voltage. CFG1 comes to a single pin of JP1 (pin 4, ringed on the
  silkscreen), with the 9 V pin above it, 15 V below and 12 V beside it:

  ```
   NC   9V       a jumper from the ringed CFG pin to one neighbour picks
  12V  (CFG)     that voltage; no jumper = 20 V; the NC pins are
   NC  15V       unconnected, somewhere to park a spare jumper
  ```

  | JP1 jumper | Parallel resistor | Effective CFG1 resistance | Requested |
  |---|---|---|---|
  | none | — | 120 kΩ | 20 V |
  | 15 | 105 kΩ | 56 kΩ | 15 V |
  | 12 | 30 kΩ | 24 kΩ | 12 V |
  | 9 | 7.15 kΩ | 6.75 kΩ | 9 V |

  Only one voltage can be selected: a jumper has to sit on the CFG pin to do
  anything, and only one fits there (two resistors in parallel would put a
  value on CFG1 that isn't in the CH224A's table). A jumper parked on a voltage
  pin and an unconnected corner pin does nothing, and a missing jumper can't
  leave CFG1 open. The CH224A's 28 V setting (210 kΩ)
  can't be reached at all; 28 V would also need an eMarker resistor and a Type-C
  plug, which this board doesn't have. The setting is read when the adapter is
  plugged in.
- **Protection:** a 3 A resettable fuse (Littelfuse 3425L300/36, rated 36 V: the
  common 1812 size tops out well below 20 V at 3 A) and an SMBJ22CA TVS diode right after the connector.
- **PD sink switch:** two P-channel MOSFETs back to back (Q2 and Q1, both
  AO4407A, sources joined) connect the regulators, their capacitors and VIN OUT
  only after the CH224A reports a PD contract (its PG pin goes low). Before
  that, VBUS sees only the CH224A and 1 µF: USB-C allows a sink at most 10 µF
  of capacitance at plug-in, 100 µF after a PD contract, and the board has
  about 30 µF behind the switch.
  - **Soft start:** a 10 nF gate-drain capacitor (C18) makes the switch turn on
    over a few milliseconds, so the capacitors charge at about 0.65 A at most
    (at 20 V).
  - **Staying off at plug-in:** a 220 nF gate-source capacitor (C19) keeps a
    sudden VBUS step from coupling through C18 and turning the switch on
    early. A 5 V plug-in step puts about 0.2 V on the gate, and the adapter's
    later step up to the contract voltage about 0.7 V; the AO4407A needs at
    least 1.7 V to start turning on.
  - **Both directions blocked:** each MOSFET has a built-in diode, and back to
    back they face opposite ways, so nothing on the board side can reach the
    USB-C connector while the switch is off.
  - If the adapter can't supply the voltage JP1 asks for, the board stays off,
    so pick a voltage the adapter offers. The PD OK LED tells you the contract
    was made.
- **Regulators:** an AP63205 (5 V, 2 A) and an AP63201 (2 A) set to 3.3 V by a
  196k/61.9k divider with a 100 pF feed-forward capacitor (the datasheet's
  values for 3.3 V, with 61.9k, the nearest 1% value JLCPCB stocks, for 62k), both running from the PD voltage. The 3.3 V side was meant
  to be the fixed AP63203, but that was out of stock everywhere in December
  2026. The AP63201 is the adjustable member of the same family; it switches at
  500 kHz instead of 1.1 MHz, so its inductor is 6.8 µH instead of 4.7 µH. Both inductors are 6 × 6 mm
  parts rated above the regulators' 3.1 A maximum current limit (4.7 µH:
  saturates at 4.97 A; 6.8 µH: 3.9 A), so a short circuit can't saturate them.
  The AP63205 feeds the 5 V rail through a Schottky diode (D51, SS54), and
  senses its output after the diode, so the rail is still 5.0 V. The 5 V rail is
  also fed from the WeAct's USB (see the POWER switch below); the diode stops
  that from leaking back through the AP63205 into VIN, VIN OUT and, with the
  PD switch on, out to the USB-C connector. Without it, unplugging the PD
  adapter while the WeAct's USB stayed connected could leave the CH224A
  powered from that leak, still holding the switch on. The diode drops about
  0.45 V, so at the full 2 A it dissipates about 0.9 W; it's in an SMC
  package for that, but on this board that's unmeasured. Treat 2 A from the
  5 V rail as a target until bring-up check 4 confirms D51's temperature and
  the rail voltage under sustained load. Divider resistors on their EN pins keep them off below
  about 6.5 V, so **a 5 V-only adapter won't run the board.** Use a USB-C PD adapter.
- **PD OK LED:** lights when the PD contract is made and the 5 V rail is up.
- **VIN out (J2):** the raw PD voltage on a keyed JST-XH 2-pin connector in the
  power corner, for motor experiments and the like. It isn't brought to the GPIO
  rows, so a stray jumper can't put 12–20 V on a GPIO pin.

### POWER switch (SW1)

| Position | 3.3 V comes from | The WeAct's own LDO |
|---|---|---|
| **BOARD** | the AP63201 on the breakout | off (EN held low) |
| **WEACT USB** | the WeAct's LDO, powered from the WeAct's own USB-C | on |

The silkscreen marks each slide switch's positions (BOARD / WEACT USB on SW1,
ON / OFF on the two LED switches). Those labels assume the usual C&K
convention: with the actuator at the terminal-1 end (the end with the small
triangle), terminals 1–2 are connected. Check one switch with a meter before
relying on the labels.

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

### Pushbuttons

Ten SMD tact switches (XKB TS-1187A, assembled by JLCPCB). Each switches to
ground through a 1 kΩ resistor, and its header pin has a 10 kΩ pull-up to
3.3 V, so a pin reads high, and about 0.3 V when the button is pressed. Jumper
J30 pin *n* to any GPIO's S pin.

- No internal pull-up or pull-down is needed. That also sidesteps the RP2350's
  E9 erratum, where an input using the internal pull-down can stick partway high.
- The 1 kΩ limits the current to about 3 mA if the GPIO is accidentally set as
  an output driving high while the button is pressed.
- There's no hardware debounce; debounce in software.

### OLED docks

Two 4-pin female sockets, one for each of the two common I²C OLED pinouts,
which are mirror images of each other. Both docks are on B1 (SDA) and B2 (SCL)
and powered from **3.3 V only**, so a module's own pull-ups go to 3.3 V, and the
1.5" SH1107 module, which is rated 2.8–3.3 V, isn't overdriven. Both can be
fitted at the same time, but only if their I²C addresses differ: most of
these modules default to 0x3C, and some have a solder jumper or resistor to
change it to 0x3D.

| Dock | Module | Pins, left to right (display side up) | Size | Mounting holes |
|---|---|---|---|---|
| J32 (upper) | 1.3" SH1106, 128 × 64 | VDD GND SCK SDA | 35.4 × 33.5 mm | M2.5, 30.4 × 28.5 mm apart |
| J33 (lower) | 1.5" SH1107, 128 × 128 | SDA SCL GND VCC | 34 × 47 mm | M2, 29 × 42 mm apart |

**Check the pin order on your module against the silkscreen before plugging it
in.** These modules come from many makers, and a module with the other pinout
plugged into the wrong dock gets its supply reversed. The module outline is
drawn on the silkscreen.

Use nylon standoffs at the four corner holes, sized to the height of the female
socket plus the module's pins.

### Potentiometers

Six hand-soldered locations, RV1–RV6, along the top edge. Each pot is wired
only to its own 3-pin header (J34–J39) just below it, on the grid side, in
the same order as the pot's pins: end, wiper (centre), end. Jumper them
anywhere.

Each location takes either of two Bourns series. The PTV09's pins are 2.50 mm
apart and the 3296W's 2.54 mm, so the holes are 1.0 mm on a 2.52 mm pitch and
fit both.

| | Bourns PTV09A-1 (vertical) | Bourns 3296W |
|---|---|---|
| Type | 9 mm knob pot, single turn | 3/8" trimmer, 25 turns, top adjust |
| Element | Carbon | Cermet |
| Taper | Linear (B) or audio (A) | Linear |
| Range | 1 kΩ to 1 MΩ | 10 Ω to 2 MΩ |
| Tolerance | ±20 % | ±10 % |
| Limits | 0.05 W, 20 V DC | 0.5 W, ±100 ppm/°C |

Use the PTV09 for something you turn by hand, and the only choice here with
an audio taper. Use the 3296W for a setpoint you dial in finely and leave. The
PTV09's two mounting lugs go in the large holes; solder them for strength.
The silkscreen circle marks the PTV09's shaft. Neither series is fitted by
JLCPCB.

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
2. **Back-feed from the WeAct's USB:** fixed. The 5 V rail used to leak back
   through the AP63205's internal high-side diode, putting about 4.4 V on VIN
   and VIN OUT whenever the WeAct's USB was plugged in; D51 now blocks it.
3. **Parts.** Every line of `bom_jlcpcb.csv` has an LCSC number. Check stock
   when quoting; R33 has already had to change once (to C23091) when its first
   choice sold out.
4. **CH224A footprint.** The ESSOP-10 footprint
   `MCU_breakout:ESSOP-10_3.9x4.9mm_P1.0mm_EP` has its exposed pad at
   2.1 × 3.3 mm, checked against the LCSC/EasyEDA footprint for C42459160
   (WCH's own drawing doesn't dimension it).
5. **Inductor footprints.** L1 and L2 (SXN SMNR6045, C135302 and C135303)
   use their own footprint, `MCU_breakout:L_SXN_SMNR6045`, matched to the
   LCSC/EasyEDA footprint: pads 2.47 × 6.12 mm, centred 2.60 mm either side.
   (KiCad's Changjiang FNR6045S footprint, used before, had 1.7 × 5.7 mm pads
   that barely covered the part's terminals.)
6. **Layout review.** The routing is machine-made and passes DRC. Bob has
   reviewed the layout and the silkscreen. The S/V/G header courtyards overlap
   by design, since the rows sit 2.54 mm apart.
7. **OLED dock dimensions.** The module outlines, hole spacing and header
   position come from the sellers' drawings and photos: the 1.5" from a
   dimensioned drawing, the 1.3" from its stated 35.4 × 33.5 mm size and the
   usual 2.5 mm hole inset, with the header assumed centred, 1.6 mm from the top
   edge. Measure a real module of each kind (header pin 1 to the nearest
   mounting hole) before ordering.

## Fabrication files

Gerbers, drill files and the placement (CPL) file are exported from KiCad 7
with JLCPCB's Fabrication Toolkit plug-in. Upload these three to JLCPCB:

- the Gerber zip;
- `*_positions.csv`, the placement file;
- `bom_jlcpcb.csv` from this folder, the SMD-only BOM with LCSC numbers. (The
  plug-in's own BOM has no LCSC numbers and lists the hand-soldered parts.)

The board's drill/place origin is its top-left corner, so every export reads
0-200 mm even though the board sits centred on an A3 sheet. Through-hole parts
appear in the placement file too; JLCPCB ignores anything not in the BOM.

### Checks made on the export (8 December 2026)

The plug-in's KiCad 7.0.7 export was compared with files exported from the
board in this repository (commit `fc0f068`; the board file itself last changed
in `f2e45d7`):

- **Gerbers, rendered layer by layer.** Soldermask, paste, silkscreen and board
  outline match exactly. (The plug-in's silk file also clears silk off every
  pad, the "subtract soldermask" option, a clear-polarity section; with that set
  aside the silk is identical, and no silk lands on a pad either way.) Copper
  differs only by pixel rounding along zone edges, all within 0.1 mm, with the
  same number of separate copper areas on every layer.
- **Drill files.** 2,708 plated and 14 non-plated holes in both, hole for hole:
  the original 2,696 plated holes plus the 11 stitching vias on the power path
  and the via for JP1's 12 V link. The plug-in writes the USB-C shield slots as
  routed moves (G00/M15) rather than G85 slots; JLCPCB accepts either.
- **Placement file against the board and the BOM.** All 142 BOM designators
  are in the placement file at the board's positions to 0.01 mm (R1 and R3
  have swapped places since the first export, as intended); every SMD part on
  the board is in the BOM, and every BOM line has an LCSC number. The plug-in
  gives through-hole parts their body centres rather than footprint origins;
  none of them is in the BOM, so JLCPCB ignores them.
- **IPC-D-356 netlist.** All 861 component-pad records carry the board's nets,
  including JP1's new wiring (pins 1 and 5 unconnected, pin 4 CFG1).
- **Rotation corrections.** The plug-in adds JLCPCB's usual offsets to four
  footprints: the resistor packs (+90°), Q1/Q2 (+270°), U2/U3 (+180°) and the
  74LVC541s (+270°). Only JLCPCB's placement preview can confirm them. Before
  confirming the order, check there: the pin 1 dot on U1 (no correction), U2/U3,
  U4-U9 and Q1/Q2; the cathode end of D2, D51 and the 48 GPIO LEDs; and that J1
  sits squarely on its pads. Fix anything wrong in JLCPCB's placement editor.

The board as it stood before the via stitching and the JP1 change was also
exported from KiCad 10.0.8 and compared, out of curiosity. The placement file, BOM, designator list and IPC-D-356 netlist hold the same
data (the netlist differs only in formatting and two header lines), and
everything but copper matches exactly. KiCad 10's zone filler rounds zone
edges a little differently everywhere, and it fills a 0.17 mm² notch inside
the thermal relief of each pushbutton's GND pad that KiCad 7 leaves open. On
the top layer that joins one GND area near the buttons to the main GND pour;
in the KiCad 7 fill it connects through vias instead. Same net, so nothing
changes electrically. KiCad 10's DRC gives the same result as KiCad 7's (only
the 40 expected S/V/G courtyard overlaps). The KiCad 7 export is the one
checked file by file above and the one to send.

## Safety

The VIN-out connector carries whatever voltage the PD adapter supplies, up to
20 V at several amps. Treat it like a bench supply. Check the JP1 setting before
plugging in, and remember that no jumper means 20 V.

The 3 A fuse is there for faults, not to hold you to the adapter's rating: a
resettable fuse carries its hold current indefinitely and can pass well over
3 A for seconds before it trips. Keep the regulators' load plus whatever VIN
OUT supplies within the current the adapter advertises at the chosen voltage
(a 60 W adapter gives 3 A at 20 V but may give less at 9 V). A PD adapter
does limit its own output, but don't rely on that as a fuse.

## Bring-up checks

The PD sink switch is designed on paper, not yet measured. On the first board,
before trusting it, check these with a scope. Until they pass, treat 2 A from
the 5 V rail, running on both supplies at once, and the VIN OUT current
through the via clusters as targets, not ratings:

1. **WeAct USB only** (no PD adapter): VBUS at the USB-C connector (J1), VIN_PD
   and VIN OUT should all stay near 0 V. (D51's leakage may let VIN_PD creep up
   a little; well under a volt is fine.)
2. **Plug-in:** with a PD adapter at each JP1 setting, scope the CH224A's PG
   line (U1 pin 10, or the bottom of R35) together with VIN_PD (at C1).
   VIN_PD should stay at 0 V until PG goes low, then rise over a few
   milliseconds. (Don't time it from the PD OK LED: the LED runs from the
   5 V rail, which only comes up after VIN_PD does.) Measure the charging
   current if you can (a current probe, or the drop across F1); it should
   stay under about 1 A.
3. **An adapter that refuses the voltage:** the switch should stay off, and
   VBUS at J1 shouldn't spike above the TVS rating.
   **Unplugging the PD adapter while the WeAct's USB is still connected:**
   scope VBUS at J1 and PG. VBUS should fall away and PG should release
   within a few tens of milliseconds; D51 keeps the WeAct's 5 V from holding
   it up.
4. **3.3 V and 5 V rails:** the AP63205's feedback is taken after D51, so a
   diode sits inside its control loop, which the datasheet's reference design
   doesn't have. The diode's small dynamic resistance should act like extra
   output-capacitor ESR and do no harm, but treat that as unproven until these
   pass, on the 5 V rail especially:
   - **Voltage:** 5 V rail 4.85–5.25 V and 3.3 V rail 3.20–3.40 V, from no
     load to 2 A (5 V) and 1 A (3.3 V), at each PD voltage.
   - **Load step** (about 0.2 A to 1.5 A and back, with an electronic load or a
     switched resistor): the rail recovers within about 200 µs, dips or
     overshoots by less than 250 mV, and rings for no more than a couple of
     cycles. Sustained ringing or oscillation is a fail.
   - **Light load** (under 10 mA): the regulator runs in bursts at light load,
     so some low-frequency ripple is normal. A rail that wanders or hiccups is
     a fail.
   - **Both supplies:** with the PD adapter *and* the WeAct's USB connected,
     the 5 V rail sits at whichever source is higher (the WeAct's USB can be
     up to 5.25 V, and then the AP63205 just idles). It must still be steady,
     with no beating between the two.
   - **D51's temperature:** after 10 minutes at 2 A from the 5 V rail, D51's
     case should stay under about 85 °C (use an IR thermometer, not a finger).
     If it runs hotter, rate the 5 V rail at 1 A.
5. **High-current path:** draw about 2.5 A from VIN OUT for 10 minutes at the
   highest PD voltage the adapter offers. Q1, Q2, F1 and the via clusters
   between them (see Board layout) should stay under about 60 °C, and VIN OUT
   should sit within about 0.3 V of VBUS at J1. (F1's 3 A rating is its hold
   current at room temperature, and it trips sooner when warm, so 3 A
   continuous isn't a realistic target.)

## License

MIT license (see `LICENSE`).
