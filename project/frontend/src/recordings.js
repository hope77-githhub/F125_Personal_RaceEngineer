// Figures of the recordings row on the start screen (RecordingsPanel.jsx), kept apart from the page for the tests.

// 409.2 -> "409 MB", 2113 -> "2.1 GB", 0.04 -> "0 MB"
export function sizeText(mb) {
  const n = Number(mb) || 0;
  if (Math.round(n) >= 1000) return `${(n / 1024).toFixed(1)} GB`;
  return `${Math.round(n)} MB`;
}

// How much the oldest recordings lose when the limit becomes limitGb: 0 when everything fits.
export function overLimitMb(totalMb, limitGb) {
  return Math.max(0, (Number(totalMb) || 0) - (Number(limitGb) || 0) * 1024);
}

// The day a session was recorded, "12/8": from the recorder's clock (seconds), '' when it has none.
export function dayText(seconds) {
  if (!seconds || seconds < 1e9) return '';
  const day = new Date(seconds * 1000);
  return `${day.getMonth() + 1}/${day.getDate()}`;
}

// Can this row be opened as a replay? Only what the replay picker lists (a session too short is not in it).
export function replayOf(row, circuits) {
  const circuit = (circuits || []).find((c) => c.id === row.circuit);
  return !!circuit && (circuit.sessions || []).some((x) => x.uid === row.uid);
}
