# BREATHE IN ASCII

*An ASCII animation by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) (2026), fan art of Pink Floyd's The Dark Side of the Moon cover*

![BREATHE IN ASCII](preview.gif)

## The idea

Pink Floyd's *The Dark Side of the Moon* cover, in letters, made into a real glass prism. A white
beam reaches it, the glass lights up where the light gets in, and six colours leave the far face,
white-hot at first. All the while the prism turns on the spot, one full turn every 16 seconds,
over a black mirror floor under the stars. Small prisms with their own beams and rainbows fly
around it, tumbling as they go and bouncing off the edges of the screen, the big prism and each
other.

## How it's made

- **Read from the cover:** the glow of the glass, the light inside it and the six colours are all taken from the cover itself.
- **A prism in 3D:** the glass, the light inside and the colours are clouds of points, seen through a camera looking a little down and gathered into a character grid; the more light in a cell, the denser its letter, from `.,'` up to `08B$#&`.
- **Clean colours:** each cell takes the colour of the strongest band in it, so the bands never blur together.
- **Edges and beam:** drawn as strokes, one letter per column, with `- _ / | \`.
- **The mirror floor:** everything drawn again upside down, fading with height.
- **The small prisms:** fly in straight lines and bounce, tumble on all three axes, and catch rainbow colours when seen edge-on.
- **Rendering:** a fine character grid, one letter per cell, with a soft glow and short motion trails.

Built with Python, NumPy and pygame-ce.

## Run it

```
pip install -r requirements.txt
python breathe.py
```

Keys: `Space` pause · `R` restart · `S` save a screenshot · `Esc` exit

## Using this code

The source is free for personal use. If you post something you made with it, a mention of
@dwcminh.ascii would be appreciated. The full terms are in LICENSE.txt.

---

Made by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) on Instagram.
The animation in this folder belongs to @dwcminh.ascii. Please ask before reusing it.
The *Dark Side of the Moon* album cover, kept at the end of `breathe.py`, and Pink Floyd's name belong
to their owners; the cover is included only so the program can run. This is unofficial fan art, not
made with or endorsed by Pink Floyd or their label, and it may not be used to make money in any form.
