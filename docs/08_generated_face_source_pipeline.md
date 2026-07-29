# 신규 얼굴 원화 적용 파이프라인

기존 눈과 입 이미지를 확대해서 재분해하지 않는다. 원본 이미지는 캐릭터 정체성, 색, 눈·코·입 앵커와 얼굴 비율을 확인하는 기준으로만 사용한다.

## 생성 세트

생성 원화는 4열 3행 아틀라스로 관리한다.

1. 중립 눈 좌우
2. 감은 눈 좌우
3. 웃는 눈 좌우
4. 중립 입
5. A/I/U/E/O 입

각 셀에는 얼굴이나 피부 조각 없이 해당 파츠 하나만 있어야 한다. 아틀라스는 크로마키 제거 후 셀별 투명 PNG로 분리한다.

## 적용 원칙

1. 중립 눈과 중립 입은 사용자가 확정한 얼굴 앵커 박스에 맞춘다.
2. 중립 눈은 sclera, shadow, iris, pupil, highlight, upper/lower lash로 분리한다.
3. 감은 눈 원화는 숨김 상태의 eyelid 레이어로 사용한다.
4. A 입 원화에서 cavity, teeth, tongue를 분리한다.
5. I/U/E/O 원화는 Cubism Blend Shape 키폼의 형태 기준으로 사용한다.
6. 생성 세트가 구조 검증을 통과한 경우에만 활성화한다.
7. 검증 실패 또는 생성 세트 부재 시 기존 파츠 분해 방식은 비상용 fallback으로만 남긴다.

## 산출물

- `outputs/generated/chisa/face_rig_generated/generated_face_source_manifest.json`
- `outputs/generated/chisa/face_rig_generated/cells/`
- `outputs/generated/chisa/face_rig_generated/previews/chisa_generated_face_cells_contact_sheet.png`
- `outputs/live2d/chisa_cubism_import/chisa_cubism_import.psd`
- `outputs/live2d/chisa_cubism_import/chisa_rig_preview.html`

매니페스트의 `face_art_source`가 `reference_guided_new_generation_not_legacy_crop`인지 확인해야 신규 원화가 실제 패키지에 적용된 것이다.
