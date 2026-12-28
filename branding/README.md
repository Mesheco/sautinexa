# The SautiNexa logo and colours

The official logo is `sautinexa-logo.png`, as the owner supplied it. It has a transparent
background. Do not redraw it, stretch it, crop it or change its colours. All files here are pixel
pictures (PNG). There is no editable vector version yet.

| File | Use it |
| --- | --- |
| `sautinexa-logo.png` | On white, ivory and other light backgrounds |
| `sautinexa-logo-on-dark.png` | On navy and other dark backgrounds. Navy parts became ivory |
| `sautinexa-logo-one-colour-navy.png`, `sautinexa-logo-one-colour-white.png` | Stamps, letters and one-colour printing |
| `sautinexa-symbol.png`, `sautinexa-symbol-on-dark.png` | Where the name already stands beside it |
| `sautinexa-icon.png` | App icon and profile picture. The Windows icon is `installer/sautinexa.ico` |

`python tools/make_logos.py`, run in `backend`, makes every other version again from the official
file. It needs Pillow and NumPy.

| Colour | Value | For |
| --- | --- | --- |
| Midnight Navy | `#101B33` | Main colour, words on light |
| Deep Navy | `#172746` | Navigation, main buttons |
| Warm Gold | `#D6AD5B` | One accent at a time, never small words on white |
| Muted Gold | `#B9954D` | Quiet highlights |
| Soft Ivory | `#F8F6F0` | Background |
| White | `#FFFFFF` | Cards |
| Slate Grey | `#64748B` | Second-level words |

The program keeps these colours in `frontend/src/index.css`. For small words it uses slightly
darker slate and gold, so that people with weak eyesight can read them.

**Name:** SautiNexa. **Tagline:** Where the Word Meets Intelligence. **Description:** The
Intelligent Church Communication, Sermon Research and Learning Platform.
