"""
Write docs/ENGINEER_VOICE_LINES.md: every line the race engineer can say, where it comes from
and when it is used. Generated from the sources so it never drifts:

  backend/data/voice/manifest.json       fixed radio clips
  backend/data/voice/modular_rules.json  "prefix + number + suffix" radio templates
  backend/radio/lines/*.py               every sentence, by topic (english + korean)
  backend/radio/situations/*.py          the situation calls: when each is made, its priority and an example
  backend/state_mgmt/engineer_brain.py   which sentences answer a question, debrief a lap, brief the race
  backend/state_mgmt/manager.py          which clips the live triggers actually emit

Run after changing any of them:  python tools/gen_voice_lines_md.py
"""
import json
import os
import re
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "backend")
VOICE = os.path.join(BACKEND, "data", "voice")
OUT = os.path.join(ROOT, "docs", "ENGINEER_VOICE_LINES.md")
sys.path.insert(0, BACKEND)
from state_mgmt import engineer_brain as brain  # noqa: E402
from radio import lines as radio_lines, situations as radio_situations  # noqa: E402
from radio.calls import COLOUR, CRITICAL, IMPORTANT, NORMAL, URGENT  # noqa: E402


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def count_mp3(folder):
    return sum(f.endswith(".mp3") for _, _, files in os.walk(os.path.join(VOICE, folder)) for f in files)


manifest = json.load(open(os.path.join(VOICE, "manifest.json"), encoding="utf-8"))["clips"]
templates = json.load(open(os.path.join(VOICE, "modular_rules.json"), encoding="utf-8"))["templates"]
manager_src = open(os.path.join(BACKEND, "state_mgmt", "manager.py"), encoding="utf-8").read()
emitted = set(re.findall(r'emit_event\("([a-z0-9_]+)"', manager_src))
plan_src = re.search(r"SESSION_RADIO_PLAN = \{(.*?)\n    \}", manager_src, re.S)
plans = dict(re.findall(r'"(\w+)": \{([^}]*)\}', plan_src.group(1))) if plan_src else {}

L = []
w = L.append
w("# 엔지니어 무전 문구 목록")
w("")
w("> 이 문서는 `python tools/gen_voice_lines_md.py`로 자동 생성됩니다. 문구를 고칠 때는 아래 원본을 고친 뒤 다시 생성하세요.")
w("> 원본: `backend/radio/lines/` · `backend/radio/situations/` · `backend/data/voice/manifest.json` · `modular_rules.json` · "
  "`backend/state_mgmt/engineer_brain.py` · `manager.py`")
w("")
w("음성은 모두 미리 만들어 둔 mp3입니다(실시간 TTS 아님). 현재 음성은 Red Bull 엔지니어 한 명뿐입니다.")
w("")

# ------------------------------------------------------------------ 1. when
w("## 1. 언제 무엇을 말하나")
w("")
w("무전과 무전 사이는 최소 6초이고, 앞 무전이 끝난 뒤 1초는 기다립니다. 같은 조건은 한 번만 말합니다(조건마다 랩당/스틴트당/세션당). "
  "타임 트라이얼은 퀄리파잉과 같은 무전을 씁니다.")
w("")
w("무전은 두 갈래입니다. **상황 콜**(8장)은 레이스 중 벌어지는 일에 반응합니다: 출발, 순위 변동, 앞·뒤차 갭, 피트, 세이프티카·깃발, "
  "페널티, 차량 상태, 날씨, 남은 랩, 피니시, 퀄리파잉 컷. **분석 무전**(아래 표)은 랩을 마친 뒤 데이터를 분석해 말합니다: "
  "랩 디브리프, 셋업 조언, 타이어 마모·전략. 급한 상황 콜(세이프티카, 피트인, 깃발, 페널티)은 말하던 무전을 끊고 나가고, "
  "나머지는 중요한 순서대로 차례를 기다립니다. 구조와 규칙은 `backend/radio/README.md`.")
w("")
if plans:
    w("| 세션 | 분석 무전 | 상황 콜 (8장) |")
    w("|---|---|---|")
    topic_title = {m.FOLDER: m.TITLE for m in radio_lines.MODULES}
    names = {"lap_debrief": "랩 디브리프(잃은 시간·섹터·코너·원인)", "setup": "셋업 조언", "stint": "롱런 타이어 수명",
             "tyre_deg": "타이어 마모", "race_pace": "느려진 랩(시간 잃은 코너, 닳은 타이어면 피트인 콜)", "box": "피트 창/피트인",
             "gap": "앞차 갭", "race_brief": "레이스 전 셋업 브리핑", "tyre_report": "랩당 타이어 마모·전략"}
    for sess, body in plans.items():
        keys = re.findall(r'"(\w+)"', body)
        topics = [topic_title[m.TOPIC] for m in radio_situations.MODULES if any(sess in sit.sessions for sit in m.SITUATIONS)]
        w(f"| {sess} | {', '.join(names.get(k, k) for k in keys)} | {', '.join(topics)} |")
    w("")
w("| 무전 | 나오는 조건 |")
w("|---|---|")
w("| 라디오 체크 | 세션 시작 시 1회 |")
w("| 랩 디브리프 (프랙티스) | 깨끗한 랩(피트·SC 제외, 베스트의 107% 이내)을 마친 뒤 다음 랩 150~1200 m에서 1회. "
  "베스트 랩보다 0.4초 이상 느리거나 한 섹터에서 0.3초 이상 잃었을 때만: 몇 초 느렸는지 + 가장 많이 잃은 코너 + 원인. "
  "개인 베스트면 '베스트 랩' + 현재 타임시트 순위. 첫 기록 랩은 타임시트 순위만. "
  "트랙 리밋으로 삭제된 랩은 베스트가 될 뻔했을 때만 '랩 삭제' |")
w("| 랩 디브리프 (퀄리파잉) | 매 푸시 랩 뒤 같은 구간에서 1회: 베스트면 '베스트 랩', 0.1초 이내면 '베스트 페이스', "
  "아니면 몇 초 느렸는지 + 가장 많이 잃은 섹터(0.1초 이상) + 코너 + 원인. 같은 코너가 직전 랩에 이어 또 가장 많이 잃으면 "
  "'그 코너에 집중하세요'. 첫 푸시 랩과 베스트 랩 뒤에는 순위 + 1위와의 차이. 삭제된 랩은 '랩 삭제'(트랙 리밋) |")
w("| 삭제된 랩 (트랙 리밋) | 랩 도중 게임이 랩을 무효로 표시하면 그 랩은 베스트·비교 기준에서 빠짐 |")
w("| 시간 잃은 코너 찾기 | 두 랩의 거리별 시간 차이를 코너마다 나눔(코너는 앞 코너 에이펙스와의 중간부터 다음 코너 에이펙스와의 "
  "중간까지, 킹크는 앞 코너에 포함). 0.1초 이상 잃은 코너만 이름을 말함. 원인: 브레이킹 지점 8 m 이상 늦음/이름, "
  "아니면 코너 최저 속도 4 km/h 이상 낮음, 아니면 탈출 속도 4 km/h 이상 낮음. 공식 코너 정의가 있는 24개 서킷은 공식 턴 번호, "
  "리버스 3개·마드리드는 오버레이 TURN 표시와 같은 학습 코너 맵(없으면 첫 깨끗한 랩의 스티어링으로 학습)을 씀 |")
w("| 느려진 랩 (레이스) | 다음 랩 첫 1500 m 안에서, 3랩에 한 번까지. 직전 랩 대비 +1.0~3.0초: 타이어가 35% 이상 닳았으면 피트인 콜, "
  "아니면 시간 잃은 코너와 원인(없으면 '리셋하라'). 3초 이상은 스핀·사고로 보고 말하지 않음. +0.45~1.0초 → 시간 잃은 코너와 원인"
  "(0.15초 이상 잃은 코너가 있을 때만, 없으면 말하지 않음). 마지막 랩에는 말하지 않음. 빨라진 랩은 8장 '레이스 페이스'. SC/VSC·피트 랩은 제외 |")
w("| 타이어 마모 | 랩당 마모율 5% 이상 / 10% 이상, 장착 컴파운드별 문장(소프트·미디엄·하드·인터·풀 웨트). "
  "스틴트당 각각 1회, 그 세트로 2랩을 마친 뒤부터. 레이스 마지막 랩에는 말하지 않음 |")
w("| 피트 콜 · 갭 | 8장 '피트 전략·피트스톱', '갭·배틀' |")
w("| 셋업 조언 (프랙티스) | 2랩 이후, 150~3000 m 구간(디브리프 다음), 랩당 최대 1회. 타이어 온도·마모 규칙 먼저, "
  "그다음 가장 빠른 차와의 비교(다운포스·밸런스·트랙션, 4장). 같은 조언은 4랩에 한 번 |")
w("| 롱런 타이어 수명 (프랙티스) | 같은 세트로 3랩 이상, 3랩마다 1회: 랩당 마모율 + 이 마모율이면 몇 랩 버티는지(45%까지, "
  "5~40랩, 그 밖은 '40랩 넘게' / '5랩도 못 버팀') |")
w("| 레이스 전 셋업 브리핑 | 레이스 세션, 라디오 체크 다음, 출발 전(1랩·랩 타이머 0)에 1회. 트랙 온도·날씨·강수 확률 (6장) |")
w("| 랩당 타이어 마모·전략 | 레이스, 출발선 뒤 700~1500 m. 이 세트의 랩당 마모율을 스틴트 3랩마다(3·6·9랩째) 말하고, "
  "피트 윈도우 전에 45%에 닿을 것 같으면 그 랩에 바로 전략 무전을 덧붙임(3랩에 한 번). 세이프티카 중, 마지막 랩, "
  "같은 랩에 타이어 마모 무전이 이미 나왔을 때는 말하지 않음 (6장) |")
w("| 질문 답변 | 대시보드 '엔지니어에게 질문'에서 물어볼 때 |")
w("")

# ------------------------------------------------------------------ 2. fixed clips
w(f"## 2. 고정 무전 클립 ({len(manifest)}개)")
w("")
w("`backend/data/voice/clips/`. **자동**은 위 조건에서 실제로 나오는 클립, **—** 는 지금은 자동으로 나오지 않는 클립입니다"
  "(갭은 3장의 숫자 문장으로 대체됨).")
w("")
w("| 자동 | id | 상황 | 문장 |")
w("|---|---|---|---|")
for c in manifest:
    w(f"| {'자동' if c['id'] in emitted else '—'} | `{c['id']}` | {cell(c.get('scenario', ''))} | {cell(c['text'])} |")
w("")

# ------------------------------------------------------------------ 3. stitched
live_templates = {"gap_ahead", "pace_drop_box"}
w("## 3. 숫자가 들어가는 무전")
w("")
w("숫자만 바꿔 말하는 문장입니다. 값별로 미리 만든 문장 파일(`phrases/`)이 있으면 그것을, 없으면 앞·숫자·뒤 조각(`segments/`)을 이어 붙여 재생합니다.")
w("")
w("| 자동 | 템플릿 | 문장 |")
w("|---|---|---|")
for name, t in templates.items():
    pat = t["prefix"]["text"] + t["number_pattern"] + t["suffix"]["text"]
    if "overtake_suffix" in t:
        pat += f" / (1초 미만) {t['prefix']['text']}{t['number_pattern']}{t['overtake_suffix']['text']}"
    w(f"| {'자동' if name in live_templates else '—'} | `{name}` | {cell(pat)} |")
w("")
phr = OrderedDict()
pdir = os.path.join(VOICE, "phrases")
for f in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
    m = re.match(r"([a-z_]+?)_(\d+(?:_\d+)?)\.mp3$", f)
    if m:
        phr.setdefault(m.group(1), []).append(float(m.group(2).replace("_", ".")))
w("| 값별 문장 파일 (`phrases/`) | 개수 | 값 범위 |")
w("|---|---|---|")
unit = {}
for k, vals in phr.items():
    vals.sort()
    w(f"| `{k}_*` | {len(vals)} | {vals[0]:g} ~ {vals[-1]:g}{unit.get(k, ' 초')} |")
w("")
if count_mp3("segments") == 0:
    w("> `segments/`(앞·숫자·뒤 조각) 폴더는 현재 비어 있습니다. 그래서 위 범위를 벗어난 값"
      "(예: 페이스 급락이 범위 최댓값보다 큰 경우)은 자막은 정상으로 표시되지만 음성은 `radio_check` 클립으로 대신 재생됩니다.")
    w("")

# ------------------------------------------------------------------ 4. setup
cond = {
    "setup_tyres_hot": "4바퀴 표면 온도 평균 > 105 °C",
    "setup_tyres_cold": "4바퀴 표면 온도 평균 < 85 °C",
    "setup_fronts_hot": "앞이 뒤보다 8 °C 이상 높고 앞 > 100 °C",
    "setup_rears_hot": "뒤가 앞보다 8 °C 이상 높고 뒤 > 100 °C",
    "setup_front_limited": "앞 마모율 ≥ 1%/랩이고 뒤의 1.3배 이상",
    "setup_rear_limited": "뒤 마모율 ≥ 1%/랩이고 앞의 1.3배 이상",
    "setup_balance_ok": "위 조건에 모두 해당하지 않음(질문했을 때만 답함)",
    "setup_understeer": "가장 빠른 차와 비교: 앞이 뜨겁거나 앞 마모가 크고, 중속 코너 에이펙스가 느린 신호 중 2개 이상",
    "setup_oversteer": "가장 빠른 차와 비교: 뒤가 뜨겁거나 뒤 마모가 크고, 저속 코너 탈출이 느린 신호 중 2개 이상",
    "setup_traction": "저속 코너 탈출이 4 km/h 이상 느리고 에이펙스보다 탈출 손실이 큼",
    "setup_more_downforce": "직선 최고 속도 +5 km/h 이상인데 중·고속 코너 에이펙스 −3 km/h 이하",
    "setup_less_downforce": "직선 최고 속도 −5 km/h 이하인데 중·고속 코너는 비슷함",
}
w(f"## 4. 셋업 조언 ({len(brain.SETUP_TEXT)}개)")
w("")
w("`backend/data/voice/setup/`. 타이어 규칙은 최근 깨끗한 2랩 평균으로, 비교 규칙은 내 베스트 랩과 가장 빠른 차의 베스트 랩으로 "
  "판단합니다(프랙티스 셋업 분석 카드와 같은 계산). 기준은 `docs/SETUP_GUIDE.md`.")
w("")
w("| key | 조건 | 영어 | 한국어 |")
w("|---|---|---|---|")
for k, (en, ko) in brain.SETUP_TEXT.items():
    w(f"| `{k}` | {cell(cond.get(k, ''))} | {cell(en)} | {cell(ko)} |")
w("")

# ------------------------------------------------------------------ 5. Q&A
w("## 5. 질문 답변")
w("")
w("### 5-1. 질문 프리셋과 인식 키워드")
w("")
w("질문 문장에 아래 키워드가 들어 있으면 해당 주제로 답합니다(위에서부터 먼저 맞는 것).")
w("")
kw = dict(brain.INTENTS)
w("| 주제 | 프리셋 질문 (한국어 / English) | 인식 키워드 |")
w("|---|---|---|")
for p in brain.PRESET_QUESTIONS:
    w(f"| `{p['intent']}` | {cell(p['ko'])} / {cell(p['en'])} | {cell(', '.join(kw.get(p['intent'], [])))} |")
w("")
w(f"### 5-2. 고정 답변 ({len(brain.QA_TEXT)}개)")
w("")
w("| key | 영어 | 한국어 |")
w("|---|---|---|")
for k, (en, ko) in brain.QA_TEXT.items():
    w(f"| `{k}` | {cell(en)} | {cell(ko)} |")
w("")
groups = OrderedDict()
for k, v in brain.NUMBERED_TEXT.items():
    m = re.match(r"(.+?)_(\d+(?:_\d+)?)$", k)
    pat = f"{m.group(1)}_{{n}}" if m else k
    groups.setdefault(pat, []).append((m.group(2) if m else "", v))
w(f"### 5-3. 숫자가 들어가는 답변 ({len(brain.NUMBERED_TEXT)}개)")
w("")
w("값마다 문장 파일이 따로 있습니다(`backend/data/voice/qa/`). 표에는 첫 값과 마지막 값만 적었습니다.")
w("")
w("| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |")
w("|---|---|---|---|---|")
for pat, items in groups.items():
    first, last = items[0], items[-1]
    rng = first[0].replace("_", ".") + (f" ~ {last[0].replace('_', '.')}" if len(items) > 1 else "")
    ex_en = first[1][0] + (f" … {last[1][0]}" if len(items) > 1 else "")
    ex_ko = first[1][1] + (f" … {last[1][1]}" if len(items) > 1 else "")
    w(f"| `{pat}` | {len(items)} | {rng} | {cell(ex_en)} | {cell(ex_ko)} |")
w("")
w("답변에는 3장의 갭 문장과 7장의 코너 문장도 섞여 나옵니다(예: \"가장 많이 잃은 곳은 5번 코너입니다\" + \"그 코너에서 브레이킹이 늦었습니다\").")
w("")

# ------------------------------------------------------------------ 6. race radio
race_fixed = {k: v for k, v in brain.RACE_TEXT.items() if not re.search(r"_\d+(?:_\d+)?$", k)}
race_groups = OrderedDict()
for k, v in brain.RACE_TEXT.items():
    m = re.match(r"(.+?)_(\d+(?:_\d+)?)$", k)
    if m:
        race_groups.setdefault(f"{m.group(1)}_{{n}}", []).append((m.group(2), v))
w(f"## 6. 레이스 무전 ({len(brain.RACE_TEXT)}개)")
w("")
w("레이스 시작 전 셋업 브리핑(트랙 온도·날씨), 랩마다 타이어 마모율, 피트 윈도우 전 타이어 전략 무전입니다. "
  "규칙은 `docs/SETUP_GUIDE.md` 6~7장, 코드는 `engineer_brain.race_brief` / `tyre_report`입니다.")
w("")
w("| key | 영어 | 한국어 |")
w("|---|---|---|")
for k, (en, ko) in race_fixed.items():
    w(f"| `{k}` | {cell(en)} | {cell(ko)} |")
w("")
w("| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |")
w("|---|---|---|---|---|")
for pat, items in race_groups.items():
    first, last = items[0], items[-1]
    rng = first[0].replace("_", ".") + f" ~ {last[0].replace('_', '.')}"
    w(f"| `{pat}` | {len(items)} | {rng} | {cell(first[1][0] + ' … ' + last[1][0])} | {cell(first[1][1] + ' … ' + last[1][1])} |")
w("")

# ------------------------------------------------------------------ 7. lap debrief
deb_fixed = {k: v for k, v in brain.DEBRIEF_TEXT.items() if not re.search(r"_\d+$", k)}
deb_groups = OrderedDict()
for k, v in brain.DEBRIEF_TEXT.items():
    m = re.match(r"(.+?)_(\d+)$", k)
    if m:
        deb_groups.setdefault(f"{m.group(1)}_{{n}}", []).append((m.group(2), v))
w(f"## 7. 랩 디브리프 무전 ({len(brain.DEBRIEF_TEXT)}개)")
w("")
w("랩을 마친 뒤 베스트 랩보다 몇 초 느렸는지, 어느 섹터·코너에서 왜 잃었는지, 프랙티스 타임시트 순위와 롱런 타이어 수명입니다. "
  "여러 문장을 이어 붙여 말합니다(예: `lap_off_best_4` + `loss_sector_2` + `loss_turn_7` + `loss_cause_late`). "
  "코드는 `state_mgmt/lap_debrief.py`(분석)와 `engineer_brain.lap_debrief` / `stint_projection`(문장)입니다.")
w("")
w("| key | 영어 | 한국어 |")
w("|---|---|---|")
for k, (en, ko) in deb_fixed.items():
    w(f"| `{k}` | {cell(en)} | {cell(ko)} |")
w("")
w("| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |")
w("|---|---|---|---|---|")
for pat, items in deb_groups.items():
    first, last = items[0], items[-1]
    w(f"| `{pat}` | {len(items)} | {first[0]} ~ {last[0]} | {cell(first[1][0] + ' … ' + last[1][0])} | {cell(first[1][1] + ' … ' + last[1][1])} |")
w("")

# ------------------------------------------------------------------ 8. situation calls (backend/radio)
BAND = [(CRITICAL, "최우선"), (URGENT, "긴급"), (IMPORTANT, "중요"), (NORMAL, "보통"), (COLOUR, "분위기")]
SESSION_KO = {"practice": "P", "qualifying": "Q", "race": "R"}
line_modules = {m.FOLDER: m for m in radio_lines.MODULES}
n_sit = len(radio_situations.SITUATIONS)
n_new = sum(len(line_modules[m.TOPIC].LINES) for m in radio_situations.MODULES)
w(f"## 8. 상황 콜 ({n_sit}개 상황, 문장 {n_new}개)")
w("")
w("레이스 중 벌어지는 일에 반응하는 무전입니다. 감지 코드는 `backend/radio/situations/<주제>.py`, 문장은 "
  "`backend/radio/lines/<주제>.py`, 음성 파일은 `backend/data/voice/<주제>/`에 있습니다. "
  "우선순위 **최우선·긴급**은 말하던 무전을 끊고 나가고, **중요**는 분석 무전보다 먼저, **보통·분위기**는 다른 할 말이 없을 때 나갑니다. "
  "긴급 미만은 직선(스로틀 90% 이상, 핸들 중립)에서 시작하고, 유효 시간 안에 차례가 오지 않으면 버립니다. "
  "`_v1`·`_v2`로 끝나는 문장은 같은 무전의 다른 표현으로, 돌아가며 씁니다.")
w("")
for mod in radio_situations.MODULES:
    lm = line_modules[mod.TOPIC]
    w(f"### 8-{radio_situations.MODULES.index(mod) + 1}. {lm.TITLE} (`{mod.TOPIC}`)")
    w("")
    w("| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |")
    w("|---|---|---|---|---|")
    for sit in mod.SITUATIONS:
        band = next(name for value, name in BAND if sit.priority >= value)
        example = radio_lines.join([radio_lines.variants(k)[0] for k in sit.sample])[0]
        w(f"| {cell(sit.ko)} (`{sit.id}`) | {band} | {' '.join(SESSION_KO[x] for x in sit.sessions)} | {cell(sit.when)} | {cell(example)} |")
    w("")
    fixed = {k: v for k, v in lm.LINES.items() if not re.search(r"\d$", k)}
    groups = OrderedDict()
    for k, v in lm.LINES.items():
        m = re.match(r"(.+?)_?(\d+(?:_\d+)?)$", k)
        if m and k not in fixed:
            groups.setdefault(re.sub(r"(\d+(?:_\d+)?)$", "{n}", k), []).append((m.group(2), v))
    for pat in [p for p, items in groups.items() if len(items) < 4]:      # variants and tiny sets: list them
        for num, v in groups.pop(pat):
            fixed[pat.replace("{n}", num)] = v
    w("| key | 영어 | 한국어 |")
    w("|---|---|---|")
    for k in lm.LINES:
        if k in fixed:
            w(f"| `{k}` | {cell(fixed[k][0])} | {cell(fixed[k][1])} |")
    w("")
    if groups:
        w("| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |")
        w("|---|---|---|---|---|")
        for pat, items in groups.items():
            first, last = items[0], items[-1]
            rng = first[0].replace("_", ".") + f" ~ {last[0].replace('_', '.')}"
            w(f"| `{pat}` | {len(items)} | {rng} | {cell(first[1][0] + ' … ' + last[1][0])} | {cell(first[1][1] + ' … ' + last[1][1])} |")
        w("")

# ------------------------------------------------------------------ 9. files
w("## 9. 파일 위치")
w("")
w("| 폴더 | 파일 수 | 내용 |")
w("|---|---|---|")
for folder, desc in [("clips", "2장 고정 무전"), ("phrases", "3장 값별 문장"), ("segments", "3장 이어 붙이기용 조각 (하위 폴더)"),
                     ("setup", "4장 셋업 조언"), ("qa", "5장 질문 답변"), ("race", "6장 레이스 무전"),
                     ("debrief", "7장 랩 디브리프 무전"),
                     *[(m.TOPIC, f"8장 {line_modules[m.TOPIC].TITLE}") for m in radio_situations.MODULES],
                     ("reference", "음성 학습용 원본 목소리")]:
    w(f"| `backend/data/voice/{folder}/` | {count_mp3(folder)} | {desc} |")
w("")
from radio import voices as radio_voices  # noqa: E402
not_baked = radio_voices.missing()
if not_baked:
    w(f"> 음성 파일이 아직 없는 문장 {len(not_baked)}개: 자막과 TV 오버레이 카드로만 나갑니다. "
      "굽는 방법은 `backend/radio/README.md`. 예: " + ", ".join(f"`{k}`" for k in not_baked[:8]) + (" …" if len(not_baked) > 8 else ""))
    w("")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(L))
print(f"wrote {OUT} ({len(L)} lines)")
