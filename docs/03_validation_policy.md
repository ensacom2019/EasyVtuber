# Validation Policy

## Numeric Validation

배경을 제외한 캐릭터 전경 중심으로 평가한다.

- Foreground SSIM
- Foreground MAE similarity
- Foreground mask IoU
- Foreground mask recall
- OpenCV NCC
- Diff preview

높은 점수가 곧 좋은 Live2D 파츠라는 뜻은 아니다. 원본 픽셀을 분해했다가 다시 합치면 점수는 높지만, 리깅 가능한 재생성 파츠와는 다르다.

## Visual Validation

다음 항목을 사람이 눈으로 확인한다.

- 얼굴 비율이 원본/레퍼런스와 맞는가
- 눈, 코, 입이 얼굴 가이드 위치에 맞는가
- 머리 크기가 얼굴과 머리카락 양에 맞는가
- 옆머리가 과도하게 넓지 않은가
- 상체와 하체 경계가 자연스러운가
- 목이 상체와 얼굴 사이에서 뜨거나 겹치지 않는가
- 분리한 장식이 원래 파츠에 남아 있지 않은가

## Acceptance

통과 파츠는 `accepted`로 승격할 때 bbox, anchor, layer order, source reference, preview, diff, pass reason을 기록한다.
