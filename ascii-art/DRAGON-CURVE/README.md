# THE DRAGON CURVE IN ASCII

*An ASCII animation by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) (2026)*

![THE DRAGON CURVE IN ASCII](preview.gif)

## The idea

Four strips of paper laid out as a cross, folded in half again and again, then opened up. Each
fold swings a copy of the whole strip 90 degrees round its far end, so the segments double every
time: 4, 8, 16 ... up to 4096. The strokes `- | / \` crowd into a grid of `+`, and the grid
condenses into a mesh of `#` with a dragon's ragged edge, in a colour wheel round the middle.
White light runs along the curve, and then it folds itself back up into the cross. Underneath,
the count of folds melts from one number into the next.

## How it's made

- **The folds:** each fold adds the strip again, backwards, turned 90 degrees round its end; the new copy swings open on screen, slowly at first, then faster.
- **Curve into letters:** the curve is sampled finely and every cell adds up how much of it runs through and which way; one direction gives `- | / \`, two that meet give `+` or `x`, and where it packs tight it becomes `=`, `#` or `X`.
- **Colour:** a colour wheel round the middle that turns with the picture, deep at the middle and paler at the tips; the newest copy is the brightest.
- **The count:** each number is turned into a distance field, and mixing two of them melts one number into the other.
- **Rendering:** a character grid with heavier strokes, a soft glow and a faint light behind the middle. The run is 13 s and ends where it starts, so it loops cleanly.

Built with Python, NumPy and pygame-ce.

## Run it

```
pip install -r requirements.txt
python dragon_curve.py
```

Keys: `Space` pause · `R` restart · `S` save a screenshot · `Esc` exit

## Using this code

The source is free for personal use. If you post something you made with it, a mention of
@dwcminh.ascii would be appreciated. The full terms are in LICENSE.txt.

---

Made by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) on Instagram.
The images and video in this folder belong to @dwcminh.ascii. Please ask before reusing them.
