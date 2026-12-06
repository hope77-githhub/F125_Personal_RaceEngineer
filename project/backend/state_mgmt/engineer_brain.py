"""
Race-engineer "brain": setup advice, lap debriefs, race radio and answers to driver questions.

* The sentences live in backend/radio/lines (one module per topic). This module decides which of them answer a
  question, debrief a lap, brief the race or report the tyres. SETUP_RULES implement docs/SETUP_GUIDE.md (keep
  both in sync).
* Every spoken line is a pre-baked file; VOICE_LINES() lists them all so the voice baker can generate exactly
  what the engineer can say. Numbers are baked per value (gap 0.2-9.9 s, tenths 1-30, laps 1-30 ...) so answers
  are spoken as whole natural sentences.
* Answers return a list of line keys (played back to back) plus English / Korean display text.
"""
import math
import os
import sys

try:
    from radio import lines as radio_lines, voices as radio_voices
except ImportError:      # loaded by file path (the voice baker): backend/ is not on sys.path yet
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from radio import lines as radio_lines, voices as radio_voices
from radio.lines import debrief as _debrief, qa as _qa, race as _race, setup as _setup
from radio.words import (ONES as _ONES, ORDINALS as _ORDINALS, clamp as _clamp,  # noqa: F401 (used by callers)
                         decimal_words as _decimal_words, int_words, secs_words as _secs_words, tenths_words,
                         value_key)

# ----------------------------------------------------------------------------- spoken lines (radio/lines)
SETUP_TEXT = _setup.LINES
QA_TEXT = _qa.FIXED
NUMBERED_TEXT = _qa.NUMBERED
RACE_TEXT = _race.LINES
DEBRIEF_TEXT = _debrief.LINES
TRACK_TEMPS, WEAR_RATES = _race.TRACK_TEMPS, _race.WEAR_RATES
TURN_MAX, STINT_LAPS, OFF_BEST_TENTHS = _debrief.TURN_MAX, _debrief.STINT_LAPS, _debrief.OFF_BEST_TENTHS


def _rate_key(rate):
    """Wear rate -> a baked race_tyre_rate_* value: tenths up to 6 %/lap, whole numbers 7 .. 10 above."""
    r = round(rate, 1)
    return value_key(_clamp(r, WEAR_RATES[0], 6.0) if r <= 6.0 else float(_clamp(int(round(r)), 7, 10)))


def _tenths_key(seconds):
    """Seconds -> a baked OFF_BEST_TENTHS value (tenths up to 3 s, whole seconds 4 .. 8 above)."""
    t = int(round(seconds * 10))
    return _clamp(t, 1, 30) if t <= 30 else _clamp(int(round(seconds)) * 10, 40, 80)


def VOICE_LINES():
    """{relative mp3 path under backend/data/voice: english text}: everything the engineer can say, except the
    clips of manifest.json and the first gap / pace-drop phrases, which the voice baker lists itself."""
    return radio_lines.voice_files()


def line_url(key):
    """Where a line's file is served from (/voice/<folder>/<key>.mp3)."""
    return radio_voices.line_url(key)


def line_text(key):
    """(english, korean) of a line, or None."""
    return radio_lines.text(key)


# ----------------------------------------------------------------------------- setup rules
def _avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _laps_with_tyres(laps):
    """Clean live laps (no safety car / pit) that carry tyre temperatures and wear."""
    return [h for h in laps if h.get("tyre_surface_avg") and h.get("tyres_wear")
            and not (h.get("flags") or {}).get("sc") and not (h.get("flags") or {}).get("pit")]


def tyre_state(laps):
    """Averages over the last 2 clean laps. Tyre order: RL, RR, FL, FR."""
    good = _laps_with_tyres(laps)
    if len(good) < 2:
        return None
    last2 = good[-2:]
    surf = [_avg([h["tyre_surface_avg"][i] for h in last2]) for i in range(4)]
    front_t, rear_t = _avg(surf[2:]), _avg(surf[:2])
    w_prev, w_last = good[-2]["tyres_wear"], good[-1]["tyres_wear"]
    rate = [max(0.0, w_last[i] - w_prev[i]) for i in range(4)]
    return {
        "surf": surf, "all_t": _avg(surf), "front_t": front_t, "rear_t": rear_t,
        "front_rate": _avg(rate[2:]), "rear_rate": _avg(rate[:2]),
        "max_wear": max(w_last), "worst_rate": max(rate), "laps": len(good),
    }


def _fmt_change(setup, field, delta, label, unit=""):
    cur = (setup or {}).get(field)
    if cur is None:
        return f"{label} {delta:+g}{unit}"
    new = round(cur + delta, 2)
    return f"{label} {cur:g}{unit} → {new:g}{unit}"


SETUP_RULES = [
    # (rule id, condition(st), [(setup field, delta, label, unit), ...])  — see docs/SETUP_GUIDE.md §3
    ("tyres_hot", lambda st: st["all_t"] > 105,
     [("m_frontLeftTyrePressure", -0.4, "FL psi", ""), ("m_frontRightTyrePressure", -0.4, "FR psi", ""),
      ("m_rearLeftTyrePressure", -0.4, "RL psi", ""), ("m_rearRightTyrePressure", -0.4, "RR psi", "")]),
    ("tyres_cold", lambda st: st["all_t"] < 85 and st["laps"] >= 2,
     [("m_frontLeftTyrePressure", 0.4, "FL psi", ""), ("m_frontRightTyrePressure", 0.4, "FR psi", ""),
      ("m_rearLeftTyrePressure", 0.4, "RL psi", ""), ("m_rearRightTyrePressure", 0.4, "RR psi", "")]),
    ("fronts_hot", lambda st: st["front_t"] - st["rear_t"] >= 8 and st["front_t"] > 100,
     [("m_frontLeftTyrePressure", -0.4, "FL psi", ""), ("m_frontRightTyrePressure", -0.4, "FR psi", ""),
      ("m_frontAntiRollBar", -2, "Front ARB", "")]),
    ("rears_hot", lambda st: st["rear_t"] - st["front_t"] >= 8 and st["rear_t"] > 100,
     [("m_rearLeftTyrePressure", -0.4, "RL psi", ""), ("m_rearRightTyrePressure", -0.4, "RR psi", ""),
      ("m_onThrottle", -5, "On-throttle diff", "%")]),
    ("front_limited", lambda st: st["front_rate"] >= 1.0 and st["front_rate"] >= 1.3 * max(st["rear_rate"], 0.01),
     [("m_frontWing", 2, "Front wing", ""), ("m_frontAntiRollBar", -2, "Front ARB", "")]),
    ("rear_limited", lambda st: st["rear_rate"] >= 1.0 and st["rear_rate"] >= 1.3 * max(st["front_rate"], 0.01),
     [("m_onThrottle", -5, "On-throttle diff", "%"), ("m_rearWing", 1, "Rear wing", "")]),
]


def setup_recommendation(laps, setup):
    """First matching rule -> {rule, key, text, text_ko, changes:[...]}; None if not enough data;
    rule 'balance_ok' when nothing needs changing."""
    st = tyre_state(laps)
    if st is None:
        return None
    basis = (f"Surface avg F {st['front_t']:.0f}°C / R {st['rear_t']:.0f}°C, "
             f"wear F {st['front_rate']:.1f}%/lap / R {st['rear_rate']:.1f}%/lap")
    for rule_id, cond, changes in SETUP_RULES:
        try:
            hit = cond(st)
        except Exception:
            hit = False
        if hit:
            key = f"setup_{rule_id}"
            en, ko = SETUP_TEXT[key]
            return {"rule": rule_id, "key": key, "text": en, "text_ko": ko, "state": st,
                    "changes": [_fmt_change(setup, f, d, lbl, u) for f, d, lbl, u in changes] + [basis]}
    en, ko = SETUP_TEXT["setup_balance_ok"]
    return {"rule": "balance_ok", "key": "setup_balance_ok", "text": en, "text_ko": ko, "state": st, "changes": [basis]}


# ----------------------------------------------------------------------------- questions
INTENTS = [
    # (intent, keywords) — checked in order, first hit wins. Korean + English.
    ("setup", ["셋업", "세팅", "setup", "set-up", "set up", "밸런스", "balance"]),
    ("pit", ["피트", "박스", "pit", "box", "언제 들어", "stop"]),
    ("tyres", ["타이어", "tyre", "tire", "마모", "wear", "온도", "temperature"]),
    ("win", ["1등", "일등", "우승", "이기", "win", "p1", "first place", "victory", "lead the race"]),
    ("catch", ["앞차", "추월", "잡", "catch", "overtake", "car ahead", "pass him", "pass the"]),
    ("time_loss", ["어디서", "느려", "손해", "잃", "시간", "losing time", "where am i", "slow", "faster", "improve"]),
    ("gap", ["갭", "간격", "차이", "gap", "interval"]),
]

PRESET_QUESTIONS = [
    {"intent": "win", "ko": "1등 하려면 어떻게 해야 해?", "en": "How can I win?"},
    {"intent": "catch", "ko": "앞차 잡을 수 있어?", "en": "Can I catch the car ahead?"},
    {"intent": "time_loss", "ko": "어디서 시간을 잃고 있어?", "en": "Where am I losing time?"},
    {"intent": "tyres", "ko": "타이어 상태 어때?", "en": "How are my tyres?"},
    {"intent": "pit", "ko": "언제 피트인 해야 해?", "en": "When should I pit?"},
    {"intent": "setup", "ko": "셋업 어떻게 바꿔야 해?", "en": "Any setup changes?"},
    {"intent": "gap", "ko": "갭 알려줘", "en": "What's the gap?"},
]


def detect_intent(text):
    t = (text or "").strip().lower()
    if not t:
        return None
    for intent, words in INTENTS:
        if any(w in t for w in words):
            return intent
    return None


def _answer(keys, intent, extra_en="", extra_ko="", details=None):
    texts = [line_text(k) or ("", "") for k in keys]
    en = " ".join(t[0] for t in texts if t[0]) + (f" {extra_en}" if extra_en else "")
    ko = " ".join(t[1] for t in texts if t[1]) + (f" {extra_ko}" if extra_ko else "")
    return {"intent": intent, "keys": keys, "text": en.strip(), "text_ko": ko.strip(), "details": details or []}


def answer(intent, snap):
    """snap: snapshot dict built by StateManager.build_qa_snapshot()."""
    group = snap.get("group")
    laps = snap.get("laps", [])

    if intent is None:
        return _answer(["qa_say_again"], "unknown")

    if intent == "setup":
        rec = setup_recommendation(laps, snap.get("setup"))
        if rec is None:
            return _answer(["qa_no_data"], intent)
        return _answer([rec["key"]], intent, details=rec["changes"])

    if intent == "tyres":
        st = tyre_state(laps)
        wear = snap.get("max_wear")
        if wear is None:
            return _answer(["qa_no_data"], intent)
        keys = [f"qa_tyre_wear_{_clamp(int(round(wear / 5.0)) * 5, 5, 95)}"]
        if st:
            if st["all_t"] < 85:
                keys.append("qa_temps_cold")
            elif st["front_t"] - st["rear_t"] >= 8 and st["front_t"] > 100:
                keys.append("qa_temps_fronts_hot")
            elif st["rear_t"] - st["front_t"] >= 8 and st["rear_t"] > 100:
                keys.append("qa_temps_rears_hot")
            else:
                keys.append("qa_temps_ok")
        return _answer(keys, intent, details=[f"Worst tyre wear {wear:.1f}%"])

    if intent in ("win", "catch", "pit", "gap") and group != "race":
        return _answer(["qa_not_race"], intent)

    if intent == "pit":
        wear, rate, rem = snap.get("max_wear"), snap.get("worst_wear_rate"), snap.get("laps_remaining")
        if wear is None:
            return _answer(["qa_no_data"], intent)
        if wear >= 45:
            return _answer(["qa_box_now"], intent)
        if not rate or rate <= 0.05:
            return _answer(["qa_no_data"], intent)
        laps_to_limit = math.floor((45 - wear) / rate)
        if rem is not None and laps_to_limit >= rem:
            return _answer(["qa_tyres_to_end"], intent, details=[f"{laps_to_limit} laps to 45% wear, {rem} laps left"])
        return _answer([f"qa_box_in_{_clamp(max(1, laps_to_limit), 1, 30)}"], intent,
                       details=[f"Wear {wear:.1f}% (+{rate:.1f}%/lap) → 45% in {laps_to_limit} laps"])

    if intent == "gap":
        keys = []
        if snap.get("position") == 1:
            keys.append("qa_no_car_ahead")
        elif snap.get("gap_ahead_s"):
            keys.append(_gap_ahead_key(snap["gap_ahead_s"], snap))
        if snap.get("position", 1) > 1 and snap.get("gap_leader_s"):
            keys.append(_leader_key(snap["gap_leader_s"]))
        return _answer(keys or ["qa_no_data"], intent)

    if intent == "catch":
        if snap.get("position") == 1:
            return _answer(["qa_no_car_ahead"], intent)
        return _catch_answer(snap, intent)

    if intent == "win":
        if snap.get("position") == 1:
            return _answer(["qa_leading"], intent)
        gap_l, rem = snap.get("gap_leader_s"), snap.get("laps_remaining")
        if not gap_l or not rem:
            return _answer(["qa_no_data"], intent)
        need = gap_l / max(rem, 1)
        keys = [_leader_key(gap_l)]
        if need > 3.0:
            keys.append("qa_win_unrealistic")
            return _answer(keys, intent, details=[f"Need {need:.2f}s/lap over {rem} laps"])
        keys.append(f"qa_need_tenths_{_clamp(int(math.ceil(need * 10)), 1, 30)}")
        catch = _catch_answer(snap, intent)
        keys += [k for k in catch["keys"] if k.startswith(("qa_sector_lose", "qa_tip"))][:1]
        return _answer(keys, intent, details=[f"Gap {gap_l:.1f}s, {rem} laps left → {need:.2f}s/lap"])

    if intent == "time_loss":
        return _time_loss_answer(snap, intent)

    return _answer(["qa_say_again"], "unknown")


def _gap_ahead_key(gap, snap):
    """The gap sentence: within a second it also says what is available (overtake mode, or DRS before 2026)."""
    g = _clamp(gap, 0.2, 9.9)
    return f"gap_ahead_drs_{value_key(g)}" if snap.get("drs") and round(g, 1) < 1.0 else f"gap_ahead_{value_key(g)}"


def _leader_key(g):
    g = _clamp(g, 0.2, 40.0)
    return f"gap_leader_{value_key(g if g < 10 else round(g))}"


def _catch_answer(snap, intent):
    gap = snap.get("gap_ahead_s")
    if not gap:
        return _answer(["qa_no_data"], intent)
    keys = [_gap_ahead_key(gap, snap)]
    details = []
    closing = snap.get("closing_s_per_lap")  # + = we are closing
    rem = snap.get("laps_remaining")
    if closing is not None:
        tenths = _clamp(int(round(abs(closing) * 10)), 1, 20)
        if closing >= 0.05:
            keys.append(f"qa_closing_{tenths}")
            laps_needed = math.ceil(max(gap - 0.5, 0.1) / closing)  # within overtake range
            if rem is not None and laps_needed > rem:
                keys.append("qa_catch_never")
            else:
                keys.append(f"qa_catch_laps_{_clamp(laps_needed, 1, 30)}")
            details.append(f"Closing {closing:.2f}s/lap → overtake range in {laps_needed} laps")
        elif closing <= -0.05:
            keys.append(f"qa_pulling_{tenths}")
            keys.append("qa_catch_never")
    sectors = snap.get("sector_delta_vs_ahead")  # [s1, s2, s3] ms, + = we are slower
    if sectors:
        worst = max(range(3), key=lambda i: sectors[i])
        if sectors[worst] > 50:
            keys.append(f"qa_sector_lose_{worst + 1}")
            details.append("Sector deltas vs car ahead: " + ", ".join(f"S{i + 1} {d / 1000:+.3f}s" for i, d in enumerate(sectors)))
        else:
            keys.append("qa_sector_faster")
    if (snap.get("ahead_tyre_age") or 0) >= (snap.get("my_tyre_age") or 0) + 3:
        keys.append("qa_tip_older_tyres")
    elif gap < 2.0:
        keys.append("qa_tip_drs" if snap.get("drs") else "qa_tip_overtake")     # pre-2026 rules: DRS
    return _answer(keys, intent, details=details)


def _time_loss_answer(snap, intent):
    sec_last, sec_best = snap.get("last_sectors_ms"), snap.get("best_sectors_ms")
    if not sec_last or not sec_best:
        return _answer(["qa_no_data"], intent)
    deltas = [l - b for l, b in zip(sec_last, sec_best)]
    worst = max(range(3), key=lambda i: deltas[i])
    keys, details = [], ["Last vs best: " + ", ".join(f"S{i + 1} {d / 1000:+.3f}s" for i, d in enumerate(deltas))]
    if deltas[worst] < 50:
        keys.append("qa_lost_nothing")
    else:
        keys.append(f"qa_lost_s{worst + 1}_{_clamp(int(round(deltas[worst] / 100)), 1, 20)}")
    corner = snap.get("worst_corner")  # lap_debrief row of the last lap vs the best lap
    if corner:
        keys += _turn_keys(corner)
        if snap.get("worst_corner_text"):
            details.append(snap["worst_corner_text"])
    return _answer(keys, intent, details=details)


# ----------------------------------------------------------------------------- lap debrief radio
# lap_debrief.analyze() result -> what the engineer says after a lap, by session (docs/ENGINEER_VOICE_LINES.md §1)
PRACTICE_LAP_LOSS, PRACTICE_SECTOR_LOSS = 0.4, 0.3   # s: practice talks about a lap only when it lost this much
QUALI_MATCH, QUALI_SECTOR_LOSS = 0.1, 0.1            # s
NAMED_CORNER_LOSS = 0.1                              # s: a turn is named when it lost at least this much
RACE_CORNER_LOSS = 0.15                              # s: race lap-loss call


def _turn_keys(row, prefix="loss_turn"):
    if not row or not 1 <= row.get("turn", 0) <= TURN_MAX:
        return []
    keys = [f"{prefix}_{row['turn']}"]
    if row.get("cause"):
        keys.append(f"loss_cause_{row['cause']}")
    return keys


def _off_best_key(delta):
    return f"lap_off_best_{_tenths_key(delta)}"


def lap_debrief(group, analysis, is_pb, prev_turn=None, rank=None, details=None, gap_top=None, first=False,
                invalid=False):
    """What to say after a lap. practice: pace + where the time went when the lap lost a lot, a new best with the
    timesheet position; qualifying (and time trial): every push lap, sector + turn + cause, 'focus' when the same
    turn costs time again, the position (and gap to the top) after a new best; race: the turn and cause of a big
    lap loss. first: the first timed lap (nothing to compare with yet: position and gap to the top only);
    invalid: the lap was deleted for track limits; rank / gap_top: timesheet position and gap to P1 in s.
    -> _answer() dict with 'turn' (named turn) or None."""
    keys, named = [], None

    def position():
        out = [f"practice_rank_{rank}"] if rank and 1 <= rank < len(_ORDINALS) else []
        if out and group == "qualifying" and rank > 1 and gap_top and gap_top >= 0.05:
            out.append(f"gap_top_{_tenths_key(gap_top)}")
        return out

    if invalid:
        keys = ["lap_invalid"]
    elif first:
        keys = position()
    elif analysis:
        delta = analysis.get("lap_delta")
        sectors = analysis.get("sectors") or []
        worst = analysis.get("worst")
        named = worst if worst and worst["loss"] >= NAMED_CORNER_LOSS else None
        if group == "practice":
            if is_pb:
                keys, named = ["lap_best"] + position(), None
            elif (delta or 0) >= PRACTICE_LAP_LOSS or (sectors and max(sectors) >= PRACTICE_SECTOR_LOSS):
                keys = ([_off_best_key(delta)] if (delta or 0) >= 0.05 else []) + _turn_keys(named)
        elif group == "qualifying":
            if is_pb:
                keys, named = ["lap_best"] + position(), None
            elif delta is not None and delta < QUALI_MATCH:
                keys, named = ["lap_matched"], None
            elif delta is not None:
                keys = [_off_best_key(delta)]
                if sectors and max(sectors) >= QUALI_SECTOR_LOSS:
                    keys.append(f"loss_sector_{max(range(3), key=lambda i: sectors[i]) + 1}")
                again = named and prev_turn == named["turn"]
                keys += _turn_keys(named, "quali_focus" if again else "loss_turn")
        elif group == "race":
            named = worst if worst and worst["loss"] >= RACE_CORNER_LOSS else None
            keys = _turn_keys(named)
    if not keys:
        return None
    res = _answer(keys, "lap_debrief", details=details)
    res["turn"] = named["turn"] if named and any(k.startswith(("loss_turn", "quali_focus")) for k in keys) else None
    return res


def setup_radio(rec, analysis):
    """Practice setup calls, most important first: [(rule, key, details)]. rec: setup_recommendation() (our tyre
    temperatures / wear), analysis: setup_analysis.analyze() (our best lap vs the fastest car)."""
    out = []
    if rec and rec.get("rule") != "balance_ok":
        out.append((rec["rule"], rec["key"], rec.get("changes") or []))
    for it in (analysis or {}).get("items", []):
        rule = it.get("rule")
        if it.get("status") == "change" and rule and f"setup_{rule}" in SETUP_TEXT:
            ev = it.get("evidence") or {}
            out.append((rule, f"setup_{rule}", [it["why"]["en"]] + ([ev["en"]] if ev.get("en") else [])))
    return out


def stint_projection(wear, age_laps):
    """Practice long run: wear per lap of the worst tyre on this set and how many laps the set would last to the
    TYRE_WEAR_LIMIT. -> _answer() dict or None (fewer than 3 laps on the set, or hardly any wear)."""
    if not wear or not age_laps or age_laps < 3:
        return None
    worst = max(wear)
    rate = worst / age_laps
    if rate < 0.3:
        return None
    life = int(TYRE_WEAR_LIMIT / rate)
    stint = ("practice_stint_long" if life >= STINT_LAPS.stop else "practice_stint_short" if life < STINT_LAPS.start
             else f"practice_stint_{life}")
    keys = [f"race_tyre_rate_{_rate_key(rate)}", stint]
    return _answer(keys, "stint", details=[f"Worst tyre {worst:.1f}% after {age_laps} laps on this set = {rate:.2f}%/lap "
                                           f"-> {TYRE_WEAR_LIMIT:.0f}% after about {life} laps"])


# ----------------------------------------------------------------------------- race radio
# docs/SETUP_GUIDE.md sections 6-7 (keep in sync)
HOT_TRACK, COOL_TRACK = 40, 25          # °C track temperature
RAIN_RISK, RAIN_LIKELY = 30, 60         # % highest rain chance in the race forecast
TYRE_WEAR_LIMIT = 45.0                  # % worst tyre: the engineer calls "box this lap" there (StateManager)
WEATHER_NAMES = {0: "clear", 1: "light cloud", 2: "overcast", 3: "light rain", 4: "heavy rain", 5: "storm"}
_PSI = [("m_frontLeftTyrePressure", "FL psi"), ("m_frontRightTyrePressure", "FR psi"),
        ("m_rearLeftTyrePressure", "RL psi"), ("m_rearRightTyrePressure", "RR psi")]


def race_brief(weather, track_temp, air_temp, rain_pct, setup):
    """Before the start of a race: setup advice for today's track temperature and weather.
    weather: 0 clear .. 5 storm (session packet), rain_pct: highest rain chance forecast for the race."""
    keys = [f"race_track_temp_{_clamp(int(track_temp), TRACK_TEMPS.start, TRACK_TEMPS.stop - 1)}"]
    details = [f"Track {track_temp}°C, air {air_temp}°C, {WEATHER_NAMES.get(weather, 'unknown')}, "
               f"rain chance in the race up to {rain_pct}%"]
    psi, wing = 0.0, 0
    if weather >= 4:
        keys.append("race_setup_wet_full")
        wing = 8
    elif weather == 3:
        keys.append("race_setup_wet_inters")
        wing = 5
    else:
        if track_temp >= HOT_TRACK:
            keys.append("race_setup_hot")
            psi = -0.4
        elif track_temp <= COOL_TRACK:
            keys.append("race_setup_cool")
            psi = 0.4
        else:
            keys.append("race_setup_normal")
        if rain_pct >= RAIN_LIKELY:
            keys.append("race_setup_rain_expected")
            wing = 5
        elif rain_pct >= RAIN_RISK:
            keys.append("race_setup_rain_risk")
            wing = 2
    if psi:
        details += [_fmt_change(setup, f, psi, label) for f, label in _PSI]
    if wing:
        details += [_fmt_change(setup, "m_frontWing", wing, "Front wing"), _fmt_change(setup, "m_rearWing", wing, "Rear wing")]
    return _answer(keys, "race_brief", details=details)


def tyre_report(wear, age_laps, current_lap, pit_ideal_lap=0, pit_latest_lap=0, with_strategy=True):
    """Race, once a lap: average wear per lap of the worst tyre on this set, plus a strategy call when that
    rate reaches TYRE_WEAR_LIMIT before the ideal pit lap (manage the tyres, or box early if it is far off).
    wear: [RL, RR, FL, FR] %, age_laps: laps on this set. None when there is nothing to report yet."""
    if not wear or not age_laps or age_laps < 1:
        return None
    worst = max(wear)
    rate = worst / age_laps
    if rate < 0.25:
        return None
    keys = [f"race_tyre_rate_{_rate_key(rate)}"]
    details = [f"Worst tyre {worst:.1f}% after {age_laps} laps on this set = {rate:.2f}%/lap"]
    strategy = None
    if with_strategy and pit_ideal_lap and current_lap < pit_ideal_lap and worst < TYRE_WEAR_LIMIT:
        laps_to_limit = (TYRE_WEAR_LIMIT - worst) / rate
        limit_lap = current_lap + int(math.floor(laps_to_limit))
        if limit_lap < pit_ideal_lap:
            short = pit_ideal_lap - limit_lap
            if short <= 3:
                strategy = "manage"
                keys.append("race_strategy_manage")
            else:
                strategy = "box_early"
                keys += ["race_strategy_box_early", f"qa_box_in_{_clamp(max(1, int(laps_to_limit)), 1, 30)}"]
            front, rear = (wear[2] + wear[3]) / 2, (wear[0] + wear[1]) / 2
            if rear >= front * 1.15:
                keys.append("race_strategy_rears")
            elif front >= rear * 1.15:
                keys.append("race_strategy_fronts")
            details.append(f"{TYRE_WEAR_LIMIT:.0f}% around lap {limit_lap}, ideal pit lap {pit_ideal_lap}"
                           + (f" (latest {pit_latest_lap})" if pit_latest_lap else "")
                           + f": {short} lap(s) short")
    res = _answer(keys, "tyre_report", details=details)
    res["strategy"] = strategy
    res["rate"] = round(rate, 2)
    return res
