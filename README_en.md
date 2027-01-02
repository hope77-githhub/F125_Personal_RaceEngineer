# 🏎️ F1 AI Race Engineer

[한국어](README.md) | **English**

<img src="project/docs/images/app_icon.svg" width="96" alt="App icon: an engineer with cap and headset">

A personal race engineer for **EA SPORTS™ F1 25**.

* 🎧 It talks to you on the team radio while you drive.
* 📺 It draws a TV-style timing tower and speedometer over the game.
* 📊 After each lap it tells you which corner cost you time.

[![Demo: a race at Shanghai in F1 25 with the TV graphics and team radio](project/docs/images/demo_preview_shanghai.webp)](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=en)

**[▶ Watch the demo](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=en)** (57 seconds, turn the sound on)

## Get started

You don't need to know any programming, and there is nothing else to install. Follow the five steps below.

**You need:** a Windows PC with F1 25 and 1 GB of free space. Use it on the same PC as the game.

### Step 1. Download

1. Open the [download page](https://github.com/hope77-githhub/F125_Personal_RaceEngineer/releases).
2. Under **Assets** of the top version, click `F1RaceEngineer.zip`.
3. Right-click the downloaded file and choose **Extract All**. Put it somewhere easy to find, such as the desktop or Documents.

> The app does not start from inside the zip. Extract it first.

### Step 2. Start the app

1. Open the extracted `F1RaceEngineer` folder and double-click the **F1RaceEngineer** file with the engineer icon.
2. If a blue window says **Windows protected your PC**, click **More info** → **Run anyway**.
3. If a **firewall** window appears, click **Allow**.

When this screen opens, it worked.

![The screen that waits for the game](project/docs/images/ui_waiting_en.png)

### Step 3. Set up the game (once)

In F1 25 go to **Settings → Telemetry** and set it exactly like this table.

| Game menu | Value |
|---|---|
| UDP Telemetry | **On** |
| UDP Broadcast Mode | **Off** |
| UDP IP Address | **127.0.0.1** |
| UDP Port | **20777** |
| UDP Send Rate | **60 Hz** |
| UDP Format | **2026** |

Then set the game's display mode to **borderless (windowed fullscreen)**. In full screen the TV graphics are hidden behind the game.

### Step 4. Drive

Enter any practice, qualifying or race session and drive. Three things start on their own.

* The **analysis screen** switches to your live data.
* The **TV graphics** appear over the game.
* The **engineer radio** starts talking.

![The analysis screen while driving](project/docs/images/ui_live_en.png)

> The radio sound comes from the analysis screen. Keep that window open while you drive.

### Step 5. Close it

Close the analysis screen window and everything stops. Next time, just double-click the **F1RaceEngineer** file again.

## If something does not work

| Problem | Try this |
|---|---|
| Nothing opens after the double-click | Wait about 10 seconds and double-click again. If it still does not open, type `localhost:8080` into your browser's address bar. |
| It stays on "Waiting for the game" | Check the table in step 3 again, and drive in a session, not in the menu. Close other telemetry apps such as SimHub. |
| No radio sound | Click once on the analysis screen and check that the button at the top right says **Radio ON**. |
| No TV graphics | Check that the game runs **borderless** and the button at the top right says **TV ON**. They hide on purpose while the game is paused or you are in the pits. |
| The speedometer does not sit on the car | With the car in view, press **Ctrl+Alt+A**. |
| It says "The app is not running" | Double-click the **F1RaceEngineer** file again. |

## Report a bug

1. Find **bug-log.txt** in the app folder, right beside the `F1RaceEngineer` file.
2. On the [Issues page](https://github.com/hope77-githhub/F125_Personal_RaceEngineer/issues) click **New issue**, write in a line or two what happened, and drag that file in.

Anyone can see what you post on the Issues page.

## More

[All features, hotkeys, replay and developer notes](project/docs/FEATURES.md)
