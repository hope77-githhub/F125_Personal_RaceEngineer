# 엔지니어 무전 문구 목록

> 이 문서는 `python tools/gen_voice_lines_md.py`로 자동 생성됩니다. 문구를 고칠 때는 아래 원본을 고친 뒤 다시 생성하세요.
> 원본: `backend/radio/lines/` · `backend/radio/situations/` · `backend/data/voice/manifest.json` · `modular_rules.json` · `backend/state_mgmt/engineer_brain.py` · `manager.py`

음성은 모두 미리 만들어 둔 mp3입니다(실시간 TTS 아님). 현재 음성은 Red Bull 엔지니어 한 명뿐입니다.

## 1. 언제 무엇을 말하나

무전과 무전 사이는 최소 6초이고, 앞 무전이 끝난 뒤 1초는 기다립니다. 같은 조건은 한 번만 말합니다(조건마다 랩당/스틴트당/세션당). 타임 트라이얼은 퀄리파잉과 같은 무전을 씁니다.

무전은 두 갈래입니다. **상황 콜**(8장)은 레이스 중 벌어지는 일에 반응합니다: 출발, 순위 변동, 앞·뒤차 갭, 피트, 세이프티카·깃발, 페널티, 차량 상태, 날씨, 남은 랩, 피니시, 퀄리파잉 컷. **분석 무전**(아래 표)은 랩을 마친 뒤 데이터를 분석해 말합니다: 랩 디브리프, 셋업 조언, 타이어 마모·전략. 급한 상황 콜(세이프티카, 피트인, 깃발, 페널티)은 말하던 무전을 끊고 나가고, 나머지는 중요한 순서대로 차례를 기다립니다. 구조와 규칙은 `backend/radio/README.md`.

| 세션 | 분석 무전 | 상황 콜 (8장) |
|---|---|---|
| practice | 랩 디브리프(잃은 시간·섹터·코너·원인), 셋업 조언, 롱런 타이어 수명, 타이어 마모 | 세이프티카·깃발, 차량 상태 (손상·연료·배터리·타이어 온도), 날씨, 남은 랩·남은 시간 |
| qualifying | 랩 디브리프(잃은 시간·섹터·코너·원인) | 세이프티카·깃발, 차량 상태 (손상·연료·배터리·타이어 온도), 날씨, 남은 랩·남은 시간, 퀄리파잉 컷 |
| race | 레이스 전 셋업 브리핑, 느려진 랩(시간 잃은 코너, 닳은 타이어면 피트인 콜), 타이어 마모, 랩당 타이어 마모·전략 | 레이스 출발, 순위 변동, 갭·배틀, 상대 차량 (타이어·백마커·페널티), 피트 전략·피트스톱, 레이스 페이스, 세이프티카·깃발, 트랙 리밋·페널티, 차량 상태 (손상·연료·배터리·타이어 온도), 날씨, 남은 랩·남은 시간, 레이스 종료 |

| 무전 | 나오는 조건 |
|---|---|
| 라디오 체크 | 세션 시작 시 1회 |
| 랩 디브리프 (프랙티스) | 깨끗한 랩(피트·SC 제외, 베스트의 107% 이내)을 마친 뒤 다음 랩 150~1200 m에서 1회. 베스트 랩보다 0.4초 이상 느리거나 한 섹터에서 0.3초 이상 잃었을 때만: 몇 초 느렸는지 + 가장 많이 잃은 코너 + 원인. 개인 베스트면 '베스트 랩' + 현재 타임시트 순위. 첫 기록 랩은 타임시트 순위만. 트랙 리밋으로 삭제된 랩은 베스트가 될 뻔했을 때만 '랩 삭제' |
| 랩 디브리프 (퀄리파잉) | 매 푸시 랩 뒤 같은 구간에서 1회: 베스트면 '베스트 랩', 0.1초 이내면 '베스트 페이스', 아니면 몇 초 느렸는지 + 가장 많이 잃은 섹터(0.1초 이상) + 코너 + 원인. 같은 코너가 직전 랩에 이어 또 가장 많이 잃으면 '그 코너에 집중하세요'. 첫 푸시 랩과 베스트 랩 뒤에는 순위 + 1위와의 차이. 삭제된 랩은 '랩 삭제'(트랙 리밋) |
| 삭제된 랩 (트랙 리밋) | 랩 도중 게임이 랩을 무효로 표시하면 그 랩은 베스트·비교 기준에서 빠짐 |
| 시간 잃은 코너 찾기 | 두 랩의 거리별 시간 차이를 코너마다 나눔(코너는 앞 코너 에이펙스와의 중간부터 다음 코너 에이펙스와의 중간까지, 킹크는 앞 코너에 포함). 0.1초 이상 잃은 코너만 이름을 말함. 원인: 브레이킹 지점 8 m 이상 늦음/이름, 아니면 코너 최저 속도 4 km/h 이상 낮음, 아니면 탈출 속도 4 km/h 이상 낮음. 공식 코너 정의가 있는 24개 서킷은 공식 턴 번호, 리버스 3개·마드리드는 오버레이 TURN 표시와 같은 학습 코너 맵(없으면 첫 깨끗한 랩의 스티어링으로 학습)을 씀 |
| 느려진 랩 (레이스) | 다음 랩 첫 1500 m 안에서, 3랩에 한 번까지. 직전 랩 대비 +1.0~3.0초: 타이어가 35% 이상 닳았으면 피트인 콜, 아니면 시간 잃은 코너와 원인(없으면 '리셋하라'). 3초 이상은 스핀·사고로 보고 말하지 않음. +0.45~1.0초 → 시간 잃은 코너와 원인(0.15초 이상 잃은 코너가 있을 때만, 없으면 말하지 않음). 마지막 랩에는 말하지 않음. 빨라진 랩은 8장 '레이스 페이스'. SC/VSC·피트 랩은 제외 |
| 타이어 마모 | 랩당 마모율 5% 이상 / 10% 이상, 장착 컴파운드별 문장(소프트·미디엄·하드·인터·풀 웨트). 스틴트당 각각 1회, 그 세트로 2랩을 마친 뒤부터. 레이스 마지막 랩에는 말하지 않음 |
| 피트 콜 · 갭 | 8장 '피트 전략·피트스톱', '갭·배틀' |
| 셋업 조언 (프랙티스) | 2랩 이후, 150~3000 m 구간(디브리프 다음), 랩당 최대 1회. 타이어 온도·마모 규칙 먼저, 그다음 가장 빠른 차와의 비교(다운포스·밸런스·트랙션, 4장). 같은 조언은 4랩에 한 번 |
| 롱런 타이어 수명 (프랙티스) | 같은 세트로 3랩 이상, 3랩마다 1회: 랩당 마모율 + 이 마모율이면 몇 랩 버티는지(45%까지, 5~40랩, 그 밖은 '40랩 넘게' / '5랩도 못 버팀') |
| 레이스 전 셋업 브리핑 | 레이스 세션, 라디오 체크 다음, 출발 전(1랩·랩 타이머 0)에 1회. 트랙 온도·날씨·강수 확률 (6장) |
| 랩당 타이어 마모·전략 | 레이스, 출발선 뒤 700~1500 m. 이 세트의 랩당 마모율을 스틴트 3랩마다(3·6·9랩째) 말하고, 피트 윈도우 전에 45%에 닿을 것 같으면 그 랩에 바로 전략 무전을 덧붙임(3랩에 한 번). 세이프티카 중, 마지막 랩, 같은 랩에 타이어 마모 무전이 이미 나왔을 때는 말하지 않음 (6장) |
| 질문 답변 | 대시보드 '엔지니어에게 질문'에서 물어볼 때 |

## 2. 고정 무전 클립 (31개)

`backend/data/voice/clips/`. **자동**은 위 조건에서 실제로 나오는 클립, **—** 는 지금은 자동으로 나오지 않는 클립입니다(갭은 3장의 숫자 문장으로 대체됨).

| 자동 | id | 상황 | 문장 |
|---|---|---|---|
| 자동 | `radio_check` | Session Start & Radio Check | Radio check. Telemetry stream is active, tyres looking good. |
| — | `traction_prev_lap` | Exit Traction Down vs Previous Lap | Exit traction was down compared to last lap. Modulate the throttle smoother on exit. |
| — | `traction_snap_wheelspin` | Rear Slip & Wheelspin on Exit Kerb | Noticeable rear slip and wheelspin on exit. Be gentle on the kerbs on throttle application. |
| — | `traction_stint_drop` | Stint Cumulative Traction Loss | We are losing exit traction throughout this stint. Rear tyres are overheating, manage throttle. |
| — | `traction_delayed_throttle` | Delayed Throttle Application | Throttle pickup was delayed on exit. Trust the rear grip and get on power earlier. |
| 자동 | `tyre_soft_deg_5pct` | Soft Tyre High Degradation (>5%/lap) | Soft tyre degradation is high, over 5 percent per lap. Protect the rear traction. |
| 자동 | `tyre_soft_deg_10pct` | Soft Tyre Critical Degradation (>10%/lap) | Critical degradation on the Softs, dropping 10 percent a lap. Tyres are falling off a cliff. |
| 자동 | `tyre_med_deg_5pct` | Medium Tyre High Degradation (>5%/lap) | Degradation on the Medium is higher than expected, roughly 5 percent a lap. Manage high speed loads. |
| 자동 | `tyre_med_deg_10pct` | Medium Tyre Critical Degradation (>10%/lap) | Severe degradation on Mediums, nearly 10 percent a lap. We cannot sustain this stint. |
| 자동 | `tyre_hard_deg_5pct` | Hard Tyre High Degradation (>5%/lap) | Hard tyre wear is running at 5 percent per lap. We need to nurse them to hit our target lap. |
| 자동 | `tyre_hard_deg_10pct` | Hard Tyre Critical Degradation (>10%/lap) | Hard tyres are tearing up, 10 percent wear per lap. Prepare for an emergency stop. |
| — | `tyre_inter_deg_5pct` | Intermediate High Degradation (>5%/lap) | The intermediates are wearing over five percent a lap. Use the wet parts of the track to cool them. |
| — | `tyre_inter_deg_10pct` | Intermediate Critical Degradation (>10%/lap) | The intermediates are wearing ten percent a lap. They will not last long like this. |
| — | `tyre_wet_deg_5pct` | Full Wet High Degradation (>5%/lap) | The full wets are wearing over five percent a lap. Keep them in the standing water where you can. |
| — | `tyre_wet_deg_10pct` | Full Wet Critical Degradation (>10%/lap) | The full wets are wearing ten percent a lap. The track may be ready for inters. |
| — | `box_window_open` | Pit Stop Window Open | Box window is open. Standby for the pit call. |
| — | `box_this_lap` | Immediate Pit Call (Box, Box!) | Box this lap, box this lap. Confirm we are boxing. |
| — | `pace_green` | Pace Improving (-0.2s faster) | Pace is very strong, delta is negative two tenths. Keep this rhythm. |
| — | `pace_drop_half_sec` | Pace Slower (+0.5s drop) | Pace dropped by roughly half a second compared to last lap. Watch the mid-corner rotation. |
| — | `pace_drop_1sec_box` | Severe Pace Loss (>1.0s) -> Urgent Box Call | Pace has dropped over a full second compared to last lap. Tyres are finished, box this lap for fresh rubber. |
| — | `pace_drop_severe_box` | Severe Degradation (>1.2s drop) -> Immediate Box | Delta is plus 1.2 seconds, we are bleeding too much lap time. Box this lap, box this lap. |
| — | `gap_ahead_overtake` | Rival Ahead in Overtake Mode Range (<1.0s) | Gap to car ahead is under a second. Overtake mode is available, push now. |
| — | `gap_ahead_1_5s` | Rival Ahead 1.5s Interval | Gap to car ahead is roughly 1.5 seconds. You are closing by two tenths a lap. |
| — | `gap_ahead_2s` | Rival Ahead 2.0s Interval | Gap to car ahead is 2 seconds. Keep chipping away. |
| — | `gap_ahead_3s` | Rival Ahead 3.0s Interval | Gap to car ahead is 3 seconds. Clean air ahead, build the tyre delta. |
| — | `gap_ahead_5s` | Rival Ahead 5.0s Interval | Gap to car ahead is 5 seconds. Focus on your own delta. |
| — | `gap_leader_3s` | Gap to Race Leader 3.0s | Gap to the leader is roughly 3 seconds. Your pace is matching. |
| — | `gap_leader_5s` | Gap to Race Leader 5.0s | Gap to the leader is 5 seconds. Managing the gap well. |
| — | `gap_leader_10s` | Gap to Race Leader 10.0s | Gap to the leader is 10 seconds. We are running in clean air. |
| — | `gap_teammate_2s` | Gap to Teammate 2.0s | Gap to your teammate is 2 seconds. Maintaining position. |
| — | `gap_teammate_5s` | Teammate 5.0s Behind | Teammate is 5 seconds behind. No pressure from behind. |

## 3. 숫자가 들어가는 무전

숫자만 바꿔 말하는 문장입니다. 값별로 미리 만든 문장 파일(`phrases/`)이 있으면 그것을, 없으면 앞·숫자·뒤 조각(`segments/`)을 이어 붙여 재생합니다.

| 자동 | 템플릿 | 문장 |
|---|---|---|
| 자동 | `gap_ahead` | Gap to car ahead is {s} seconds. / (1초 미만) Gap to car ahead is {s} seconds, overtake mode available. |
| — | `gap_leader` | Gap to the leader is {s} seconds. |
| — | `gap_teammate` | Gap to your teammate is {s} seconds. |
| 자동 | `pace_drop_box` | Pace dropped by {s} seconds. Tyres are finished, box this lap! |
| — | `pace_drop_normal` | Pace dropped by {s} seconds. |
| — | `pace_gain` | Pace improved by {s} seconds, strong rhythm. |
| — | `tyre_deg` | Tyre degradation is running at {pct} percent per lap. |

| 값별 문장 파일 (`phrases/`) | 개수 | 값 범위 |
|---|---|---|
| `gap_ahead_*` | 98 | 0.2 ~ 9.9 초 |
| `pace_drop_*` | 41 | 1 ~ 5 초 |

> `segments/`(앞·숫자·뒤 조각) 폴더는 현재 비어 있습니다. 그래서 위 범위를 벗어난 값(예: 페이스 급락이 범위 최댓값보다 큰 경우)은 자막은 정상으로 표시되지만 음성은 `radio_check` 클립으로 대신 재생됩니다.

## 4. 셋업 조언 (12개)

`backend/data/voice/setup/`. 타이어 규칙은 최근 깨끗한 2랩 평균으로, 비교 규칙은 내 베스트 랩과 가장 빠른 차의 베스트 랩으로 판단합니다(프랙티스 셋업 분석 카드와 같은 계산). 기준은 `docs/SETUP_GUIDE.md`.

| key | 조건 | 영어 | 한국어 |
|---|---|---|---|
| `setup_tyres_hot` | 4바퀴 표면 온도 평균 > 105 °C | Tyre temperatures are running high. Try dropping all four tyre pressures by zero point four psi. | 타이어 온도가 높습니다. 4바퀴 공기압을 0.4 psi씩 낮춰 보세요. |
| `setup_tyres_cold` | 4바퀴 표면 온도 평균 < 85 °C | Tyres are running cold. Add zero point four psi to bring them into the window. | 타이어가 차갑습니다. 공기압을 0.4 psi 올려 작동 온도로 맞추세요. |
| `setup_fronts_hot` | 앞이 뒤보다 8 °C 이상 높고 앞 > 100 °C | The fronts are overheating. Drop the front pressures by zero point four psi and soften the front anti-roll bar by two. | 앞타이어가 과열됩니다. 앞 공기압 −0.4 psi, 프런트 안티롤바 −2를 권장합니다. |
| `setup_rears_hot` | 뒤가 앞보다 8 °C 이상 높고 뒤 > 100 °C | The rears are overheating on exit. Drop the rear pressures by zero point four psi and take five percent off the on-throttle differential. | 탈출 때 뒤타이어가 과열됩니다. 뒤 공기압 −0.4 psi, On-throttle 디퍼렌셜 −5%를 권장합니다. |
| `setup_front_limited` | 앞 마모율 ≥ 1%/랩이고 뒤의 1.3배 이상 | The car is front limited. Try two clicks more front wing, or soften the front anti-roll bar by two. | 앞타이어가 먼저 닳는 앞 제한 상태입니다. 프런트 윙 +2 또는 프런트 안티롤바 −2를 권장합니다. |
| `setup_rear_limited` | 뒤 마모율 ≥ 1%/랩이고 앞의 1.3배 이상 | The rears are wearing faster than the fronts. Take five percent off the on-throttle differential and add one click of rear wing. | 뒤타이어가 더 빨리 닳습니다. On-throttle 디퍼렌셜 −5%, 리어 윙 +1을 권장합니다. |
| `setup_balance_ok` | 위 조건에 모두 해당하지 않음(질문했을 때만 답함) | The balance looks good. No setup change needed for now. | 밸런스가 좋습니다. 지금은 셋업을 바꿀 필요가 없습니다. |
| `setup_understeer` | 가장 빠른 차와 비교: 앞이 뜨겁거나 앞 마모가 크고, 중속 코너 에이펙스가 느린 신호 중 2개 이상 | The front is sliding wide in the medium speed corners. Add some front downforce and soften the front anti-roll bar. | 중속 코너에서 언더스티어가 납니다. 프런트 윙을 올리고 프런트 안티롤바를 부드럽게 하세요. |
| `setup_oversteer` | 가장 빠른 차와 비교: 뒤가 뜨겁거나 뒤 마모가 크고, 저속 코너 탈출이 느린 신호 중 2개 이상 | The rear is stepping out on us. Add a little rear downforce and soften the rear anti-roll bar. | 리어가 미끄러집니다. 리어 윙을 조금 올리고 리어 안티롤바를 부드럽게 하세요. |
| `setup_traction` | 저속 코너 탈출이 4 km/h 이상 느리고 에이펙스보다 탈출 손실이 큼 | We are losing traction out of the slow corners. Take five percent off the on-throttle differential. | 저속 코너 탈출에서 트랙션이 부족합니다. On-throttle 디퍼렌셜을 5% 낮추세요. |
| `setup_more_downforce` | 직선 최고 속도 +5 km/h 이상인데 중·고속 코너 에이펙스 −3 km/h 이하 | We are quick on the straights but slow through the fast corners. Add two clicks of downforce, front and rear. | 직선은 빠른데 고속 코너에서 느립니다. 앞뒤 윙을 2클릭씩 올리세요. |
| `setup_less_downforce` | 직선 최고 속도 −5 km/h 이하인데 중·고속 코너는 비슷함 | We are losing time on the straights. Take two clicks of downforce off, front and rear. | 직선에서 시간을 잃고 있습니다. 앞뒤 윙을 2클릭씩 내리세요. |

## 5. 질문 답변

### 5-1. 질문 프리셋과 인식 키워드

질문 문장에 아래 키워드가 들어 있으면 해당 주제로 답합니다(위에서부터 먼저 맞는 것).

| 주제 | 프리셋 질문 (한국어 / English) | 인식 키워드 |
|---|---|---|
| `win` | 1등 하려면 어떻게 해야 해? / How can I win? | 1등, 일등, 우승, 이기, win, p1, first place, victory, lead the race |
| `catch` | 앞차 잡을 수 있어? / Can I catch the car ahead? | 앞차, 추월, 잡, catch, overtake, car ahead, pass him, pass the |
| `time_loss` | 어디서 시간을 잃고 있어? / Where am I losing time? | 어디서, 느려, 손해, 잃, 시간, losing time, where am i, slow, faster, improve |
| `tyres` | 타이어 상태 어때? / How are my tyres? | 타이어, tyre, tire, 마모, wear, 온도, temperature |
| `pit` | 언제 피트인 해야 해? / When should I pit? | 피트, 박스, pit, box, 언제 들어, stop |
| `setup` | 셋업 어떻게 바꿔야 해? / Any setup changes? | 셋업, 세팅, setup, set-up, set up, 밸런스, balance |
| `gap` | 갭 알려줘 / What's the gap? | 갭, 간격, 차이, gap, interval |

### 5-2. 고정 답변 (18개)

| key | 영어 | 한국어 |
|---|---|---|
| `qa_say_again` | Say again, I did not copy. Ask me about pace, tyres, the gap or the setup. | 잘 못 들었습니다. 페이스, 타이어, 갭, 셋업에 대해 물어봐 주세요. |
| `qa_no_data` | Give me one more lap of data and I will have an answer for you. | 한 랩만 더 데이터를 주시면 답해 드리겠습니다. |
| `qa_not_race` | That one is for the race. In this session, focus on your own laps. | 그건 레이스에서 의미 있는 질문입니다. 이번 세션은 본인 랩에 집중하세요. |
| `qa_leading` | You are leading the race. Keep this rhythm and manage the tyres to the flag. | 레이스를 리드하고 있습니다. 이 리듬을 유지하며 타이어를 관리하세요. |
| `qa_no_car_ahead` | There is no car ahead of you. You are leading. | 앞차가 없습니다. 선두입니다. |
| `qa_win_unrealistic` | Winning is not realistic from here. Focus on the car ahead, one place at a time. | 현재로선 우승이 어렵습니다. 한 계단씩, 앞차에 집중하세요. |
| `qa_catch_never` | At this rate we will not catch him before the flag. We need more pace. | 지금 페이스로는 체커 전까지 따라잡기 어렵습니다. 페이스가 더 필요합니다. |
| `qa_sector_faster` | You are faster than him in every sector. | 모든 섹터에서 앞차보다 빠릅니다. |
| `qa_tip_overtake` | Stay within one second at the detection point for overtake mode, and push on the exit of the last corner. | 감지 지점에서 1초 이내를 유지해 오버테이크 모드를 쓰고, 마지막 코너 탈출에 집중하세요. |
| `qa_tip_drs` | Stay within one second at the detection point for DRS, and push on the exit of the last corner. | 감지 지점에서 1초 이내를 유지해 DRS를 쓰고, 마지막 코너 탈출에 집중하세요. |
| `qa_tip_older_tyres` | He is on older tyres. Push now while he is struggling. | 앞차 타이어가 더 오래됐습니다. 지금 밀어붙이세요. |
| `qa_lost_nothing` | Last lap was your best lap. Keep doing exactly that. | 지난 랩이 베스트 랩입니다. 그대로 유지하세요. |
| `qa_temps_ok` | Tyre temperatures are in the window. | 타이어 온도는 적정 범위입니다. |
| `qa_temps_fronts_hot` | The fronts are running hot. | 앞타이어 온도가 높습니다. |
| `qa_temps_rears_hot` | The rears are running hot. | 뒤타이어 온도가 높습니다. |
| `qa_temps_cold` | The tyres are running cold. | 타이어가 차갑습니다. |
| `qa_tyres_to_end` | The tyres will make it to the end. No stop needed. | 타이어가 끝까지 버팁니다. 피트스톱이 필요 없습니다. |
| `qa_box_now` | Box this lap, box this lap. The tyres are done. | 이번 랩에 피트인하세요. 타이어가 다 됐습니다. |

### 5-3. 숫자가 들어가는 답변 (341개)

값마다 문장 파일이 따로 있습니다(`backend/data/voice/qa/`). 표에는 첫 값과 마지막 값만 적었습니다.

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `qa_need_tenths_{n}` | 30 | 1 ~ 30 | To win, you need to find one tenth a lap on the leader. … To win, you need to find three seconds a lap on the leader. | 우승하려면 선두보다 랩당 0.1초 빨라야 합니다. … 우승하려면 선두보다 랩당 3.0초 빨라야 합니다. |
| `qa_catch_laps_{n}` | 30 | 1 ~ 30 | At this rate you will be on him next lap. … At this rate you will catch him in thirty laps. | 지금 페이스면 1랩 안에 따라잡습니다. … 지금 페이스면 30랩 안에 따라잡습니다. |
| `qa_box_in_{n}` | 30 | 1 ~ 30 | We are looking at boxing next lap. … We are looking at boxing in thirty laps. | 1랩 뒤 피트인을 예상합니다. … 30랩 뒤 피트인을 예상합니다. |
| `qa_closing_{n}` | 20 | 1 ~ 20 | You are closing by one tenth a lap. … You are closing by two seconds a lap. | 랩당 0.1초씩 좁히고 있습니다. … 랩당 2.0초씩 좁히고 있습니다. |
| `qa_pulling_{n}` | 20 | 1 ~ 20 | He is pulling away by one tenth a lap. … He is pulling away by two seconds a lap. | 앞차가 랩당 0.1초씩 멀어지고 있습니다. … 앞차가 랩당 2.0초씩 멀어지고 있습니다. |
| `qa_lost_s1_{n}` | 20 | 1 ~ 20 | Last lap you lost one tenth in sector one. … Last lap you lost two seconds in sector one. | 지난 랩 섹터 1에서 0.1초 잃었습니다. … 지난 랩 섹터 1에서 2.0초 잃었습니다. |
| `qa_lost_s2_{n}` | 20 | 1 ~ 20 | Last lap you lost one tenth in sector two. … Last lap you lost two seconds in sector two. | 지난 랩 섹터 2에서 0.1초 잃었습니다. … 지난 랩 섹터 2에서 2.0초 잃었습니다. |
| `qa_lost_s3_{n}` | 20 | 1 ~ 20 | Last lap you lost one tenth in sector three. … Last lap you lost two seconds in sector three. | 지난 랩 섹터 3에서 0.1초 잃었습니다. … 지난 랩 섹터 3에서 2.0초 잃었습니다. |
| `qa_sector_lose_{n}` | 3 | 1 ~ 3 | You are losing most time to him in sector one. … You are losing most time to him in sector three. | 앞차에게 섹터 1에서 가장 많이 잃고 있습니다. … 앞차에게 섹터 3에서 가장 많이 잃고 있습니다. |
| `qa_tyre_wear_{n}` | 19 | 5 ~ 95 | Tyre wear is five percent on the worst tyre. … Tyre wear is ninety five percent on the worst tyre. | 가장 많이 닳은 타이어 마모는 5%입니다. … 가장 많이 닳은 타이어 마모는 95%입니다. |
| `gap_leader_{n}` | 129 | 0.2 ~ 40.0 | Gap to the leader is zero point two seconds. … Gap to the leader is forty seconds. | 선두와의 갭은 0.2초입니다. … 선두와의 갭은 40초입니다. |

답변에는 3장의 갭 문장과 7장의 코너 문장도 섞여 나옵니다(예: "가장 많이 잃은 곳은 5번 코너입니다" + "그 코너에서 브레이킹이 늦었습니다").

## 6. 레이스 무전 (124개)

레이스 시작 전 셋업 브리핑(트랙 온도·날씨), 랩마다 타이어 마모율, 피트 윈도우 전 타이어 전략 무전입니다. 규칙은 `docs/SETUP_GUIDE.md` 6~7장, 코드는 `engineer_brain.race_brief` / `tyre_report`입니다.

| key | 영어 | 한국어 |
|---|---|---|
| `race_setup_hot` | It is hot today. Take zero point four psi out of all four tyres and look after the rears in the first stint. | 덥습니다. 타이어 공기압을 4바퀴 모두 0.4 psi 낮추고, 첫 스틴트에서는 뒤타이어를 아끼세요. |
| `race_setup_cool` | It is cool today. Raise the tyre pressures by zero point four psi, and take care on the first laps. | 쌀쌀합니다. 타이어 공기압을 0.4 psi 올리고, 첫 몇 랩은 조심하세요. |
| `race_setup_normal` | Temperatures are normal today. Keep the tyre pressures as they are. | 오늘 온도는 보통입니다. 타이어 공기압은 그대로 두세요. |
| `race_setup_rain_risk` | There is a chance of showers later in the race. A bit more downforce will help if they come. | 레이스 중 비가 올 가능성이 있습니다. 다운포스를 조금 올려 두면 비가 와도 대응하기 쉽습니다. |
| `race_setup_rain_expected` | We expect a wet race. Add downforce, about five clicks front and rear, and raise the ride height a little. | 레이스 중 비가 예상됩니다. 앞뒤 윙을 5클릭 정도 올려 다운포스를 늘리고, 차고를 조금 높이세요. |
| `race_setup_wet_inters` | The track is wet. Start on the intermediates, and run extra downforce with a higher ride height. | 트랙이 젖어 있습니다. 인터미디어트로 시작하고, 다운포스를 올리고 차고를 높이세요. |
| `race_setup_wet_full` | It is raining hard. Start on the full wets, with maximum downforce and soft suspension. | 비가 많이 옵니다. 풀 웨트로 시작하고, 다운포스는 최대로, 서스펜션은 부드럽게 하세요. |
| `race_strategy_manage` | At this rate the tyres will not reach the pit window. Look after them now: smooth on the throttle and lift a little before the big stops. | 지금 마모 속도면 피트 윈도우까지 타이어가 못 버팁니다. 지금부터 관리하세요. 가속은 부드럽게, 큰 브레이킹 전에는 살짝 리프트하세요. |
| `race_strategy_box_early` | At this rate the tyres will not make the pit window. We will box early. | 지금 마모 속도면 피트 윈도우까지 타이어가 못 버팁니다. 일찍 피트인합니다. |
| `race_strategy_rears` | The rears are going first. Be gentle on the throttle out of the slow corners. | 뒤타이어가 먼저 닳고 있습니다. 저속 코너 탈출 때 가속을 부드럽게 하세요. |
| `race_strategy_fronts` | The fronts are going first. Take it easy on them through the long turns. | 앞타이어가 먼저 닳고 있습니다. 긴 코너에서는 앞타이어를 아끼세요. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `race_track_temp_{n}` | 51 | 10 ~ 60 | Track temperature is ten degrees. … Track temperature is sixty degrees. | 트랙 온도는 10도입니다. … 트랙 온도는 60도입니다. |
| `race_tyre_rate_{n}` | 62 | 0.3 ~ 10.0 | Tyre wear per lap is zero point three percent on this set. … Tyre wear per lap is ten percent on this set. | 타이어 마모는 랩당 0.3%입니다. … 타이어 마모는 랩당 10%입니다. |

## 7. 랩 디브리프 무전 (200개)

랩을 마친 뒤 베스트 랩보다 몇 초 느렸는지, 어느 섹터·코너에서 왜 잃었는지, 프랙티스 타임시트 순위와 롱런 타이어 수명입니다. 여러 문장을 이어 붙여 말합니다(예: `lap_off_best_4` + `loss_sector_2` + `loss_turn_7` + `loss_cause_late`). 코드는 `state_mgmt/lap_debrief.py`(분석)와 `engineer_brain.lap_debrief` / `stint_projection`(문장)입니다.

| key | 영어 | 한국어 |
|---|---|---|
| `lap_best` | That is a new personal best. Good lap. | 개인 베스트 랩입니다. 좋습니다. |
| `lap_matched` | Right on your best pace, within a tenth. | 베스트 페이스와 0.1초 이내입니다. |
| `loss_cause_late` | You were late on the brakes there. | 그 코너에서 브레이킹이 늦었습니다. |
| `loss_cause_early` | You braked too early there. | 그 코너에서 브레이킹이 너무 일렀습니다. |
| `loss_cause_apex` | You were too slow through the middle of that corner. | 코너 중간 속도가 너무 낮았습니다. |
| `loss_cause_exit` | The exit was slow, get on the power earlier there. | 탈출이 느렸습니다. 가속을 더 일찍 시작하세요. |
| `lap_invalid` | That lap was deleted for track limits. | 트랙 리밋으로 랩 타임이 삭제됐습니다. |
| `practice_stint_long` | This set would last well over forty laps at this wear rate. | 이 마모 속도면 이 타이어는 40랩 넘게 버팁니다. |
| `practice_stint_short` | This set would not even last five laps at this wear rate. | 이 마모 속도면 이 타이어는 5랩도 못 버팁니다. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `loss_turn_{n}` | 30 | 1 ~ 30 | We lost the most time at turn one on that lap. … We lost the most time at turn thirty on that lap. | 가장 많이 잃은 곳은 1번 코너입니다. … 가장 많이 잃은 곳은 30번 코너입니다. |
| `quali_focus_{n}` | 30 | 1 ~ 30 | We keep losing time at turn one, so focus on that one. … We keep losing time at turn thirty, so focus on that one. | 1번 코너에서 계속 시간을 잃고 있습니다. 그 코너에 집중하세요. … 30번 코너에서 계속 시간을 잃고 있습니다. 그 코너에 집중하세요. |
| `loss_sector_{n}` | 3 | 1 ~ 3 | Sector one is where most of the time went. … Sector three is where most of the time went. | 섹터 1에서 가장 많이 잃었습니다. … 섹터 3에서 가장 많이 잃었습니다. |
| `lap_off_best_{n}` | 35 | 1 ~ 80 | That lap was zero point one seconds off your best. … That lap was eight seconds off your best. | 베스트 랩보다 0.1초 느렸습니다. … 베스트 랩보다 8.0초 느렸습니다. |
| `gap_top_{n}` | 35 | 1 ~ 80 | That is zero point one seconds off the top time. … That is eight seconds off the top time. | 1위 기록보다 0.1초 느립니다. … 1위 기록보다 8.0초 느립니다. |
| `practice_rank_{n}` | 22 | 1 ~ 22 | You are the fastest so far. … You are twenty second fastest so far. | 현재 타임시트 1위입니다. … 현재 타임시트 22위입니다. |
| `practice_stint_{n}` | 36 | 5 ~ 40 | This set would last about five laps at this wear rate. … This set would last about forty laps at this wear rate. | 이 마모 속도면 이 타이어는 약 5랩 버팁니다. … 이 마모 속도면 이 타이어는 약 40랩 버팁니다. |

## 8. 상황 콜 (73개 상황, 문장 309개)

레이스 중 벌어지는 일에 반응하는 무전입니다. 감지 코드는 `backend/radio/situations/<주제>.py`, 문장은 `backend/radio/lines/<주제>.py`, 음성 파일은 `backend/data/voice/<주제>/`에 있습니다. 우선순위 **최우선·긴급**은 말하던 무전을 끊고 나가고, **중요**는 분석 무전보다 먼저, **보통·분위기**는 다른 할 말이 없을 때 나갑니다. 긴급 미만은 직선(스로틀 90% 이상, 핸들 중립)에서 시작하고, 유효 시간 안에 차례가 오지 않으면 버립니다. `_v1`·`_v2`로 끝나는 문장은 같은 무전의 다른 표현으로, 돌아가며 씁니다.

### 8-1. 레이스 출발 (`start`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 포메이션 랩 (`formation_lap`) | 중요 | R | 레이스에서 포메이션 랩이 시작될 때 1회 | This is the formation lap. Get the tyres and the brakes up to temperature. |
| 출발 결과 (`start_summary`) | 중요 | R | 1랩을 마치고 2랩에 들어설 때 1회: 그리드보다 몇 계단 올랐는지/밀렸는지 + 현재 순위 | Good start. You made up two places on the opening lap. Position five. Keep it going. |

| key | 영어 | 한국어 |
|---|---|---|
| `formation_lap` | This is the formation lap. Get the tyres and the brakes up to temperature. | 포메이션 랩입니다. 타이어와 브레이크 온도를 올리세요. |
| `start_held` | Good clean start. You held your position. | 깔끔한 출발입니다. 순위를 지켰습니다. |
| `start_lead` | Great start, you lead the race. Build a gap and break the overtake range. | 훌륭한 출발입니다. 선두입니다. 갭을 벌려 오버테이크 범위에서 벗어나세요. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `start_gained_{n}` | 10 | 1 ~ 10 | Good start. You made up one place on the opening lap. … Good start. You made up ten places on the opening lap. | 좋은 출발입니다. 첫 랩에 1계단 올라섰습니다. … 좋은 출발입니다. 첫 랩에 10계단 올라섰습니다. |
| `start_lost_{n}` | 10 | 1 ~ 10 | We lost one place on the opening lap. Stay calm, there is a long way to go. … We lost ten places on the opening lap. Stay calm, there is a long way to go. | 첫 랩에 1계단 밀렸습니다. 침착하세요. 아직 갈 길이 멉니다. … 첫 랩에 10계단 밀렸습니다. 침착하세요. 아직 갈 길이 멉니다. |

### 8-2. 순위 변동 (`position`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 추월 성공 (`pos_gained`) | 중요 | R | 트랙에서 순위가 올라 4초 이상 유지됐을 때: 칭찬(3가지 중 번갈아) + 현재 순위 | Good move, that is the place. Position four. Keep it going. |
| 추월당함 (`pos_lost`) | 중요 | R | 트랙에서 순위가 내려가 4초 이상 유지됐을 때: 격려(3가지 중 번갈아) + 현재 순위 | He is through. Stay with him and get it back. Position six. Keep it going. |
| 선두 등극 (`pos_lead`) | 중요 | R | 트랙에서 추월해 1위가 됐을 때 | You have the lead! Clear track ahead, control the pace from the front. |
| 앞차 피트인으로 순위 상승 (`pos_rival_pit`) | 중요 | R | 앞에 있던 차가 피트인해서 순위가 올랐을 때: 앞이 비었다는 안내 + 현재 순위 | The car ahead is in the pits. You have clear air, use it. Position three. Keep it going. |
| 앞차 리타이어로 순위 상승 (`pos_rival_out`) | 중요 | R | 앞에 있던 차가 리타이어해서 순위가 올랐을 때 + 현재 순위 | The car ahead is out of the race. That is a free place. Position three. Keep it going. |
| 순위 안내 (`pos_update`) | 중요 | R | 세이프티카 중 순위가 바뀌었을 때(피트·언랩): 현재 순위만 | Position seven. Keep it going. |

| key | 영어 | 한국어 |
|---|---|---|
| `pos_gain_v1` | Good move, that is the place. | 좋은 추월입니다. 순위를 가져왔습니다. |
| `pos_gain_v2` | Great overtake. Keep the momentum. | 멋진 추월입니다. 이 기세를 이어 가세요. |
| `pos_gain_v3` | Nicely done. Now pull away from him. | 잘했습니다. 이제 갭을 벌리세요. |
| `pos_lost_v1` | He is through. Stay with him and get it back. | 추월당했습니다. 붙어서 다시 가져오세요. |
| `pos_lost_v2` | Lost the place. Head down, stay in his overtake range. | 순위를 내줬습니다. 집중해서 오버테이크 범위 안에 머무르세요. |
| `pos_lost_v3` | Okay, he got by. Keep it clean, the race is long. | 추월당했습니다. 깔끔하게 가세요. 레이스는 깁니다. |
| `pos_lead_taken` | You have the lead! Clear track ahead, control the pace from the front. | 선두로 올라섰습니다! 앞이 비었습니다. 선두에서 페이스를 조절하세요. |
| `pos_gain_rival_pit` | The car ahead is in the pits. You have clear air, use it. | 앞차가 피트인했습니다. 앞이 비었으니 페이스를 올리세요. |
| `pos_gain_rival_out` | The car ahead is out of the race. That is a free place. | 앞차가 리타이어했습니다. 순위가 하나 올랐습니다. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `pos_now_{n}` | 22 | 1 ~ 22 | You are leading the race. … Position twenty two. Keep it going. | 현재 1위, 선두입니다. … 현재 22위입니다. |

### 8-3. 갭·배틀 (`gaps`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 앞차 사정권 (공격) (`gap_attack`) | 보통 | R | 앞차가 1초 이내일 때 매 랩, 출발선 뒤 150~700 m: 갭(2026 규정이면 오버테이크 모드, 그 전 규정이면 DRS 안내 포함), 두 랩에 한 번은 공격 조언(3가지 중 번갈아). 그 차의 타이어를 아직 말하지 않았으면 조언 대신 타이어 정보, 그다음은 섹터 비교(직전에 둘 다 마친 랩 기준: 가장 많이 따라잡는 섹터 '거기가 기회', 따라잡는 곳이 없으면 가장 많이 잃는 섹터, 세 섹터 모두 빠르면 '모든 섹터에서 빠르다'. 0.05초 이상 차이 날 때만, 같은 내용은 4랩에 한 번) | Gap to car ahead is 0.7 seconds, overtake mode available. You are in range. Get a good exit and use the overtake mode. |
| 뒤차 사정권 (방어) (`gap_defend`) | 보통 | R | 뒤차가 1초 이내일 때 매 랩 같은 구간: 뒤차 갭 + 방어 조언(3가지 중 번갈아, 처음 한 번은 그 차의 타이어 정보). 앞뒤 모두 1초 이내면 랩마다 번갈아 | The car behind is zero point six seconds back. He has overtake mode. Cover the inside into the big stops. |
| 앞차 갭 (`gap_ahead`) | 보통 | R | 배틀이 아닐 때 두 랩에 한 번 같은 구간: 앞차 갭(9.9초 이내) + 지난 랩보다 몇 초 줄었는지/늘었는지(0.1초 이상일 때). 3초 이내인 차의 타이어(컴파운드가 다르면 컴파운드, 같으면 5랩 이상 오래됐는지/새것인지)를 아직 말하지 않았으면 추세 대신 그것을 말함(그 차의 스틴트마다 1회). 3초 이내면 섹터 비교도 같은 자리에 들어감(4랩에 한 번) | Gap to car ahead is 2.4 seconds. That is zero point three seconds less than last lap. |
| 뒤차 갭 (`gap_behind`) | 보통 | R | 배틀이 아닐 때 두 랩에 한 번, 뒤차가 앞차보다 가까우면(4초 이내): 뒤차 갭 + 지난 랩보다 몇 초 줄었는지/늘었는지 | The car behind is one point eight seconds back. That is zero point two seconds less than last lap. |
| 앞뒤 여유 (`gap_clear`) | 분위기 | R | 앞 10초·뒤 4초 안에 차가 없을 때 6랩에 한 번 | Clear behind. No pressure, focus on your own pace. |

| key | 영어 | 한국어 |
|---|---|---|
| `attack_v1` | You are in range. Get a good exit and use the overtake mode. | 사정권입니다. 탈출을 잘 살리고 오버테이크 모드를 쓰세요. |
| `attack_v2` | Keep the pressure on. He will make a mistake. | 계속 압박하세요. 앞차가 실수할 겁니다. |
| `attack_v3` | Be patient and pick your moment. The move will come. | 서두르지 말고 기회를 고르세요. 기회는 옵니다. |
| `defend_v1` | He has overtake mode. Cover the inside into the big stops. | 뒤차가 오버테이크 모드를 씁니다. 큰 브레이킹 구간에서 안쪽을 막으세요. |
| `defend_v2` | The car behind is in range. Use your battery on the exits and keep it clean. | 뒤차가 사정권입니다. 탈출에서 배터리를 쓰고 깔끔하게 가세요. |
| `defend_v3` | Pressure from behind. No mistakes, hit every apex. | 뒤에서 압박이 옵니다. 실수 없이 모든 에이펙스를 지키세요. |
| `attack_drs` | You are in range. Get a good exit and open the DRS early. | 사정권입니다. 탈출을 잘 살리고 DRS를 일찍 여세요. |
| `defend_drs` | He has DRS on you. Cover the inside into the big stops. | 뒤차가 DRS를 씁니다. 큰 브레이킹 구간에서 안쪽을 막으세요. |
| `gap_clear_behind` | Clear behind. No pressure, focus on your own pace. | 뒤는 비었습니다. 압박이 없으니 본인 페이스에 집중하세요. |
| `gap_free_air` | You are in free air. Manage the tyres and hit your marks. | 앞뒤가 비었습니다. 타이어를 관리하며 리듬을 유지하세요. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `gap_behind_{n}` | 39 | 0.2 ~ 4.0 | The car behind is zero point two seconds back. … The car behind is four seconds back. | 뒤차와의 갭은 0.2초입니다. … 뒤차와의 갭은 4초입니다. |
| `gap_ahead_drs_{n}` | 8 | 0.2 ~ 0.9 | Gap to car ahead is zero point two seconds. You have DRS, use it. … Gap to car ahead is zero point nine seconds. You have DRS, use it. | 앞차와의 갭은 0.2초입니다. DRS를 쓸 수 있습니다. … 앞차와의 갭은 0.9초입니다. DRS를 쓸 수 있습니다. |
| `gap_down_{n}` | 15 | 1 ~ 15 | That is zero point one seconds less than last lap. … That is one point five seconds less than last lap. | 지난 랩보다 0.1초 줄었습니다. … 지난 랩보다 1.5초 줄었습니다. |
| `gap_up_{n}` | 15 | 1 ~ 15 | That is zero point one seconds more than last lap. … That is one point five seconds more than last lap. | 지난 랩보다 0.1초 늘었습니다. … 지난 랩보다 1.5초 늘었습니다. |

### 8-4. 상대 차량 (타이어·백마커·페널티) (`rivals`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 백마커 접근 (`traffic`) | 보통 | R | 레이스에서 한 랩 이상 뒤진 차가 트랙 위 150 m 안 앞에 있을 때. 30초에 한 번, 같은 차는 2분에 한 번(2가지 문장 번갈아) | There is traffic ahead, a backmarker. He has blue flags and will let you by. |
| 앞차 페널티 (`rival_penalty_ahead`) | 보통 | R | 바로 앞차에 타임 페널티가 있고 그 차와의 갭이 페널티 + 5초 이내일 때(5초·10초는 전용 문장). 차량·페널티마다 1회 | The car ahead has a five second penalty. Stay within five seconds of him. |
| 뒤차 페널티 (`rival_penalty_behind`) | 보통 | R | 바로 뒤차에 타임 페널티가 있고 5초 이내일 때. 차량·페널티마다 1회 | The car behind has a time penalty. No need to take risks defending. |

| key | 영어 | 한국어 |
|---|---|---|
| `ahead_tyres_older` | His tyres are older than yours. He will struggle before you do. | 앞차 타이어가 더 오래됐습니다. 앞차가 먼저 힘들어질 겁니다. |
| `ahead_tyres_fresher` | The car ahead has fresher tyres than you. | 앞차 타이어가 더 새것입니다. |
| `behind_tyres_fresher` | The car behind has fresher tyres. Expect him to attack. | 뒤차 타이어가 더 새것입니다. 공격해 올 겁니다. |
| `behind_tyres_older` | The car behind is on older tyres. He should drop away. | 뒤차 타이어가 더 오래됐습니다. 곧 떨어질 겁니다. |
| `traffic_v1` | There is traffic ahead, a backmarker. He has blue flags and will let you by. | 앞에 백마커가 있습니다. 블루 플래그를 받았으니 비켜 줄 겁니다. |
| `traffic_v2` | There is a backmarker ahead. Be patient, he will move over. | 앞에 백마커입니다. 서두르지 마세요. 비켜 줄 겁니다. |
| `rival_pen_ahead_5` | The car ahead has a five second penalty. Stay within five seconds of him. | 앞차는 5초 페널티가 있습니다. 5초 이내만 유지하세요. |
| `rival_pen_ahead_10` | The car ahead has a ten second penalty. Stay within ten seconds of him. | 앞차는 10초 페널티가 있습니다. 10초 이내만 유지하세요. |
| `rival_pen_ahead` | The car ahead has a time penalty. Stay close to him to the flag. | 앞차는 타임 페널티가 있습니다. 체커까지 가까이 붙어 있으세요. |
| `rival_pen_behind` | The car behind has a time penalty. No need to take risks defending. | 뒤차는 타임 페널티가 있습니다. 무리해서 막을 필요 없습니다. |
| `sector_best_1` | You are quicker than him in sector one. That is your chance. | 섹터 1에서 앞차보다 빠릅니다. 거기가 기회입니다. |
| `sector_weak_1` | You lose time to him in sector one. Stay close through there. | 섹터 1에서 앞차에게 시간을 잃습니다. 그 구간에서 바짝 붙으세요. |
| `sector_best_2` | You are quicker than him in sector two. That is your chance. | 섹터 2에서 앞차보다 빠릅니다. 거기가 기회입니다. |
| `sector_weak_2` | You lose time to him in sector two. Stay close through there. | 섹터 2에서 앞차에게 시간을 잃습니다. 그 구간에서 바짝 붙으세요. |
| `sector_best_3` | You are quicker than him in sector three. That is your chance. | 섹터 3에서 앞차보다 빠릅니다. 거기가 기회입니다. |
| `sector_weak_3` | You lose time to him in sector three. Stay close through there. | 섹터 3에서 앞차에게 시간을 잃습니다. 그 구간에서 바짝 붙으세요. |
| `ahead_on_soft` | The car ahead is on the soft tyre, a different compound to you. | 앞차는 소프트 타이어입니다. 우리와 다른 컴파운드입니다. |
| `behind_on_soft` | The car behind is on the soft tyre, a different compound to you. | 뒤차는 소프트 타이어입니다. 우리와 다른 컴파운드입니다. |
| `ahead_on_medium` | The car ahead is on the medium tyre, a different compound to you. | 앞차는 미디엄 타이어입니다. 우리와 다른 컴파운드입니다. |
| `behind_on_medium` | The car behind is on the medium tyre, a different compound to you. | 뒤차는 미디엄 타이어입니다. 우리와 다른 컴파운드입니다. |
| `ahead_on_hard` | The car ahead is on the hard tyre, a different compound to you. | 앞차는 하드 타이어입니다. 우리와 다른 컴파운드입니다. |
| `behind_on_hard` | The car behind is on the hard tyre, a different compound to you. | 뒤차는 하드 타이어입니다. 우리와 다른 컴파운드입니다. |
| `ahead_on_inter` | The car ahead is on intermediates, a different compound to you. | 앞차는 인터미디어트 타이어입니다. 우리와 다른 컴파운드입니다. |
| `behind_on_inter` | The car behind is on intermediates, a different compound to you. | 뒤차는 인터미디어트 타이어입니다. 우리와 다른 컴파운드입니다. |
| `ahead_on_wet` | The car ahead is on full wets, a different compound to you. | 앞차는 풀 웨트 타이어입니다. 우리와 다른 컴파운드입니다. |
| `behind_on_wet` | The car behind is on full wets, a different compound to you. | 뒤차는 풀 웨트 타이어입니다. 우리와 다른 컴파운드입니다. |

### 8-5. 피트 전략·피트스톱 (`pit`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 타이어 한계 임박 (`pit_wear_close`) | 보통 | R | 가장 많이 닳은 타이어가 38% 이상일 때 스틴트당 1회(남은 랩이 3랩 이하면 생략) | The tyres are getting close to the limit. Stand by for the pit call. |
| 피트인 콜 (`box_now`) | 최우선 | R | 가장 많이 닳은 타이어가 45% 이상일 때 스틴트마다(피트 후 다시 닳으면 또 나옴). 들어오지 않으면 다음 랩 후반(트랙 60% 지점 이후)에 반복, 최대 3랩. 게임이 복귀 예상 순위를 주면 덧붙임 | Box, box. Box this lap, the tyres are finished. You will rejoin in position eight. Keep it tidy. |
| 체커까지 스테이 아웃 (`pit_stay_out`) | 중요 | R | 45% 이상 닳았지만 남은 랩이 3랩 이하일 때 스틴트당 1회 | The tyres are past their best, but we stay out to the flag. Look after them. |
| 피트 윈도우 예고 (`pit_window_next`) | 보통 | R | 게임의 이상적 피트 랩 한 랩 전, 랩 초반 200~1500 m에서 1회 | The pit window opens next lap. We are ready for you. |
| 피트 윈도우 진입 (`pit_window_open`) | 중요 | R | 게임의 이상적 피트 랩에 들어섰을 때 1회 + 지금 피트인하면 복귀하는 순위 | We are in the pit window now. Box when the tyres start to go. You will rejoin in position eight. Keep it tidy. |
| 피트 윈도우 마지막 랩 (`pit_window_last`) | 긴급 | R | 게임의 피트 윈도우 마지막 랩에 아직 피트인하지 않았을 때 1회 | This is the last lap of the pit window. Box this lap, box this lap. |
| 피트 윈도우 놓침 (`pit_window_missed`) | 중요 | R | 마른 레이스에서 게임이 스톱을 계획했는데(피트 윈도우 있음) 한 번도 피트인하지 않은 채 윈도우 마지막 랩을 넘겼을 때 1회 | We have missed the pit window. We still need to stop, box when you can. |
| 미이행 피트스톱 경고 (`pit_must_stop`) | 최우선 | R | 위와 같은 조건에서 남은 랩이 3랩이 됐는데도 피트인하지 않았을 때 1회. 이때는 '체커까지 스테이 아웃'을 말하지 않음 | We have not made our pit stop yet. Box this lap or the next. |
| 피트 레인 진입 (`pit_entry`) | 긴급 | R | 레이스 중 피트 레인에 들어설 때. 이행할 타임 페널티가 있으면 '이번 스톱에서 페널티 이행'을 덧붙임 | You are in the pit lane. Limiter on, hit your marks. |
| 피트 아웃 (`pit_exit`) | 긴급 | R | 피트스톱을 마치고 트랙에 복귀할 때: 장착한 컴파운드별 아웃랩 조언 + 현재 순위 | Good stop. Fresh mediums on. Build the temperature gently on the out lap. Position nine. Keep it going. |
| 뒤차 피트인 (언더컷 경계) (`rival_pit_behind`) | 보통 | R | 4초 이내에 있던 뒤차가 피트 레인에 들어갔을 때 그 차의 스톱마다 1회 | The car behind is in the pits. Push now, we have to cover the undercut. |

| key | 영어 | 한국어 |
|---|---|---|
| `pit_window_next` | The pit window opens next lap. We are ready for you. | 다음 랩에 피트 윈도우가 열립니다. 준비됐습니다. |
| `pit_window_open` | We are in the pit window now. Box when the tyres start to go. | 지금 피트 윈도우입니다. 타이어가 떨어지기 시작하면 들어오세요. |
| `pit_window_last` | This is the last lap of the pit window. Box this lap, box this lap. | 피트 윈도우 마지막 랩입니다. 이번 랩에 피트인하세요. |
| `pit_window_missed` | We have missed the pit window. We still need to stop, box when you can. | 피트 윈도우를 놓쳤습니다. 아직 스톱이 필요하니 가능할 때 들어오세요. |
| `pit_must_stop` | We have not made our pit stop yet. Box this lap or the next. | 아직 피트스톱을 하지 않았습니다. 이번 랩이나 다음 랩에 들어오세요. |
| `pit_wear_close` | The tyres are getting close to the limit. Stand by for the pit call. | 타이어가 한계에 가까워지고 있습니다. 피트 콜을 기다리세요. |
| `pit_box_v1` | Box, box. Box this lap, the tyres are finished. | 박스, 박스. 이번 랩에 피트인하세요. 타이어가 다 됐습니다. |
| `pit_box_v2` | Box this lap, box this lap. The crew is ready for you. | 이번 랩에 피트인하세요. 크루가 준비됐습니다. |
| `pit_tyres_to_flag` | The tyres are past their best, but we stay out to the flag. Look after them. | 타이어가 한계를 넘었지만 체커까지 그대로 갑니다. 잘 아껴 주세요. |
| `pit_entry` | You are in the pit lane. Limiter on, hit your marks. | 피트 레인입니다. 리미터를 켜고 정지 위치를 정확히 맞추세요. |
| `pit_exit_soft` | Good stop. Fresh softs on. They come in quickly, use the grip. | 좋은 피트스톱입니다. 새 소프트입니다. 금방 올라오니 그립을 쓰세요. |
| `pit_exit_medium` | Good stop. Fresh mediums on. Build the temperature gently on the out lap. | 좋은 피트스톱입니다. 새 미디엄입니다. 아웃랩에서 온도를 천천히 올리세요. |
| `pit_exit_hard` | Good stop. Hards on. They need a lap or two to wake up, be patient. | 좋은 피트스톱입니다. 하드입니다. 한두 랩은 걸리니 기다려 주세요. |
| `pit_exit_inter` | Good stop. Intermediates on. Find the grip and stay off the white lines. | 좋은 피트스톱입니다. 인터미디어트입니다. 그립을 찾고 흰 선은 피하세요. |
| `pit_exit_wet` | Good stop. Full wets on. Take it steady on the out lap. | 좋은 피트스톱입니다. 풀 웨트입니다. 아웃랩은 차분하게 가세요. |
| `pit_rival_behind` | The car behind is in the pits. Push now, we have to cover the undercut. | 뒤차가 피트인했습니다. 지금 밀어붙여 언더컷을 막아야 합니다. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `pit_rejoin_{n}` | 22 | 1 ~ 22 | You will rejoin in the lead. Keep it tidy. … You will rejoin in position twenty two. Keep it tidy. | 피트인하면 1위로 복귀합니다. 깔끔하게 들어오세요. … 피트인하면 22위로 복귀합니다. 깔끔하게 들어오세요. |

### 8-6. 레이스 페이스 (`pace`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 패스티스트 랩 (`fastest_lap`) | 보통 | R | 레이스 3랩 이후 우리가 레이스 최고 랩을 기록했을 때 | That is the fastest lap of the race. Great pace. |
| 패스티스트 랩 상실 (`fastest_lap_lost`) | 분위기 | R | 우리가 갖고 있던 최고 랩을 다른 차가 깼을 때 | We have lost the fastest lap. There is time to take it back. |
| 레이스 개인 베스트 (`race_best`) | 분위기 | R | 깨끗한 랩(SC·피트 제외)이 이번 레이스 본인 최고 기록일 때, 3랩에 한 번 | That is your best lap of the race. Good job. |
| 페이스 개선 (`pace_gain`) | 분위기 | R | 직전 랩보다 0.2~1.0초 빨랐을 때: 실제 차이를 말함(0.1초 단위) | Good lap. That was zero point three seconds quicker than your last lap. |
| 일정한 페이스 (`pace_steady`) | 분위기 | R | 연속 3랩이 0.25초 이내일 때, 8랩에 한 번 | Very consistent laps. That is exactly what we need. |

| key | 영어 | 한국어 |
|---|---|---|
| `pace_race_best` | That is your best lap of the race. Good job. | 이번 레이스 본인 베스트 랩입니다. 좋습니다. |
| `pace_fastest_lap` | That is the fastest lap of the race. Great pace. | 레이스 패스티스트 랩입니다. 페이스가 훌륭합니다. |
| `pace_fastest_lost` | We have lost the fastest lap. There is time to take it back. | 패스티스트 랩을 빼앗겼습니다. 되찾을 시간은 있습니다. |
| `pace_consistent` | Very consistent laps. That is exactly what we need. | 랩 타임이 아주 일정합니다. 바로 이게 필요합니다. |
| `pace_reset` | That lap was well off the pace. Reset and hit your marks. | 그 랩은 페이스가 많이 떨어졌습니다. 가다듬고 리듬을 되찾으세요. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `pace_gain_{n}` | 9 | 2 ~ 10 | Good lap. That was zero point two seconds quicker than your last lap. … Good lap. That was one second quicker than your last lap. | 좋은 랩입니다. 지난 랩보다 0.2초 빨랐습니다. … 좋은 랩입니다. 지난 랩보다 1.0초 빨랐습니다. |

### 8-7. 세이프티카·깃발 (`flags`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 레드 플래그 (`red_flag`) | 최우선 | P Q R | 레드 플래그가 나왔을 때(모든 세션) | Red flag, red flag. Slow down and come back to the pit lane. |
| 세이프티카 투입 (`sc_deployed`) | 최우선 | R | 세이프티카가 나오는 즉시 + 피트 판단: 5랩 넘게 남았고 타이어가 20% 이상 닳았거나 아직 스톱 전이고 피트 윈도우 3랩 이내면 '이번 랩 피트인', 아니면 '스테이 아웃' | Safety car, safety car. Slow down and keep your delta positive. This is a cheap stop. Box this lap, box this lap. |
| 버추얼 세이프티카 투입 (`vsc_deployed`) | 최우선 | R | VSC가 나오는 즉시 | Virtual safety car. Stay positive on the delta. |
| 세이프티카 복귀 예고 (`sc_in`) | 긴급 | R | 게임이 세이프티카 복귀를 알릴 때(이벤트 패킷) | Safety car in this lap. Warm the tyres, the leader controls the restart. |
| 레이스 재개 (`sc_restart`) | 최우선 | R | 세이프티카가 끝나 그린 플래그가 되는 순간 | Green flag, green flag. We are racing, go. |
| VSC 종료 예고 (`vsc_ending`) | 긴급 | R | 게임이 VSC 종료를 알릴 때(이벤트 패킷) | The virtual safety car is ending. Get ready to go. |
| VSC 종료 (`vsc_ended`) | 최우선 | R | VSC가 끝나는 순간 | The track is clear. Back to racing, push. |
| 옐로 플래그 (`yellow_flag`) | 긴급 | P Q R | 마셜 포스트에 옐로가 뜨면 그 섹터를 말함(내 위치에서 가장 먼저 만나는 섹터). 섹터를 알 수 없으면 내 차에 옐로가 표시될 때 일반 문장. SC 중 제외, 30초에 한 번. 퀄리파잉 푸시 랩 중이면 '이번 랩은 어렵다' | Yellow flag in sector two. No overtaking, be ready to lift. |
| 트랙 클리어 (`flag_clear`) | 중요 | P Q R | 옐로 플래그 무전 뒤 내 차와 모든 섹터에서 깃발이 3초 이상 사라졌을 때 | The track is clear. Green flag. |
| 블루 플래그 (`blue_flag`) | 긴급 | R | 레이스에서 내 차에 블루 플래그가 표시될 때, 40초에 한 번 | Blue flag. Let the faster car through and lose as little time as you can. |

| key | 영어 | 한국어 |
|---|---|---|
| `sc_deployed` | Safety car, safety car. Slow down and keep your delta positive. | 세이프티카입니다. 속도를 줄이고 델타를 플러스로 유지하세요. |
| `sc_box` | This is a cheap stop. Box this lap, box this lap. | 지금이 싸게 피트인할 기회입니다. 이번 랩에 들어오세요. |
| `sc_stay_out` | We stay out. Keep heat in the tyres and the brakes. | 그대로 갑니다. 타이어와 브레이크 온도를 유지하세요. |
| `sc_in_this_lap` | Safety car in this lap. Warm the tyres, the leader controls the restart. | 세이프티카가 이번 랩에 들어갑니다. 타이어를 데우세요. 재출발은 선두가 정합니다. |
| `sc_restart` | Green flag, green flag. We are racing, go. | 그린 플래그입니다. 레이스 재개, 가세요. |
| `vsc_deployed` | Virtual safety car. Stay positive on the delta. | 버추얼 세이프티카입니다. 델타를 플러스로 유지하세요. |
| `vsc_ending` | The virtual safety car is ending. Get ready to go. | 버추얼 세이프티카가 곧 끝납니다. 준비하세요. |
| `vsc_ended` | The track is clear. Back to racing, push. | 트랙이 정리됐습니다. 레이스 재개, 밀어붙이세요. |
| `flag_yellow` | Yellow flag ahead. No overtaking, be ready to lift. | 앞에 옐로 플래그입니다. 추월 금지, 속도를 줄일 준비를 하세요. |
| `flag_yellow_s1` | Yellow flag in sector one. No overtaking, be ready to lift. | 섹터 1에 옐로 플래그입니다. 추월 금지, 속도를 줄일 준비를 하세요. |
| `flag_yellow_s2` | Yellow flag in sector two. No overtaking, be ready to lift. | 섹터 2에 옐로 플래그입니다. 추월 금지, 속도를 줄일 준비를 하세요. |
| `flag_yellow_s3` | Yellow flag in sector three. No overtaking, be ready to lift. | 섹터 3에 옐로 플래그입니다. 추월 금지, 속도를 줄일 준비를 하세요. |
| `flag_yellow_quali` | Yellow flag on track. Lift, that lap is compromised. | 옐로 플래그입니다. 속도를 줄이세요. 이번 랩은 어렵습니다. |
| `flag_clear` | The track is clear. Green flag. | 트랙이 정리됐습니다. 그린 플래그입니다. |
| `flag_blue` | Blue flag. Let the faster car through and lose as little time as you can. | 블루 플래그입니다. 빠른 차를 보내 주고 시간 손실을 줄이세요. |
| `flag_red` | Red flag, red flag. Slow down and come back to the pit lane. | 레드 플래그입니다. 속도를 줄이고 피트 레인으로 돌아오세요. |

### 8-8. 트랙 리밋·페널티 (`penalties`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 트랙 리밋 경고 (`track_limits`) | 중요 | R | 레이스에서 코너 커팅 경고가 늘 때마다: 1·2·3번째 경고 문장이 다르고 4번째부터는 '페널티는 안 된다' | Track limits again. That is two warnings now. |
| 타임 페널티 (`time_penalty`) | 긴급 | R | 페널티 시간이 늘었을 때: 5초·10초는 전용 문장, 그 밖은 일반 문장 | We have a five second time penalty. Build a gap to the car behind. |
| 드라이브 스루 페널티 (`drive_through`) | 긴급 | R | 드라이브 스루 페널티를 받았을 때 | Drive through penalty. We have to serve it within three laps. |
| 스톱 앤 고 페널티 (`stop_go`) | 긴급 | R | 스톱 앤 고 페널티를 받았을 때 | Stop and go penalty. We serve it in the pit lane within three laps. |
| 페널티 이행 (`penalty_served`) | 보통 | R | 드라이브 스루 / 스톱 앤 고를 이행했을 때 | Penalty served. Back to it. |

| key | 영어 | 한국어 |
|---|---|---|
| `limits_warn_1` | Track limits. That is your first warning, keep it inside the white lines. | 트랙 리밋입니다. 첫 번째 경고입니다. 흰 선 안으로 달리세요. |
| `limits_warn_2` | Track limits again. That is two warnings now. | 또 트랙 리밋입니다. 경고가 두 번입니다. |
| `limits_warn_3` | Third warning for track limits. One more and it is a penalty. | 트랙 리밋 세 번째 경고입니다. 한 번 더면 페널티입니다. |
| `limits_warn_more` | Track limits again. We cannot afford a penalty, keep it clean. | 또 트랙 리밋입니다. 페널티는 안 됩니다. 깔끔하게 달리세요. |
| `pen_time_5` | We have a five second time penalty. Build a gap to the car behind. | 5초 타임 페널티를 받았습니다. 뒤차와 갭을 벌리세요. |
| `pen_time_10` | We have a ten second time penalty. Head down, every lap counts now. | 10초 타임 페널티를 받았습니다. 집중하세요. 이제 매 랩이 중요합니다. |
| `pen_time` | We have picked up a time penalty. Head down and build a gap. | 타임 페널티를 받았습니다. 집중해서 갭을 벌리세요. |
| `pen_drive_through` | Drive through penalty. We have to serve it within three laps. | 드라이브 스루 페널티입니다. 3랩 안에 이행해야 합니다. |
| `pen_stop_go` | Stop and go penalty. We serve it in the pit lane within three laps. | 스톱 앤 고 페널티입니다. 3랩 안에 피트 레인에서 이행합니다. |
| `pen_serve_stop` | We serve the time penalty at this stop. Stay calm in the box. | 이번 스톱에서 타임 페널티를 이행합니다. 박스에서 침착하게 기다리세요. |
| `pen_served` | Penalty served. Back to it. | 페널티를 이행했습니다. 다시 집중하세요. |

### 8-9. 차량 상태 (손상·연료·배터리·타이어 온도) (`car`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 접촉 (`contact`) | 긴급 | R | 레이스에서 게임이 내 차의 충돌(중간 이상)을 알릴 때(이벤트 패킷), 20초에 한 번 | We saw the contact. Checking the car now, carry on. |
| 스핀·트랙 위 정지 (`spin`) | 중요 | P Q R | 트랙 위에서 시속 120 km 이상으로 달리다 6초 안에 시속 30 km 아래로 떨어졌을 때(피트·SC·포메이션 랩 제외), 30초에 한 번 | Okay, keep calm. Get going again, we are checking the car. |
| 프런트 손상 (`damage_front`) | 최우선 | P Q R | 프런트 윙 손상이 10% 이상이 되면 '작은 손상', 40% 이상이 되면 '이번 랩 피트인, 노즈 교체'(모든 세션) | Big damage on the front of the car. Box this lap for repairs. |
| 리어 손상 (`damage_rear`) | 중요 | P Q R | 리어 윙 손상이 15% 이상이 됐을 때 | We have damage at the rear of the car. Take care in the fast corners. |
| 플로어 손상 (`damage_floor`) | 중요 | P Q R | 플로어·디퓨저·사이드포드 손상이 20% 이상이 됐을 때 | The floor of the car is damaged. You will lose some downforce, adjust your braking. |
| 타이어 손상 (`damage_tyre`) | 최우선 | R | 레이스에서 타이어 손상이 60% 이상이고 마모보다 30%p 이상 클 때(펑처) 스틴트당 1회 | We see damage on a tyre. Box this lap, box this lap. |
| 연료 부족 (`fuel_short`) | 보통 | R | 레이스 3랩 이후 연료가 완주 기준 0.3랩 넘게 모자라면 '리프트 앤 코스트', 1랩 넘게 모자라면 '위험'. 모자란 동안 5랩마다 반복 | We are short on fuel. Lift early before the big braking zones. |
| 연료 정상화 (`fuel_ok`) | 보통 | R | 연료 부족 무전 뒤 연료가 목표치로 돌아왔을 때 | Fuel is back on target. You can push again. |
| 연료 여유 (`fuel_plenty`) | 보통 | R | 레이스 마지막 구간(남은 랩 5랩 또는 전체의 1/4 이하)에 연료가 1랩 이상 남을 때 1회 | We have fuel in hand. No need to save, push to the end. |
| 배터리 부족 (`battery_low`) | 보통 | R | 레이스에서 배터리가 8% 아래로 2초 이상 머물 때, 3랩에 한 번 | Battery is low. Harvest for a few corners before you attack again. |
| 배터리 가득 (`battery_full`) | 보통 | R | 레이스에서 배터리가 95% 이상이고 앞차가 1.5초 이내일 때, 4랩에 한 번 | Battery is full. Use it, do not waste the energy. |
| 타이어 온도 (`tyre_temps`) | 보통 | R | 레이스에서 지난 랩 평균 표면 온도가 앞/뒤 한쪽만 103 °C 이상(6 °C 이상 차이)이면 그쪽 과열, 앞뒤 모두 80 °C 미만이면 '차갑다'. SC·피트 랩 제외, 5랩에 한 번 | Rear temperatures are climbing. Be smooth on the throttle out of the slow corners. |

| key | 영어 | 한국어 |
|---|---|---|
| `car_spin` | Okay, keep calm. Get going again, we are checking the car. | 괜찮습니다, 침착하세요. 다시 출발하세요. 차량을 점검하고 있습니다. |
| `dmg_contact` | We saw the contact. Checking the car now, carry on. | 접촉을 확인했습니다. 차량을 점검 중이니 계속 달리세요. |
| `dmg_front_light` | There is some damage on the front of the car. It is small, carry on. | 차량 앞쪽에 손상이 조금 있습니다. 크지 않으니 계속 달리세요. |
| `dmg_front_heavy` | Big damage on the front of the car. Box this lap for repairs. | 차량 앞쪽 손상이 큽니다. 이번 랩에 들어와 수리하세요. |
| `dmg_rear` | We have damage at the rear of the car. Take care in the fast corners. | 차량 뒤쪽에 손상이 있습니다. 고속 코너에서 조심하세요. |
| `dmg_floor` | The floor of the car is damaged. You will lose some downforce, adjust your braking. | 플로어가 손상됐습니다. 다운포스가 줄어드니 브레이킹을 조절하세요. |
| `dmg_tyre` | We see damage on a tyre. Box this lap, box this lap. | 타이어가 손상됐습니다. 이번 랩에 피트인하세요. |
| `fuel_save` | We are short on fuel. Lift early before the big braking zones. | 연료가 부족합니다. 큰 브레이킹 구간 앞에서 일찍 발을 떼세요. |
| `fuel_critical` | Fuel is critical. We need lift and coast every lap to make the flag. | 연료가 위험합니다. 완주하려면 매 랩 리프트 앤 코스트가 필요합니다. |
| `fuel_ok` | Fuel is back on target. You can push again. | 연료가 목표치로 돌아왔습니다. 다시 밀어붙여도 됩니다. |
| `fuel_plenty` | We have fuel in hand. No need to save, push to the end. | 연료가 남습니다. 아낄 필요 없으니 끝까지 밀어붙이세요. |
| `ers_low` | Battery is low. Harvest for a few corners before you attack again. | 배터리가 부족합니다. 몇 코너 동안 충전한 뒤 다시 공격하세요. |
| `ers_full` | Battery is full. Use it, do not waste the energy. | 배터리가 가득 찼습니다. 낭비하지 말고 쓰세요. |
| `tyres_fronts_hot` | Front tyre temperatures are high. Ease the entry speed for a few corners. | 앞타이어 온도가 높습니다. 몇 코너 동안 진입 속도를 줄이세요. |
| `tyres_rears_hot` | Rear temperatures are climbing. Be smooth on the throttle out of the slow corners. | 뒤타이어 온도가 오르고 있습니다. 저속 코너 탈출에서 가속을 부드럽게 하세요. |
| `tyres_cold` | The tyres are cold. Push harder to bring the temperature up. | 타이어가 차갑습니다. 더 밀어붙여 온도를 올리세요. |

### 8-10. 날씨 (`weather`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 비 예보 (`rain_forecast`) | 중요 | P Q R | 지금은 마른 상태인데 이 세션 예보에 비가 15·10·5분 안으로 들어올 때 각각 1회 | We expect rain in about ten minutes. Keep it in mind. |
| 비 시작 (`rain_start`) | 긴급 | P Q R | 날씨가 비로 바뀌는 순간 | It is starting to rain. Careful on the kerbs and the white lines. |
| 인터미디어트 교체 콜 (`box_inters`) | 최우선 | R | 레이스에서 약한 비가 90초 이상 이어지는데 슬릭을 끼고 있을 때 1회(남은 랩 2랩 이하면 생략) | The track is too wet for slicks. Box this lap for intermediates. |
| 풀 웨트 교체 콜 (`box_wets`) | 최우선 | R | 레이스에서 폭우가 30초 이상 이어지는데 풀 웨트가 아닐 때 1회 | It is heavy rain now. Box this lap for the full wets. |
| 비 그침 (`rain_stopped`) | 중요 | P Q R | 비가 그치는 순간 | The rain has stopped. We are watching for the crossover to slicks. |

| key | 영어 | 한국어 |
|---|---|---|
| `wx_rain_in_5` | Rain is expected in about five minutes. Stay out for now, we will call the tyres. | 약 5분 뒤 비가 예상됩니다. 일단 그대로 가세요. 타이어는 저희가 부릅니다. |
| `wx_rain_in_10` | We expect rain in about ten minutes. Keep it in mind. | 약 10분 뒤 비가 예상됩니다. 염두에 두세요. |
| `wx_rain_in_15` | The radar shows rain in about fifteen minutes. | 레이더상 약 15분 뒤 비가 옵니다. |
| `wx_rain_start` | It is starting to rain. Careful on the kerbs and the white lines. | 비가 내리기 시작합니다. 연석과 흰 선에서 조심하세요. |
| `wx_box_inters` | The track is too wet for slicks. Box this lap for intermediates. | 슬릭으로는 트랙이 너무 젖었습니다. 이번 랩에 들어와 인터미디어트로 바꾸세요. |
| `wx_box_wets` | It is heavy rain now. Box this lap for the full wets. | 비가 많이 옵니다. 이번 랩에 들어와 풀 웨트로 바꾸세요. |
| `wx_rain_stopped` | The rain has stopped. We are watching for the crossover to slicks. | 비가 그쳤습니다. 슬릭으로 바꿀 시점을 보고 있습니다. |

### 8-11. 남은 랩·남은 시간 (`progress`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 레이스 절반 (`half_distance`) | 보통 | R | 10랩 이상 레이스의 절반을 넘는 랩에 들어설 때 1회 | Half distance. Keep this rhythm, you are doing a good job. |
| 남은 랩 (`laps_to_go`) | 보통 | R | 랩이 바뀔 때: 10랩 남음(20랩 이상 레이스), 5랩 남음(9랩 이상), 2랩 남음(5랩 이상) | Five laps to go. Bring it home. |
| 마지막 랩 (`last_lap`) | 중요 | R | 마지막 랩에 들어설 때: 뒤차가 1.5초 이내면 '실수 금지', 앞차가 1.5초 이내면 '전부 쏟아부어라', 아니면 기본 문장 | Last lap, last lap. Bring it home. |
| 남은 시간 (`time_left`) | 보통 | P Q | 프랙티스: 10분·5분 남았을 때, 퀄리파잉: 5분·2분 남았을 때(세션이 그 두 배보다 길 때만) | Five minutes left in the session. Time for one more run. |
| 세션 종료 체커 (`session_flag`) | 중요 | P Q | 프랙티스·퀄리파잉 시간이 0이 됐는데 플라잉 랩 중일 때 | The chequered flag is out. Finish this lap, it still counts. |

| key | 영어 | 한국어 |
|---|---|---|
| `laps_half` | Half distance. Keep this rhythm, you are doing a good job. | 레이스 절반입니다. 이 리듬을 유지하세요. 잘하고 있습니다. |
| `laps_10` | Ten laps to go. Keep it tidy. | 10랩 남았습니다. 깔끔하게 가세요. |
| `laps_5` | Five laps to go. Bring it home. | 5랩 남았습니다. 끝까지 가져갑시다. |
| `laps_2` | Two laps to go. Stay focused. | 2랩 남았습니다. 집중하세요. |
| `laps_last` | Last lap, last lap. Bring it home. | 마지막 랩입니다. 끝까지 가져갑시다. |
| `last_lap_attack` | Last lap. He is right there, give it everything. | 마지막 랩입니다. 앞차가 바로 앞입니다. 전부 쏟아부으세요. |
| `last_lap_defend` | Last lap. He is right behind you, no mistakes. | 마지막 랩입니다. 뒤차가 바로 뒤입니다. 실수는 안 됩니다. |
| `time_10` | There are ten minutes left in the session. | 세션 종료까지 10분 남았습니다. |
| `time_5` | Five minutes left in the session. Time for one more run. | 세션 종료까지 5분 남았습니다. 한 번 더 달릴 시간입니다. |
| `time_2` | Two minutes to go. This is your last lap, make it count. | 2분 남았습니다. 마지막 랩입니다. 꼭 살리세요. |
| `time_flag` | The chequered flag is out. Finish this lap, it still counts. | 체커기가 나왔습니다. 이번 랩은 유효하니 끝까지 달리세요. |

### 8-12. 레이스 종료 (`finish`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 체커 플래그 (`finish`) | 최우선 | R | 레이스를 완주하는 순간: 순위별 문장(우승 / 포디움 / 포인트 / 그 밖) + 패스티스트 랩을 가졌으면 그 안내, 아니고 그리드보다 3계단 이상 올랐으면 그 안내 | Chequered flag. Position three, that is a podium! Great drive, well done. You made up places from the grid today. Good racing. |
| 쿨다운 랩 (`cooldown`) | 보통 | R | 체커 무전 14초 뒤 1회 | Slow down lap now. Pick up some rubber and bring the car home. |
| 리타이어 (`retired`) | 중요 | R | 레이스 중 내 차가 리타이어 / DNF 처리될 때 | That is the end of our race. Sorry about that, we will come back. |

| key | 영어 | 한국어 |
|---|---|---|
| `finish_gained` | You made up places from the grid today. Good racing. | 오늘 그리드보다 순위를 끌어올렸습니다. 좋은 레이스였습니다. |
| `finish_fastest_lap` | And you have the fastest lap of the race. | 그리고 패스티스트 랩도 가져왔습니다. |
| `finish_cooldown` | Slow down lap now. Pick up some rubber and bring the car home. | 쿨다운 랩입니다. 고무를 묻히면서 차를 데려오세요. |
| `finish_dnf` | That is the end of our race. Sorry about that, we will come back. | 레이스는 여기까지입니다. 아쉽습니다. 다음에 다시 합시다. |

| 패턴 | 개수 | 값 범위 | 예시 (영어) | 예시 (한국어) |
|---|---|---|---|---|
| `finish_p{n}` | 22 | 1 ~ 22 | Chequered flag! Position one, that is the victory! Brilliant drive, absolutely brilliant. … Chequered flag. Position twenty two at the end. We will come back stronger. | 체커 플래그! 우승입니다! 정말 훌륭한 주행이었습니다. … 체커 플래그. 22위로 마쳤습니다. 다음에 더 강하게 돌아옵시다. |

### 8-13. 퀄리파잉 컷 (`qualifying`)

| 상황 | 우선순위 | 세션 | 나오는 조건 | 예시 |
|---|---|---|---|---|
| 퀄리파잉 컷 (`quali_cut`) | 보통 | Q | Q1·Q2(스프린트 슛아웃 1·2 포함)에서 랩을 마칠 때마다 타임시트 순위를 컷과 비교: 탈락권이면 '탈락권', 컷 라인과 그 바로 위면 '버블', 탈락권·버블에서 벗어나면 '통과할 것 같다'. 상태가 바뀔 때와, 탈락권이면 3랩마다 | You are in the drop zone. We need a better lap to get through. |

| key | 영어 | 한국어 |
|---|---|---|
| `quali_drop_zone` | You are in the drop zone. We need a better lap to get through. | 탈락권입니다. 통과하려면 더 좋은 랩이 필요합니다. |
| `quali_on_bubble` | You are on the bubble. We need another clean lap to be safe. | 컷 라인에 걸려 있습니다. 안전하려면 깨끗한 랩이 하나 더 필요합니다. |
| `quali_safe` | That should be enough to get through. Good job. | 이 기록이면 통과할 것 같습니다. 잘했습니다. |

## 9. 파일 위치

| 폴더 | 파일 수 | 내용 |
|---|---|---|
| `backend/data/voice/clips/` | 31 | 2장 고정 무전 |
| `backend/data/voice/phrases/` | 139 | 3장 값별 문장 |
| `backend/data/voice/segments/` | 0 | 3장 이어 붙이기용 조각 (하위 폴더) |
| `backend/data/voice/setup/` | 12 | 4장 셋업 조언 |
| `backend/data/voice/qa/` | 359 | 5장 질문 답변 |
| `backend/data/voice/race/` | 124 | 6장 레이스 무전 |
| `backend/data/voice/debrief/` | 200 | 7장 랩 디브리프 무전 |
| `backend/data/voice/start/` | 23 | 8장 레이스 출발 |
| `backend/data/voice/position/` | 31 | 8장 순위 변동 |
| `backend/data/voice/gaps/` | 87 | 8장 갭·배틀 |
| `backend/data/voice/rivals/` | 26 | 8장 상대 차량 (타이어·백마커·페널티) |
| `backend/data/voice/pit/` | 38 | 8장 피트 전략·피트스톱 |
| `backend/data/voice/pace/` | 14 | 8장 레이스 페이스 |
| `backend/data/voice/flags/` | 16 | 8장 세이프티카·깃발 |
| `backend/data/voice/penalties/` | 11 | 8장 트랙 리밋·페널티 |
| `backend/data/voice/car/` | 16 | 8장 차량 상태 (손상·연료·배터리·타이어 온도) |
| `backend/data/voice/weather/` | 7 | 8장 날씨 |
| `backend/data/voice/progress/` | 11 | 8장 남은 랩·남은 시간 |
| `backend/data/voice/finish/` | 26 | 8장 레이스 종료 |
| `backend/data/voice/qualifying/` | 3 | 8장 퀄리파잉 컷 |
| `backend/data/voice/reference/` | 5 | 음성 학습용 원본 목소리 |
