# Piano

The piano on its own: open `index.html`. It works offline; keep `samples.js` and `choir.js` beside it.

Three octaves, F3 to B5 (whole black-key groups), on a maroon page.

## Laptop / Classroom

The switch in the top-left corner. The choice is remembered on that device, and `?layout=classroom`
or `?layout=laptop` in the address sets it too.

- **Laptop:** the keys fill most of the screen, with the sound pills underneath.
- **Classroom** (the big wall screen): the keyboard sits on the bottom edge, low enough for the
  students to reach, with the sound pills beneath it on the bottom edge.

## Sounds

Two pills, the same as Free Piano in the main app: **Piano** plays the piano, and each tap on
**Sounds** steps to the next sound and wraps around. Going back to Piano and then to Sounds again
carries on where the cycle left off. Every visit starts on the piano.

The order: Choir, Real Piano, Harp, Violin, String Orchestra, Trumpet, Clarinet, Marimba,
Xylophone, Bells, Pipe Organ, then the synthesised ones: Bass, Cello, Flute, Electro, Laser, Robot,
Monster, Alien, Duck, Goblins. Bass through Alien are a copy of the main app's code, so a change there does not reach here; Duck and Goblins are on this page only.

**Duck:** a buzzy, nasal quack on each key, sagging in pitch; hold a key and it keeps quacking.
**Goblins:** modelled on General MIDI #102, FX 6 (Goblins): a dark pad that swells in slowly with gurgling vowel sounds underneath, in the long hall.

**Choir:** every key is a full SATB choir. Sopranos and altos sing the note, and tenors and basses
sing it an octave below. Each section sums several real singers from both a forte and a mezzo-forte
take. It plays into a long cathedral reverb, and it sustains while the key is held.

## Credits

Instrument recordings are from [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE)
by Versilian Studios (CC0). The organ was sampled by Simon Dalzell of Ivy Audio.

Choir samples derived from VocalSet (Wilkins, Seetharaman, Wahl, Pardo 2018), CC BY 4.0,
https://doi.org/10.5281/zenodo.1442513 — [epic-choir](https://github.com/thepok/epic-choir) by thepok.
Mixed into one full choir per note for this page (see `tools/build_choir.py`).

To rebuild: `python3 tools/build_samples.py CACHE_DIR` and
`python3 tools/build_choir.py EPIC_CHOIR_SAMPLES_DIR` (need numpy and ffmpeg).
