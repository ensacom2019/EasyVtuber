# 앞머리·뒷머리 연결 규칙

현재 구조에서는 `head_face_base`가 뒷머리보다 위에 있으므로, 앞머리 파츠가 정수리 피부 영역까지 가려야 한다. 따라서 새 파츠는 정수리·앞머리 연결층으로 만들되, 뒷머리와 색·가르마·하이라이트가 이어져 하나의 머리처럼 보여야 한다.

## 적용 규칙

1. 뒷머리의 바깥 실루엣은 유지하고, 연결층만 안쪽 정수리 범위로 확장한다.
2. `hair_crown`은 `head_face_base` 위에서 피부가 비치지 않도록 정수리 영역을 채운다.
3. 바깥 경계는 뒷머리 내부에서 끝나며, 밝은 외곽선 대신 동일한 어두운 모발색으로 이어진다.
4. 뒷머리의 기본색, 하이라이트 밝기, 가르마 방향과 선 굵기를 기준으로 맞춘다.
5. 앞머리 외곽에 밝은 테두리를 두지 않는다.
6. `hair_back`, `hair_crown`, `hair_front`, 리본 매듭은 먼저 `D_HairCommon`의 공통 관성을 받는다.
7. `hair_crown`은 공통 움직임에 고정하고, `D_HairBack`과 `D_HairFront`에서는 끝부분만 작은 국소 흔들림을 받는다.
8. 새 후보는 이전 후보를 덮어쓰지 않고 새 버전으로 저장한다.

## 검증

- 기존 배치 박스 안에서 피부가 드러나는 큰 투명 틈이 없어야 한다.
- 생성 파츠에 크로마키 녹색이 남지 않아야 한다.
- 뒷머리와 겹치는 영역의 밝기 차이를 별도 기록한다.
- 원본, 이전 합성, 새 합성을 한 장의 비교 프리뷰로 확인한다.

## 산출물

- `outputs/generated/chisa/hair_transition_generated/generated_front_hair_manifest.json`
- `outputs/generated/chisa/hair_transition_generated/previews/chisa_hair_front_candidate11_back_lift_review.png`
- `outputs/generated/chisa/gpt_image_parts/alpha/gpt_hair_crown_candidate_03_back_lift_connector_alpha.png`
- `outputs/generated/chisa/gpt_image_parts/alpha/gpt_hair_front_candidate_11_guided_bangs_alpha.png`
