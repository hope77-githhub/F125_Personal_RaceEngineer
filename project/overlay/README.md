# TV Overlay

A broadcast-style HUD for **F1 25** drawn from the game's UDP telemetry. It runs in a transparent window on top of
the game (Electron) or as an OBS Browser Source. It never touches the game's files or memory.

Part of **F1 AI Race Engineer**. The overlay started from the open-source
[f1-25-tv-overlay](https://github.com/thenotrealuser/f1-25-tv-overlay) (MIT licence, see [`LICENSE`](LICENSE) and
[`UPSTREAM.md`](UPSTREAM.md)) and has been reworked for this app. It is an independent fan project, not an official
product of Formula 1, the FIA, EA or any team.

## Running it with F1 AI Race Engineer

There is one switch: **📺 TV** in the web app (the setup screen card or the dashboard header). It is **ON by default**
and remembered between runs.

| Step | What happens |
|---|---|
| App starts | The app listens for the game on UDP `20777`. Nothing is drawn yet. |
| First game packet | The overlay starts by itself: server on `http://127.0.0.1:8090/`, transparent window on top of the game. |
| While you drive | The app forwards every game packet to the overlay on UDP `20778`. Replays are forwarded too, so you can try it without the game. |
| Switch OFF / app closed | The overlay window and server close. |

The overlay window (Electron, about 370 MB) is downloaded **once**, only when you press **Install** on the TV card.
At start the app writes the official turn maps of 24 tracks into `curvas/`, so the TURN number is right from the first lap. Each turn also carries its direction, drawn as a left or right arrow above the number.

Run the game in **Windowed (Fullscreen)** / borderless mode so the window can sit on top of it (no window can draw
over exclusive fullscreen). While the switch is ON the window keeps itself above the game — after Alt+Tab, a minimise
or show-desktop it takes the top again within half a second, without ever taking the game's focus.

## What it shows

- **Timing tower** — positions, intervals, tyres, pit and retirements. When places change the two rows slide past
  each other and the position cell flashes green (place gained) or red (place lost). The header reads `SPRINT` in a sprint race and
  `FIA Formula 1 World Championship` otherwise; practice and qualifying show the session (`FP1`, `Q2`, …) and the time
  left, plus the elimination-zone line in Q1/Q2.
- **Lap cards**
  - *Qualifying (and time trial):* up to 3 cards at the **bottom centre** — your car first, then cars on a flying lap. Each
    shows the live lap time, the reference time and driver, a 5-second delta when a sector closes, and S1/S2/S3 bars
    (green = personal best, purple = session best, yellow = slower).
  - *Practice and race:* one card at the top right with **only your own times** — live lap time, sector delta against your own
    best lap, `BEST LAP`, and sector colours. S3 is worked out when you cross the line (last lap − S1 − S2) and the
    closed lap stays on screen for 5 s.
- **Halo HUD** (fitted to F1 25's TV Pod camera: the arc traces the car's halo, the dial hangs under its top bar,
  gears and RPM run down its right leg, names down its left leg) — speed in km/h and mph, gear, an RPM bar scaled to the car's max RPM,
  brake (left) and throttle (right) gauges around the dial, ERS, Boost / Overtake / Active Aero states
  (DRS in the 2025 format), the official turn number, and the names of your car and the car ahead.
  Pill states: grey = unavailable, pulsing green outline = ready, solid green = in use, yellow = active-aero zone ahead.
- **Race control** — yellow flag, Safety Car, VSC and red flag in the tower header; a VSC/SC delta panel only while the
  game sends a recent delta; an 8-second purple fastest-lap banner near the top of the screen.
- **Onboard card** — name, team and number of the viewed driver (off by default; the game does not report the camera).
- **Car status card** (practice and race, under your lap card) — wear of the four tyres (yellow from 40 %, red from
  60 %), in a race the fuel margin in laps (`+0.42 LAPS` green, `-0.30 LAPS` red), and a damage line that only appears
  when the front wing, rear wing, floor, diffuser or sidepods are damaged. It answers the questions that otherwise
  need the in-game MFD, without taking a hand off the wheel.
- **Compact tower** (off by default) — the tower shrinks to the leader plus the two cars ahead of and behind the
  viewed car, so it covers far less of the left edge of the track in a race.
- **Hidden while paused** — the whole HUD goes away while the game reports a pause, so it never covers the pause menu
  (can be switched off in `/control`).
- **Hidden when the race is over** — from the moment your own race ends (finish, retirement, disqualification) or the
  game ends the session, until the next session starts; a flashback to before the crash brings it back. Nothing of
  the last session is drawn in a new one: the HUD waits for the session, the cars and the drivers' names.

## Control panel and hotkeys

Open `http://127.0.0.1:8090/control` (standalone: port `8080`). Every HUD can be switched on/off, moved and resized
(0.3× to 3×); the halo also has a position and size per team. **Automatic** mode follows the session type;
**Qualifying** and **Race** force a layout.

| Global hotkey (overlay window open) | Action |
|---|---|
| `Ctrl+Alt+H`, `Ctrl+Shift+H` or `Ctrl+Alt+F10` | Whole HUD |
| `Ctrl+Alt+T` | Timing tower |
| `Ctrl+Alt+K` | Lap cards (qualifying) |
| `Ctrl+Alt+L` | My lap card (practice / race) |
| `Ctrl+Alt+G` | Halo |
| `Ctrl+Alt+O` | Onboard card |
| `Ctrl+Alt+C` | Car status card |
| `Ctrl+Alt+R` | Compact tower |
| `Ctrl+Alt+F` | Tower alerts and VSC/SC delta |
| `Ctrl+Alt+V` | Fastest-lap banner |
| `Ctrl+Alt+M` | Cycle Automatic → Qualifying → Race |
| `Ctrl+Alt+E` or `Ctrl+Shift+E` | Edit mode |
| `Ctrl+Alt+A` or `Ctrl+Alt+F9` | Halo auto-fit (see below) |

Each action has a second hotkey in case another program has taken one; a short notice at the bottom of the screen
says whether they all registered. With the overlay page focused in a browser, the keys `H T K L G O C R F V M` do the same.

**Edit mode:** pause the game from its own menu, press `Ctrl+Alt+E`, drag a HUD to move it, use the yellow corner or
the mouse wheel to resize it, double-click to reset, and leave with `Esc`. Data stays frozen while you edit. Positions
and sizes are saved in `hud-offsets.json`, `hud-scales.json` and `halo-layouts.json`, and the car status / compact
tower / hide-on-pause switches in `hud-prefs.json` (personal, never committed).

**Halo auto-fit:** the overlay can find your car's halo on screen by itself. The first time you drive a team that
has no halo profile yet (halo HUD on, 80+ km/h), the window hides its HUD for a quarter of a second, captures the
screen, finds the halo's top bar (`halo-fit.js`) and saves the HUD's position and size for that team. Press
`Ctrl+Alt+A` (or the **Auto-fit to my car** button in `/control`) to do it again, e.g. after changing the camera.
A profile remembers the screen it was made on: on a monitor of another shape (16:9 to ultrawide, 16:10 ...) the
team is fitted again by itself. A profile that does not say which screen it was made on (saved by an older version,
or adjusted with the sliders in `/control`) is taken to belong to the screen the overlay is on when it next sees it,
once per team each time the overlay runs. It needs a clear view of the halo: with a menu or another window over it
nothing is changed and a notice says so. The result is a normal per-team profile, so edit mode and `/control` can still fine-tune it.

Page options: `?gap=leader` shows the gap to the leader instead of the car ahead, `?rows=10` limits the tower to ten
rows, `?theme=original` turns the broadcast theme off.

## Running it on its own

Don't run these while F1 AI Race Engineer is running — both want UDP port `20777`.

| Launcher | What it does |
|---|---|
| `start-overlay.bat` | Installs Electron on the first run, starts the server and the transparent window |
| `start-server.bat` | Server only: open `http://127.0.0.1:8080/` in a browser or add it to OBS as a Browser Source (transparent, same size as your scene) |
| `start-demo.bat` | Simulated race, no game needed (`node server.js --demo --quali` for qualifying) |

Game settings (Settings → Telemetry): UDP telemetry **On**, broadcast mode **Off**, IP `127.0.0.1`, port `20777`,
20–60 Hz, format **2026** for the 2026 Season Pack.

## Where the data comes from

```text
F1 25 ──UDP──> server.js ──HTTP/SSE──> overlay.html  (Electron window / browser / OBS)
                               └─────> control.html
```

| Packet | Used for |
|---|---|
| Session (1) | session type, total laps, time left, SC/VSC state, marshal-zone yellow flags, game paused |
| Lap data (2) | positions, lap and sector times, pit state, VSC/SC delta, lap distance (turn number) |
| Event (3) | `FTLP` fastest lap, `RDFL` red flag, `SCAR` safety car |
| Participants (4) | names, teams, numbers |
| Car telemetry (6) | speed, gear, RPM, brake, throttle, steering |
| Car status (7) | tyres, ERS store and mode (Boost), flag shown to the player, max RPM, fuel margin in laps |
| Car damage (10) | tyre wear and bodywork damage of your car (car status card) |
| Session history (11) | best laps and best sectors |
| Car telemetry 2 (16) | 2026 active aero and overtake state and activation distances |

Spec: [EA 2026 Season Pack UDP structures](https://forums.ea.com/t5/s/tghpe58374/attachments/tghpe58374/f1-games-game-info-hub-en/61/8/2026%20Season%20Pack%20Telemetry%20Output%20Structures%20(1).txt).
Delta sign: [FIA explanation](https://www.fia.com/news/fia-insights-developing-new-delta-for-double-yellow-flag-zones).

The game sends no "delta required now" flag. The delta panel therefore needs a recent non-zero value; a delta that
stays at exactly zero for over a second can hide it even if it is still required.

## Diagnostics and checks

| Command | Purpose |
|---|---|
| `diagnose.bat` | Records one packet per type to `dump/id*-size*.bin` and samples your car every 500 ms to `dump/player-samples.jsonl`. `dump/` is local and git-ignored — it can contain your session data, so review it before sharing. |
| `node check-dump.js` | Checks parsing of the packets recorded in `dump/` |
| `node check-turns.js` | Tests turn learning on a synthetic track |
| `node check-halo-fit.js` | Tests the halo auto-fit on synthetic TV Pod frames (positions, sizes, 16:9 to 32:9, 16:10, 4:3, 5:4, display scaling, covered halo) |
| `node check-hide.js` | Checks when the HUD leaves the screen and comes back: no data, pause, garage and pit lane, end of the race, new session |
| `node check-window.js` | Checks the window without opening it: start-up and hotkeys, leaving the screen when there is nothing to draw, following the display, and when a halo profile is fitted again (another screen shape, a profile without a screen) |
| `node check-server.js` | Checks the server without the game or an open port: tower codes from names in any script, the length of a radio line, who may change the overlay (this PC's own pages and programs only), bad requests, layout files that cannot be written |
| `node server.js` + `node replay-dump.js` | Replays the recorded packets to a local server (a frozen sample, not a moving lap) |

## Performance

The page draws at most about 60 times a second (also on 120/144 Hz monitors) and only touches the parts of the HUD
whose value changed: a frame of the race layout changes about 8 DOM nodes instead of rewriting about 290, and the
script time per frame went from roughly 0.9 ms to 0.2 ms (measured on the demo race in Chromium). While the HUD is
hidden (pause, pits, race over, switched off) nothing is drawn, and after about a second the window itself leaves the
screen, so nothing is composited over the game's menus or the desktop.

Delay behind the game: the server pushes a frame to the page as soon as a car-telemetry packet arrives (instead of
on a fixed 20 ms timer), and the page's smoothing delay follows the time between packets (about 25 ms at 60 Hz,
about 58 ms at 20 Hz) instead of a fixed 50 ms. Measured end to end with a 60 Hz feed through the app's UDP forward
(packet sent → value on the page, Chromium): 62 ms before, 23 ms now on average, 28 ms with the dashboard open and
recording. This was measured with recorded packets, not inside the game.

## Known limits

- The pause flag comes from the session packet; if a game mode does not send it, the HUD still hides after 3 s
  without packets, as before.
- The telemetry does not say which camera is active: switch the onboard card and the halo by hand.
- The halo position differs between teams, cars, cameras and resolutions: calibrate it per team in `/control` or edit mode.
- Brake and throttle follow the values the game sends; a device that only sends 0 % / 100 % gives binary bars.
- The 2026 battery scale is experimental. The 2025 format keeps the older parser and has not been checked with a real capture.
- SC/VSC, red-flag and fastest-lap transitions and S3 over a full race still need real captures to confirm.
- On tracks without an official turn map the overlay learns the corners on the first clean lap; learned numbers can
  differ from the official ones (edit or delete `curvas/<trackId>.json` to relearn).

## If something does not appear

| Symptom | Check |
|---|---|
| Nothing on screen | TV switch ON, a session started, UDP telemetry on with the right IP/port/format, whole HUD on (`Ctrl+Alt+H`) |
| Shows in a browser but not over the game | Game in Windowed (Fullscreen); the overlay window is installed and running |
| Halo misaligned | `/control` → pick the team and adjust, or edit mode |
| My lap card missing | It shows in practice and races (not qualifying); check `Ctrl+Alt+L` and the button in `/control` |
| Car status card missing | It shows in practice and races; check `Ctrl+Alt+C`. Fuel appears only in a race, damage only when there is some |
| Tower shows only a few cars | Compact tower is on: `Ctrl+Alt+R` or the switch in `/control` |
| A hotkey does nothing | Another program took it: use the second hotkey or the button in `/control` |

## Licence and artwork

The original overlay code is MIT-licensed; its licence text must stay in [`LICENSE`](LICENSE). Formula 1, FIA, EA and
team names, marks, logos and fonts belong to their owners. Official artwork is never committed: put your own files in
[`local-assets/`](local-assets/README.md) (git-ignored) for personal use.
