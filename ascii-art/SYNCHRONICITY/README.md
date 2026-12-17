# SYNCHRONICITY IN ASCII

*An ASCII animation by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) (2026), fan art of The Police's Synchronicity cover*

![SYNCHRONICITY IN ASCII](preview.gif)

## The idea

The Police's *Synchronicity* cover, in letters. The two names are there from the start. Three
brushes, blue, yellow and red, sweep across almost together, and each strip of photographs
develops behind its wet paint, white-hot where the brush has just passed. Then the strips start
to drift sideways, each at its own steady speed and its own way, and every 20 seconds they meet
at home again, in sync.

## How it's made

- **Read from the cover:** the white paper is left out and everything printed on it is kept; each cell takes its letter, colour and brightness from the cover underneath.
- **Light and dark by rank:** the photographs are ranked by brightness, so they use the whole range of letters, from `1il!` up to `08B$#&`; the strongest contours become strokes like `/ | \ -`.
- **Shaded inside the letters:** the ink inside each letter is dimmed pixel by pixel to follow the cover, so the faces read through the letters.
- **Wet paint:** each strip starts in its brush's colour and the photographs come up through it as it dries, with flecks of paint thrown off the brush heads.
- **The drift:** the strips slide by whole cells and wrap round; each travels a whole number of widths in one loop, so the animation loops without a jump.
- **Rendering:** a fine character grid, one letter per cell, with a soft glow and short motion trails.

Built with Python, NumPy and pygame-ce.

## Run it

```
pip install -r requirements.txt
python synchronicity.py
```

Keys: `Space` pause · `R` restart · `S` save a screenshot · `Esc` exit

## Using this code

The source is free for personal use. If you post something you made with it, a mention of
@dwcminh.ascii would be appreciated. The full terms are in LICENSE.txt.

---

Made by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) on Instagram.
The animation and video in this folder belong to @dwcminh.ascii. Please ask before reusing them.
The *Synchronicity* album cover, kept at the end of `synchronicity.py`, and The Police's name belong to
their owners; the cover is included only so the program can run. This is unofficial fan art, not made
with or endorsed by The Police or their label, and it may not be used to make money in any form.
