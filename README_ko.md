# 🏎️ F1 AI Race Engineer

> **EA SPORTS™ F1 25**(2026 시즌 팩 포함)용 개인 레이스 엔지니어예요. 게임의 실시간 텔레메트리를 읽어서 실제 F1 엔지니어처럼 팀 라디오로 말을 걸고, 게임 화면 위에 중계 스타일 TV 그래픽을 띄우고, 매 랩을 코너별로 분석해요.
>
> 🇺🇸 English: [README.md](README.md)

## 🎬 데모

**[▶ 데모 재생](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=ko)**: 소리를 켜고 보세요. 엔지니어 무전이 영상에 함께 들어 있어요.

[![데모: F1 25 상하이 레이스, TV 오버레이와 할로 HUD, 팀 라디오](project/docs/images/demo_preview_shanghai.webp)](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=ko)

<sub>상하이 20랩 레이스의 2~3랩을 레드불로 TV-pod 카메라 시점에서 달린 장면이에요. 차를 뺀 화면의 모든 그래픽은 이 앱이 게임 텔레메트리로 그린 거예요. 소리가 있는 전체 영상: **[▶ 데모 페이지에서 보기](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=ko)** (57초, 플레이어와 장면 이동 버튼) · [mp4 파일](docs/media/f1_demo_shanghai_race.mp4).</sub>

**영상에서 보이고 들리는 것**

| 시간 | 화면 | 무전 |
|---|---|---|
| 0:04 | 추월해서 11위, 오른쪽에 무전 카드가 열림 | *"Good move, that is the place. Position eleven. Keep it going."* (좋은 추월입니다. 현재 11위입니다.) |
| 0:24 | 다른 드라이버의 패스티스트 랩 배너 | |
| 0:30 | 순위표에 옐로 플래그 | *"Yellow flag in sector three. No overtaking, be ready to lift."* (섹터 3 옐로 플래그, 추월 금지) |
| 0:38 | 초반이라 타이어가 차가움 | *"The tyres are cold. Push harder to bring the temperature up."* (타이어가 차갑습니다. 더 밀어붙여 온도를 올리세요.) |
| 계속 | 할로 HUD: 속도(km/h, mph), 기어, RPM, 브레이크·스로틀, 배터리, 부스트·오버테이크, 액티브 에어로, 다음 코너 | |

## ✨ 주요 기능
* **🎧 팀 라디오로 말하는 레이스 엔지니어** — 포메이션 랩부터 체커 플래그까지 73가지 레이스 상황에 반응해요: 순위 변동, 앞·뒤차 갭과 그 변화, 앞차보다 빠른 섹터, 피트 윈도우와 복귀 순위가 담긴 피트인 콜, 세이프티카와 깃발, 페널티, 손상, 연료, 배터리, 비, 남은 랩. 랩이 끝나면 베스트보다 몇 초 느렸는지, 어느 코너에서 왜 잃었는지 알려 줘요. "앞차 잡을 수 있어?"처럼 한국어나 영어로 물어볼 수도 있어요.
* **📺 게임 위 중계 그래픽** — 타이밍 타워, 랩 카드, 차량 상태 카드(타이어 마모·연료 여유·손상), 패스티스트 랩 배너, 깃발과 세이프티카 델타, 팀 라디오 카드, 차 위에 겹쳐지는 할로 HUD를 게임 창 위에 투명하게 그려요.
* **📊 실시간 대시보드** — 탭 4개(라이브 · 랩 분석 · 서킷 맵 · 차량)로 나뉘어 있어요. 베스트 랩·평균 페이스·이론상 베스트·일관성과 랩별 페이스 차트가 담긴 랩 요약, 랩·섹터 기록, 타이어 마모와 온도, 셋업, 코너별 표(진입·에이펙스·탈출 속도, 기어, 페달, 브레이킹 지점, G)를 앞차·선두와 비교해요. 프랙티스에서는 가장 빠른 차와 셋업을 비교 분석해요.
  * **라이브 델타** — 달리는 중인 랩이 내 베스트 랩보다 지금 몇 초 빠르거나 느린지, 이대로면 랩 타임이 얼마일지, 방금 끝낸 랩이 새 베스트인지 보여 줘요.
  * **랩 비교** — 두 랩을 거리 축에 겹쳐서 속도·누적 시간 차·스로틀·브레이크를 한 번에 보고, 시간을 가장 많이 잃은 코너 3개와 그 이유(에이펙스·탈출 속도, 브레이킹 지점)를 순위로 알려 줘요.
  * **스틴트 예측** — 랩당 타이어 마모, 체커 플래그 때 예상 마모, 70%까지 남은 랩, 연료 여유를 보여 주고 피트가 필요한지 한 줄로 말해 줘요.
* **🗺 24개 트랙 코너 맵**과 게임 없이 보는 **⏪ 리플레이**.

## 🧭 동작 방식
```mermaid
flowchart LR
    G["F1 25<br/>UDP 텔레메트리 60Hz"] --> A["이 앱 (Python)<br/>포트 20777"]
    A --> D["대시보드<br/>localhost:8080"]
    A --> E["레이스 엔지니어<br/>상황 판단 → 무전"]
    E --> D
    D --> V["음성: 차임 + 미리 녹음한 문장<br/>무전 필터 적용"]
    A -- "패킷 그대로 전달" --> O["TV 오버레이<br/>(Node + Electron, 포트 20778)"]
    D -- "무전 카드" --> O
```
* 엔지니어 음성은 **미리 녹음한 문장**이에요(값마다 따로 녹음한 1,174문장: "Position eleven", "zero point three seconds" …). 달리는 동안 음성을 합성하지 않아서 GPU는 게임만 써요.
* 무전은 게임이 데이터를 보내는 동안에만 나오고, 오버레이는 게임 데이터가 끊기면 3초 뒤 사라져요.

## 🚀 빠른 시작
테스트 환경: Windows 11, Python 3.12, F1 25. 빌드된 화면이 포함돼 있어서 Node.js는 TV 오버레이에만 필요해요.

```bash
pip install -r project/requirements.txt
python project/run_app.py
```

브라우저가 `http://localhost:8080`으로 열려요(열지 않으려면 `--no-browser`). 이 PC에서만 열리고, 같은 네트워크의 다른 기기에서도 열려면 `--host 0.0.0.0`을 붙여요.

1. **게임 설정**(설정 → 텔레메트리): UDP Telemetry **On** · Broadcast Mode Off · IP `127.0.0.1` · Port `20777` · Send Rate **60Hz** · UDP Format **2026**.
2. **앱 시작 화면**: **LIVE**가 선택되고 **엔지니어 무전** 스위치가 켜진 상태에서 **LIVE 시작**을 눌러요.
3. 게임에서 Practice, Qualifying, Race 세션을 시작해요. 무전은 대시보드가 재생하니 대시보드를 열어 두세요.

**실행 파일(.exe):** `project/build.bat`(cx_Freeze)을 실행하면 `project/build/F1RaceEngineer/F1RaceEngineer.exe`가 만들어져요. Python 없이 실행되고, 콘솔 창을 닫으면 종료돼요. TV 오버레이는 여기서도 Node.js가 필요해요.

## 🎧 엔지니어 무전
세션 종류는 게임 데이터로 구분해요. 실제 팀 라디오처럼 급한 무전(세이프티카, 피트인, 깃발, 페널티)은 말하던 무전을 끊고 들어오고, 나머지는 앞 무전이 끝나길 기다렸다가 직선 구간에서 중요한 순서대로 나와요. 너무 오래 기다린 무전은 늦게 말하지 않고 버려요. 숫자는 언제나 게임의 실제 값이고, 그 값에 맞는 녹음 문장이 없으면 비슷한 숫자로 바꾸지 않고 빼요.

**상황 콜**(73가지)은 레이스 중 벌어지는 일에 반응해요.

| 주제 | 무전 예 | 나오는 때 |
|---|---|---|
| 출발 | *"Good start. You made up two places on the opening lap. Position five. Keep it going."* | 포메이션 랩, 1랩을 마친 뒤 그리드 대비 순위 |
| 순위 변동 | *"Good move, that is the place."* / *"He is through. Stay with him and get it back."* | 추월하거나 추월당한 순위가 4초 이상 유지될 때. 앞차의 피트인·리타이어로 오른 순위는 따로 안내 |
| 갭·배틀 | *"Gap to car ahead is 1.3 seconds. You are quicker than him in sector two. That is your chance."* | 1초 이내면 매 랩(공격·방어 조언), 아니면 두 랩에 한 번: 갭, 지난 랩 대비 변화, 상대 타이어, 앞차보다 빠르거나 느린 섹터. 2026 규정이면 오버테이크 모드, 그 전 규정이면 DRS |
| 상대 차량 | *"There is traffic ahead, a backmarker. He has blue flags and will let you by."* | 랩 다운시킬 백마커가 바로 앞에 있을 때, 앞·뒤차에 타임 페널티가 있을 때 |
| 피트 | *"Box, box. Box this lap, the tyres are finished. You will rejoin in position eight. Keep it tidy."* | 스틴트마다 타이어 마모, 게임의 피트 윈도우, 복귀 예상 순위, 계획된 스톱을 아직 안 했을 때, 피트 레인, 컴파운드별 아웃랩, 뒤차 피트인(언더컷) |
| 세이프티카·깃발 | *"Safety car, safety car. Slow down and keep your delta positive. This is a cheap stop. Box this lap, box this lap."* | SC·VSC 투입과 종료(피트 판단 포함), 옐로(어느 섹터인지)·블루·레드 플래그 |
| 트랙 리밋·페널티 | *"Third warning for track limits. One more and it is a penalty."* | 경고마다, 5초·10초 페널티, 드라이브 스루, 스톱 앤 고, 스톱에서 이행 |
| 차량 상태 | *"We are short on fuel. Lift early before the big braking zones."* | 스핀, 접촉과 손상, 연료, 배터리, 타이어 온도 |
| 날씨 | *"Rain is expected in about five minutes. Stay out for now, we will call the tyres."* | 비 예보, 비 시작, 인터미디어트·풀 웨트 교체 콜, 비 그침 |
| 페이스 | *"Good lap. That was zero point three seconds quicker than your last lap."* | 빨라진 랩, 레이스 베스트, 패스티스트 랩, 일정한 페이스 |
| 남은 랩·시간 | *"Last lap. He is right behind you, no mistakes."* | 레이스 절반, 10·5·2랩, 마지막 랩 / 프랙티스·퀄리파잉 남은 시간 |
| 피니시 | *"Chequered flag. Position three, that is a podium! Great drive, well done."* | 1~22위 순위별 체커 무전, 쿨다운 랩, 리타이어 |
| 퀄리파잉 컷 | *"You are in the drop zone. We need a better lap to get through."* | Q1·Q2에서 랩을 마칠 때마다 |

**분석 무전**은 랩을 마친 뒤 나와요.

| 무전 | 나오는 조건 | P | Q | R |
|---|---|:-:|:-:|:-:|
| 랩 디브리프 — *"That lap was zero point four seconds off your best. We lost the most time at turn seven on that lap. You were late on the brakes there."* | 깨끗한 랩을 마친 뒤 베스트와 비교: 몇 초, 어느 섹터·코너, 왜(브레이킹이 늦음/이름, 코너 최저 속도, 탈출) | ✅ | ✅ | |
| 느려진 랩 | 0.45초 이상 느려진 랩의 원인 코너. 타이어가 닳았을 때만 피트인 콜 | | | ✅ |
| 셋업 조언 | 타이어 온도·마모, 그다음 가장 빠른 차와 비교([셋업 가이드](project/docs/SETUP_GUIDE.md)) | ✅ | | |
| 레이스 브리핑, 타이어 마모·전략 | 출발 전 트랙 온도와 날씨, 이후 랩당 마모율과 피트 윈도우까지 못 버틸 때 전략 무전 | | | ✅ |

* 대시보드 무전 패널의 **엔지니어에게 질문**: 1등 하는 법, 앞차 추격, 시간을 잃는 곳, 타이어, 피트 시점, 셋업, 갭.
* 시작 화면 **QA 테스트** 탭에서 모든 상황의 예시 무전을 들어볼 수 있어요.
* 모든 문장과 나오는 조건: [ENGINEER_VOICE_LINES.md](project/docs/ENGINEER_VOICE_LINES.md). 무전 구조와 문장·상황·목소리 추가 방법: [backend/radio/README.md](project/backend/radio/README.md).

## 📺 TV 오버레이
[f1-25-tv-overlay](https://github.com/thenotrealuser/f1-25-tv-overlay)(MIT)를 바탕으로 `project/overlay/`에 포함했어요.

1. **Node.js 18 이상**을 설치하고 게임 디스플레이를 **테두리 없는 창(창 모드 전체 화면)** 으로 바꿔요.
2. **기본이 켜짐**이라 게임이 텔레메트리를 보내면 바로 나타나요. 시작 화면의 **TV 오버레이** 스위치나 대시보드의 **📺 TV** 버튼으로 켜고 꺼요. 오버레이 창(Electron, 약 370MB)은 **설치**를 누를 때 한 번만 내려받아요.
3. 단축키: **Ctrl+Alt+H** 표시/숨김 · **Ctrl+Alt+E** 배치 편집 · **Ctrl+Alt+A** 할로 자동 맞춤 · **Ctrl+Alt+C** 차량 상태 카드 · **Ctrl+Alt+R** 컴팩트 타워. 세부 설정: `http://127.0.0.1:8090/control`.

보여 주는 것:
* **타이밍 타워** — 레이스에서는 갭 칸이 5초마다 앞차 간격과 선두 대비 갭으로 번갈아 바뀌고, 한 바퀴 이상 뒤진 차는 **+1 LAP**으로 표시돼요. 순위가 바뀌면 중계처럼 행이 미끄러지며 자리를 바꾸고, 올라간 차는 초록, 내려간 차는 빨강으로 잠깐 표시돼요. 프랙티스·퀄리파잉에서는 베스트 랩, 실시간 랩 시간, 퀄리파잉 컷을 보여 줘요. **컴팩트 타워**(기본 꺼짐)를 켜면 선두와 내 앞뒤 2대씩만 남아서 트랙 왼쪽을 덜 가려요.
* **차량 상태 카드** — 프랙티스와 레이스에서 내 랩 카드 아래에 나와요. 타이어 4개의 마모(40%부터 노랑, 60%부터 빨강), 레이스에서는 연료 여유(랩 단위), 차체 손상은 있을 때만 표시돼요. 게임 MFD를 열지 않아도 돼요.
* **할로 HUD** — km/h와 mph 속도, 기어, RPM, 브레이크·스로틀, 배터리, 부스트·오버테이크 모드, 액티브 에어로(2026 전 규정은 DRS), 다음 코너. TV-pod 카메라 기준이고 팀마다 차에 자동으로 맞춰져요.
* **부드러운 움직임** — 게임은 초당 60번 데이터를 보내지만 고르게 도착하지 않아요. 오버레이는 초당 최대 60번 화면을 그리되 값이 바뀐 부분만 다시 그리고, 속도, RPM, 페달, 배터리, 갭, 랩·세션 시계를 데이터 사이에서 보간하고, 데이터가 늦으면 잠깐 앞으로 예측해서 값이 뚝뚝 끊기거나 멈추지 않아요. 게임 데이터가 도착하는 즉시 화면으로 보내고, 보간에 쓰는 지연도 데이터 간격에 맞춰 스스로 줄여서, 화면에 보이는 값은 게임보다 평균 약 0.03초 늦어요(60Hz 기준, 이전 약 0.06초).
* **팀 라디오 카드** — 엔지니어가 말하는 동안 내 차의 성, 팀 색 차 번호와 파형, 팀 로고, 그리고 무전 내용이 나와요. 문장은 무전 차임이 울리는 동안 빠르게 채워져서 음성이 시작될 때 이미 완성돼 있어요.
* **알아서 숨기** — 게임을 일시정지했을 때, 내 차가 개러지나 피트 레인에 있을 때, 레이스가 끝났을 때(완주, 리타이어, 실격, 결과 화면), 그리고 게임 데이터가 끊긴 뒤 3초(메뉴, 게임 종료). 다시 주행하거나 새 세션이 시작되면 바로 돌아와요. 숨어 있는 동안에는 창도 화면에서 내려가요.
* 공식 로고·폰트는 포함돼 있지 않아서 `project/overlay/local-assets/`에 직접 넣으면 적용돼요.

게임은 UDP를 한 포트로만 보낼 수 있어서, 앱이 20777로 받은 패킷을 도착하는 즉시 오버레이(20778)로 넘겨줘요. 리플레이도 오버레이에 표시돼요.

## ⏪ 리플레이
* 실시간으로 한 번 주행한 뒤 시작 화면에서 **리플레이**를 고르고 **서킷 → 세션 → 랩**과 배속을 선택하세요.
* 녹화 파일(`project/backend/data/circuit_<트랙>/lap*.jsonl`, 주행 1분에 약 45MB)은 저장소에 없고, 새 세션이 시작되거나 앱을 끄면 **자동으로 지워져요**. 남기려면 시작 화면의 **녹화 저장** 스위치를 켜세요.

## ⚠️ 알아둘 점
* 시간을 잃은 코너를 말하려면 코너 맵이 필요해요. 역방향 레이아웃(Silverstone·Austria·Zandvoort)과 Madrid는 내 스티어링으로 학습한 맵을 써요. 전개로 지나가는 일부 코너는 매핑되지 않았어요(Jeddah T22~26, Baku T15·T20, Las Vegas T11).
* 셋업 조언은 F1 게임 셋업 경험칙이에요. 바꾼 뒤에는 랩타임으로 확인하세요.
* 연료·배터리·손상·날씨 무전은 게임이 보내는 값 그대로 판단해요.
* 무전은 다른 드라이버 이름을 말하지 않아요("the car ahead"). 이름을 넣으려면 드라이버마다 문장을 따로 녹음해야 해요.
* 새 무전 문장을 만들려면 파인튜닝한 음성 모델과 GPT-SoVITS가 필요한데, 저장소에는 없어요. 앱이 쓰는 음성 파일은 모두 포함돼 있어요.

## 📸 스크린샷

**TV 오버레이와 할로 HUD**: 타이밍 타워, 패스티스트 랩 배너, 섹터 카드, 할로 HUD를 게임 화면 위에 투명하게 그려요.

![TV 오버레이와 할로 HUD](project/docs/images/05_tv_overlay_hud.webp)

| 세션 시작 | 라이브 |
| :---: | :---: |
| ![세션 시작 화면](project/docs/images/ui_setup_ko.png) | ![라이브 탭](project/docs/images/ui_live_ko.png) |
| LIVE(게임 연결)나 리플레이를 고르고, 엔지니어 무전·TV 오버레이·녹화 저장을 스위치로 켜고 꺼요. | 베스트 랩 대비 델타와 예상 랩 타임, 속도·페달 그래프, 순위, 팀 라디오. |
| **랩 분석** | **랩 비교** |
| ![랩 요약과 랩별 페이스](project/docs/images/ui_laps_ko.png) | ![랩 비교](project/docs/images/ui_compare_ko.png) |
| 베스트·평균·이론상 베스트·일관성과 랩별 페이스, 랩 목록. | 두 랩을 겹친 속도·누적 시간 차·페달 그래프와 시간을 가장 많이 잃은 코너. |
| **코너 분석** | **서킷 맵** |
| ![코너 분석 표](project/docs/images/ui_corners_ko.png) | ![서킷 맵](project/docs/images/ui_track_ko.png) |
| 코너별 진입·에이펙스·탈출 속도, 기어, 페달, 브레이킹 지점, 최대 G, 상대 대비 시간. | 레이싱 라인 위 코너 번호와 차량 위치. 코너를 누르면 그 코너 기록이 열려요. |

**프랙티스 셋업 분석**: 내 베스트 랩을 가장 빠른 다른 차와 비교해 유지/변경 판단과 시도할 값을 알려 줘요.

![프랙티스 셋업 분석](project/docs/images/09_practice_setup_analysis.png)

## 🎙️ 엔지니어 음성 (GPT-SoVITS 퓨샷 파인튜닝)
음성은 **[GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) v2ProPlus**를 목표 목소리 **3분 36초**로 파인튜닝해서 만들었어요. 모든 문장을 미리 만들어 두고, 앱은 맞는 파일을 골라 재생만 해요.

```mermaid
flowchart LR
    T["텍스트"] --> G2P["G2P<br/>음소"]
    G2P --> GPT["GPT 단계 (s1)<br/>음소 → 의미 토큰"]
    R["참조 음성"] --> GPT
    GPT --> SV["SoVITS 단계 (s2)<br/>토큰 → 파형"]
    R --> EMB["화자 임베딩"] --> SV
    SV --> W["무전 문장 (mp3)"]
```

* **파인튜닝:** 3~10초 문장 44개(Whisper로 받아쓰기) → SoVITS 12에폭(음색), GPT 10에폭(말투).
* **품질 확인:** 문장마다 여러 번 생성해 Whisper로 다시 받아 적고, 대본과 가장 가까운 결과를 남겨요. 또렷하게 말하지 못한 문장은 표현을 바꿨어요(문장을 숫자로 끝내지 않기, "tenths a lap"·"wing" 피하기).
* **결과:** 통문장 1,174개, 56분 분량, 43MB. 대본과의 평균 일치도 0.93.
* 시도했다가 뺀 것: Coqui XTTS-v2(유사도 낮음), Fish Audio S2 Pro(VRAM 16~24GB 필요).

## 💻 개발
```bash
cd project/backend && python main.py --no-browser   # API + WebSocket :8080
cd project/frontend && npm install && npm run dev   # 핫 리로드 UI :5173
cd project/backend && python -m pytest tests         # 무전·디브리프·음성 파일 테스트
```

문서: [데이터 · 렌더링 가이드](project/docs/DATA_AND_RENDERING_GUIDE.md) · [셋업 가이드](project/docs/SETUP_GUIDE.md) · [엔지니어 무전 문구](project/docs/ENGINEER_VOICE_LINES.md) · [무전 패키지](project/backend/radio/README.md) · [작업 기록](project/README.md)
