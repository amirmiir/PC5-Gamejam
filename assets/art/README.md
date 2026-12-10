# assets/art

Art by id. `game/art.py` loads `assets/art/<id>.png`. Every file is optional: if one is missing or broken, the game draws its placeholder (the caped rebel, or the code-drawn street). Only your own art goes here, no third-party images.

## Palette rule

- **Indexed PNG (8-bit), the game's palette order.** The game swaps indices 0–4 to the scene's mood (day, night, consequence), so you draw each image once.

  | Index | Role |
  |---|---|
  | 0 | ink (outlines, the darkest) |
  | 1 | shadow |
  | 2 | mid |
  | 3 | light |
  | 4 | accent (one meaning per scene: a scar, the lamp) |
  | 5 | transparent (save it as `#ff00ff`) |

  The colors in the file don't matter, only the index. Indices above 5 keep their own color and aren't swapped, so don't use them.
- **Plain RGB or RGBA PNGs** also work, as they are: no palette swap, the same in every mood. In RGB, `#ff00ff` is transparent.
- **Each person has their own coloring** on top of the mood (`TINTS` in `game/figures.py`): the wounded soldier blue, his companion a redder blue (indigo), the rebel dark green, Khalil a lighter green. It applies to their indexed `bust_` and `actor_` files and to the caped placeholder. People without a tint (officer, guard) keep the mood's colors. Draw in plain tones; the game adds the color.
- **From a photo:** cut the person out (transparent PNG), then `uv run python ../my-docs/tools/make_bust.py <cutout.png> assets/art/bust_<who>.png <x> <y> <w> <h>` crops the person from the top of the head down to the waist and turns it into coarse pixel art, 146 px tall and narrower than the slot (15 % slimmer than the photo, so people take less room; the game centres it): each pixel 2×2 on screen, with a light dot pattern, 4 flat tones in indices 0–3, an ink outline, 5 for transparent. The photo is only a model; no face survives in detail. `bust_soldier.png` and `bust_elder.png` were made this way from `my-docs/art-source/`, and `bust_rebel.png` from `my-docs/art-tests/sources/rebel-cutout.png`. `bust_companion.png` (the second soldier) from `my-docs/art-source/companion/`. The exact boxes: soldier `358 4 412 600`, Khalil `287 30 397 580`, companion `295 15 440 720`, rebel `90 5 550 660 2 0.3 97` (the 9th argument, 97, keeps the light tone for the cape's brighter folds only). The rebel's older, finer bust is kept in `my-docs/art-tests/variants/`. After the box: pixel size (2; 3 and 4 are coarser), dither (0.3; 0 for flat tones), bright (96) and thin (0.85; 1 keeps the photo's shape).

## Ids

`<who>` is one of `elder`, `soldier`, `companion`, `rebel`, `officer`, `guard`.

| Id | Size | Anchor | Used for |
|---|---|---|---|
| `bust_<who>` | **146×146** | the slot's top-left corner, at (33,108) on the 480×360 canvas | the speaker, in front of the street, standing on the counter (canvas y 254). All 146 rows show |
| `actor_<who>` | **128×160** sheet of 32×40 frames | foot anchor **(16,38)** in every frame | the person walking and standing in the street |
| `arm_new` | **100×200** | — | the new steel arm, for the bench minigame (Armar el brazo). As in the photo (not mirrored), 4 tones with a light dither, ink outline, recolored per mood. Not wired into the minigame yet. Remake: `uv run python ../my-docs/tools/make_bust.py sprite ../my-docs/art-source/arm/brazo-moderno.png assets/art/arm_new.png 200 1 0.35` (change 200 for another height) |
| `arm_old` | **104×200** | — | the old, worn arm, for the bench when you repair the used one (Reparar el brazo usado). Same filter as `arm_new`, mirrored from the photo. Not wired into the minigame yet. Remake: `uv run python ../my-docs/tools/make_bust.py sprite ../my-docs/art-source/arm/old-arm.png assets/art/arm_old.png 200 1 0.35 mirror` |
| `bg_street` | **480×254** | top-left at (0,0) | replaces the code-drawn street, fence and props. A file of any other size is ignored |

### Busts at other sizes

The game never scales pixel art by a fraction. A bust that isn't 146×146 is fitted like this:
- At least twice the slot on both sides: shrunk by a whole factor (for example 292×292 → 146×146).
- Then centered across. If it's taller than the slot, its top is kept and the bottom is cut; if shorter, it stands on the slot's bottom.

A 160×200 bust (the size planned in `my-docs/art-assets.md`) therefore loses 7 px on each side and its bottom 54 px, and the counter hides 24 more. Keep its head and shoulders in columns 7–152 of the top 122 rows.

### Actor sheet

```
          col 0   col 1   col 2   col 3      (32 px each)
row 0     idle front, 2 frames                (40 px each)
row 1     idle back, 2 frames
row 2     walk front, 4 frames
row 3     walk back, 4 frames
```

- **Front** faces the viewer and is turned to the **left** (walking down-left). **Back** faces away, also turned left (walking up-left). The game mirrors both for the right-hand directions.
- **Foot anchor (16,38):** the frame is drawn at the person's ground point minus (16,38). Put the soles on row 37, centered between columns 15 and 16, so the mirrored frame lands in the same place. The figure is about 32 px tall.
- **Speeds:** idle 1.25 frames/s (a breath), walk 8 frames/s.
- Empty cells use index 5.

### `bg_street`

A 2:1 isometric grid with 32×16 tiles. Tile (i, j) has its top corner at
`x = 344 + 16·(i − j)`, `y = −32 + 8·(i + j)`; i grows down-right and j down-left.
The people are drawn on top of the painting at fixed tiles, so keep the layout. With a painting there is no separate fence layer, so people walking in through the gate are drawn over it. See `my-docs/art-assets.md`, "Isometric street", for the landmarks and where people stand.
