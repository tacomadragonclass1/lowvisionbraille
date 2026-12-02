// Free Piano: the print round's keyboard with nothing to follow. No demo, no
// guide dot, no count, no end - and two sound pills, PIANO and SOUNDS, where
// every SOUNDS press steps to the next voice in a fixed cycle.
import { loadApp } from './dom.mjs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const HTML = path.join(HERE, '..', '..', 'index.html');
let pass = 0, fail = 0;
const ok = (cond, msg) => { cond ? (pass++, console.log('  ok   ' + msg))
                                 : (fail++, console.log('  FAIL ' + msg)); };

loadApp(HTML, `
  globalThis.__F = { start, goHome, pianoActive, freeDown, freeUp, freeSlide, freeLift,
                     get down() { return pnDown; }, freeSetVoice, freeNextVoice,
                     FREE_VOICES, FREE_CYCLE, FREE_LEVEL, FREE_MAX_HOLD_MS, PIANO_SONGS, pianoRange,
                     get free() { return pnFree; }, get voice() { return pnVoice; },
                     get held() { return pnHeld; }, get keys() { return pnKeys; },
                     get turn() { return pnTurn; }, get mode() { return mode; },
                     el: pianoEl, pvPiano, pvCycle };
`);
const F = globalThis.__F;

let now = 0, nextId = 1; const q = new Map();
globalThis.setTimeout = (fn, ms = 0) => { const id = nextId++; q.set(id, { fn, at: now + ms }); return id; };
globalThis.clearTimeout = id => { q.delete(id); };
function advance(ms) {
  const end = now + ms;
  for (;;) {
    let best = null;
    for (const [id, t] of q) if (t.at <= end && (!best || t.at < best[1].at)) best = [id, t];
    if (!best) break;
    q.delete(best[0]); now = best[1].at; best[1].fn();
  }
  now = end;
}

console.log('\n  -- the screen --');
F.start('freepiano', null);
ok(F.mode === 'freepiano' && F.pianoActive() && F.free, 'the Free Piano card opens the piano in free mode');
ok(F.el.classList.contains('on') && F.el.classList.contains('free') && !F.el.classList.contains('ghost'),
   'keys up at once: no ghosted demonstration');
const [lo, hi] = F.pianoRange(F.PIANO_SONGS[0]);
const keys = F.keys;
ok(keys.size === hi - lo + 1 && keys.has(65) && keys.has(83), `the same keyboard as the print round: F4..B5, ${keys.size} keys`);
ok(F.voice === 'piano' && F.pvPiano.classList.contains('on') && !F.pvCycle.classList.contains('on'),
   'it starts on the piano voice, PIANO pill lit');
ok(!F.turn, 'there is no student turn to count');

console.log('\n  -- playing --');
F.freeDown(1, 69);
ok(keys.get(69).classList.contains('lit'), 'a held key is lit');
F.freeDown(2, 73); F.freeDown(3, 76);
ok(F.held.size === 3, 'three fingers, three notes (chords play)');
F.freeUp(1); advance(200);
ok(!keys.get(69).classList.contains('lit') && keys.get(73).classList.contains('lit'),
   'lifting one finger unlights only its key');
F.freeUp(2); F.freeUp(3); advance(200);
ok(F.held.size === 0, 'all released');
F.freeDown(4, 60);
ok(F.held.size === 0, 'a note off the keyboard is ignored');
for (let i = 0; i < 40; i++) { F.freeDown(5, 65 + (i % 19)); F.freeUp(5); }
advance(10000);
ok(F.pianoActive() && F.free, 'forty taps and ten seconds later it is still open: free play never ends');

console.log('\n  -- dragging --');
// elementFromPoint stand-in: x is the MIDI note under the finger, 0 = the gap.
globalThis.document.elementFromPoint = x => x ? { closest: () => keys.get(x) } : null;
F.down.add('t1'); F.freeSlide('t1', 65, 0);
ok(F.held.get('t1')?.midi === 65, 'a finger landing on F4 plays F4');
F.freeSlide('t1', 65, 0);
ok(F.held.get('t1')?.midi === 65, 'moving within the same key does not re-strike it');
const crossed = [];
for (const m of [67, 69, 71, 72]) { F.freeSlide('t1', m, 0); crossed.push(F.held.get('t1')?.midi); }
ok(crossed.join() === '67,69,71,72' && F.held.size === 1, 'sliding across G A B C plays each key in turn, one note held at a time');
F.freeSlide('t1', 0, 0);
ok(!F.held.has('t1') && F.down.has('t1'), 'sliding into the gap lets go of the note but the finger is still down');
F.freeSlide('t1', 74, 0);
ok(F.held.get('t1')?.midi === 74, 'and sliding back onto a key plays it');
F.down.add('t2'); F.freeSlide('t2', 79, 0); F.freeSlide('t2', 77, 0);
ok(F.held.size === 2 && F.held.get('t1').midi === 74 && F.held.get('t2').midi === 77, 'two fingers drag independently');
F.freeLift('t1'); F.freeLift('t2');
ok(F.held.size === 0 && F.down.size === 0, 'lifting both ends both');
F.freeSlide('t1', 69, 0);
ok(F.held.size === 0, 'a finger that has lifted plays nothing');
advance(200);

console.log('\n  -- the sound pills --');
const order = ['bass','cello','flute','electro','laser','robot','monster','alien'];
ok(F.FREE_CYCLE.join() === order.join(), 'eight sounds: the four instruments, then laser, robot, monster, alien');
const got = [];
for (let i = 0; i < 10; i++) { F.freeSetVoice(F.freeNextVoice(), true); got.push(F.voice); }
ok(got.join() === [...order, 'bass', 'cello'].join(), `SOUNDS steps through them in order and wraps round (${got.join(' ')})`);
ok(F.pvCycle.classList.contains('on') && !F.pvPiano.classList.contains('on'), 'the SOUNDS pill lights while one of them plays');
ok(F.pvCycle.innerHTML === '<span class="pvpre">Sounds · </span>Cello',
   `and names it, the prefix in a span a phone hides ("${F.pvCycle.innerHTML}")`);
ok(F.FREE_VOICES.bass.shift === -24 && F.FREE_VOICES.cello.shift === -12, 'bass sounds two octaves down, cello one');
ok(F.FREE_VOICES.monster.shift === -24 && F.FREE_VOICES.alien.shift === 12, 'monster two octaves down, alien one up');
ok(F.FREE_CYCLE.every(v => F.FREE_LEVEL[v] > 0 && F.FREE_VOICES[v]), 'every sound has a name and a level');
F.freeSetVoice('piano', true);
ok(F.voice === 'piano' && F.pvCycle.textContent === 'Sounds' && F.pvPiano.classList.contains('on'),
   'PIANO puts the standard sound back');
F.freeSetVoice(F.freeNextVoice(), true);
ok(F.voice === 'flute', 'and SOUNDS after PIANO carries on where the cycle left off');
for (const v of order) {
  F.freeSetVoice(v, false); F.freeDown(20, 70);
  ok(F.held.get(20)?.v, `${v} holds a note`);
  F.freeUp(20);
}
advance(200);

console.log('\n  -- holding and leaving --');
F.freeSetVoice('cello', false);
F.freeDown(7, 70);
advance(F.FREE_MAX_HOLD_MS + 10);
ok(F.held.size === 0, `a note held past ${F.FREE_MAX_HOLD_MS / 1000} s releases itself`);
F.freeDown(8, 70);
F.goHome();
ok(!F.pianoActive() && !F.free && F.held.size === 0 && !F.el.classList.contains('on') && !F.el.classList.contains('free'),
   'the home button closes it and drops every held note');
F.start('freepiano', null);
ok(F.voice === 'piano', 'coming back starts on the piano again');
ok(F.freeNextVoice() === 'bass', 'and the first SOUNDS press is the bass again');
F.freeSetVoice('piano', false);
F.goHome();
advance(60000);
ok(q.size === 0, 'and nothing is left scheduled');

export default { pass, fail };
