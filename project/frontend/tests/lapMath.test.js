// Which laps count on the lap page (src/lapMath.js). Run: npm test  (node --test, no dependency)
// The laps are shaped like the ones the backend sends; the numbers are a practice run at Monza, laps 3 to 9,
// where lap 9 was abandoned after 18 seconds and is in the list with the lap clock of that moment.
import test from 'node:test';
import assert from 'node:assert/strict';
import { bestLapOf, completeLaps, isCompleteLap, isValidLap, newestLap, numbersOf, parseTime, readLaps, scaleTop, summariseLaps } from '../src/lapMath.js';

test('the numbers of a list: nothing else gets into a maximum', () => {
  assert.deepEqual(numbersOf([12.3, '-', null, undefined, NaN, 10.1]), [12.3, 10.1]);
  assert.deepEqual(numbersOf([]), []);
  assert.deepEqual(numbersOf(undefined), []);
  assert.deepEqual(numbersOf('12'), []);
});

test('the speed scale keeps its usual top until the trace goes past it', () => {
  assert.equal(scaleTop(360, [0, 301, 352]), 360);
  assert.equal(scaleTop(360, [0, 360]), 360);
  assert.equal(scaleTop(360, [301, 372]), 380);
  assert.equal(scaleTop(360, [380]), 380);
  assert.equal(scaleTop(225, [231]), 240);
  assert.equal(scaleTop(360, []), 360);
  assert.equal(scaleTop(360, [undefined, '-']), 360);
});

const TRACK = 5793;
const trace = (from, to, n) => Array.from({ length: n }, (_, i) => ({ distance_m: from + ((to - from) * i) / (n - 1), speed: 200 }));

// a replayed lap: it carries its own sector times
const replayed = (lap, time, sector1, sector2, sector3) => ({
  lap, time, time_ms: parseTime(time), sector1, sector2, sector3, delta: '---', telemetry_points: trace(20, 5780, 260), corners: [],
});
const abandoned = { lap: 9, time: '0:18.016', time_ms: 18016, sector1: '-', sector2: '-', sector3: '-', delta: '0.000s (Best)', telemetry_points: trace(28, 1004, 46), corners: [] };
const monza = [
  replayed(3, '1:22.342', '0:26.407', '0:27.254', '0:28.680'),
  replayed(4, '1:25.742', '0:27.502', '0:29.005', '0:29.233'),
  replayed(5, '1:24.979', '0:27.130', '0:28.560', '0:29.288'),
  replayed(6, '1:23.345', '0:26.523', '0:28.411', '0:28.410'),
  replayed(7, '1:23.933', '0:26.986', '0:27.960', '0:28.985'),
  replayed(8, '1:23.907', '0:27.413', '0:28.362', '0:28.131'),
  abandoned,
];

// a lap driven live: no sector fields; the game's sector table (sector_history) has a row for it
const live = (lap, ms, points = trace(20, 5780, 260), flags) => ({ lap, time: `1:${((ms - 60000) / 1000).toFixed(3)}`, time_ms: ms, delta: '---', telemetry_points: points, corners: [], source: 'live', ...(flags ? { flags } : {}) });
const sectorRow = (lap, ms, valid = true) => ({ lap, lap_time_ms: ms, sector1_ms: 27000, sector2_ms: 28000, sector3_ms: ms - 55000, valid });

test('a full lap counts', () => {
  assert.equal(isCompleteLap(monza[0], TRACK), true);
  // by its trace alone (line to line), when nothing timed its sectors
  assert.equal(isCompleteLap(live(2, 83000), TRACK), true);
  // by its own sector times alone, when the trace is only part of the lap (the app was started during it)
  assert.equal(isCompleteLap({ ...monza[0], telemetry_points: trace(3000, 5780, 120) }, TRACK), true);
});

test('the lap abandoned after 18 seconds does not count', () => {
  assert.equal(isCompleteLap(abandoned, TRACK), false);
  assert.equal(isCompleteLap(abandoned, 0), false);        // nor while the track length is not known yet
  const read = readLaps(monza, TRACK, []);
  assert.equal(read.rows.length, 7);                       // it stays in the list
  assert.deepEqual(read.rows[6], { lap: abandoned, n: 9, done: false, valid: true, ms: 0, s: [0, 0, 0] });
  assert.deepEqual(read.done.map((r) => r.n), [3, 4, 5, 6, 7, 8]);
  assert.equal(read.best.n, 3);
  assert.deepEqual(completeLaps(monza, TRACK).map((l) => l.lap), [3, 4, 5, 6, 7, 8]);

  const sum = summariseLaps(monza, [], TRACK);
  assert.equal(sum.best.lap, 3);
  assert.equal(sum.best.ms, 82342);
  assert.equal(sum.last.lap, 8);                           // the last lap is the last finished one
  assert.deepEqual(sum.rows.map((r) => r.lap), [3, 4, 5, 6, 7, 8]);
  assert.equal(sum.clean.length, 6);
  assert.equal(Math.round(sum.avg), 84041);
  assert.equal(sum.theo, 26407 + 27254 + 28131);           // 1:21.792, below the best lap
});

test('the lap shown by itself: the newest finished one, as the race goes on', () => {
  assert.equal(newestLap(monza, TRACK), 8);                 // not lap 9, which the recording stopped in
  const shown = [1, 2, 3].map((n) => newestLap(
    [1, 2, 3].slice(0, n).map((lap) => live(lap, 83000, trace(20, 5780, 260))), TRACK));
  assert.deepEqual(shown, [1, 2, 3]);
  const begun = { lap: 1, corners: [{ passed: true, entry_speed: 231 }] };
  assert.equal(newestLap([begun, { lap: 2, corners: [{ passed: false, entry_speed: '-' }] }], TRACK), 1);
  assert.equal(newestLap([{ lap: 4 }], TRACK), 4);
});

test('a live lap without sector fields counts once the game has timed its three sectors', () => {
  const started = live(2, 83000, trace(3000, 5780, 120));   // the app was started half-way round this lap
  assert.equal(isCompleteLap(started, TRACK), false);
  assert.equal(isCompleteLap(started, TRACK, [sectorRow(1, 85000)]), false);      // no row for this lap
  assert.equal(isCompleteLap(started, TRACK, [sectorRow(2, 83000)]), true);
  assert.equal(isCompleteLap(started, TRACK, [{ ...sectorRow(2, 83000), sector3_ms: 0 }]), false);   // two sectors only
  assert.equal(isCompleteLap(started, TRACK, [sectorRow(2, 91000)]), false);      // a lap 2 of another run

  const sum = summariseLaps([started, live(3, 82000)], [sectorRow(2, 83000), sectorRow(3, 82000)], TRACK);
  assert.deepEqual(sum.rows.map((r) => r.lap), [2, 3]);
  assert.deepEqual(sum.rows[0].s, [27000, 28000, 28000]);  // sector times come from the game's table
  assert.equal(sum.best.lap, 3);
  assert.equal(sum.theo, 27000 + 28000 + 27000);
});

test('a lap the game deleted is never the best lap', () => {
  const laps = [live(1, 84000), live(2, 81000), live(3, 83000)];
  const sectors = [sectorRow(1, 84000), sectorRow(2, 81000, false), sectorRow(3, 83000)];
  assert.equal(isValidLap(laps[1], sectors), false);
  assert.equal(isCompleteLap(laps[1], TRACK, sectors), true);      // it was driven and has a time ...
  const read = readLaps(laps, TRACK, sectors);
  assert.equal(read.best.n, 3);                                    // ... but the best is the fastest valid lap
  assert.equal(bestLapOf(laps, TRACK, sectors).lap, 3);
  const sum = summariseLaps(laps, sectors, TRACK);
  assert.equal(sum.best.lap, 3);
  assert.deepEqual(sum.rows.map((r) => [r.lap, r.valid]), [[1, true], [2, false], [3, true]]);
  assert.equal(sum.theo, 27000 + 28000 + 28000);                   // its sectors do not count either

  // the flag the backend puts on a live lap says the same without the table
  const flagged = [live(1, 84000), live(2, 81000, undefined, { invalid: true })];
  assert.equal(readLaps(flagged, TRACK).best.n, 1);
  assert.equal(bestLapOf(flagged, TRACK).lap, 1);

});

test('while every finished lap is a deleted one, the fastest of them is the reference', () => {
  const laps = [live(1, 84000), live(2, 81000)];
  const sectors = [sectorRow(1, 84000, false), sectorRow(2, 81000, false)];
  assert.equal(readLaps(laps, TRACK, sectors).best, null);         // the lap list marks no best lap
  const sum = summariseLaps(laps, sectors, TRACK);
  assert.equal(sum.best.lap, 2);
  assert.equal(sum.best.valid, false);
  assert.equal(sum.last.lap, 2);
  assert.deepEqual(sum.rows.map((r) => [r.lap, r.valid]), [[1, false], [2, false]]);
  assert.equal(sum.theo, 27000 + 28000 + 26000);
  assert.equal(bestLapOf(laps, TRACK, sectors).lap, 2);
  // one deleted lap alone
  assert.equal(summariseLaps([laps[1]], sectors, TRACK).best.lap, 2);
  assert.equal(bestLapOf([laps[1]], TRACK, sectors).lap, 2);
  // an unfinished lap still never counts, deleted or not
  const part = live(3, 18000, trace(28, 1004, 46), { invalid: true });
  assert.equal(summariseLaps([part], [], TRACK), null);
  assert.equal(bestLapOf([part], TRACK), null);
  assert.equal(summariseLaps([...laps, part], sectors, TRACK).best.lap, 2);
  assert.equal(bestLapOf([...laps, part], TRACK, sectors).lap, 2);
});

test('once there is a valid lap, a faster deleted lap is not the best', () => {
  const laps = [live(1, 81000), live(2, 80500), live(3, 84000)];
  const sectors = [sectorRow(1, 81000, false), sectorRow(2, 80500, false), sectorRow(3, 84000)];
  assert.equal(readLaps(laps, TRACK, sectors).best.n, 3);
  const sum = summariseLaps(laps, sectors, TRACK);
  assert.equal(sum.best.lap, 3);
  assert.equal(sum.best.valid, true);
  assert.equal(sum.theo, 27000 + 28000 + 29000);                   // from the valid lap alone
  assert.equal(bestLapOf(laps, TRACK, sectors).lap, 3);
});

test('an empty list', () => {
  for (const laps of [[], null, undefined]) {
    assert.deepEqual(readLaps(laps, TRACK, []), { rows: [], done: [], best: null });
    assert.deepEqual(completeLaps(laps, TRACK), []);
    assert.equal(summariseLaps(laps, [], TRACK), null);
    assert.equal(bestLapOf(laps, TRACK), null);
  }
  assert.equal(isCompleteLap(null, TRACK), false);
  assert.equal(isCompleteLap({ lap: 1, time: '-', time_ms: 0, telemetry_points: trace(20, 5780, 260) }, TRACK), false);   // no official time
  assert.equal(summariseLaps([abandoned], [], TRACK), null);        // only the abandoned lap: nothing to summarise
});
