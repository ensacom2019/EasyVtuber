# Live2D 상세 얼굴 리깅 설계

이 문서는 눈과 입을 단일 이미지 변형으로 처리하지 않고 실제 Cubism ArtMesh, clipping, parameter, Blend Shape 구조로 제작하기 위한 공통 기준이다.

## 1. 공식 근거

2026-07-11 기준 Live2D 공식 문서를 우선 근거로 사용했다.

| 주제 | 적용 기준 | 공식 자료 |
|---|---|---|
| 표준 ID | 눈 열림은 `ParamEyeLOpen/ROpen`, 안구는 `ParamEyeBallX/Y`, 입은 `ParamMouthOpenY`와 `ParamMouthForm`을 사용한다. | [Standard Parameter List](https://docs.live2d.com/en/cubism-editor-manual/standard-parameter-list/) |
| 눈 클리핑 | 홍채, 동공, 하이라이트는 흰자 ArtMesh를 clipping mask로 사용한다. 모든 파라미터 범위에 mask keyform이 존재해야 한다. | [Clipping Mask](https://docs.live2d.com/en/cubism-editor-manual/clipping-mask/) |
| 얼굴 메시 | 속눈썹과 입처럼 크게 변형되는 얇은 파츠는 자동 메시만 쓰지 않고 수동으로 정점을 배치한다. | [Edit Mesh Manually](https://docs.live2d.com/en/cubism-editor-manual/mesh-edit-manual/) |
| 키폼 | 파라미터 최소, 기본, 최대 범위에 필요한 키를 만들고 기본형부터 확정한다. | [Add/Delete Keys](https://docs.live2d.com/en/cubism-editor-manual/edit-parameters/) |
| 추가 표정 | 기본형 차이를 더하는 표정과 모음 형태는 Blend Shape로 분리할 수 있다. 기본형 변경이 끝난 뒤 작업한다. | [Blend Shape](https://docs.live2d.com/en/cubism-editor-manual/blend-shape/) |
| 모음 충돌 | A, I, U, E, O가 동시에 섞여 형태가 무너지지 않도록 Blend Shape weight limit을 둔다. | [Limit Settings for Blend Shape Weights](https://docs.live2d.com/en/cubism-editor-manual/limit-settings-for-blend-shape-weights/) |
| 음성 연동 | 기본형은 입 열림/형태 2축으로도 동작하며, 고급형은 모음별 Blend Shape를 Motion-sync에 매핑한다. | [Motion-sync](https://docs.live2d.com/en/cubism-editor-manual/motion-sync/) |
| 제작 예제 | 공식 눈 깜빡임 PSD와 A/I/U/E/O 입 모양 예제를 기준 동작으로 삼는다. | [Eye Blink Tutorial](https://docs.live2d.com/en/cubism-editor-tutorials/eye-blink/), [A/I/U/E/O Tutorial](https://docs.live2d.com/en/cubism-editor-tutorials/mouth-aiueo/) |

## 2. 현재 치사에 적용한 구조

기존 `face_eye_viewer_left`, `face_eye_viewer_right`, `face_mouth`는 위치와 색을 제공하는 제작 원본으로만 사용한다. 최종 Cubism PSD에는 이 세 단일 레이어를 넣지 않는다.

```mermaid
flowchart TD
    F["D_Face"] --> EL["D_EyeL"]
    F --> ER["D_EyeR"]
    F --> M["D_Mouth"]
    EL --> EBL["D_EyeBallL"]
    ER --> EBR["D_EyeBallR"]
    EL --> ELC["sclera / lashes / eyelid"]
    ER --> ERC["sclera / lashes / eyelid"]
    EBL --> EBP1["iris / pupil / highlight"]
    EBR --> EBP2["iris / pupil / highlight"]
    M --> MP["cavity / teeth / tongue / lips / corners"]
```

### 눈 파츠

각 눈은 8개 파츠다.

1. `sclera`: 흰자와 clipping mask
2. `shadow`: 흰자 음영과 원본 색상 잔여
3. `iris`: 홍채
4. `pupil`: 동공
5. `highlight`: 하이라이트
6. `lower_lash`: 아래 속눈썹
7. `upper_lash`: 위 속눈썹
8. `eyelid`: 감은 눈과 웃는 눈 선, 기본 상태에서는 숨김

홍채, 동공, 하이라이트, 음영은 해당 눈의 `sclera`에 clipping한다. 깜빡임은 눈 전체를 세로로 찌그러뜨리지 않는다. 위 속눈썹과 아래 속눈썹이 만나도록 변형하고 흰자 mask를 닫으며, 감은 눈 선의 opacity를 올린다.

### 입 파츠

입은 7개 파츠다.

1. `cavity`: 구강과 clipping mask, 기본 상태에서는 숨김
2. `teeth`: 치아, cavity에 clipping
3. `tongue`: 혀, cavity에 clipping
4. `upper_lip`: 윗입술 선
5. `lower_lip`: 아랫입술 선
6. `corner_left`: 화면 왼쪽 입꼬리
7. `corner_right`: 화면 오른쪽 입꼬리

닫힌 상태에서는 원본 입 선을 분할한 입술과 입꼬리만 보인다. `ParamMouthOpenY`가 올라가면 윗입술과 아랫입술이 분리되고 cavity, teeth, tongue가 나타난다.

## 3. 파라미터 계약

### 표준 파라미터

| ID | 범위 | 역할 |
|---|---|---|
| `ParamEyeLOpen`, `ParamEyeROpen` | 0 / 1 / 1 | 각 눈 깜빡임 |
| `ParamEyeLSmile`, `ParamEyeRSmile` | 0 / 0 / 1 | 웃는 눈 차이 |
| `ParamEyeBallX`, `ParamEyeBallY` | -1 / 0 / 1 | 중첩 안구 디포머 이동 |
| `ParamEyeBallForm` | -1 / 0 / 1 | 선택적 홍채 크기 변화 |
| `ParamMouthOpenY` | 0 / 0 / 1 | 입 열림 |
| `ParamMouthForm` | -1 / 0 / 1 | 둥근/중립/미소 기본형 |

### 모음 Blend Shape

`ParamMouthA`, `ParamMouthI`, `ParamMouthU`, `ParamMouthE`, `ParamMouthO`는 프로젝트 공통 custom ID다. 모두 범위 `0 / 0 / 1`의 Blend Shape로 만든다.

| 모음 | 형태 |
|---|---|
| A | 넓고 세로로 크게 열림 |
| I | 가로로 넓고 얕게 열림 |
| U | 입꼬리를 모은 작은 원형 |
| E | 가로로 넓고 중간 정도 열림 |
| O | 좁고 세로로 긴 타원 |

다섯 파라미터는 `MouthViseme` weight-limit 그룹에 넣고 합계 영향도를 `1.0` 이하로 제한한다.

## 4. Cubism 제작 순서

1. 상세 PSD의 중립 합성이 원본 얼굴 위치와 일치하는지 확인한다.
2. 속눈썹, 흰자 외곽, 입술, 입꼬리를 수동 메시로 만든다.
3. `D_EyeL/R`, `D_EyeBallL/R`, `D_Mouth` 계층을 만든다.
4. 흰자와 구강 clipping ID를 연결한다.
5. 모든 일반 파라미터의 기본값에 keyform을 만들고 기본형을 잠근다.
6. 눈 열림 0과 1을 만들고 좌우 타이밍과 감은 눈 선을 맞춘다.
7. 입 열림 0, 0.5, 1과 입 형태 -1, 0, 1을 만든다.
8. 안구 XY와 선택적 안구 형태를 만든다.
9. A/I/U/E/O Blend Shape를 만들고 weight limit을 설정한다.
10. `face_rig_test.motion3.json`으로 깜빡임, 시선, 웃는 눈, 모음을 먼저 검수한다.
11. 그 뒤에 머리 각도, 호흡, 머리카락 물리를 연결한다.

Blend Shape 작업 뒤 일반 파라미터의 기본형을 다시 바꾸면 모든 모음 차이가 달라질 수 있다. 따라서 5번의 기본형 잠금은 승인 게이트다.

## 5. 새 캐릭터 적용

새 캐릭터도 같은 파츠 이름과 파라미터 ID를 사용한다. 캐릭터마다 바꾸는 값은 다음뿐이다.

- 눈과 입의 원본 bbox
- 흰자, 홍채, 속눈썹, 구강, 혀 팔레트
- 최대 안구 이동량
- 최대 입 벌림 bbox
- 감은 눈 곡선과 모음별 형태
- 품질 승인 임계값

단일 눈/입 레이어를 최종 ArtMesh로 승격하지 않는다. 의미 분리 결과가 나쁘면 억지로 리깅하지 않고 상세 얼굴 원화를 다시 제작한다.

## 6. 산출물

- `outputs/live2d/chisa_cubism_import/face_rig_spec.json`
- `outputs/live2d/chisa_cubism_import/previews/chisa_detailed_face_parts_contact_sheet.png`
- `outputs/live2d/chisa_cubism_import/motions/face_rig_test.motion3.json`
- `outputs/live2d/chisa_cubism_import/previews/chisa_face_rig_preview.gif`
- `outputs/live2d/chisa_cubism_import/chisa_rig_preview.html`

웹 프리뷰의 Face 모드는 사전 검수용 근사 렌더다. 실제 ArtMesh 정점, clipping ID, keyform은 Cubism에서 완성해야 한다.
