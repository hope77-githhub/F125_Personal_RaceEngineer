// Where the corner numbers (T1…) and the sector marks (S1…) stand on the circuit map. A fixed offset puts some of them
// on the track or on the next corner, so every label tries the directions around its point and takes the one with the
// most room: away from the track line, from the other points and from the labels that already have their place.
// All in the map's own units (the drawing is 400 x 400, a label is about 16 wide and 8 high).

const AWAY = 15;       // from the point to the middle of its label, unless the point asks for more
const DIRECTIONS = Array.from({ length: 16 }, (_, i) => [Math.cos((i * Math.PI) / 8), Math.sin((i * Math.PI) / 8)]);

// a label is wider than it is high: something beside it has to be further away than something above it
const room = (x, y, p) => Math.hypot((x - p[0]) * 0.7, y - p[1]);

// line: [[x, y], …] of the track; points: [{ id, x, y, away }, …] -> { id: { x, y } }, the middle of each label
export function placeLabels(line, points) {
  const placed = [], spots = {};
  for (const p of points) {
    let best = null;
    for (const [dx, dy] of DIRECTIONS) {
      const x = p.x + dx * (p.away || AWAY), y = p.y + dy * (p.away || AWAY);
      let free = Infinity;
      for (const q of line) free = Math.min(free, room(x, y, q));
      for (const q of points) if (q !== p) free = Math.min(free, room(x, y, [q.x, q.y]));
      for (const q of placed) free = Math.min(free, room(x, y, q) - 6);
      const outwards = (dx * (p.x - 200) + dy * (p.y - 200)) / 400;   // the outside of the circuit wins a tie
      if (!best || free + outwards > best.score) best = { x, y, score: free + outwards };
    }
    placed.push([best.x, best.y]);
    spots[p.id] = { x: best.x, y: best.y };
  }
  return spots;
}

// The map is drawn again with every packet, and the labels only move when the circuit or its corners change.
let last = { key: null, spots: {} };
export function labelSpots(line, points) {
  const key = `${line.length}|${points.map((p) => `${p.id}:${Math.round(p.x)},${Math.round(p.y)}`).join(' ')}`;
  if (key !== last.key) last = { key, spots: placeLabels(line, points) };
  return last.spots;
}
