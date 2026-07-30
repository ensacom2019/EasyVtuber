# Final Part Generation Gate

## Non-negotiable Rule

원본 이미지는 캐릭터의 디자인, 좌표, 색상, 포즈를 판단하는 기준이다. 원본에서 색 영역을 잘라낸 PNG, 알파 마스크, 외곽선 추적 결과는 **가이드 또는 검토 후보**일 뿐이며 최종 Live2D 파츠로 승격할 수 없다.

최종 파츠는 원본의 앵커와 재질 정보를 참고해 새로 생성하거나 새로 그린 독립 이미지여야 한다. 특히 앞머리 뒤, 턱 아래, 팔 뒤, 꼬리 뒤처럼 가려진 부분은 원본 픽셀을 늘리거나 복사하지 않고 새로 채운다.

## Required Manifest Fields

각 최종 파츠는 다음 값을 가져야 한다.

```json
{
  "material_origin": "reference_guided_new_generation",
  "source_pixel_reuse": false,
  "source_extraction_used_for_final_art": false,
  "occluded_region_policy": "newly_drawn_or_generated",
  "review_state": "approved"
}
```

`source_pixel_reuse: true`, `material_origin: source_extraction`, 또는 `review_state: candidate`가 하나라도 있으면 해당 매니페스트은 최종 파츠 묶음으로 사용할 수 없다.

## Allowed Use of Masks

- 파츠 소유 영역, 외곽 경로, 색상 팔레트, 앵커 추정
- 생성 프롬프트의 제외 조건: 예를 들어 앞머리에는 귀·목·피부·눈썹을 그리지 않음
- 생성 후 배치, 실루엣, 배경 누수, 레이어 순서의 검증

## Forbidden Use

- 마스크를 씌운 원본 PNG를 최종 PNG로 등록
- 원본의 눈·입·머리카락을 잘라 최종 표정 또는 변형용 파츠로 사용
- 원본의 빈 부분을 늘리거나 미러링해서 가려진 영역을 보완
- 높은 원본/조립 IoU를 생성 파츠 품질로 선언

## Validation

최종 파츠 매니페스트를 만들면 다음 명령을 실행한다.

```powershell
python scripts/validate_final_part_origin.py <final-part-manifest.json>
```

이 검증은 알파·배치 품질을 보장하지 않는다. 원본 픽셀 재사용 금지와 새로 그린 가려진 영역이라는 승격 조건만 강제한다.
