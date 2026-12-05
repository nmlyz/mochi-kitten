# mochi-kitten

[![make.fun · u-mfnakmal-cutest-cat-photo-contest-a8f65d39](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/nmlyz/mochi-kitten/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/nmlyz/mochi-kitten/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)

mochi-kitten draws a portrait of a kitten — Mochi, eight weeks old, with a
small blue butterfly resting on the bridge of her nose — as a 1024x1024 PNG.

The picture is drawn entirely by the program: warm morning light, soft
bokeh, big amber eyes with catchlights, fluffy fur, whiskers and blush, and
a one-line caption naming the kitten. It uses only the Python standard
library — no image libraries, no network, no fonts on disk. The shapes are
drawn on a supersampled canvas with plain vector geometry, the caption is
set with a small built-in bitmap face, and the PNG file is encoded by hand.
Running the program twice writes byte-identical output.

## Run it

```sh
python3 main.py
```

Writes `entry.png` to `/output` (or `$MAKEFUN_OUTPUT_DIR` when set) and
prints its size and SHA-256.
