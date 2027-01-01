# 🏎️ F1 AI Race Engineer

> A personal race engineer for **EA SPORTS™ F1 25** (including the 2026 season pack). It reads the game's live telemetry, talks to you on the team radio like a real F1 engineer, draws broadcast-style TV graphics over the game, and breaks every lap down corner by corner.
>
> 🇰🇷 한국어 안내: [README_ko.md](README_ko.md)

## 🎬 Demo

**[▶ Play the demo](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/)** with the sound on: the engineer's radio is part of the video.

[![Demo: a race at Shanghai in F1 25 with the TV overlay, halo HUD and team radio](project/docs/images/demo_preview_shanghai.webp)](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/)

<sub>Lap 2–3 of a 20-lap race at Shanghai, driving the Red Bull from the TV-pod camera. Everything on screen except the car comes from this app, driven by the game's telemetry. Full clip with sound: **[▶ watch on the demo page](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/)** (57 s, with a player and jump-to-moment buttons) · [mp4 file](docs/media/f1_demo_shanghai_race.mp4).</sub>

**What you see and hear in the clip**

| Time | On screen | On the radio |
|---|---|---|
| 0:04 | Overtake into P11; the radio card opens on the right | *"Good move, that is the place. Position eleven. Keep it going."* |
| 0:24 | Fastest-lap banner for another driver | |
| 0:30 | Yellow flag in the tower | *"Yellow flag in sector three. No overtaking, be ready to lift."* |
| 0:38 | Cold tyres after the first laps | *"The tyres are cold. Push harder to bring the temperature up."* |
| all along | Halo HUD: speed (km/h, mph), gear, RPM, brake / throttle, battery, boost / overtake, active aero, the next turn | |

## ✨ What it does
* **🎧 A race engineer on the team radio** — 73 race situations, from the formation lap to the chequered flag: places won and lost, the gap ahead and behind and how it changes, where you are quicker than the car ahead, pit window and box calls with your rejoin position, safety car and flags, penalties, damage, fuel, battery, rain, laps to go. After a lap he tells you how far off your best it was and which turn cost the time and why. Ask him questions ("Can I catch the car ahead?") in Korean or English.
* **📺 Broadcast TV graphics over the game** — timing tower, lap cards, a car status card (tyre wear, fuel margin, damage), fastest-lap banner, flags and safety-car delta, a team radio card, and a halo HUD laid onto the car, drawn transparently on top of the game window.
* **📊 Live dashboard** — four tabs (Live · Lap analysis · Circuit map · Car): a lap summary with best lap, average pace, theoretical best, consistency and a lap-by-lap pace chart, lap and sector times, tyre wear and temperatures, setup, and a turn-by-turn table (entry / apex / exit speed, gear, pedals, braking point, G) against the car ahead and the leader. Practice setup analysis against the fastest car.
  * **Live delta** — how far the lap in progress is ahead of or behind your best lap right now, the lap time it is heading for, and whether the lap you just finished is a new best.
  * **Lap comparison** — two laps laid over each other on a distance axis (speed, running time difference, throttle, brake), with the three turns that cost the most time ranked, and why (apex and exit speed, braking point).
  * **Stint forecast** — tyre wear per lap, the wear expected at the flag, laps left to 70 %, the fuel margin, and one line saying whether you need to pit.
* **🗺 Corner maps for 24 tracks** and **⏪ replays** of your recorded sessions without the game.

## 🧭 How it works
```mermaid
flowchart LR
    G["F1 25<br/>UDP telemetry 60 Hz"] --> A["This app (Python)<br/>port 20777"]
    A --> D["Dashboard<br/>localhost:8080"]
    A --> E["Race engineer<br/>situations → radio call"]
    E --> D
    D --> V["Voice: chime + pre-recorded line<br/>through a radio filter"]
    A -- "forwards every packet" --> O["TV overlay<br/>(Node + Electron, port 20778)"]
    D -- "radio card" --> O
```
* The engineer's lines are **pre-recorded** (1,174 sentences, one per value: "Position eleven", "zero point three seconds" …), so nothing is synthesised while you race and the GPU stays with the game.
* The radio speaks only while the game is sending data, and the overlay hides 3 s after the game stops sending.

## 🚀 Quick start
Tested on Windows 11, Python 3.12, F1 25. The built UI is included, so you need Node.js only for the TV overlay.

```bash
pip install -r project/requirements.txt
python project/run_app.py
```

The browser opens at `http://localhost:8080` (add `--no-browser` to stop that). Only this PC can open it; add `--host 0.0.0.0` to let other devices on your network in.

1. **In the game** (Settings → Telemetry): UDP Telemetry **On** · Broadcast Mode Off · IP `127.0.0.1` · Port `20777` · Send Rate **60 Hz** · UDP Format **2026**.
2. **In the app**: keep **LIVE** selected and the **Engineer radio** switch on, then click **Start LIVE**.
3. Start a Practice, Qualifying or Race session. Keep the dashboard open: it plays the radio.

**Standalone .exe:** run `project/build.bat` (cx_Freeze). It builds `project/build/F1RaceEngineer/F1RaceEngineer.exe`, which runs without Python; close its console window to quit. The TV overlay still needs Node.js on PATH.

## 🎧 Engineer radio
The session type comes from the game. As on real team radio, urgent calls (safety car, box, flags, penalties) cut into the line on air; the others wait until the line ends, go out on a straight, and in order of importance. A call that waited too long is dropped rather than said late. Numbers are always the real ones from the game, and a value with no recorded sentence is left out rather than rounded.

**Situation calls** (73) react to what happens in the race:

| Topic | Example | When |
|---|---|---|
| Start | *"Good start. You made up two places on the opening lap. Position five. Keep it going."* | Formation lap; after lap one, places against the grid |
| Position | *"Good move, that is the place."* / *"He is through. Stay with him and get it back."* | A place won or lost that holds for 4 s; a place from a rival's stop or retirement gets its own call |
| Gaps and fights | *"Gap to car ahead is 1.3 seconds. You are quicker than him in sector two. That is your chance."* | Every lap within 1 s (attack / defend tips), otherwise every second lap: the gap, how much it changed since last lap, the rival's tyres, where you gain or lose on the car ahead. Overtake mode under 2026 rules, DRS before |
| Rivals | *"There is traffic ahead, a backmarker. He has blue flags and will let you by."* | A backmarker you are about to lap; a time penalty on the car ahead or behind |
| Pit | *"Box, box. Box this lap, the tyres are finished. You will rejoin in position eight. Keep it tidy."* | Tyre wear in every stint, the game's pit window, your rejoin position, a planned stop not made, the pit lane, the out lap by compound, the car behind pitting (undercut) |
| Safety car and flags | *"Safety car, safety car. Slow down and keep your delta positive. This is a cheap stop. Box this lap, box this lap."* | SC / VSC out and in (with the pit decision), yellow (which sector), blue and red flags |
| Track limits and penalties | *"Third warning for track limits. One more and it is a penalty."* | Each warning, 5 s / 10 s penalties, drive-through, stop-go, serving it at the stop |
| The car | *"We are short on fuel. Lift early before the big braking zones."* | A spin, contact and damage, fuel, battery, tyre temperatures |
| Weather | *"Rain is expected in about five minutes. Stay out for now, we will call the tyres."* | Rain on the forecast, rain starting, the call for intermediates or wets, rain stopping |
| Pace | *"Good lap. That was zero point three seconds quicker than your last lap."* | A quicker lap, best lap of the race, fastest lap, consistent laps |
| Laps and time left | *"Last lap. He is right behind you, no mistakes."* | Half distance, 10 / 5 / 2 laps, the last lap; minutes left in practice and qualifying |
| Finish | *"Chequered flag. Position three, that is a podium! Great drive, well done."* | The result for every position P1–P22, the slow-down lap, a retirement |
| Qualifying cut | *"You are in the drop zone. We need a better lap to get through."* | After every lap in Q1 / Q2 |

**Analysis calls** come after a lap:

| Call | When | P | Q | R |
|---|---|:-:|:-:|:-:|
| Lap debrief — *"That lap was zero point four seconds off your best. We lost the most time at turn seven on that lap. You were late on the brakes there."* | After a clean lap, against your best: how much, which sector and turn, and why (late / early braking, minimum speed, exit) | ✅ | ✅ | |
| Slower lap | A lap ≥ 0.45 s slower: the turn that cost the time. A box call only on worn tyres | | | ✅ |
| Setup advice | Tyre temperatures and wear, then the comparison with the fastest car ([setup guide](project/docs/SETUP_GUIDE.md)) | ✅ | | |
| Race brief, tyre wear and strategy | Before the start: track temperature and weather; then wear per lap and a strategy call when the tyres won't reach the pit window | | | ✅ |

* **Ask the engineer** from the dashboard's radio panel: how to win, catching the car ahead, where you lose time, tyres, when to pit, setup, gaps.
* The **QA test** tab on the start screen lists every situation with an example you can play.
* Every line and when it is used: [ENGINEER_VOICE_LINES.md](project/docs/ENGINEER_VOICE_LINES.md). How the radio is built and how to add lines, situations or another voice: [backend/radio/README.md](project/backend/radio/README.md) (both in Korean).

## 📺 TV overlay
Based on [f1-25-tv-overlay](https://github.com/thenotrealuser/f1-25-tv-overlay) (MIT), included in `project/overlay/`.

1. Install **Node.js 18+** and set the game to **borderless / windowed fullscreen**.
2. It is **on by default** and appears as soon as the game sends telemetry. Turn it on or off with the **TV overlay** switch on the start screen or **📺 TV** in the dashboard. The overlay window (Electron, ~370 MB) downloads once, when you click **Install**.
3. Hotkeys: **Ctrl+Alt+H** show / hide · **Ctrl+Alt+E** edit layout · **Ctrl+Alt+A** fit the halo to your car · **Ctrl+Alt+C** car status card · **Ctrl+Alt+R** compact tower. Settings: `http://127.0.0.1:8090/control`.

What it shows:
* **Timing tower** — in a race the gap column switches every 5 s between the interval to the car ahead and the gap to the leader; lapped cars show **+1 LAP**. When places change the rows slide past each other as on the broadcast, the car that gained flashing green and the one that lost flashing red. In practice and qualifying it shows best laps, live lap clocks and the qualifying cut. **Compact tower** (off by default) keeps only the leader and the two cars either side of you, so less of the track edge is covered.
* **Car status card** — in practice and races, under your lap card: wear of the four tyres (yellow from 40 %, red from 60 %), the fuel margin in laps in a race, and bodywork damage only when there is some. No need to open the in-game MFD.
* **Halo HUD** — speed in km/h and mph, gear, RPM, brake and throttle, battery, boost and overtake mode, active aero (DRS before 2026), the next turn. Made for the TV-pod camera; it fits itself to each team's car.
* **Smooth motion** — the game sends 60 updates a second but they arrive unevenly. The overlay draws up to 60 times a second, rewrites only the parts that changed, and interpolates speed, RPM, pedals, battery, gaps and the lap and session clocks between updates, predicting a short way ahead when an update is late, so nothing steps or freezes. Each update is pushed to the screen as it arrives and the smoothing delay adapts to the update rate, so what you see is on average about 0.03 s behind the game (at 60 Hz; about 0.06 s before).
* **Team radio card** — while the engineer talks: your surname, car number and a waveform in the team colour, the team logo, and the message, typed out during the radio chime so it is complete when the voice starts.
* **Steps aside** — while the game is paused, while your car is in the garage or the pit lane, when your race is over (finished, retired, disqualified, results screen), and 3 s after the game stops sending data (menus, game closed). It is back as soon as you drive again or a new session starts. While it is hidden its window leaves the screen too.
* Official logos and fonts are not included; drop your own into `project/overlay/local-assets/`.

The game sends UDP to one port only, so the app receives on 20777 and forwards every packet to the overlay on 20778 the moment it arrives. Replays feed the overlay too.

## ⏪ Replay
* After driving live, choose **Replay** on the start screen and pick **circuit → session → lap** and the playback speed.
* Recordings (`project/backend/data/circuit_<track>/lap*.jsonl`, about 45 MB per minute of driving) are not in the repository and are **deleted automatically** when the next session starts or the app closes. To keep them, turn on the **Keep recordings** switch on the start screen.

## ⚠️ Known limitations
* Naming the turn that cost the time needs a corner map: reverse layouts (Silverstone / Austria / Zandvoort) and Madrid use a map learned from your own steering. A few flat-out kinks are unmapped (Jeddah T22–26, Baku T15/T20, Las Vegas T11).
* Setup advice uses general F1-game rules of thumb. Check your lap time after a change.
* Fuel, battery, damage and weather calls go by the values the game sends.
* The radio names no other drivers ("the car ahead"); a name would need its own recorded line for every driver.
* New radio lines need the fine-tuned voice model and GPT-SoVITS, which are not in the repository. All voice files the app uses are included.

## 📸 Screenshots

**TV overlay and halo HUD**: timing tower, fastest-lap banner, sector card and the halo HUD, drawn transparently over the game.

![TV overlay and halo HUD](project/docs/images/05_tv_overlay_hud.webp)

| Start a session | Live |
| :---: | :---: |
| ![Session start screen](project/docs/images/ui_setup_en.png) | ![Live tab](project/docs/images/ui_live_en.png) |
| Pick LIVE (the game) or a replay, and switch the engineer radio, TV overlay and recordings on or off. | Delta to your best lap and the predicted lap time, speed and pedal traces, standings, team radio. |
| **Lap analysis** | **Lap comparison** |
| ![Lap summary and pace by lap](project/docs/images/ui_laps_en.png) | ![Lap comparison](project/docs/images/ui_compare_en.png) |
| Best, average, theoretical best and consistency, pace by lap, and the lap list. | Two laps overlaid: speed, time gained and lost, pedals, and the corners that cost the most time. |
| **Corners** | **Circuit map** |
| ![Corner table](project/docs/images/ui_corners_en.png) | ![Circuit map](project/docs/images/ui_track_en.png) |
| Entry / apex / exit speed, gear, pedals, braking point, peak G and time against a rival, corner by corner. | Turn numbers and the cars on the racing line; click a turn for its record. |

**Practice setup analysis**: your best lap against the fastest other car, with a keep / change verdict and the value to try.

![Practice Setup Analysis](project/docs/images/09_practice_setup_analysis.png)

## 🎙️ Engineer voice (GPT-SoVITS few-shot fine-tuning)
The voice is **[GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) v2ProPlus**, fine-tuned on **3 min 36 s** of the target voice. Every line is generated in advance; the app only picks and plays the right file.

```mermaid
flowchart LR
    T["Text"] --> G2P["G2P<br/>phonemes"]
    G2P --> GPT["GPT stage (s1)<br/>phonemes → semantic tokens"]
    R["Reference clip"] --> GPT
    GPT --> SV["SoVITS stage (s2)<br/>tokens → waveform"]
    R --> EMB["Speaker embedding"] --> SV
    SV --> W["Radio line (mp3)"]
```

* **Fine-tuning:** 44 sentences of 3–10 s (transcribed with Whisper) → SoVITS 12 epochs (timbre), GPT 10 epochs (delivery).
* **Quality check:** each line is generated several times, transcribed back with Whisper, and the take closest to the script is kept. Lines the voice could not say clearly were reworded (no number at the very end of a sentence, no "tenths a lap", no "wing").
* **Output:** 1,174 whole sentences, 56 minutes of speech, 43 MB. Average match with the script 0.93.
* Tried and dropped: Coqui XTTS-v2 (low similarity), Fish Audio S2 Pro (needs 16–24 GB VRAM).

## 💻 Development
```bash
cd project/backend && python main.py --no-browser   # API + WebSocket on :8080
cd project/frontend && npm install && npm run dev   # UI with hot reload on :5173
cd project/backend && python -m pytest tests         # radio, debrief and voice-coverage tests
```

Docs: [data & rendering guide](project/docs/DATA_AND_RENDERING_GUIDE.md) · [setup guide](project/docs/SETUP_GUIDE.md) · [engineer voice lines](project/docs/ENGINEER_VOICE_LINES.md) · [radio package](project/backend/radio/README.md) · [work log](project/README.md)
