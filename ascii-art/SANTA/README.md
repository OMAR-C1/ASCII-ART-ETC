# SANTA IN ASCII

*An ASCII animation by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) (2026)*

![SANTA IN ASCII](preview.gif)

## The idea

Santa flies across the night sky towards the moon in his sleigh, pulled by two reindeer. The moon
is drawn round; a golden comet streaks down past it and touches the front of the sleigh, and the
sleigh is drawn front to back. Santa pops into it piece by piece, with his sack of presents, and
turns his head to look at us. Then the reindeer are drawn one after the other, nose to tail,
glittering as they grow; their bells pop on, the reins run out from his hands and the lead
reindeer's nose lights up red. They gallop on over a dark range of hills, leaving a wake of magic
dust. Santa waves, then throws the presents down one by one, each landing on the hills with a
flash; fireworks are shot up and burst, and the team speeds away out of the frame, its wake
glittering across the sky behind it.

## How it's made

- **Built in 3D:** the sleigh, Santa, his sack and the reindeer are made of points on surfaces, each with its own normal, lit and seen through a camera; the reindeer's legs are drawn fresh every frame as they gallop.
- **Drawn as it is built:** each part grows in its turn, glows white as it appears and cools to its own colour.
- **Dots and letters:** the solid shapes are drawn as round dots of 12 sizes, bigger where they are brighter; outlines, sparks and the greeting are letters.
- **The sky:** stars stream slowly past, a moon, light snow and a range of hills far below, all sliding by as the team flies on.
- **Rendering:** a fine character grid, one dot or letter per cell, with a soft glow.

Built with Python, NumPy and pygame-ce.

## Run it

```
pip install -r requirements.txt
python santa.py
```

Keys: `Space` pause · `R` restart · `S` save a screenshot · `Esc` exit

## Using this code

The source is free for personal use. If you post something you made with it, a mention of
@dwcminh.ascii would be appreciated. The full terms are in LICENSE.txt.

---

Made by [@dwcminh.ascii](https://instagram.com/dwcminh.ascii) on Instagram.
The images and video in this folder belong to @dwcminh.ascii. Please ask before reusing them.
