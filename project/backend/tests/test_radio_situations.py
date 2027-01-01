"""The team radio package (backend/radio): the line catalogue, the director and every situation detector, fed
with hand-made snapshots; then the StateManager with the director connected."""
import logging
import os
import re
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
from radio import lines, situations  # noqa: E402
from radio.calls import CRITICAL, URGENT  # noqa: E402
from radio.director import STRAIGHT_WAIT_S, RadioDirector, speech_seconds  # noqa: E402
from radio.situations.qualifying import cut_position  # noqa: E402
from radio.snapshot import Snapshot  # noqa: E402

NEW_TOPICS = [m for m in lines.MODULES if m.FOLDER in {s.TOPIC for s in situations.MODULES}]


def car(position, pit_status=0, pit_stops=0, result_status=2, lap=5):
    return {"position": position, "pit_status": pit_status, "pit_stops": pit_stops, "result_status": result_status, "lap": lap}


def race(**kw):
    """A dry race in progress: lap 5 of 20, P5, on mediums, nobody near."""
    base = dict(t=1000.0, group="race", session_type=15, lap=5, lap_dist=2500.0, lap_time_ms=40000, total_laps=20,
                track_len=5000, position=5, grid=5, wear=(10.0, 10.0, 8.0, 8.0), tyre_age=4,
                cars={0: car(5), 1: car(4), 2: car(6)}, ahead=1, behind=2, active_cars=20)
    base.update(kw)
    return Snapshot(**base)


def calls(*snaps, director=None):
    """Feed snapshots to a director; -> every call it hands out, in order. The director only takes its baseline
    from the first snapshot it ever sees, so a fresh one is shown the first snapshot twice."""
    d = director
    if d is None:
        d = RadioDirector()
        d.observe(snaps[0].but(t=snaps[0].t - 1.0))
    out = []
    for s in snaps:
        d.observe(s)
        while True:
            c = d.take(s.t)
            if not c:
                break
            out.append(c)
    return out


def keys(*snaps, **kw):
    return [c.keys for c in calls(*snaps, **kw)]


# ----------------------------------------------------------------------------- the catalogue
def test_every_line_has_english_and_korean_and_one_folder():
    for key, (en, ko) in lines.TEXT.items():
        assert en and en.strip() == en, key
        if lines.FOLDER_OF[key] != "clips":          # the first clips have no Korean text
            assert ko, key
    assert len(set(lines.voice_files(everything=True))) == len(lines.TEXT)


def test_new_lines_follow_the_writing_rules():
    for mod in NEW_TOPICS:
        for key, (en, _ko) in mod.LINES.items():
            assert not re.search(r"\d", en), f"{key}: numbers are written as words"
            assert not re.search(r"\b(wing|tenths?)\b", en, re.I), f"{key}: a word the voice slurs"
            assert "Max" not in en, f"{key}: no driver names, any driver can be the player"
            assert not re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|twenty)[.!]$", en), \
                f"{key}: the voice swallows a number at the very end"
            assert len(en.split()) <= 20, f"{key}: too long for one radio call"


def test_no_spoken_line_names_a_driver():
    assert not [k for k, (en, _ko) in lines.TEXT.items() if re.search(r"\bMax\b", en)]


def test_every_situation_has_a_sample_that_exists_and_is_documented():
    assert len(situations.SITUATIONS) >= 60
    for sid, sit in situations.SITUATIONS.items():
        assert sit.title and sit.ko and sit.when and sit.sample, sid
        for group in sit.sample:
            assert all(lines.exists(k) for k in lines.variants(group)), (sid, group)


def test_variant_groups_rotate():
    d = RadioDirector()
    d.observe(race())
    said = [d.say("pos_gained", "pos_gain", "pos_now_4").keys[0] for _ in range(4)]
    assert said == ["pos_gain_v1", "pos_gain_v2", "pos_gain_v3", "pos_gain_v1"]


# ----------------------------------------------------------------------------- the director
def test_the_most_important_call_goes_first_and_old_calls_expire():
    d = RadioDirector()
    d.observe(race())
    d._now = 1000.0
    d.say("gap_ahead", "gap_ahead_2_0")
    d.say("sc_deployed", "sc_deployed", "sc_stay_out")
    d.say("laps_to_go", "laps_5")
    assert d.take(1000.0).situation.id == "sc_deployed"
    assert d.take(1001.0, min_priority=URGENT) is None       # nothing urgent left
    assert d.take(1009.0).situation.id == "laps_to_go"       # the gap call (8 s) is old news by now
    assert d.take(1009.0) is None


def test_a_call_still_waiting_at_the_flag_is_dropped():
    d = RadioDirector()
    d.observe(race(lap=20))
    d.observe(race(t=1001.0, lap=20))
    d.say("gap_ahead", "gap_ahead_2_0")                # its turn never came on the last lap
    d.observe(race(t=1002.0, lap=20, result_status=3))
    assert d.take(1002.0).situation.id == "finish"
    assert d.take(1003.0) is None


def test_a_newer_call_of_the_same_situation_replaces_the_waiting_one():
    d = RadioDirector()
    d.observe(race())
    d.say("pos_gained", "pos_gain", "pos_now_4")
    d.say("pos_gained", "pos_gain", "pos_now_3")
    assert len(d.queue) == 1 and d.take(0.0).keys[-1] == "pos_now_3"


def test_routine_calls_wait_for_a_straight_but_urgent_ones_do_not():
    d = RadioDirector()
    corner = race(throttle=0.2, steer=0.4, brake=0.6)
    d.observe(corner)
    d._now = corner.t
    d.say("gap_ahead", "gap_ahead_2_0")
    assert d.take(corner.t + 1.0) is None                              # in a corner: wait
    d.say("yellow_flag", "flag_yellow")
    assert d.take(corner.t + 1.0).situation.id == "yellow_flag"        # urgent: now
    d.observe(corner.but(t=corner.t + 2.0, throttle=1.0, steer=0.0, brake=0.0))
    assert d.take(corner.t + 2.0).situation.id == "gap_ahead"          # on the straight
    d.observe(corner)
    d._now = corner.t
    d.say("laps_to_go", "laps_5")
    assert d.take(corner.t + STRAIGHT_WAIT_S + 0.1).situation.id == "laps_to_go"   # waited long enough


def test_speech_length_grows_with_the_words():
    assert 2.0 < speech_seconds("Box this lap, box this lap.") < 4.0
    assert speech_seconds(" ".join(["word"] * 36)) > 10.0


# ----------------------------------------------------------------------------- start and position
def test_start_summary_says_places_gained_lost_or_held_once():
    lap1 = race(lap=1, lap_dist=4900.0, grid=8, position=6)
    assert keys(lap1, lap1.but(t=1001.0, lap=2, lap_dist=20.0)) == [["start_gained_2", "pos_now_6"]]
    lost = race(lap=1, grid=3, position=6)
    assert keys(lost, lost.but(t=1001.0, lap=2)) == [["start_lost_3", "pos_now_6"]]
    held = race(lap=1, grid=6, position=6)
    assert keys(held, held.but(t=1001.0, lap=2)) == [["start_held", "pos_now_6"]]
    lead = race(lap=1, grid=2, position=1)
    assert keys(lead, lead.but(t=1001.0, lap=2)) == [["start_lead"]]


def test_formation_lap_once():
    grid = race(lap=1, lap_time_ms=0, sc=0)
    assert keys(grid, grid.but(t=1001.0, sc=3), grid.but(t=1002.0, sc=3)) == [["formation_lap"]]


def test_an_overtake_is_called_after_it_holds_and_side_by_side_flips_are_not():
    base = race()
    passed = base.but(position=4, cars={0: car(4), 1: car(5), 2: car(6)}, ahead=None, behind=1)
    out = keys(base, passed.but(t=1001.0), base.but(t=1002.0), passed.but(t=1003.0), passed.but(t=1005.0),
               passed.but(t=1007.5))
    assert out == [["pos_gain_v1", "pos_now_4"]]


def test_a_lost_place_and_taking_the_lead():
    base = race()
    lost = base.but(position=6, cars={0: car(6), 1: car(4), 2: car(5)})
    assert keys(base, lost.but(t=1001.0), lost.but(t=1006.0)) == [["pos_lost_v1", "pos_now_6"]]
    p2 = race(position=2, cars={0: car(2), 1: car(1)}, ahead=1, behind=None)
    p1 = p2.but(position=1, cars={0: car(1), 1: car(2)}, ahead=None, behind=1)
    assert keys(p2, p1.but(t=1001.0), p1.but(t=1006.0)) == [["pos_lead_taken"]]


def test_a_place_from_a_rivals_stop_or_retirement_is_not_called_an_overtake():
    base = race()
    pit = base.but(position=4, cars={0: car(4), 1: car(9, pit_status=1), 2: car(5)})
    assert keys(base, pit.but(t=1001.0), pit.but(t=1006.0)) == [["pos_gain_rival_pit", "pos_now_4"]]
    out = base.but(position=4, cars={0: car(4), 1: car(20, result_status=7), 2: car(5)})
    assert keys(base, out.but(t=1001.0), out.but(t=1006.0)) == [["pos_gain_rival_out", "pos_now_4"]]


def test_no_position_call_for_our_own_pit_stop():
    base = race()
    in_pit = base.but(t=1001.0, pit_status=1, position=12)
    back = base.but(t=1030.0, pit_stops=1, position=11, tyre_age=0)
    out = calls(base, in_pit, in_pit.but(t=1010.0), back, back.but(t=1040.0))
    assert [c.situation.id for c in out] == ["pit_entry", "pit_exit"]


# ----------------------------------------------------------------------------- gaps
def at_line(lap, **kw):
    return race(t=1000.0 + lap * 90, lap=lap, lap_dist=300.0, **kw)


def test_gap_ahead_every_second_lap_with_the_trend():
    out = keys(at_line(4, gap_ahead=3.0).but(lap_dist=100.0), at_line(4, gap_ahead=3.0), at_line(5, gap_ahead=2.7),
               at_line(6, gap_ahead=2.4), at_line(7, gap_ahead=2.6), at_line(8, gap_ahead=3.0))
    assert out == [["gap_ahead_3_0"], ["gap_ahead_2_4", "gap_down_3"], ["gap_ahead_3_0", "gap_up_4"]]


def test_the_closer_car_behind_is_called_instead():
    out = keys(at_line(4).but(lap_dist=100.0), at_line(4, gap_ahead=6.0, gap_behind=2.0),
               at_line(5, gap_ahead=6.0, gap_behind=1.7), at_line(6, gap_ahead=6.0, gap_behind=1.5))
    assert out == [["gap_behind_2_0"], ["gap_behind_1_5", "gap_down_2"]]


def test_in_a_fight_the_gap_comes_every_lap_with_a_tip():
    out = keys(at_line(4).but(lap_dist=100.0), at_line(4, gap_ahead=0.8), at_line(5, gap_ahead=0.6),
               at_line(6, gap_ahead=0.7))
    assert out == [["gap_ahead_0_8", "attack_v1"], ["gap_ahead_0_6"], ["gap_ahead_0_7", "attack_v2"]]
    out = keys(at_line(4).but(lap_dist=100.0), at_line(4, gap_ahead=5.0, gap_behind=0.6), at_line(5, gap_ahead=5.0, gap_behind=0.9))
    assert out == [["gap_behind_0_6", "defend_v1"], ["gap_behind_0_9", "defend_v2"]]


def test_no_gap_calls_under_the_safety_car_in_the_pit_lane_or_after_the_flag():
    for quiet in (dict(sc=1), dict(pit_status=1), dict(result_status=3)):
        assert keys(at_line(4, **quiet).but(lap_dist=100.0), at_line(4, gap_ahead=0.8, **quiet)) == []


def test_clear_track_is_said_now_and_then():
    out = keys(at_line(4, position=1).but(lap_dist=100.0),
               *[at_line(n, position=1, cars={0: car(1)}, total_laps=50) for n in range(4, 12)])
    assert out == [["gap_clear_behind"], ["gap_clear_behind"]]            # laps 4 and 10


# ----------------------------------------------------------------------------- pit
def test_box_call_once_per_stint_again_after_the_stop():
    worn = race(wear=(46.0, 44.0, 40.0, 40.0), pit_rejoin=9)
    first = calls(race(), worn.but(t=1001.0), worn.but(t=1002.0))
    assert [c.keys for c in first] == [["pit_box_v1", "pit_rejoin_9"]] and first[0].priority == CRITICAL
    d = RadioDirector()
    stop = [race(), worn.but(t=1001.0), worn.but(t=1100.0, pit_status=1), race(t=1130.0, pit_stops=1, tyre_age=0, wear=(0, 0, 0, 0)),
            race(t=2000.0, pit_stops=1, lap=15, wear=(45.5, 44.0, 40.0, 40.0), pit_rejoin=0)]
    ids = [(c.situation.id, c.keys[0]) for c in calls(*stop, director=d)]
    assert ids == [("box_now", "pit_box_v1"), ("pit_entry", "pit_entry"), ("pit_exit", "pit_exit_medium"),
                   ("box_now", "pit_box_v2")]


def test_box_call_is_repeated_late_in_the_next_laps_when_the_driver_stays_out():
    worn = race(wear=(46.0, 44.0, 40.0, 40.0))
    out = keys(race(), worn.but(t=1001.0), worn.but(t=1050.0, lap=6, lap_dist=1000.0),
               worn.but(t=1090.0, lap=6, lap_dist=3500.0), worn.but(t=1091.0, lap=6, lap_dist=3600.0))
    assert out == [["pit_box_v1"], ["pit_box_v2"]]


def test_tyres_stay_on_with_three_laps_left_and_stand_by_before_the_limit():
    assert keys(race(lap=18), race(t=1001.0, lap=18, wear=(46.0, 44.0, 40.0, 40.0))) == [["pit_tyres_to_flag"]]
    assert keys(race(), race(t=1001.0, wear=(39.0, 38.0, 30.0, 30.0)),
                race(t=1002.0, wear=(40.0, 38.0, 30.0, 30.0))) == [["pit_wear_close"]]


def test_the_games_pit_window_is_announced_lap_by_lap():
    def lap(n):
        return race(t=1000.0 + n * 90, lap=n, lap_dist=1000.0, pit_ideal=8, pit_latest=10, pit_rejoin=11, tyre_age=n - 1)
    out = keys(lap(6), lap(7), lap(8), lap(9), lap(10))
    assert out == [["pit_window_next"], ["pit_window_open", "pit_rejoin_11"], ["pit_window_last"]]


def test_out_lap_call_names_the_compound_and_the_position():
    out = keys(race(), race(t=1001.0, pit_status=1), race(t=1025.0, pit_stops=1, tyre_age=0, compound="hard", position=9))
    assert out == [["pit_entry"], ["pit_exit_hard", "pos_now_9"]]
    drive_through = keys(race(), race(t=1001.0, pit_status=1), race(t=1020.0))
    assert drive_through == [["pit_entry"]]


def test_the_car_behind_pitting_is_an_undercut_warning():
    out = keys(race(gap_behind=1.8), race(t=1001.0, gap_behind=1.8, cars={0: car(5), 1: car(4), 2: car(6, pit_status=1)}))
    assert out == [["pit_rival_behind"]]
    far = keys(race(gap_behind=8.0), race(t=1001.0, gap_behind=8.0, cars={0: car(5), 1: car(4), 2: car(6, pit_status=1)}))
    assert far == []


# ----------------------------------------------------------------------------- flags and penalties
def test_safety_car_with_the_pit_decision_and_the_restart():
    fresh = keys(race(), race(t=1001.0, sc=1), race(t=1100.0, sc=1), race(t=1101.0, sc=0))
    assert fresh == [["sc_deployed", "sc_stay_out"], ["sc_restart"]]
    worn = race(wear=(25.0, 24.0, 20.0, 20.0))
    assert keys(worn, worn.but(t=1001.0, sc=1)) == [["sc_deployed", "sc_box"]]
    late = race(lap=17, wear=(25.0, 24.0, 20.0, 20.0))
    assert keys(late, late.but(t=1001.0, sc=1)) == [["sc_deployed", "sc_stay_out"]]


def test_virtual_safety_car_and_the_games_safety_car_events():
    assert keys(race(), race(t=1001.0, sc=2), race(t=1050.0, sc=0)) == [["vsc_deployed"], ["vsc_ended"]]
    returning = (("SCAR", {"safetyCarType": 1, "eventType": 1}),)
    assert keys(race(sc=1), race(t=1001.0, sc=1, events=returning)) == [["sc_in_this_lap"]]
    assert keys(race(sc=2), race(t=1001.0, sc=2, events=(("SCAR", {"safetyCarType": 2, "eventType": 1}),))) == [["vsc_ending"]]


def test_yellow_then_clear_blue_and_red():
    out = keys(race(), race(t=1001.0, fia_flag=3), race(t=1002.0, fia_flag=3), race(t=1003.0, fia_flag=0),
               race(t=1007.0, fia_flag=0))
    assert out == [["flag_yellow"], ["flag_clear"]]
    assert keys(race(), race(t=1001.0, fia_flag=2), race(t=1002.0, fia_flag=0), race(t=1003.0, fia_flag=2)) == [["flag_blue"]]
    quali = Snapshot(t=1000.0, group="qualifying", session_type=5, lap=3, lap_time_ms=30000, driver_status=1)
    assert keys(quali, quali.but(t=1001.0, fia_flag=3)) == [["flag_yellow_quali"]]
    assert keys(race(), race(t=1001.0, red_flags=1, events=(("RDFL", {}),)), race(t=1002.0, red_flags=1)) == [["flag_red"]]


def test_track_limits_warnings_and_penalties():
    out = keys(race(), race(t=1001.0, corner_warnings=1), race(t=1100.0, corner_warnings=2),
               race(t=1200.0, corner_warnings=3), race(t=1300.0, corner_warnings=4, penalties_s=5))
    assert out == [["limits_warn_1"], ["limits_warn_2"], ["limits_warn_3"], ["pen_time_5"]]
    assert keys(race(), race(t=1001.0, penalties_s=10)) == [["pen_time_10"]]
    assert keys(race(), race(t=1001.0, penalties_s=3)) == [["pen_time"]]
    assert keys(race(), race(t=1001.0, dt_pens=1), race(t=1100.0, dt_pens=0)) == [["pen_drive_through"], ["pen_served"]]


# ----------------------------------------------------------------------------- the car and the weather
def test_damage_is_called_by_level_and_again_after_a_repair():
    out = keys(race(), race(t=1001.0, dmg_front=15), race(t=1002.0, dmg_front=18), race(t=1100.0, dmg_front=45),
               race(t=1200.0, dmg_front=0), race(t=1300.0, dmg_front=12))
    assert out == [["dmg_front_light"], ["dmg_front_heavy"], ["dmg_front_light"]]
    assert keys(race(), race(t=1001.0, dmg_rear=20), race(t=1002.0, dmg_floor=25, dmg_rear=20)) == [["dmg_rear"], ["dmg_floor"]]
    hit = (("COLL", {"vehicle1Idx": 3, "vehicle2Idx": 0, "severity": 1}),)
    assert keys(race(), race(t=1001.0, events=hit)) == [["dmg_contact"]]
    assert keys(race(), race(t=1001.0, events=(("COLL", {"vehicle1Idx": 3, "vehicle2Idx": 4, "severity": 2}),))) == []


def test_a_puncture_is_a_box_call_but_plain_wear_is_not():
    assert keys(race(), race(t=1001.0, tyre_damage=80)) == [["dmg_tyre"]]
    assert keys(race(wear=(30.0, 30.0, 25.0, 25.0)), race(t=1001.0, wear=(30.0, 30.0, 25.0, 25.0), tyre_damage=45)) == []
    assert keys(race(wear=(40.0, 40.0, 30.0, 30.0)), race(t=1001.0, wear=(40.0, 40.0, 30.0, 30.0), tyre_damage=62)) == \
        [["pit_wear_close"]]                                    # 62 % "damage" is mostly the 40 % wear


def test_fuel_short_then_back_and_fuel_in_hand_near_the_end():
    out = keys(race(fuel_laps=0.2), race(t=1001.0, fuel_laps=-0.5), race(t=1002.0, fuel_laps=-0.6),
               race(t=1100.0, fuel_laps=-1.2), race(t=1200.0, fuel_laps=0.1))
    assert out == [["fuel_save"], ["fuel_critical"], ["fuel_ok"]]
    assert keys(race(lap=16, fuel_laps=1.4), race(t=1001.0, lap=16, fuel_laps=1.4)) == [["fuel_plenty"]]
    assert keys(race(lap=2, fuel_laps=-0.8), race(t=1001.0, lap=2, fuel_laps=-0.8)) == []          # too early to tell


def test_battery_calls_need_a_trusted_reading():
    assert keys(race(ers=0.02), race(t=1001.0, ers=0.02), race(t=1004.0, ers=0.02)) == []           # never seen charged
    out = keys(race(ers=0.6), race(t=1001.0, ers=0.05), race(t=1004.0, ers=0.05), race(t=1010.0, ers=0.04))
    assert out == [["ers_low"]]
    assert keys(race(ers=0.6), race(t=1001.0, ers=0.97, gap_ahead=1.2)) == [["ers_full"]]


def test_tyre_temperatures_of_the_last_lap():
    def laps(*temps):
        return tuple({"lap": n + 1, "time_ms": 90000, "tyre_surface_avg": list(t), "flags": {}} for n, t in enumerate(temps))
    ok, rears, cold = (95, 95, 93, 93), (106, 106, 96, 96), (74, 74, 72, 72)
    assert keys(race(laps=laps(ok)), race(t=1001.0, laps=laps(ok, rears))) == [["tyres_rears_hot"]]
    assert keys(race(laps=laps(ok)), race(t=1001.0, laps=laps(ok, (94, 94, 105, 105)))) == [["tyres_fronts_hot"]]
    assert keys(race(laps=laps(ok)), race(t=1001.0, laps=laps(ok, cold))) == [["tyres_cold"]]
    assert keys(race(laps=laps(ok)), race(t=1001.0, laps=laps(ok, ok))) == []


def test_rain_forecast_rain_and_the_tyre_calls():
    out = keys(race(), race(t=1001.0, forecast=((0, 0, 5), (15, 3, 60))), race(t=1300.0, forecast=((0, 0, 5), (10, 3, 70))),
               race(t=1600.0, forecast=((0, 1, 20), (5, 3, 80))), race(t=1601.0, forecast=((0, 1, 20), (5, 3, 80))))
    assert out == [["wx_rain_in_15"], ["wx_rain_in_10"], ["wx_rain_in_5"]]
    out = keys(race(), race(t=1001.0, weather=3), race(t=1050.0, weather=3), race(t=1095.0, weather=3),
               race(t=1200.0, weather=3, compound="inter"), race(t=1300.0, weather=1, compound="inter"))
    assert out == [["wx_rain_start"], ["wx_box_inters"], ["wx_rain_stopped"]]
    assert keys(race(weather=3, compound="inter"), race(t=1001.0, weather=4, compound="inter"),
                race(t=1040.0, weather=4, compound="inter")) == [["wx_box_wets"]]


# ----------------------------------------------------------------------------- progress, pace, finish, qualifying
def test_laps_to_go_half_distance_and_the_last_lap():
    def start_of(lap, **kw):
        return race(lap=lap - 1, lap_dist=4900.0), race(t=1001.0, lap=lap, lap_dist=30.0, **kw)
    assert keys(*start_of(11)) == [["laps_10"]]              # lap 11 of 20 is also half distance: one call
    assert keys(*start_of(16)) == [["laps_5"]]
    assert keys(*start_of(19)) == [["laps_2"]]
    assert keys(*start_of(20)) == [["laps_last"]]
    assert keys(*start_of(20, gap_behind=0.9)) == [["last_lap_defend"]]
    assert keys(*start_of(20, gap_ahead=1.1)) == [["last_lap_attack"]]
    assert keys(*start_of(12)) == []
    assert keys(race(lap=10, total_laps=30), race(t=1001.0, lap=11, total_laps=30)) == []
    assert keys(race(lap=15, total_laps=30), race(t=1001.0, lap=16, total_laps=30)) == [["laps_half"]]
    assert keys(race(lap=20, total_laps=30), race(t=1001.0, lap=21, total_laps=30)) == [["laps_10"]]


def test_session_time_left_in_practice_and_qualifying():
    fp = Snapshot(t=1000.0, group="practice", session_type=1, lap=4, lap_time_ms=20000, time_left=601, session_minutes=60)
    assert keys(fp, fp.but(t=1001.0, time_left=600), fp.but(t=1300.0, time_left=301), fp.but(t=1301.0, time_left=300)) == \
        [["time_10"], ["time_5"]]
    q = Snapshot(t=1000.0, group="qualifying", session_type=5, lap=4, lap_time_ms=20000, time_left=121, session_minutes=18,
                 driver_status=1)
    assert keys(q, q.but(t=1001.0, time_left=120), q.but(t=1120.0, time_left=1), q.but(t=1121.0, time_left=0)) == \
        [["time_2"], ["time_flag"]]


def race_laps(*times):
    return tuple({"lap": n + 1, "time_ms": int(t * 1000), "flags": {}} for n, t in enumerate(times))


def test_pace_calls_use_the_real_gain():
    two = race_laps(91.0, 91.6)
    assert keys(race(laps=two), race(t=1001.0, lap=5, laps=two + race_laps(0, 0, 91.26)[2:])) == [["pace_gain_3"]]
    three = race_laps(92.0, 91.5, 91.6)
    assert keys(race(laps=three), race(t=1001.0, laps=three + race_laps(0, 0, 0, 91.2)[3:])) == [["pace_race_best"]]
    steady = race_laps(91.5, 91.6, 91.55)
    assert keys(race(laps=steady), race(t=1001.0, laps=steady + race_laps(0, 0, 0, 91.62)[3:])) == [["pace_consistent"]]
    slower = race_laps(91.5, 91.6)
    assert keys(race(laps=slower), race(t=1001.0, laps=slower + race_laps(0, 0, 92.4)[2:])) == []


def test_fastest_lap_taken_and_lost():
    assert keys(race(fastest=(3, 90500)), race(t=1001.0, fastest=(0, 90100)), race(t=1100.0, fastest=(3, 89900))) == \
        [["pace_fastest_lap"], ["pace_fastest_lost"]]


def test_the_finish_by_position_then_the_slow_down_lap():
    out = keys(race(lap=20, position=1), race(t=1001.0, lap=20, position=1, result_status=3),
               race(t=1016.0, lap=21, position=1, result_status=3))
    assert out == [["finish_p1"], ["finish_cooldown"]]
    assert keys(race(position=3, grid=8), race(t=1001.0, position=3, grid=8, result_status=3)) == [["finish_p3", "finish_gained"]]
    assert keys(race(position=7, fastest=(0, 90000)), race(t=1001.0, position=7, fastest=(0, 90000), result_status=3)) == \
        [["finish_p7", "finish_fastest_lap"]]
    assert keys(race(position=14), race(t=1001.0, position=14, result_status=3)) == [["finish_p14"]]
    assert keys(race(), race(t=1001.0, result_status=7)) == [["finish_dnf"]]


def test_qualifying_cut():
    assert cut_position(5, 20) == 15 and cut_position(5, 22) == 16 and cut_position(6, 22) == 10
    assert cut_position(7, 20) is None and cut_position(8, 20) is None

    def q(n_laps, rank):
        return Snapshot(t=1000.0 + n_laps, group="qualifying", session_type=5, lap=n_laps + 1, lap_time_ms=20000,
                        active_cars=20, laps=race_laps(*[80.0] * n_laps), timesheet=lambda: (rank, 0.5))
    out = keys(q(1, 18), q(2, 18), q(3, 17), q(4, 15), q(5, 9), q(6, 8))
    assert out == [["quali_drop_zone"], ["quali_on_bubble"], ["quali_safe"]]


# ----------------------------------------------------------------------------- StateManager with the director
SETUP = {"m_frontWing": 30, "m_rearWing": 28}


def lap_row(position, **kw):
    base = dict(m_currentLapNum=5, m_currentLapTimeInMS=30000, m_lapDistance=2500.0, m_carPosition=position,
                m_deltaToCarInFrontMSPart=0, m_deltaToCarInFrontMinutesPart=0, m_pitStatus=0, m_numPitStops=0,
                m_resultStatus=2, m_driverStatus=4, m_gridPosition=position)
    base.update(kw)
    return NS(**base)


def manager():
    from state_mgmt.manager import StateManager
    m = StateManager(auto_preload=False)
    m.player_car_index = 0
    me, ahead, behind = lap_row(5), lap_row(4), lap_row(6)
    m.lap_data = NS(m_lapData=[me, ahead, behind])
    m.session = NS(m_sessionType=15, m_weather=0, m_trackTemperature=30, m_airTemperature=25, m_numWeatherForecastSamples=0,
                   m_weatherForecastSamples=[], m_pitStopWindowIdealLap=0, m_pitStopWindowLatestLap=0, m_totalLaps=30,
                   m_trackLength=5000, m_safetyCarStatus=0)
    m.car_status = NS(m_carStatusData=[NS(m_tyresAgeLaps=4, m_visualTyreCompound=17)] * 3)
    m.car_damage = NS(m_carDamageData=[NS(m_tyresWear=[10.0, 10.0, 8.0, 8.0])] * 3)
    m._player_setup_dict = lambda: SETUP
    m._triggered_voice_conditions.update({"session_start", "race_brief"})
    m.evaluate_voice_triggers()                      # the first tick is the radio's baseline
    return m, me, ahead, behind


def tick(m):
    m._last_voice_trigger_time = 0
    return m.evaluate_voice_triggers()


def test_manager_box_call_comes_again_in_the_next_stint():
    m, me, _ahead, _behind = manager()
    m.car_damage = NS(m_carDamageData=[NS(m_tyresWear=[46.0, 44.0, 40.0, 40.0])] * 3)
    ev = tick(m)
    assert ev["situation"] == "box_now" and ev["badge"] == "BOX THIS LAP" and ev["type"] == "radio"
    assert ev["text"].startswith("Box, box.") and ev["text_ko"] and ev["category"] == "pit"
    me.m_pitStatus = 1
    assert tick(m)["situation"] == "pit_entry"
    me.m_pitStatus, me.m_numPitStops = 0, 1
    m.car_status = NS(m_carStatusData=[NS(m_tyresAgeLaps=0, m_visualTyreCompound=18)] * 3)
    m.car_damage = NS(m_carDamageData=[NS(m_tyresWear=[0.0, 0.0, 0.0, 0.0])] * 3)
    out = tick(m)
    assert out["situation"] == "pit_exit" and out["keys"] == ["pit_exit_hard", "pos_now_5"]
    me.m_currentLapNum = 20
    m.car_damage = NS(m_carDamageData=[NS(m_tyresWear=[45.5, 44.0, 40.0, 40.0])] * 3)
    again = tick(m)
    assert again["situation"] == "box_now" and again["event_id"] != ev["event_id"]


def test_manager_gap_calls_ahead_and_behind():
    m, me, _ahead, behind = manager()
    me.m_currentLapNum, me.m_lapDistance, me.m_deltaToCarInFrontMSPart = 6, 300.0, 2400
    ev = tick(m)
    assert ev["situation"] == "gap_ahead" and ev["keys"] == ["gap_ahead_2_4"] and ev["segments"] == ["/voice/phrases/gap_ahead_2_4.mp3"]
    me.m_currentLapNum, behind.m_deltaToCarInFrontMSPart = 7, 700
    ev = tick(m)
    assert ev["situation"] == "gap_defend" and ev["keys"][0] == "gap_behind_0_7"


def test_manager_safety_car_cuts_into_the_line_on_air_but_routine_calls_wait():
    m, me, _ahead, _behind = manager()
    me.m_currentLapNum, me.m_lapDistance, me.m_deltaToCarInFrontMSPart = 6, 300.0, 2400
    gap = tick(m)
    assert gap["situation"] == "gap_ahead"
    m.session.m_safetyCarStatus = 1
    assert m.evaluate_voice_triggers() is gap                # 0 s after the gap call: not even urgent calls
    m._last_voice_trigger_time -= 2.0
    sc = m.evaluate_voice_triggers()
    assert sc["situation"] == "sc_deployed" and sc["keys"] == ["sc_deployed", "sc_stay_out"]


def test_manager_reads_the_games_event_packet():
    from telemetry.f1_types import event
    m, _me, _ahead, _behind = manager()
    pkt = event.PacketEventData()
    pkt.m_eventStringCode[:] = list(b"COLL")
    pkt.m_eventDetails.Collision.vehicle1Idx, pkt.m_eventDetails.Collision.vehicle2Idx = 7, 0
    pkt.m_eventDetails.Collision.severity = 2
    m.update(3, pkt)
    assert tick(m)["situation"] == "contact"
    pkt.m_eventStringCode[:] = list(b"BUTN")
    m.update(3, pkt)
    assert m._radio_events == []                             # button presses are not radio events


def test_manager_plays_a_sample_call_of_any_situation():
    m, _me, _ahead, _behind = manager()
    for sid in situations.SITUATIONS:
        ev = m.radio_sample_event(sid)
        assert ev["situation"] == sid and ev["text"] and ev["keys"]
    assert m.radio_sample_event("no_such_call") is None


def test_manager_a_slow_lap_is_a_box_call_only_on_worn_tyres_and_not_every_lap():
    def laps(*seconds):
        return [{"lap": n + 1, "time_ms": int(t * 1000), "flags": {}} for n, t in enumerate(seconds)]
    m, me, _ahead, _behind = manager()
    m.lap_history[0] = laps(90.0, 90.1, 90.0, 90.2, 91.5)
    me.m_currentLapNum, me.m_lapDistance = 6, 900.0
    ev = tick(m)
    assert ev["keys"] == ["pace_reset"] and ev["badge"] == "PACE"            # tyres 10 % worn: not a box call
    m.lap_history[0] = laps(90.0, 90.1, 90.0, 90.2, 91.5, 92.8)
    me.m_currentLapNum = 7
    assert tick(m) is ev                                                     # a slow lap again: not every lap
    m.lap_history[0] = laps(90.0, 90.1, 90.0, 90.2, 91.5, 92.8, 92.9, 92.8, 94.0)
    m.car_damage = NS(m_carDamageData=[NS(m_tyresWear=[37.0, 36.0, 30.0, 30.0])] * 3)
    me.m_currentLapNum = 10
    box = tick(m)
    assert box["type"] == "modular_stitched" and "box this lap" in box["text"]
    m.lap_history[0] = laps(90.0, 91.4)
    m2, me2, _a, _b = manager()
    m2.lap_history[0] = laps(90.0, 91.4)
    me2.m_currentLapNum, me2.m_lapDistance = 3, 2600.0                       # too far into the lap: old news
    assert (tick(m2) or {}).get("badge") != "PACE"


# ----------------------------------------------------------------------------- second batch: rivals, DRS, owed stop
def rival(position, compound="medium", tyre_age=4, penalties=0, lap_dist=-1.0, total_dist=0.0, **kw):
    return dict(car(position, **kw), compound=compound, tyre_age=tyre_age, penalties=penalties, lap_dist=lap_dist,
                total_dist=total_dist)


def test_the_gap_call_tells_a_nearby_rivals_tyres_once():
    cars = {0: car(5), 1: rival(4, compound="soft"), 2: rival(6, tyre_age=12)}
    out = keys(at_line(4, cars=cars).but(lap_dist=100.0), at_line(4, gap_ahead=2.0, cars=cars),
               at_line(6, gap_ahead=1.8, cars=cars), at_line(8, gap_ahead=6.0, gap_behind=2.0, cars=cars),
               at_line(10, gap_ahead=6.0, gap_behind=1.9, cars=cars))
    assert out == [["gap_ahead_2_0", "ahead_on_soft"], ["gap_ahead_1_8"], ["gap_behind_2_0", "behind_tyres_older"],
                   ["gap_behind_1_9"]]
    far = keys(at_line(4, cars=cars).but(lap_dist=100.0), at_line(4, gap_ahead=5.0, cars=cars))
    assert far == [["gap_ahead_5_0"]]                                    # too far away for his tyres to matter


def test_in_a_fight_the_rivals_tyres_come_before_the_tip_and_again_after_his_stop():
    cars = {0: car(5), 1: rival(4, compound="hard"), 2: car(6)}
    stopped = {0: car(5), 1: rival(4, compound="soft", pit_stops=1), 2: car(6)}
    out = keys(at_line(4, cars=cars).but(lap_dist=100.0), at_line(4, gap_ahead=0.8, cars=cars),
               at_line(6, gap_ahead=0.7, cars=cars), at_line(8, gap_ahead=0.9, cars=stopped))
    assert out == [["gap_ahead_0_8", "ahead_on_hard"], ["gap_ahead_0_7", "attack_v1"], ["gap_ahead_0_9", "ahead_on_soft"]]


def test_before_2026_rules_the_fight_calls_say_drs():
    out = keys(at_line(4, drs=True).but(lap_dist=100.0), at_line(4, gap_ahead=0.8, drs=True),
               at_line(5, gap_ahead=5.0, gap_behind=0.6, drs=True), at_line(7, gap_ahead=1.4, drs=True))
    assert out == [["gap_ahead_drs_0_8", "attack_drs"], ["gap_behind_0_6", "defend_drs"], ["gap_ahead_1_4"]]


def test_a_lapped_car_just_ahead_on_track_is_traffic():
    me = race(lap=10, lap_dist=2000.0, total_dist=47000.0)
    lapped = {0: car(5), 1: car(4), 3: rival(15, lap_dist=2100.0, total_dist=42100.0)}
    assert keys(me.but(cars=lapped), me.but(t=1001.0, cars=lapped), me.but(t=1040.0, cars=lapped)) == [["traffic_v1"]]
    racing = {0: car(5), 1: car(4), 3: rival(6, lap_dist=2100.0, total_dist=47100.0)}       # ahead on track, same lap
    far = {0: car(5), 1: car(4), 3: rival(15, lap_dist=2600.0, total_dist=42600.0)}
    in_pit = {0: car(5), 1: car(4), 3: rival(15, lap_dist=2100.0, total_dist=42100.0, pit_status=1)}
    for other in (racing, far, in_pit):
        assert keys(me.but(cars=other), me.but(t=1001.0, cars=other)) == []


def test_a_penalty_on_the_car_ahead_or_behind_is_passed_on_once():
    cars = {0: car(5), 1: rival(4, penalties=5), 2: rival(6, penalties=10)}
    near = race(cars=cars, gap_ahead=6.0, gap_behind=3.0)
    assert keys(near, near.but(t=1001.0), near.but(t=1030.0)) == [["rival_pen_ahead_5"], ["rival_pen_behind"]]
    assert keys(race(cars=cars, gap_ahead=14.0, gap_behind=8.0)) == []            # out of reach either way


def test_the_planned_stop_not_made_is_chased_and_not_called_off():
    def lap(n, **kw):
        return race(t=1000.0 + n * 90, lap=n, lap_dist=1000.0, pit_ideal=8, pit_latest=10, tyre_age=n - 1, **kw)
    said = [c.keys for c in calls(lap(10), lap(11), lap(12), lap(18), lap(19)) if c.situation.id.startswith("pit_")]
    assert said == [["pit_window_last"], ["pit_window_missed"], ["pit_must_stop"]]
    worn = (46.0, 44.0, 40.0, 40.0)
    ids = [c.situation.id for c in calls(lap(18, wear=worn), lap(19, wear=worn))]
    assert "pit_must_stop" in ids and "pit_stay_out" not in ids
    done = [c.situation.id for c in calls(lap(11, pit_stops=1), lap(18, pit_stops=1))]
    assert "pit_window_missed" not in done and "pit_must_stop" not in done


def test_a_time_penalty_is_served_at_the_stop():
    assert keys(race(penalties_s=5), race(t=1001.0, penalties_s=5, pit_status=1)) == [["pit_entry", "pen_serve_stop"]]


def test_yellow_flag_names_the_first_sector_we_reach():
    out = keys(race(), race(t=1001.0, yellow_sectors=(2,)), race(t=1002.0, yellow_sectors=(2,)), race(t=1003.0),
               race(t=1007.0))
    assert out == [["flag_yellow_s2"], ["flag_clear"]]
    assert keys(race(sector=3), race(t=1001.0, sector=3, yellow_sectors=(1, 2))) == [["flag_yellow_s1"]]
    assert keys(race(sector=2), race(t=1001.0, sector=2, yellow_sectors=(1, 2))) == [["flag_yellow_s2"]]
    assert keys(race(sc=1), race(t=1001.0, sc=1, yellow_sectors=(1, 2, 3))) == []           # the safety car call covers it


def test_a_spin_is_called_but_a_slow_corner_and_the_pit_lane_are_not():
    fast = race(speed=250, throttle=1.0, steer=0.0, brake=0.0)
    assert keys(fast, fast.but(t=1001.0, speed=140), fast.but(t=1002.0, speed=60), fast.but(t=1003.0, speed=12),
                fast.but(t=1004.0, speed=0), fast.but(t=1006.0, speed=40), fast.but(t=1007.0, speed=10)) == [["car_spin"]]
    assert keys(fast, fast.but(t=1002.0, speed=45), fast.but(t=1004.0, speed=180)) == []
    assert keys(fast, fast.but(t=1002.0, speed=60, pit_status=1), fast.but(t=1004.0, speed=0, pit_status=2)) == [["pit_entry"]]
    assert keys(fast, fast.but(t=1002.0, speed=60, sc=3), fast.but(t=1003.0, speed=0, sc=3)) == [["formation_lap"]]


def test_questions_are_answered_with_drs_before_2026_rules():
    from state_mgmt import engineer_brain as b
    snap = {"group": "race", "position": 3, "gap_ahead_s": 0.8, "laps": []}
    assert b.answer("catch", snap)["keys"] == ["gap_ahead_0_8", "qa_tip_overtake"]
    assert b.answer("catch", dict(snap, drs=True))["keys"] == ["gap_ahead_drs_0_8", "qa_tip_drs"]
    assert b.answer("gap", dict(snap, drs=True))["keys"] == ["gap_ahead_drs_0_8"]
    assert b.answer("gap", dict(snap, drs=True, gap_ahead_s=1.6))["keys"] == ["gap_ahead_1_6"]


def test_snapshot_reads_the_rules_the_yellow_sectors_and_the_rivals_tyres():
    from radio import snapshot
    m, _me, ahead, _behind = manager()
    assert snapshot.take(m).drs is False and snapshot.take(m).yellow_sectors == ()
    m.car_telemetry2 = NS(m_carTelemetry2Data=[NS(m_2026Regulations=0)] * 3)
    m.session.m_numMarshalZones, m.session.m_sector2LapDistanceStart, m.session.m_sector3LapDistanceStart = 3, 1700.0, 3400.0
    m.session.m_marshalZones = [NS(m_zoneStart=0.0, m_zoneFlag=0), NS(m_zoneStart=0.4, m_zoneFlag=3), NS(m_zoneStart=0.8, m_zoneFlag=1)]
    m.car_status = NS(m_carStatusData=[NS(m_tyresAgeLaps=4, m_visualTyreCompound=17), NS(m_tyresAgeLaps=11, m_visualTyreCompound=16),
                                       NS(m_tyresAgeLaps=2, m_visualTyreCompound=18)])
    ahead.m_penalties = 5
    s = snapshot.take(m)
    assert s.drs is True and s.yellow_sectors == (2,)
    assert (s.cars[1]["compound"], s.cars[1]["tyre_age"], s.cars[1]["penalties"]) == ("soft", 11, 5)
    assert s.cars[2]["compound"] == "hard" and s.compound == "medium"
    m.car_telemetry2 = NS(m_carTelemetry2Data=[NS(m_2026Regulations=1)] * 3)
    assert snapshot.take(m).drs is False


def test_numbers_are_said_only_when_a_sentence_holds_exactly_that_number():
    # the gap is the measured one to a tenth; the change is the difference between the two measured gaps
    out = keys(at_line(4, gap_ahead=1.62).but(lap_dist=100.0), at_line(4, gap_ahead=1.62), at_line(5, gap_ahead=1.44),
               at_line(6, gap_ahead=1.31))
    assert out == [["gap_ahead_1_6"], ["gap_ahead_1_3", "gap_down_1"]]            # 1.4 -> 1.3, not 1.6 -> 1.3
    # a jump there is no sentence for is not rounded down to the biggest one
    out = keys(at_line(4, gap_ahead=4.0).but(lap_dist=100.0), at_line(4, gap_ahead=4.0), at_line(5, gap_ahead=4.0),
               at_line(6, gap_ahead=1.6))
    assert out == [["gap_ahead_4_0"], ["gap_ahead_1_6"]]
    # closer than the smallest sentence (side by side): the tip without a wrong number
    out = keys(at_line(4, gap_ahead=0.08).but(lap_dist=100.0), at_line(4, gap_ahead=0.08))
    assert out == [["attack_v1"]]
    out = keys(at_line(4, gap_ahead=5.0, gap_behind=0.1).but(lap_dist=100.0), at_line(4, gap_ahead=5.0, gap_behind=0.1))
    assert out == [["defend_v1"]]
    # more places on lap one than there are sentences: the position only
    start = race(lap=1, grid=20, position=7)
    assert keys(start, start.but(t=1001.0, lap=2)) == [["pos_now_7"]]


def test_the_attack_call_says_where_we_gain_on_the_car_ahead():
    def lap(n, deltas, gap=0.8, **kw):
        return at_line(n, gap_ahead=gap, sector_deltas=lambda: deltas, **kw)
    gain, lose, level, faster = (0.05, -0.21, 0.02), (0.12, 0.30, 0.08), (0.02, -0.03, 0.01), (-0.10, -0.20, -0.06)
    out = keys(lap(4, gain).but(lap_dist=100.0), lap(4, gain), lap(5, gain), lap(6, gain), lap(7, lose), lap(8, gain), lap(9, gain))
    assert out == [["gap_ahead_0_8", "sector_best_2"],        # the sector we gain the most in
                   ["gap_ahead_0_8"],                         # odd lap, nothing new
                   ["gap_ahead_0_8", "attack_v1"],            # same note within four laps: the tip instead
                   ["gap_ahead_0_8", "sector_weak_2"],        # we gain nowhere now: where we lose the most
                   ["gap_ahead_0_8", "attack_v2"],            # a sector note the lap before: not again yet
                   ["gap_ahead_0_8", "sector_best_2"]]
    assert keys(lap(4, faster).but(lap_dist=100.0), lap(4, faster)) == [["gap_ahead_0_8", "qa_sector_faster"]]
    assert keys(lap(4, level).but(lap_dist=100.0), lap(4, level)) == [["gap_ahead_0_8", "attack_v1"]]
    assert keys(lap(4, None).but(lap_dist=100.0), lap(4, None)) == [["gap_ahead_0_8", "attack_v1"]]
    # chasing within three seconds gets it too, further back does not
    assert keys(lap(4, gain, gap=2.2).but(lap_dist=100.0), lap(4, gain, gap=2.2)) == [["gap_ahead_2_2", "sector_best_2"]]
    assert keys(lap(4, gain, gap=5.0).but(lap_dist=100.0), lap(4, gain, gap=5.0)) == [["gap_ahead_5_0"]]


def test_manager_compares_sectors_with_the_car_ahead_on_the_last_lap_both_finished():
    def history(*laps):
        rows = [NS(m_lapTimeInMS=sum(l), m_sector1TimeMSPart=l[0], m_sector1TimeMinutes=0, m_sector2TimeMSPart=l[1],
                   m_sector2TimeMinutes=0, m_sector3TimeMSPart=l[2], m_sector3TimeMinutes=0, m_lapValidBitFlags=15) for l in laps]
        return NS(m_numLaps=len(rows), m_lapHistoryData=rows)
    m, me, _ahead, _behind = manager()
    assert m.radio_sector_deltas_ahead() is None                         # no history yet
    m.session_history = {0: history((30000, 31000, 29000), (30100, 30800, 29050)),
                         1: history((30050, 31000, 29100), (30000, 31000, 29000))}
    me.m_currentLapNum = 3
    assert m.radio_sector_deltas_ahead() == (0.1, -0.2, 0.05)            # lap 2, ours minus his
    m._lap_flags[2] = {"sc": True, "pit": False}
    assert m.radio_sector_deltas_ahead() is None                         # a safety car lap says nothing about pace
    m._lap_flags[2] = {"sc": False, "pit": False}
    m.session_history[1] = history((30050, 31000, 29100), (30000, 31000, 52000))
    assert m.radio_sector_deltas_ahead() is None                         # his pit stop: not pace either
    me.m_carPosition = 1
    assert m.radio_sector_deltas_ahead() is None                         # nobody ahead


def test_every_position_of_the_grid_has_its_own_sentences_and_none_is_rounded():
    from radio.words import GRID
    for n in range(1, GRID + 1):
        for key in (f"pos_now_{n}", f"pit_rejoin_{n}", f"finish_p{n}", f"practice_rank_{n}"):
            assert lines.exists(key), key
    for n in (1, 2, 9, 14, 22):                       # the position said is the position held
        finish = race(position=n, grid=n)
        assert keys(finish, finish.but(t=1001.0, result_status=3))[0][0] == f"finish_p{n}"
    out_lap = keys(race(), race(t=1001.0, pit_status=1), race(t=1025.0, pit_stops=1, tyre_age=0, position=17))
    assert out_lap == [["pit_entry"], ["pit_exit_medium", "pos_now_17"]]
    # a place beyond the sentences we have: no position is said rather than the nearest one
    far = keys(race(), race(t=1001.0, pit_status=1), race(t=1025.0, pit_stops=1, tyre_age=0, position=24))
    assert far == [["pit_entry"], ["pit_exit_medium"]]
    assert keys(race(position=23), race(t=1001.0, position=23, result_status=3)) == []



def test_manager_talks_about_slow_laps_through_a_whole_race():
    """The live lap history of a car used to stop growing at 12 laps, and with it these calls."""
    m, me, _ahead, _behind = manager()
    said = []
    for lap in range(8, 29, 5):                              # laps 8, 13, 18, 23 and 28 are 1.3 s slower
        m.lap_history[0] = [{"lap": n, "time_ms": 91300 if n == lap else 90000, "flags": {}}
                            for n in range(max(1, lap - 11), lap + 1)]        # the last 12 laps
        me.m_currentLapNum, me.m_lapDistance = lap + 1, 900.0
        ev = tick(m)
        if ev and ev["badge"] == "PACE" and ev["title"] not in said:
            said.append(ev["title"])
    assert said == [f"Lap {n}: off the pace" for n in (8, 13, 18, 23, 28)]
