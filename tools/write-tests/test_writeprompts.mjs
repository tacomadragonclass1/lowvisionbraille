// Write: the music bed and Carl's prompt schedule. Six prompts in rotation,
// 20 s from the end of one to the start of the next; after 4 minutes the next
// slot is the "start over" line, then the rotation begins again. Clear does not
// move the schedule.
import { loadApp } from './dom.mjs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const HTML = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'index.html');
let pass = 0, fail = 0;
const ok = (cond, msg) => { cond ? (pass++, console.log('  ok   ' + msg))
                                 : (fail++, console.log('  FAIL ' + msg)); };

// Every clip the app plays, by file name; and the music element.
const played = [];
loadApp(HTML, `
  globalThis.__W = { start, goHome, writeActive, writeWipe,
                     WRITE_PROMPTS, WRITE_PROMPT_RESTART, WRITE_PROMPT_GAP, WRITE_PROMPT_LOOP,
                     WRITE_PROMPT_FIRST, ASSESS_MUSIC, ASSESS_MUSIC_LEVEL,
                     get music() { return aMusic; }, get idx() { return wPromptIdx; } };
  const __pc = playClip;
  playClip = (src, onEnd) => { globalThis.__played.push(src); return __pc(src, onEnd); };
`);
globalThis.__played = played;
const W = globalThis.__W;

// A virtual clock for setTimeout, setInterval and performance.now alike.
let now = 0, nextId = 1; const q = new Map();
globalThis.setTimeout = (fn, ms = 0) => { const id = nextId++; q.set(id, { fn, at: now + ms }); return id; };
globalThis.clearTimeout = id => { q.delete(id); };
globalThis.setInterval = (fn, ms) => { const id = nextId++; const t = { fn, at: now + ms, every: ms }; q.set(id, t); return id; };
globalThis.clearInterval = id => { q.delete(id); };
globalThis.performance.now = () => now;
function advance(ms) {
  const end = now + ms;
  for (;;) {
    let best = null;
    for (const [id, t] of q) if (t.at <= end && (!best || t.at < best[1].at)) best = [id, t];
    if (!best) break;
    const [id, t] = best; now = t.at;
    if (t.every) t.at += t.every; else q.delete(id);
    t.fn();
  }
  now = end;
}
const name = s => s.replace(/^.*\//, '').replace('.wav', '');
const clips = () => played.filter(s => s.includes('audio/write/')).map(name);

console.log('\n  -- music --');
W.start('write', null);
ok(W.writeActive(), 'the Write card opens');
ok(W.music && W.music.src === W.ASSESS_MUSIC && W.music.loop, 'the assessment music plays, looping');
advance(1000);
ok(Math.abs(W.music.volume - W.ASSESS_MUSIC_LEVEL) < 1e-9, `and fades up to the assessment level (${W.music.volume})`);
W.music.currentTime = 206; const plays0 = W.music.plays;
W.music.fire('ended');
ok(W.music.currentTime === 0 && W.music.plays === plays0 + 1, 'if the track ends anyway, it starts again from the top');

console.log('\n  -- the schedule --');
// The stub's clips are 2 s long with no 'ended', so each one finishes on
// playClip's 2.6 s fallback. A slot therefore comes every 2.6 + 20 s.
advance(W.WRITE_PROMPT_FIRST - 1000);
ok(clips().join() === 'prompt-1', 'prompt 1 plays 1.5 s in');
advance(2600 + W.WRITE_PROMPT_GAP - 1);
ok(clips().length === 1, 'nothing more until 20 s after it ends');
advance(1);
ok(clips().join() === 'prompt-1,prompt-2', 'then prompt 2');
// Clear in the middle of the rotation.
W.writeWipe();
ok(W.idx === 2, 'clearing the page does not move the rotation');
advance(2 * (2600 + W.WRITE_PROMPT_GAP));
ok(clips().join() === 'prompt-1,prompt-2,prompt-3,prompt-4', 'and prompts 3 and 4 follow on as before');
advance(4 * (2600 + W.WRITE_PROMPT_GAP));
ok(clips().slice(4).join() === 'prompt-5,prompt-6,prompt-1,prompt-2', 'after 6 the rotation wraps back to 1');

// Run until the restart line appears and check when it did.
let t7 = null;
for (let i = 0; i < 20 && t7 === null; i++) {
  advance(2600 + W.WRITE_PROMPT_GAP);
  if (clips().at(-1) === 'prompt-7') t7 = now;
}
ok(t7 !== null && t7 >= W.WRITE_PROMPT_LOOP && t7 - W.WRITE_PROMPT_LOOP < 2600 + W.WRITE_PROMPT_GAP,
   `prompt 7 plays at the first slot after 4 minutes (${(t7 / 1000).toFixed(1)} s)`);
ok(clips().filter(c => c === 'prompt-7').length === 1, 'exactly once');
advance(2600 + W.WRITE_PROMPT_GAP);
ok(clips().at(-1) === 'prompt-1', 'then the rotation starts again from prompt 1');
const before = clips().length;
advance(W.WRITE_PROMPT_LOOP - 30000);
ok(!clips().slice(before).includes('prompt-7'), 'and the next restart line waits another full 4 minutes');
advance(60000);
ok(clips().slice(before).includes('prompt-7'), 'then comes round again');

console.log('\n  -- leaving --');
W.goHome();
ok(!W.writeActive(), 'the home button closes Write');
const n = clips().length;
advance(600000);
ok(clips().length === n, 'and no prompt plays after it');
ok(W.music.volume === 0, 'the music fades out');
const plays1 = W.music.plays; W.music.fire('ended');
ok(W.music.plays === plays1, 'and once Write is closed, an end does not restart it');
ok(q.size === 0, 'nothing is left scheduled');
W.start('write', null);
advance(W.WRITE_PROMPT_FIRST);
ok(clips().at(-1) === 'prompt-1', 'coming back starts from prompt 1 again');
W.goHome(); advance(5000);

export default { pass, fail };
