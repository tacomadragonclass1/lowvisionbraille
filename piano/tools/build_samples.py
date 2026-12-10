#!/usr/bin/env python3
"""Build ../samples.js from VSCO 2 Community Edition (CC0 recordings).

    python3 build_samples.py CACHE_DIR      (needs numpy and ffmpeg)

Each instrument keeps a recording roughly every few semitones across the
keyboard; the app pitches the nearest one to the key.  Held instruments get a
crossfaded loop so a note lasts as long as the finger does.
"""
import base64, json, re, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path
import numpy as np

REPO = 'sgossner/VSCO-2-CE'
RAW = f'https://raw.githubusercontent.com/{REPO}/master/'
SR = 44100
KEYS = (65, 83)                      # F4..B5, the app's keyboard
NAME = re.compile(r'_([A-G]#?)(\d)(?:_|$)')
PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)

# id: folder, filename filter, octave shift, longest clip (s), looped?
INSTRUMENTS = {
    'grand':    ('Keys/Upright Nr1',             r'_mf_RR1|_mf_RR2', 0, 4.0, False),
    'harp':     ('Strings/Harp',                 r'.',               0, 3.5, False),
    'violin':   ('Strings/Solo Violin/Arco Vib', r'_f$',             0, 4.0, True),
    'strings':  ('Strings/Violin Section/susVib', r'_v2$',           0, 4.0, True),
    'trumpet':  ('Brass/Trumpet/susvib',         r'_v2_',            0, 3.5, True),
    'clarinet': ('Woodwinds/Clarinet/susLong',   r'_v2_',            0, 4.0, True),
    'marimba':  ('Percussion/Marimba',           r'.',               0, 2.5, False),
    'xylo':     ('Percussion/Xylo',              r'.',              12, 1.6, False),
    'glock':    ('Percussion/Glock',             r'.',              12, 3.0, False),
    'organ':    ('Keys/Organ/Loud',              r'Man3',            0, 4.0, True),
}

def get(url, dest):
    if not dest.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'sample-builder'})
        dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return dest

def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR),
                          '-f', 'f32le', '-'], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)

def pitch(x, expect):
    """MIDI pitch (fractional) of the partial series nearest `expect`, in cents terms."""
    seg = x[int(.08 * SR):int(.08 * SR) + 32768]
    n = 1 << 18
    mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n))
    f = 440 * 2 ** ((expect - 69) / 12)
    lo, hi = int(f * 2 ** (-.6 / 12) * n / SR), int(f * 2 ** (.6 / 12) * n / SR) + 2
    i = lo + int(np.argmax(mag[lo:hi]))
    a, b, c = np.log(mag[i - 1:i + 2] + 1e-12)
    i += .5 * (a - c) / (a - 2 * b + c)
    return 69 + 12 * np.log2(i * SR / n / 440), mag[lo:hi].max() / mag.max()

def loop(x):
    """Equal-power crossfade the loop's end into what precedes its start."""
    start, fade = int(.9 * SR), int(.35 * SR)
    end = len(x) - int(.05 * SR)
    # Slide the end to where the waveform best lines up with the loop start.
    ref = x[start - 2048:start]
    cands = range(end - 3000, end)
    end = max(cands, key=lambda e: np.dot(x[e - 2048:e], ref) /
              (np.linalg.norm(x[e - 2048:e]) + 1e-9))
    y = x[:end].copy()
    t = np.linspace(0, np.pi / 2, fade)
    y[end - fade:] = y[end - fade:] * np.cos(t) + x[start - fade:start] * np.sin(t)
    # MP3 decoders can shift audio by a few ms. Repeating a little of the loop
    # after its end, and moving both loop points by half of that, keeps the
    # join seamless wherever the shift lands.
    pad = int(.1 * SR)
    y = np.concatenate([y, x[start:start + 2 * pad]])
    return y, (start + pad) / SR, (end + pad) / SR

def main(cache):
    cache.mkdir(parents=True, exist_ok=True)
    tree = json.loads(get(f'https://api.github.com/repos/{REPO}/git/trees/master?recursive=1',
                          cache / 'tree.json').read_text())['tree']
    out = {}
    for inst, (folder, keep, shift, longest, looped) in INSTRUMENTS.items():
        lo, hi = KEYS[0] + shift, KEYS[1] + shift
        found = {}
        for e in tree:
            p = Path(e['path'])
            if str(p.parent) != folder or p.suffix != '.wav' or not re.search(keep, p.stem):
                continue
            if inst == 'organ':
                named = 35 + int(p.stem.rsplit('_', 1)[1])
            else:
                m = NAME.search(p.stem)
                named = 12 * (int(m[2]) + 1) + PC[m[1][0]] + (len(m[1]) == 2)
            # Libraries disagree about octave numbers, so look a wide span.
            if lo - 16 <= named <= hi + 16:
                found.setdefault(named, e['path'])
        clips = {}
        for named, path in found.items():
            wav = get(RAW + urllib.parse.quote(path), cache / f'{inst}-{named}.wav')
            x = decode(wav)
            peak = np.abs(x).max()
            x = x[max(0, np.argmax(np.abs(x) > peak * .02) - 64):]
            clips[named] = x
        # Which octave convention is this folder? Pick the one the audio agrees with.
        score = {o: np.median([pitch(x, n + o)[1] for n, x in clips.items()]) for o in (0, 12, -12)}
        octave = 0 if score[0] > .25 else max(score, key=score.get)
        zones = []
        for named, x in sorted(clips.items()):
            midi = named + octave
            if not lo - 4 <= midi <= hi + 4:
                continue
            real, strength = pitch(x, midi)
            root = real if abs(real - midi) < .6 and strength > .1 else midi
            x = x[:int(longest * SR)].copy()
            entry = {}
            if looped:
                x, entry['ls'], entry['le'] = loop(x)
            else:
                f = min(len(x), int(.4 * SR))
                x[-f:] *= np.linspace(1, 0, f) ** 2
            x[:64] *= np.linspace(0, 1, 64)
            # Level match: same loudness for the first second, never clipping.
            rms = np.sqrt(np.mean(x[:SR if looped else SR // 3] ** 2))
            x *= min(.16 / (rms + 1e-9), .89 / np.abs(x).max())
            mp3 = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1',
                                  '-i', '-', '-c:a', 'libmp3lame', '-q:a', '3', '-f', 'mp3', '-'],
                                 input=x.astype(np.float32).tobytes(), check=True,
                                 capture_output=True).stdout
            entry.update(root=round(float(root), 3), data=base64.b64encode(mp3).decode())
            zones.append(entry)
            print(f'{inst:9} {Path(found[named]).stem:36} midi {midi} measured {real:.2f} ({strength:.2f})')
        out[inst] = zones
    dest = Path(__file__).resolve().parent.parent / 'samples.js'
    dest.write_text('// Generated by tools/build_samples.py. Recordings: VSCO 2 CE (CC0).\n'
                    'window.SAMPLES=' + json.dumps(out, separators=(',', ':')) + ';\n')
    print(dest, dest.stat().st_size)

main(Path(sys.argv[1]))
