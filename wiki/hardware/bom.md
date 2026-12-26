# Bill of materials

Quantities are for one handheld and one dock. Case hardware comes from [hardware/case/README.md](https://github.com/bjorngluck/pico-panel/blob/main/hardware/case/README.md).

## Electronics

| Qty | Part |
| --- | --- |
| 1 | Raspberry Pi Pico 2 W |
| 1 | Waveshare Pico-Eval-Board, 3.5 inch 480x320 |
| 1 | Protected 1S LiPo, about 2800 mAh, JST PH 2.0, polarity matched to the board |
| 1 | Adafruit MAX17048 #5580 and two short JST PH 2.0 leads |
| 1 pair | 5-way magnetic pogo, 2.8 mm pitch |
| 1 | Phase 0 reverse-block diode: 1N5822, plus the 5.1k/6.8k divider |
| 1 | micro USB breakout for the dock |

v1 replaces the 1N5822 with an LM66100 or LM66200 ideal diode in the same bay. Fit one reverse-block part, never both.

## Printed parts

Print `fit_coupon` first. Then handheld front, back, shelf, buttons, dock, and dock cover.

## Fasteners and sundries

| Qty | Part |
| --- | --- |
| 6 | M2 heat-set insert, 3.5 mm OD, about 4 mm long |
| 4 | M2 x 8 seam screws |
| 2 | M2 dock cover screws |
| 1 | Glue for the pogo halves: cyanoacrylate gel or 2-part epoxy |
| - | 0.5 mm foam tape, rubber feet, void stickers |

Use a protected cell. Check polarity with a meter before the first connection. See [Safety](safety.md).
