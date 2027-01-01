// The backend names the session, the weather and the tyres in English, as the game does. These are the Korean words
// for the screen. A word that is not listed stays as it is.
const KO = {
  Clear: '맑음', 'Light Cloud': '구름 조금', Overcast: '흐림', 'Light Rain': '약한 비', 'Heavy Rain': '강한 비', Storm: '폭풍우',
  Soft: '소프트', Medium: '미디엄', Hard: '하드', Inter: '인터미디어트', Wet: '웨트',
  Race: '레이스', 'Race 2': '레이스 2', 'Race 3': '레이스 3', 'Time Trial': '타임 트라이얼',
  'Practice 1': '프랙티스 1', 'Practice 2': '프랙티스 2', 'Practice 3': '프랙티스 3', 'Short Practice': '짧은 프랙티스',
  'Qualifying 1': '퀄리파잉 1', 'Qualifying 2': '퀄리파잉 2', 'Qualifying 3': '퀄리파잉 3',
  'Short Qualifying': '짧은 퀄리파잉', 'One-Shot Qualifying': '원샷 퀄리파잉',
  'Sprint Shootout 1': '스프린트 슛아웃 1', 'Sprint Shootout 2': '스프린트 슛아웃 2', 'Sprint Shootout 3': '스프린트 슛아웃 3',
  'Short Sprint Shootout': '짧은 스프린트 슛아웃', 'One-Shot Sprint Shootout': '원샷 스프린트 슛아웃',
  Unknown: '알 수 없음', Leader: '선두',
  corner: '코너', kink: '완만한 코너', hairpin: '헤어핀', chicane: '시케인',
};

export const word = (text, language) => (language === 'en' ? text : KO[text] || text);

// English counts: "1 car", "20 cars". Korean has no plural.
export const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

// A lap count that was worked out, rounded down: "약 3랩" / "about 3 laps". Less than a lap to go is not "0 laps".
export function aboutLaps(laps, language) {
  const en = language === 'en';
  if (laps > 0 && laps < 1) return en ? 'under 1 lap' : '1랩 미만';
  const n = Math.max(0, Math.floor(laps) || 0);
  return en ? `about ${plural(n, 'lap')}` : `약 ${n}랩`;
}

// "ANTONELLI (You)" -> "ANTONELLI (나)"
export const driverName = (name, language) => (language === 'en' || !name ? name : name.replace('(You)', '(나)'));

// "-0.045s (Faster)" -> "-0.045s"; "0.000s (Best)" -> "0.000s": the colour or the badge beside it says the rest
export const bareTime = (text) => String(text || '').split(' ')[0];

// The gap beside a car as the backend sends it: "Leader", "+12.345s", "+1:15.300", or nothing usable ("-", or
// "+0.000s" for a car the game has no gap for). -> ms, 0 when there is no gap
export function gapMs(gap) {
  const m = /^\+(?:(\d+):)?(\d+(?:\.\d+)?)s?$/.exec(String(gap == null ? '' : gap).trim());
  return m ? Math.round(((Number(m[1]) || 0) * 60 + Number(m[2])) * 1000) : 0;
}

// ... and as it is shown: "선두" / "+12.345s" / "+1:15.3" (a minute or more: to a tenth, so it fits its column) / "—"
export function gapText(gap, language) {
  if (gap === 'Leader') return word(gap, language);
  const ms = gapMs(gap);
  if (!(ms > 0)) return '—';
  if (ms < 60000) return `+${(ms / 1000).toFixed(3)}s`;
  const tenths = Math.round(ms / 100);
  return `+${Math.floor(tenths / 600)}:${((tenths % 600) / 10).toFixed(1).padStart(4, '0')}`;
}
