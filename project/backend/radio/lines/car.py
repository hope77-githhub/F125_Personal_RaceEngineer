"""The car during a race: contact and damage, fuel, battery and tyre temperatures.
The voice cannot say "wing" clearly, so damage lines say "the front of the car" and "repairs"."""
FOLDER = "car"
TITLE = "차량 상태 (손상·연료·배터리·타이어 온도)"

LINES = {
    "car_spin": ("Okay, keep calm. Get going again, we are checking the car.",
                 "괜찮습니다, 침착하세요. 다시 출발하세요. 차량을 점검하고 있습니다."),
    "dmg_contact": ("We saw the contact. Checking the car now, carry on.",
                    "접촉을 확인했습니다. 차량을 점검 중이니 계속 달리세요."),
    "dmg_front_light": ("There is some damage on the front of the car. It is small, carry on.",
                        "차량 앞쪽에 손상이 조금 있습니다. 크지 않으니 계속 달리세요."),
    "dmg_front_heavy": ("Big damage on the front of the car. Box this lap for repairs.",
                        "차량 앞쪽 손상이 큽니다. 이번 랩에 들어와 수리하세요."),
    "dmg_rear": ("We have damage at the rear of the car. Take care in the fast corners.",
                 "차량 뒤쪽에 손상이 있습니다. 고속 코너에서 조심하세요."),
    "dmg_floor": ("The floor of the car is damaged. You will lose some downforce, adjust your braking.",
                  "플로어가 손상됐습니다. 다운포스가 줄어드니 브레이킹을 조절하세요."),
    "dmg_tyre": ("We see damage on a tyre. Box this lap, box this lap.",
                 "타이어가 손상됐습니다. 이번 랩에 피트인하세요."),
    "fuel_save": ("We are short on fuel. Lift early before the big braking zones.",
                  "연료가 부족합니다. 큰 브레이킹 구간 앞에서 일찍 발을 떼세요."),
    "fuel_critical": ("Fuel is critical. We need lift and coast every lap to make the flag.",
                      "연료가 위험합니다. 완주하려면 매 랩 리프트 앤 코스트가 필요합니다."),
    "fuel_ok": ("Fuel is back on target. You can push again.",
                "연료가 목표치로 돌아왔습니다. 다시 밀어붙여도 됩니다."),
    "fuel_plenty": ("We have fuel in hand. No need to save, push to the end.",
                    "연료가 남습니다. 아낄 필요 없으니 끝까지 밀어붙이세요."),
    "ers_low": ("Battery is low. Harvest for a few corners before you attack again.",
                "배터리가 부족합니다. 몇 코너 동안 충전한 뒤 다시 공격하세요."),
    "ers_full": ("Battery is full. Use it, do not waste the energy.",
                 "배터리가 가득 찼습니다. 낭비하지 말고 쓰세요."),
    "tyres_fronts_hot": ("Front tyre temperatures are high. Ease the entry speed for a few corners.",
                         "앞타이어 온도가 높습니다. 몇 코너 동안 진입 속도를 줄이세요."),
    "tyres_rears_hot": ("Rear temperatures are climbing. Be smooth on the throttle out of the slow corners.",
                        "뒤타이어 온도가 오르고 있습니다. 저속 코너 탈출에서 가속을 부드럽게 하세요."),
    "tyres_cold": ("The tyres are cold. Push harder to bring the temperature up.",
                   "타이어가 차갑습니다. 더 밀어붙여 온도를 올리세요."),
}
