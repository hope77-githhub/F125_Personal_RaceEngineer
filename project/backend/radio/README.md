# 엔지니어 팀 무전 (`backend/radio`)

엔지니어가 **무슨 말을 하는지**(문구)와 **언제 하는지**(상황)를 한곳에 모은 폴더예요.
목소리와는 분리돼 있어서, 문구는 그대로 두고 목소리만 늘릴 수 있어요.

모든 문구와 나오는 조건을 표로 보려면 [`docs/ENGINEER_VOICE_LINES.md`](../../docs/ENGINEER_VOICE_LINES.md)를 보세요. 이 폴더에서 자동으로 만들어지는 문서예요.

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `lines/` | **무엇을 말하나.** 주제별 파일 하나에 문장(영어 + 한국어)이 들어 있어요. `start` `position` `gaps` `rivals` `pit` `pace` `flags` `penalties` `car` `weather` `progress` `finish` `qualifying` 그리고 기존 `debrief` `setup` `qa` `race` `phrases` `clips` |
| `situations/` | **언제 말하나.** `lines/`와 같은 이름의 파일이 그 주제의 상황을 감지해요. 상황마다 우선순위, 유효 시간, 나오는 조건 설명이 붙어 있어요 |
| `snapshot.py` | 게임 상태를 한 번에 읽은 값(순위, 갭, 타이어, 깃발, 연료 등). 감지기는 이 값만 봐요 |
| `director.py` | 지금 내보낼 무전 하나를 고르는 곳(우선순위, 간격, 중복 방지) |
| `calls.py` | 우선순위 단계와 `Situation` / `Call` 정의 |
| `voices.py` | 음성 팩(목소리별 파일 폴더) |
| `words.py` | 숫자를 말로 바꾸는 함수 |

레이스 전 브리핑, 랩 디브리프, 셋업 조언, 질문 답변의 판단 로직은 예전처럼 `state_mgmt/engineer_brain.py`와 `state_mgmt/manager.py`에 있고, 문장만 이 폴더에서 가져가요.

## 무전 한 번이 나가는 과정

1. `StateManager.evaluate_voice_triggers()`가 화면을 갱신할 때마다 `snapshot.take()`로 게임 상태를 읽어요.
2. `RadioDirector.observe()`가 모든 감지기에 "방금 전 상태"와 "지금 상태"를 보여 줘요. 감지기는 변화가 있으면 `say(상황, 문구...)`로 무전을 대기열에 넣어요.
3. `RadioDirector.take()`가 대기열에서 가장 중요한 무전을 하나 꺼내요.
4. 매니저가 문구를 음성 파일 주소로 바꿔 대시보드에 보내고, 대시보드가 차임 → 음성 순으로 재생하면서 TV 오버레이의 팀 라디오 카드에도 띄워요.

## 우선순위와 간격

| 단계 | 값 | 예 | 동작 |
|---|---|---|---|
| `CRITICAL` | 100 | 레드 플래그, 세이프티카, 피트인 콜, 체커 | 말하던 무전을 1.5초 뒤 끊고 바로 나가요 |
| `URGENT` | 85 | 옐로·블루 플래그, 페널티, 피트 레인, 비 시작 | 위와 같아요 |
| `IMPORTANT` | 70 | 순위 변동, 출발 결과, 손상, 비 예보 | 앞 무전이 끝나길 기다렸다가, 랩 디브리프·타이어 리포트보다 먼저 나가요 |
| `NORMAL` | 50 | 갭, 남은 랩, 연료, 배터리 | 앞 무전이 끝나고 다른 할 말이 없을 때 나가요 |
| `COLOUR` | 30 | 칭찬, 일정한 페이스, 앞뒤 여유 | 가장 나중이에요 |

* 무전과 무전 사이는 최소 6초이고, 앞 무전의 길이(단어 수로 추정)에 1초를 더한 만큼은 기다려요.
* `URGENT` 미만은 **직선에서만** 시작해요(스로틀 90% 이상, 핸들 중립). 4초 넘게 기다리면 그냥 나가요.
* 상황마다 유효 시간(`ttl`)이 있어서, 그 안에 차례가 오지 않으면 버려요. 지난 얘기는 하지 않아요.
* 같은 상황의 무전이 대기 중이면 새 것으로 바꿔요.
* `_v1`, `_v2`처럼 끝나는 문구는 같은 무전의 다른 표현이에요. 돌아가며 써서 같은 문장이 연달아 나오지 않아요.

## 문구 쓰는 규칙

실제 무전처럼 들리게 하고, 지금 목소리(GPT-SoVITS로 만든 음성)가 또렷하게 말할 수 있게 하려는 규칙이에요. 뒤쪽 네 가지는 구워 본 결과에서 나왔어요.

* 짧게, 중요한 정보를 먼저 말해요. 한 무전은 20단어 이하로 하고, 급한 콜은 핵심어를 두 번 말해요("Box, box", "Safety car, safety car").
* 드라이버 이름을 넣지 않아요. 플레이어가 어떤 드라이버든 될 수 있어요.
* 숫자는 글자로 써요("zero point three seconds"). 값마다 문장이 따로 있어요(`gap_behind_1_4`).
* 숫자는 게임에서 잰 값과 정확히 맞는 문장이 있을 때만 말해요(갭은 0.1초 단위로 반올림). 구워 둔 범위를 벗어난 값은 가까운 숫자로 바꿔 말하지 않고 그 문장을 빼요(예: 갭이 한 랩에 1.5초 넘게 변하면 변화량은 말하지 않음).
* 문장을 숫자로 끝내지 않아요. 순위처럼 숫자가 핵심이면 숫자 바로 뒤에서 문장을 끊고 다음 문장을 붙여요("Position seven. Keep it going."). "seven now"처럼 한 단어가 붙으면 뭉개져요.
* "tenths a lap"은 쓰지 않고 "zero point three seconds ... every lap"으로 써요.
* "wing"은 발음이 불분명해서 "downforce", "the front of the car"로 써요.
* 문장 첫 단어가 낯설거나 관사 없이 시작하면 뭉개지기 쉬워요("Formation lap." → "This is the formation lap.", "Track is clear." → "The track is clear.").
* 숫자 뒤에 붙이는 문장은 잘 구워지는 짧은 것을 써요("Keep it going.", "Keep it tidy."). "Plan your out lap."는 뭉개졌어요.

`tests/test_radio_situations.py`가 숫자·금지 단어·길이 규칙을 검사해요.

## 추가하는 방법

**문구 하나 추가**
1. `lines/<주제>.py`의 `LINES`에 `"키": ("영어", "한국어")`를 넣어요.
2. 음성을 구워요(아래).
3. `python tools/gen_voice_lines_md.py`로 문서를 다시 만들어요.

**상황 하나 추가**
1. `situations/<주제>.py`의 `SITUATIONS`에 `Situation(id, 영어 제목, 한국어 이름, 나오는 조건, 우선순위, 예시 문구)`를 넣어요.
2. 같은 파일의 `detect(s, p, mem, say)`에서 조건을 확인하고 `say("id", "문구 키", ...)`를 불러요. `s`는 지금, `p`는 직전 상태, `mem`은 세션 동안 유지되는 메모예요.
3. 필요한 값이 `snapshot.py`에 없으면 거기에 필드를 추가해요.
4. `tests/test_radio_situations.py`에 스냅숏 두세 개로 테스트를 써요.

**새 주제 추가**: `lines/`와 `situations/`에 같은 이름의 파일을 만들고 각 `__init__.py`의 `MODULES`에 넣어요.

**목소리 추가**
1. `voices.py`의 `VOICES`에 `"id": {"name": "...", "dir": "packs/id"}`를 넣어요.
2. `radio.lines.voice_files(everything=True)`가 주는 `{파일 경로: 영어 문장}`을 그 목소리로 구워 `backend/data/voice/packs/<id>/`에 같은 경로로 넣어요.
3. 아직 없는 문장은 기본 목소리(`gp`) 파일로 대신 재생돼요. `radio.voices.missing("id")`가 빠진 문장을 알려 줘요.

목소리 선택을 화면과 연결하는 부분(`line_url(key, voice)`에 선택한 목소리를 넘기는 것)은 아직 없어요. 두 번째 목소리를 만들 때 붙이면 돼요.

## 음성 굽기

음성은 실시간 합성이 아니라 미리 구운 mp3예요. GPT-SoVITS 폴더(저장소 밖)의 `bake_f125_voice.py`가 `engineer_brain.VOICE_LINES()`를 읽어, 파일이 없는 문장만 구워요.

```powershell
cd C:\Users\bijab\python\GPT-SoVITS
.\.venv-rocm\Scripts\python.exe bake_f125_voice.py --takes 5
```

* 문장마다 여러 번 만들어 Whisper가 가장 정확히 받아 적은 것을 남겨요. 결과는 `output/f125_bake_report.csv`에 점수와 함께 기록돼요.
* 문장을 고쳤으면 해당 mp3를 지우고 다시 돌리거나 `--force --only <파일 이름 일부>`로 구워요.
* 음성 파일이 없는 문장은 자막과 TV 오버레이 카드로만 나가요.

## 확인하는 방법

* **QA 화면**(시작 화면의 "QA 테스트" 탭 아래 "엔지니어 무전 상황"): 상황별 예시를 듣고, LIVE 대시보드로 보내 실제 무전처럼 재생해 볼 수 있어요.
* **테스트**: `python -m pytest backend/tests` (`test_radio_situations.py`: 문구 규칙, 디렉터, 상황별 시나리오. `test_voice_coverage.py`: 모든 문구에 음성 파일이 있는지)
* **API**: `GET /api/radio/catalog`(상황·문구·음성 유무), `POST /api/radio/test/{상황 id}`(예시 재생)

## 조정할 수 있는 값

| 값 | 위치 | 뜻 |
|---|---|---|
| `TYRE_REPORT_EVERY_LAPS = 3` | `state_mgmt/manager.py` | 레이스 타이어 마모율 리포트 주기(스틴트 랩 기준). 1이면 매 랩 |
| `RACE_PACE_EVERY_LAPS = 3` | 〃 | 느려진 랩 무전의 최소 간격(랩) |
| `PACE_DROP_TYRE_WEAR = 35` | 〃 | 이 마모(%) 이상일 때만 1초 넘게 느려진 랩을 타이어 탓으로 보고 피트인을 불러요 |
| `EVERY_LAPS = 2`, `BATTLE_S = 1.0` | `situations/gaps.py` | 배틀이 아닐 때 갭 무전 주기, 배틀로 보는 갭 |
| `WEAR_CLOSE = 38`, `WEAR_LIMIT = 45` | `situations/pit.py` | 피트 임박 / 피트인 콜 마모(%) |

## 아직 없는 것

* 상대 드라이버 이름("Leclerc ahead"). 이름마다 문장을 구워야 하고 발음 확인이 필요해요.
* 페널티 사유("충돌 때문", "피트 레인 과속"). 게임이 사유 번호를 보내 주지만 번호표(스펙 부록)가 `docs/`의 스펙 문서에 없어서 넣지 않았어요.
* 젖은 트랙이 말라 갈 때 슬릭으로 바꾸라는 콜. 게임 데이터에 노면 젖음 정도가 없어서 "비가 그쳤다"까지만 말해요.
* 엔진·기어박스·ERS 고장, 피트스톱 소요 시간, 언더컷 성공 여부, 레드 플래그 뒤 재출발 절차.
* 퀄리파잉 아웃랩의 트래픽 안내, 팀메이트 관련 무전.

## 규정(DRS / 오버테이크 모드) 구분

게임은 차마다 2026 규정 적용 여부를 보내요(패킷 16 `m_2026Regulations`). 플레이어 차가 2026 규정이 아니면 1초 이내 갭 문장과
공격·방어 조언, 질문 답변이 "overtake mode" 대신 "DRS"로 나가요(`snapshot.drs`). 패킷 16이 없으면 세션의 DRS 존 유무로 판단하고,
둘 다 없으면 오버테이크 모드로 말해요.
* 목소리 선택 화면 연결(위 "목소리 추가" 참고).
