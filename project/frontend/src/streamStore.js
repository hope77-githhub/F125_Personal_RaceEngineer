// The backend does not send the whole session on every tick (it would be megabytes): it sends one small row per
// car, and the heavy detail of the cars on screen only when a part of it changed (backend/state_mgmt/stream.py).
// This store adds those messages up again into the payload shape the dashboard renders from. Parts that did not
// change keep the same object, so React can skip what depends on them.

const STATIC_KEYS = ['reference_track', 'circuit_corners', 'sector_comparisons', 'setup_analysis', 'voice_clips'];
const NO_DETAIL = Object.freeze({
  strategy: '',
  car_setup: Object.freeze({}),
  lap_history: Object.freeze([]),
  current_telemetry: Object.freeze([]),
  live_corners: Object.freeze([]),
  sector_history: Object.freeze([]),
  best_info: Object.freeze({}),
});

export function createStreamStore() {
  let statics = {};
  let cars = {};        // car id -> its detail, as last put together
  let laps = {};        // car id -> Map(lap number -> lap entry)

  const applyDetail = (id, delta) => {
    const car = { ...(cars[id] || NO_DETAIL) };
    for (const [key, value] of Object.entries(delta)) {
      if (key === 'lap_history') {
        const known = new Map(laps[id] || []);
        for (const lap of value.laps) known.set(String(lap.lap), lap);
        car.lap_history = value.order.map((n) => known.get(String(n))).filter(Boolean);
        laps[id] = new Map(car.lap_history.map((lap) => [String(lap.lap), lap]));
      } else if (key === 'current_telemetry') {
        car.current_telemetry = (car.current_telemetry || []).slice(0, value.from).concat(value.points);
      } else {
        car[key] = value;
      }
    }
    cars[id] = car;
  };

  return {
    // one message in, the full payload out
    apply(msg) {
      for (const key of STATIC_KEYS) if (key in msg) statics = { ...statics, [key]: msg[key] };
      if (msg.watch) {
        for (const id of Object.keys(cars)) {
          if (!msg.watch.includes(id)) {
            delete cars[id];
            delete laps[id];
          }
        }
      }
      if (msg.detail) for (const [id, delta] of Object.entries(msg.detail)) applyDetail(id, delta);
      const players = (msg.players || []).map((row) => ({ ...(cars[row.id] || NO_DETAIL), ...row }));
      const { watch, detail, ...rest } = msg;
      return { ...statics, ...rest, players };
    },
  };
}
