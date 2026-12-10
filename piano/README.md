# Piano

The piano on its own: open `index.html`. It works offline; keep `samples.js` beside it.

Nineteen sounds. Tap the yellow name to see them all, or step with the arrows.

- **Recorded instruments (10):** Real Piano, Harp, Violin, String Orchestra, Trumpet,
  Clarinet, Marimba, Xylophone, Bells, Pipe Organ.
- **Synthesised (9):** the sounds from Free Piano in the main app. That code is a
  copy, so a change there does not reach here.

## Credits

Recordings are from [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE)
by Versilian Studios (CC0). The organ was sampled by Simon Dalzell of Ivy Audio.

To rebuild `samples.js`: `python3 tools/build_samples.py CACHE_DIR` (needs numpy and ffmpeg).
