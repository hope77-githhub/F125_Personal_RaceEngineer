# 🏎️ F1 AI Race Engineer

<img src="project/docs/images/app_icon.svg" width="96" alt="앱 아이콘: 모자와 헤드셋을 쓴 엔지니어">

**EA SPORTS™ F1 25**를 달릴 때 옆에서 도와주는 개인 레이스 엔지니어예요.

* 🎧 달리는 동안 실제 팀 라디오처럼 말을 걸어요.
* 📺 게임 화면 위에 중계 방송 같은 순위표와 속도계를 띄워요.
* 📊 랩이 끝나면 어느 코너에서 시간을 잃었는지 알려 줘요.

🇺🇸 English: [README.md](README.md)

[![데모: F1 25 상하이 레이스, TV 그래픽과 팀 라디오](project/docs/images/demo_preview_shanghai.webp)](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=ko)

**[▶ 데모 영상 보기](https://hope77-githhub.github.io/F125_Personal_RaceEngineer/?lang=ko)** (57초, 소리를 켜고 보세요)

## 시작하기

코딩을 몰라도 되고, 따로 설치할 프로그램도 없어요. 아래 5단계만 따라 하세요.

**준비물:** F1 25가 설치된 윈도우 PC, 빈 공간 1GB. 게임과 같은 PC에서 써요.

### 1단계. 내려받기

1. [다운로드 페이지](https://github.com/hope77-githhub/F125_Personal_RaceEngineer/releases)를 열어요.
2. 맨 위 버전의 **Assets**에서 `F1RaceEngineer.zip`을 눌러 내려받아요.
3. 받은 파일을 마우스 오른쪽 버튼으로 누르고 **압축 풀기**를 골라요. 바탕 화면이나 문서 폴더처럼 찾기 쉬운 곳에 풀어 주세요.

> 압축을 풀지 않고 zip 안에서 바로 실행하면 켜지지 않아요.

### 2단계. 앱 켜기

1. 압축을 푼 `F1RaceEngineer` 폴더를 열고, 엔지니어 아이콘의 **F1RaceEngineer** 파일을 더블클릭해요.
2. 파란 창에 **Windows의 PC 보호**라고 나오면 **추가 정보** → **실행**을 눌러요.
3. **방화벽** 창이 나오면 **허용**을 눌러요.

아래 화면이 열리면 성공이에요.

![게임을 기다리는 화면](project/docs/images/ui_waiting_ko.png)

### 3단계. 게임 설정 맞추기 (처음 한 번만)

F1 25에서 **설정 → 텔레메트리**로 들어가 아래 표와 똑같이 맞춰요.

| 게임 메뉴 | 값 |
|---|---|
| UDP Telemetry | **On** |
| UDP Broadcast Mode | **Off** |
| UDP IP Address | **127.0.0.1** |
| UDP Port | **20777** |
| UDP Send Rate | **60Hz** |
| UDP Format | **2026** |

그리고 게임의 화면 모드를 **테두리 없는 창(창 모드 전체 화면)** 으로 바꿔 주세요. 전체 화면에서는 TV 그래픽이 게임 뒤에 가려져요.

### 4단계. 달리기

프랙티스, 퀄리파잉, 레이스 중 아무 세션이나 들어가서 달리면 돼요. 세 가지가 저절로 켜져요.

* **분석 화면**이 실시간 기록으로 바뀌어요.
* **TV 그래픽**이 게임 화면 위에 나타나요.
* **엔지니어 무전**이 들려요. 영어로 말하고, 한국어 뜻은 분석 화면에 나와요.

![주행 중 분석 화면](project/docs/images/ui_live_ko.png)

> 무전 소리는 분석 화면에서 나와요. 달리는 동안 이 창을 닫지 마세요.

### 5단계. 끄기

분석 화면 창을 닫으면 모두 꺼져요. 다음에도 **F1RaceEngineer** 파일만 더블클릭하면 돼요.

## 잘 안될 때

| 이럴 때 | 이렇게 해 보세요 |
|---|---|
| 더블클릭해도 창이 안 열려요 | 10초쯤 기다렸다가 한 번 더 더블클릭해요. 그래도 안 열리면 브라우저 주소창에 `localhost:8080`을 입력해요. |
| "게임을 기다리고 있어요"에서 안 바뀌어요 | 3단계 표를 다시 확인하고, 메뉴가 아니라 세션 안에서 달려 보세요. SimHub 같은 다른 텔레메트리 앱은 꺼 주세요. |
| 무전 소리가 안 나요 | 분석 화면을 한 번 클릭하고, 오른쪽 위 버튼이 **무전 ON**인지 보세요. |
| TV 그래픽이 안 보여요 | 게임 화면 모드가 **테두리 없는 창**인지, 오른쪽 위 버튼이 **TV ON**인지 보세요. 일시정지 중이거나 피트에 있을 때는 일부러 숨어요. |
| 속도계가 차와 어긋나요 | 차가 보이는 상태에서 **Ctrl+Alt+A**를 눌러요. |
| "앱이 꺼져 있어요"라고 나와요 | **F1RaceEngineer** 파일을 다시 더블클릭해요. |

## 버그 알려 주기

1. 앱 폴더에서 **bug-log.txt** 파일을 찾아요. `F1RaceEngineer` 파일 바로 옆에 있어요.
2. [Issues 페이지](https://github.com/hope77-githhub/F125_Personal_RaceEngineer/issues)에서 **New issue**를 누르고, 무슨 일이 있었는지 한두 줄 적은 뒤 그 파일을 끌어다 놓아요.

Issues에 올린 글과 파일은 누구나 볼 수 있어요.

## 더 알아보기

[기능 전체, 단축키, 리플레이, 개발자 정보](project/docs/FEATURES_ko.md)
