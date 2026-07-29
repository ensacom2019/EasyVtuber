# Live2D 제작 플레이북

이 문서는 치사 작업에서 실제로 사용한 공정을 정리하고, 같은 실패를 반복하지 않으면서 새 캐릭터를 시작하는 방법을 정의한다.

- 갱신일: 2026-07-10
- 현재 활성 리깅 규칙: `chisa_rig_rules_v3_neck_attachment_pivot`
- 적용 범위: 레퍼런스 수집부터 Cubism 입력 패키지, 브라우저 모션 검수, Cubism/VTube Studio 인계까지

## 1. 현재 치사 작업의 정확한 상태

현재 치사는 다음 단계까지 완료됐다.

- 원본 캐릭터와 A포즈 기준 이미지 등록
- 사용자 검수 기반 머리/얼굴 가이드 확정
- 몸, 얼굴 베이스, 앞머리, 뒷머리, 얼굴 특징, 장식 파츠 구성
- 원본 기준 얼굴 특징 재배치
- 앞머리/뒷머리 톤과 접합부 보정
- Cubism 입력용 PSD와 전체 캔버스 PNG 생성
- ArtMesh/파라미터/Deformer 작업 가이드 생성
- 브라우저 Idle/Head/Manual 프리뷰 생성
- Anime2.5D 호환 프리뷰 생성
- 패키지 및 프로젝트 자동 검증 통과

아직 완료되지 않은 단계도 분명하다.

- Cubism에서 실제 ArtMesh와 Warp Deformer 작성
- 눈, 입, 머리카락의 최종 키폼 제작
- 물리 연산 및 표정 파라미터 완성
- `.cmo3`, `.moc3`, `.model3.json`, 텍스처 아틀라스 최종 출력
- VTube Studio에서 트래킹 실기 검수
- 최종 파츠를 `outputs/accepted`로 승격

따라서 현재 브라우저 프리뷰는 최종 Live2D 모델이 아니라, 파츠 배치와 부모-자식 움직임을 Cubism 작업 전에 확인하는 근사 프리뷰다.

## 2. Source of Truth 우선순위

서로 다른 좌표나 규칙이 충돌하면 아래 순서로 판단한다.

1. 원본 캐릭터 시트와 사용자가 승인한 레퍼런스
2. 사용자가 검수한 A포즈 기준 이미지
3. 사용자가 검수한 머리, 얼굴, 턱, 눈, 코, 입 가이드
4. 캐릭터별 활성 규칙 파일
5. 캐릭터별 canonical 파츠 배치 파일
6. 명시적인 사용자 수동 오버라이드
7. 생성된 Cubism manifest와 프리뷰
8. 얼굴 탐지기, segmentation, 자동 관절 추정 결과

탐지기와 segmentation은 진단 및 후보 생성 도구다. 사용자가 확정한 얼굴 좌표나 캐릭터 디자인을 자동 결과가 덮어쓰면 안 된다.

치사의 현재 대응 파일은 다음과 같다.

| 역할 | 파일 |
|---|---|
| 원본 A포즈 | `workspace/source_character/chisa/chisa_a_pose_source.png` |
| 레퍼런스 인덱스 | `workspace/source_character/chisa/source_character_refs.json` |
| 활성 캐릭터 규칙 | `scripts/chisa_model_rules.py` |
| canonical 배치 | `outputs/generated/chisa/gpt_image_parts/chisa_layer_placement.json` |
| 사용자 오버라이드 | `outputs/generated/chisa/gpt_image_parts/USER_LOCKED_PLACEMENT.json` |
| 생성된 리깅 규칙 | `outputs/live2d/chisa_cubism_import/rig_rules.json` |
| Cubism 레이어 manifest | `outputs/live2d/chisa_cubism_import/cubism_layer_manifest.json` |
| QA 결과 | `outputs/live2d/chisa_cubism_import/cubism_package_validation.json` |

## 3. 전체 제작 흐름

```mermaid
flowchart LR
    R[레퍼런스 등록] --> A[A포즈 기준 원본]
    A --> G[좌표 가이드 확정]
    G --> L[파츠 및 레이어 계획]
    L --> C[파츠 후보 생성]
    C --> S[정지 합성 검수]
    S --> M[계층 및 모션 검수]
    M --> P[Cubism 입력 패키지]
    P --> U[Cubism 실제 리깅]
    U --> E[VTube Studio 출력]
    C -->|불합격| C
    S -->|배치 불합격| G
    M -->|접합 불합격| L
```

핵심은 생성과 승인을 분리하는 것이다. 생성됐다는 사실은 통과를 뜻하지 않는다.

## 4. 단계별 공정과 승인 게이트

### Gate 0. 프로젝트 격리

해야 할 일:

- 새 캐릭터 ID와 폴더를 만든다.
- 원본 레퍼런스를 읽기 전용 입력으로 보존한다.
- 다른 캐릭터의 생성 파츠, 좌표, 수동 잠금, 탐지 결과를 복사하지 않는다.
- 이전 실패 결과가 있다면 `discarded` 또는 `rejected`로 명시한다.

통과 조건:

- 원본 파일 해시와 크기가 기록돼 있다.
- 캐릭터별 작업 폴더가 분리돼 있다.
- 기존 캐릭터의 활성 JSON이 새 프로젝트에 섞이지 않았다.

### Gate 1. 캐릭터 일관성 정의

먼저 기록할 항목:

- 얼굴형, 턱 폭과 길이
- 눈매, 눈 색, 홍채 크기, 속눈썹 형태
- 앞머리 가르마, 옆머리 폭, 뒷머리 길이와 실루엣
- 피부, 머리, 의상, 장식 색상
- 체형, 어깨, 허리, 골반 비율
- 의상 구조와 캐릭터 식별 장식
- 반드시 분리해야 하는 장식과 무기

통과 조건:

- 바뀌면 캐릭터가 달라지는 고정 특징이 문서화됐다.
- 포즈에 따라 바뀔 수 있는 요소와 디자인 고정 요소가 분리됐다.

### Gate 2. Live2D용 A포즈 원본

기준:

- 정면 또는 거의 정면이다.
- 팔과 몸통, 손과 치마, 머리카락과 장식이 불필요하게 겹치지 않는다.
- 앞머리, 옆머리, 뒷머리의 역할이 시각적으로 구분된다.
- 숨은 영역을 재생성할 수 있도록 레이어 의도가 분명하다.
- 예쁜 한 장보다 분리와 변형이 쉬운 원본을 우선한다.

통과 조건:

- 전신 실루엣과 얼굴 인상이 레퍼런스와 일치한다.
- 파츠 분리를 방해하는 교차가 제거됐다.

### Gate 3. 좌표 가이드

전체 원본에서 직접 측정한다.

- 캔버스 크기와 캐릭터 전경 bbox
- 몸 중심선
- 머리 외곽 bbox와 얼굴 피부 bbox
- 정수리, 턱끝, 귀 중심, 목 접점
- 눈선, 눈 중심, 눈 바깥/안쪽 끝
- 코 중심과 입 중심
- 어깨, 가슴, 허리, 골반, 무릎, 발목, 발바닥

머리 bbox는 용도에 따라 분리한다.

- `hair_silhouette_bbox`: 머리카락 전체 외곽
- `skull_bbox`: 두상 기준
- `face_skin_bbox`: 귀를 제외한 얼굴 피부 영역
- `feature_safe_bbox`: 눈코입이 들어갈 수 있는 영역

치사에서 머리카락 전체를 머리 bbox로 쓰거나, 귀까지 얼굴 폭으로 계산하면서 비율이 계속 흔들렸다. 새 캐릭터에서는 이 네 박스를 하나로 뭉치지 않는다.

통과 조건:

- 가이드가 원본 위에 표시된 프리뷰가 있다.
- 사용자가 머리, 턱, 얼굴, 눈코입 기준을 승인했다.
- 자동 탐지 결과와 수동 가이드를 구분해 저장했다.

### Gate 4. 파츠 계획

초기 coarse group:

- `hair_back`
- `body_merged` 또는 `body_upper` + `body_lower`
- `head_face_base`
- `hair_side_left`, `hair_side_right`
- `hair_front`
- `face_features`
- `accessories`

얼굴의 Live2D 세부 파츠:

- 좌우 눈썹
- 좌우 눈 그룹
- 코
- 입
- 필요 시 흰자, 홍채, 동공, 하이라이트, 윗속눈썹, 아랫속눈썹, 눈꺼풀로 추가 분리

분리 판단 기준은 독립 움직임과 가림 관계다. 움직이지 않는 파츠를 무조건 잘게 나누지 않는다.

각 파츠 계획에는 반드시 다음 값이 있어야 한다.

- 이름과 목적
- 생성 또는 분리 방식
- source reference
- target bbox와 anchor
- 앞뒤 overlap
- z-order
- parent deformer
- 움직일 파라미터

### Gate 5. 파츠 후보 생성

원칙:

- target bbox와 anchor를 정한 뒤 생성한다.
- 생성 파츠를 직사각형 crop으로 대체하지 않는다.
- 비율을 깨는 비균일 stretch를 하지 않는다.
- 액세서리가 머리나 의상에 남은 채 별도 파츠로 중복되지 않게 한다.
- 새 파츠를 만들 때마다 해당 파츠의 bbox에서 다시 위치를 계산한다.
- 이전 후보의 `left`, `top`, `scale`을 새 파일에 그대로 재사용하지 않는다.

파츠 후보 산출물:

- 투명 PNG
- alpha bbox
- 원본 캔버스 재합성
- source overlay
- visual diff
- pass/fail 및 사유

### Gate 6. 얼굴 정석 배치

순서:

1. `head_face_base`의 턱선과 볼륨을 원본 턱에 맞춘다.
2. 목과 턱의 겹침을 확인한다.
3. 눈선을 맞춘다.
4. 좌우 눈 크기와 간격을 맞춘다.
5. 눈썹을 앞머리 가림 관계까지 포함해 맞춘다.
6. 코와 입 중심을 맞춘다.
7. 머리카락 전체와 귀 영역을 다시 확인한다.

금지:

- 탐지기의 face crop을 얼굴 파츠로 사용
- 탐지 landmark를 검수 없이 최종 anchor로 승격
- 눈 모양이 다른 후보를 크기 조절만으로 억지 배치
- 눈 전체를 자른 뒤 홍채/속눈썹 조각을 눈 박스 전체로 재확대
- 얼굴 특징을 가운데로 모아 귀 침범만 피하는 방식

### Gate 7. 머리카락 정합

뒷머리:

- 후면 그림이 아니라 정면에서 보이는 후두부와 긴 머리 실루엣이어야 한다.
- 정수리와 가르마는 앞머리와 한 머리통으로 이어져야 한다.
- 뒷머리 크기를 머리 외곽 bbox에 맞추되 귀와 어깨 침범을 따로 확인한다.

앞머리:

- 앞머리 뿌리, 가르마, 외곽선, 하이라이트 방향을 뒷머리와 맞춘다.
- 밝은 외곽선과 단단한 alpha edge가 분리감을 만들지 확인한다.
- 눈과 눈썹보다 위 z-order에 두고, 원본처럼 필요한 부분만 가린다.

옆머리:

- 폭은 귀와 볼 두께에 맞춘다.
- 얼굴 반쪽만큼 넓은 옆머리 후보는 거부한다.
- 검수되지 않은 후보를 활성 레이어로 올리지 않는다.

### Gate 8. Canonical 배치와 사용자 오버라이드

전체 캔버스 PNG는 기본적으로 다음 transform을 사용한다.

```json
{"left": 0, "top": 0, "scale": 1}
```

이렇게 해야 잠금 파일이 없어져도 위치가 무너지지 않는다.

사용자 수동 조정은 별도 lock 파일에 transform만 기록한다. 파일 경로, z-order, 파츠 이름을 lock에서 덮어쓰지 않는다. 새 파츠가 생성되면 기존 수동 transform을 자동 재사용하지 않고 다시 검수한다.

### Gate 9. 리깅 계층

치사에서 검증된 기본 계층:

```text
Root
└─ D_Body
   └─ D_Breath
      ├─ body
      ├─ D_Head
      │  └─ D_HeadXYZ
      │     ├─ head_face_base
      │     ├─ D_HairBack
      │     ├─ D_Face
      │     ├─ D_HairFront
      │     └─ D_HeadAccessory
      └─ D_BodyAccessory
```

핵심 규칙:

- 뒷머리 뿌리는 머리 자식이다.
- 뒷머리 아래쪽 끝만 local sway를 가진다.
- 머리 전체는 몸과 호흡을 상속한다.
- 호흡 후 머리에 별도 rigid Y 상승을 한 번 더 주지 않는다.
- 머리 Z 회전 피벗은 얼굴 중앙이 아니라 목 접점에 둔다.
- 목 접점은 `head_face_base` 하단보다 약간 위에서 잡고 실제 겹침을 측정한다.
- 장식 매듭은 부모에 붙이고 꼬리/끝만 흔든다.

### Gate 10. 정지 합성과 모션 검수

정지 검수:

- 원본 대비 머리/얼굴/몸 비율
- 턱과 목 겹침
- 앞머리/뒷머리 가르마와 하이라이트
- 눈썹/눈과 앞머리의 가림
- 귀 영역 침범
- 액세서리 중복

모션 검수:

- `Breath=0`과 `Breath=1` 비교
- Head X/Y/Z 최소, 중립, 최대 비교
- 뒷머리 뿌리가 머리에서 분리되지 않는지 확인
- 목과 턱 겹침이 모든 각도에서 유지되는지 확인
- 앞머리와 뒷머리가 서로 다른 머리처럼 미끄러지지 않는지 확인
- tie/ribbon의 고정점이 부모에서 떨어지지 않는지 확인

브라우저 프리뷰, GIF contact sheet, Cubism 실제 키폼을 모두 본다. 브라우저 프리뷰 한 종류만 보고 승인하지 않는다.

### Gate 11. 수치 검증

필수 지표:

- foreground SSIM
- foreground MAE similarity
- foreground mask IoU
- source foreground recall
- composite extra ratio
- OpenCV NCC
- source/composite visual diff

수치는 회귀 감지용이다. 높은 점수만으로 예술적 품질이나 리깅 적합성을 통과시키지 않는다.

### Gate 12. Cubism 및 VTube Studio

순서:

1. PSD import와 레이어 순서 확인
2. Deformer 계층 작성
3. ArtMesh 작성
4. 눈 깜빡임과 입부터 키폼 작성
5. Head X/Y/Z 작성
6. Body/Breath 작성
7. 머리카락과 장식 secondary motion 작성
8. included motion으로 테스트
9. `.cmo3`, `.moc3`, `.model3.json`, texture export
10. export validator 실행
11. VTube Studio에서 트래킹 검수

## 5. 치사 공정에서 확인된 실패와 교훈

| 실패 | 원인 | 새 규칙 |
|---|---|---|
| 원본 머리 bbox가 과대 | 머리카락 전체와 두상을 같은 박스로 사용 | hair/skull/face/feature bbox 분리 |
| 얼굴이 가운데로 몰림 | 탐지 결과와 안전 박스를 그대로 최종 사용 | 턱 우선 수동 가이드 후 눈코입 배치 |
| 귀 영역 침범 | 얼굴 폭과 귀 포함 머리 폭 혼동 | face skin과 ear 영역 분리 검수 |
| 눈 모양 불일치 | 기존 얼굴 묶음에서 잘라낸 눈을 재사용 | 모양 불일치 시 새 눈 파츠 생성 |
| 앞/뒷머리 분리감 | 톤, 하이라이트, alpha edge 불일치 | 가르마, 하이라이트, 접합 edge 공동 검수 |
| 뒷머리가 몸과 따로 움직임 | 뒷머리가 Head 계층 밖에 있음 | 뿌리는 D_HeadXYZ 하위, 끝만 sway |
| 머리가 목에서 들림 | 몸 호흡 뒤 머리 Y 이동을 추가 적용 | 머리는 D_Breath만 상속, local breath Y=0 |
| 머리 기울기 접합 불량 | 얼굴 중앙 회전 피벗 | 목 접점 회전 피벗 |
| 반복 refresh 시 크기 변형 | 이미 배치된 full-canvas 파츠 transform 재사용 | 원본 후보 transform 상수와 identity 출력 분리 |
| Anime2.5D 눈 변형 | 홍채/속눈썹 조각을 눈 전체 bbox에 재적합 | 원본 크기와 위치 보존, 표정 상태만 합성 |

## 6. 치사 현재 실행 순서

```powershell
python scripts\refresh_chisa_source_guided_parts.py
python scripts\build_chisa_cubism_package.py
python scripts\validate_chisa_cubism_package.py
python scripts\validate_project.py
```

`refresh_chisa_source_guided_parts.py` is the safe refresh orchestrator. It reapplies the approved original-face anchors and accessory-clean back hair while preserving the generated front hair, fixed crown connector, and manual head lock. The legacy full regeneration routine remains internal and must not be used for routine refreshes.

검증 후 확인할 주요 파일:

- `outputs/live2d/chisa_cubism_import/chisa_rig_preview.html`
- `outputs/live2d/chisa_cubism_import/RIG_RULES.md`
- `outputs/live2d/chisa_cubism_import/QA_CUBISM_IMPORT.md`
- `outputs/live2d/chisa_cubism_import/previews/chisa_motion_preview_contact_sheet.png`
- `outputs/live2d/chisa_cubism_import/previews/chisa_cubism_import_source_diff.png`

## 7. 새 캐릭터 시작 절차

### 7.1 먼저 만들 것

1. `character_id`를 영문 소문자와 밑줄로 정한다.
2. `workspace/source_character/<character_id>/`를 만든다.
3. 원본 레퍼런스와 해시 manifest를 등록한다.
4. `docs/templates/character_project_spec.template.json`을 복사해 캐릭터 설정을 작성한다.
5. 캐릭터 일관성 문서를 작성한다.
6. A포즈 기준 원본을 승인받는다.
7. 머리/얼굴/몸 좌표 가이드를 승인받는다.
8. 그 뒤에만 파츠 생성을 시작한다.

### 7.2 절대 복사하지 않을 것

- `scripts/chisa_model_rules.py`의 좌표값
- `USER_LOCKED_PLACEMENT.json`
- 치사의 얼굴 target box
- 치사의 머리/앞머리/뒷머리 transform
- 치사의 후보 PNG와 alpha mask
- 치사의 탐지 결과
- 치사의 리본/넥타이 전용 레이어 이름

계층의 원칙은 재사용할 수 있지만 캐릭터별 좌표, 파츠 구성, 장식, z-order는 새로 확정한다.

### 7.3 새 캐릭터용 승인 순서

```text
레퍼런스 승인
→ A포즈 승인
→ source guide 승인
→ coarse layer plan 승인
→ 얼굴/머리 정지 합성 승인
→ 전체 정지 합성 승인
→ 호흡/머리 접합 승인
→ Cubism 입력 패키지 승인
→ Cubism 실제 리깅 승인
→ VTube Studio 승인
```

앞 단계가 승인되지 않은 상태에서 뒤 단계의 수치를 다듬지 않는다.

## 8. 새 캐릭터 자동화를 위한 코드 구조

현재 저장소의 Python 스크립트 25개는 모두 치사 이름 또는 치사 경로를 포함한다. 따라서 현재 코드는 치사 레퍼런스 구현이며, 새 캐릭터에 그대로 실행할 수 있는 범용 CLI가 아니다.

새 캐릭터를 반복 제작하려면 다음 구조로 일반화해야 한다.

```text
characters/<character_id>/character_spec.json
scripts/pipeline/
  paths.py
  source_guides.py
  part_generation.py
  placement.py
  rig_rules.py
  build_cubism.py
  validate.py
```

필요한 변경:

- 경로와 캐릭터 이름을 `character_spec.json`에서 읽기
- 치사 전용 상수를 캐릭터 spec으로 이동
- 공통 계층 검증과 캐릭터별 레이어 구성을 분리
- 각 stage를 `--character`와 `--stage`로 실행
- generated, accepted, rejected 상태를 manifest로 관리
- 수동 lock을 캐릭터별로 격리
- 빌드 실패 시 lock과 출력 복구

목표 인터페이스 예시는 다음과 같다. 이 명령은 목표 설계이며 아직 구현된 CLI가 아니다.

```text
python scripts/run_character_pipeline.py --character <id> --stage init
python scripts/run_character_pipeline.py --character <id> --stage guides
python scripts/run_character_pipeline.py --character <id> --stage parts
python scripts/run_character_pipeline.py --character <id> --stage build
python scripts/run_character_pipeline.py --character <id> --stage validate
```

새 캐릭터를 실제로 시작하기 전, 이 config-driven runner를 먼저 만드는 것이 25개 치사 스크립트를 복제하는 것보다 안전하다.

## 9. 최종 승인 체크리스트

눈과 입의 세부 파츠, clipping, 표준 파라미터, A/I/U/E/O Blend Shape는 `docs/07_detailed_face_rigging.md`를 공통 계약으로 사용한다.

파츠 승인:

- 목적, bbox, anchor, z-order, parent, source가 기록됐다.
- 원본 비율이 유지됐다.
- 독립 움직임이 필요한 요소만 분리됐다.
- 재합성과 diff가 있다.
- 새 파일 생성 후 위치를 다시 계산했다.

얼굴 승인:

- 턱과 목을 먼저 맞췄다.
- 눈 크기와 모양이 원본과 같다.
- 눈 간격이 귀 영역을 침범하지 않는다.
- 코와 입 중심이 원본과 같다.
- 앞머리 가림이 원본과 같다.

머리 승인:

- 머리통 크기가 원본과 같다.
- 앞/뒷머리 가르마가 이어진다.
- 하이라이트 방향과 밝기가 이어진다.
- 뒷머리 뿌리가 Head 계층을 따른다.
- 끝머리만 secondary motion을 가진다.

모션 승인:

- Breath 0/1에서 목 접합이 유지된다.
- Head Z가 목 피벗을 중심으로 돈다.
- Head X/Y에서 얼굴과 머리카락이 따로 미끄러지지 않는다.
- 장식 고정점이 부모에서 떨어지지 않는다.

출력 승인:

- package validator가 오류 없이 통과한다.
- 브라우저 콘솔 오류가 없다.
- desktop/mobile 프리뷰가 잘리지 않는다.
- Cubism에서 layer order와 parent hierarchy가 일치한다.
- VTube Studio 실제 트래킹 검수가 끝났다.
