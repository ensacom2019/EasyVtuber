# EasyVtuber

원본 캐릭터 이미지를 기준으로 Live2D 작업용 파츠, 배치 가이드, Cubism 입력 패키지와 브라우저 검토 프리뷰를 만드는 **reference-first** 파이프라인입니다.

이 저장소에는 자동화 코드와 문서만 포함합니다. 캐릭터 원본, 사용자 주석, 생성 이미지, PSD, 출력물은 포함하지 않습니다.

## 제공 범위

- 원본 기준 얼굴, 머리, 목, 이목구비 앵커 측정
- 앞머리, 옆머리, 뒷머리 경계 검토 및 파츠 계획
- 얼굴 파츠와 표정 레이어 구성
- Cubism용 PSD, 레이어 매니페스트, ArtMesh/파라미터 가이드 생성
- 브라우저 기반 리그·모션 프리뷰와 검증 리포트 생성
- 새 캐릭터용 규칙 템플릿과 reference-first 제작 문서

## 원칙

1. 원본 이미지와 사용자가 확정한 가이드가 최우선 기준입니다.
2. 단순 사각 크롭을 Live2D 파츠로 취급하지 않습니다.
3. 자동 검출 결과는 진단용이며, 최종 얼굴·머리 배치는 검토된 앵커를 따릅니다.
4. 기존 파츠 활용이 지정된 작업에서는 새 이미지 생성 대신 앵커, 마스크, 레이어 순서와 등록값만 조정합니다.
5. 새로 생성한 후보는 별도 검토 산출물로 격리하고, 승인 전에는 활성 리그를 교체하지 않습니다.
6. 새 캐릭터의 기준 원화는 반드시 전신 **A 포즈**로 생성합니다. A 포즈가 승인되기 전에는 좌표 가이드, 파츠 생성, 리깅을 시작하지 않습니다.
7. 원본에서 얻은 마스크·외곽선·색상·앵커는 **생성 지시와 검증용 데이터**입니다. 원본 픽셀을 마스크로 잘라 저장한 파일은 최종 Live2D 파츠가 될 수 없습니다.
8. 최종 파츠는 `reference_guided_new_generation` 출처와 `source_pixel_reuse: false`를 매니페스트에 기록하고, 승격 검증기를 통과해야 합니다. 가려진 영역은 반드시 새로 그립니다.

## 파츠 검출과 도형화 방법

### 1. 원본 좌표계와 앵커를 먼저 고정

원본 이미지의 캔버스 크기를 기준 좌표계로 사용합니다. 파츠를 찾기 전에 다음 앵커를 JSON 가이드로 기록합니다.

- 머리: 정수리, 가르마, 머리 외곽, 귀 중심, 턱 끝
- 얼굴: 눈 중심·눈꺼풀 상하선, 눈썹 중심선, 코 중심, 입 중심과 양끝
- 몸: 목 중심·양쪽 경계, 어깨, 몸통 경계

자동 얼굴 검출 결과는 후보 앵커를 제시하는 용도입니다. 최종 앵커는 원본 위 오버레이와 사용자 검토로 확정합니다. 이 좌표가 모든 파츠의 위치, 크기, 회전 중심을 결정합니다.

### 2. 파츠는 의미 단위로 분류

색이 같거나 붙어 있다는 이유만으로 한 파츠로 합치지 않습니다. 가려짐 관계와 리깅 목적을 기준으로 다음처럼 분류합니다.

```text
뒷머리 -> 몸(목 포함) -> 머리통/얼굴 -> 이목구비 -> 옆머리 -> 앞머리 -> 액세서리
```

- **뒷머리**: 얼굴과 몸 뒤로 계속되는 머리 질량입니다. 얼굴이나 옷이 알파에 들어가면 실패입니다.
- **머리통/얼굴**: 피부, 턱, 볼, 귀의 실제 외곽을 포함합니다. 목은 몸 파츠에 붙어 있는 경우 분리하지 않습니다.
- **옆머리**: 가르마에서 시작해 귀·볼 바깥을 따라 내려오는 비앞머리 질량입니다.
- **앞머리**: 가르마에서 연결되어 이마 앞으로 덮이는 스트랜드입니다. 피부·눈썹·귀·목은 절대 포함하지 않습니다.
- **이목구비**: 눈썹, 눈꺼풀, 흰자, 홍채, 동공, 하이라이트, 코, 입을 독립 레이어로 계획합니다.

### 3. 외곽선은 재질 분류 후 추출

가장 가까운 진한 선을 그대로 따라가면 눈썹, 속눈썹, 그림자를 머리카락 외곽으로 잘못 인식할 수 있습니다. 그래서 아래 순서로 처리합니다.

1. 검토된 관심 영역(ROI)을 원본에 등록합니다.
2. ROI 안에서 피부, 머리카락, 의상, 배경의 색상·명도 범위를 분류합니다.
3. 피부와 머리카락을 상호 배타적인 마스크로 만들고, 눈썹·속눈썹·귀선·목선은 별도 제외 마스크로 둡니다.
4. 목표 파츠에 속한 재질 마스크에서만 외곽 후보를 찾습니다.
5. 가장 큰 연결 성분과 가르마에 연결된 성분을 우선 채택하고, 작은 먼지·배경 테두리·분리된 화살표 표시는 제거합니다.
6. 원본의 진한 잉크선에 맞춰 경로를 보정하되, 사용자 표시선을 최종 경로로 복사하지 않습니다.

앞머리는 `가르마 -> 이마 경계 -> 스트랜드 끝 -> 같은 머리 질량으로 되돌아오는 경로`가 끊기지 않아야 합니다. 피부로 열린 구간은 머리카락의 빈 공간일 수 있으므로, 양쪽 가장자리를 하나의 순서 있는 외곽선으로 유지합니다.

### 4. 도형 데이터와 알파 마스크를 함께 보관

각 파츠는 이미지 파일만 저장하지 않습니다. 재생성·재배치·검증을 위해 다음 정보를 함께 남깁니다.

```json
{
  "part_id": "hair_front",
  "canvas": [864, 1821],
  "anchors": {"parting": [441, 94], "jaw_center": [433, 304]},
  "outline": [[x, y], [x, y]],
  "visible_bbox": [left, top, right, bottom],
  "mask_policy": "hair_only_excluding_skin_brow_ear_neck",
  "render_order": 80
}
```

- **외곽선**은 검토용 벡터 경로이며, 실제 렌더링 알파와 분리해 관리합니다.
- **알파 마스크**는 파츠의 실제 보이는 영역입니다. 빈 배경·옷·다른 파츠가 남지 않아야 합니다.
- **배치값**은 원본 캔버스 기준으로 보관합니다. 억지 비균일 스트레칭으로 맞추지 않습니다.

### 5. 이목구비는 얼굴 비례와 원본 위치를 동시에 검증

눈·코·입은 일반 얼굴 검출 박스를 그대로 사용하지 않습니다. 턱선, 얼굴 중심축, 눈높이, 양쪽 동공 간격을 먼저 확정하고 원본 위에서 다음을 비교합니다.

- 눈의 외안각·내안각, 상·하 눈꺼풀의 두께와 기울기
- 좌우 눈의 높이, 크기, 홍채 중심과 하이라이트 위치
- 눈썹과 속눈썹의 소유 관계
- 코의 중심과 입 중심, 입 양끝의 수평성
- 턱 끝과 목 중심이 만나는 위치

정면 포즈에서는 좌우가 같은 높이인지 확인하지만, 원본 자체가 기울어졌다면 대칭 강제 대신 원본의 얼굴 축을 따릅니다.

### 6. 파츠별 검증 게이트

파츠를 활성 리그에 넣기 전 다음을 확인합니다.

- 원본 오버레이에서 앵커 오차와 외곽선 이탈을 확인합니다.
- 알파 경계에 배경색·크로마키 찌꺼기·검은 사각형·다른 신체 부위가 없는지 확인합니다.
- 파츠 단독 보기와 조립 보기 모두에서 레이어 소유 관계가 맞는지 확인합니다.
- 앞머리는 피부·눈썹 제외, 옆머리는 귀·볼 외곽 연결, 뒷머리는 옷·액세서리 제외를 각각 확인합니다.
- 정적 합성뿐 아니라 머리 이동·깜빡임·입 모양 전환 때 가려짐이 깨지지 않는지 확인합니다.

검증에서 실패한 파츠는 이름만 바꿔 활성 상태로 남기지 않습니다. 후보 디렉터리에 격리하고, 원본 앵커와 마스크 정책을 수정한 뒤 다시 검토합니다.

## 설치

Python 3.11 이상을 권장합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

일부 얼굴 가이드 스크립트는 `anime-face-detector`가 필요합니다. Cubism 편집과 VTube Studio 내보내기는 각 데스크톱 애플리케이션에서 별도로 수행합니다.

## 시작하기

1. `docs/templates/character_project_spec.template.json`을 복사해 캐릭터 작업 명세를 작성합니다.
2. 원본 이미지와 사용자 검토 자료는 로컬 `workspace/`에만 둡니다. 이 폴더는 Git에서 제외됩니다.
3. `docs/01_reference_first_pipeline.md`와 `docs/06_production_playbook.md` 순서로 가이드와 파츠 계획을 확정합니다.
4. `scripts/`의 측정·분리·검증 스크립트를 필요한 단계에 맞춰 실행합니다.
5. 생성된 결과는 로컬 `outputs/`에서 검토합니다. 이 폴더도 Git에서 제외됩니다.

예시 검증:

```powershell
python scripts/validate_project.py
```

이 명령은 로컬 작업 입력과 산출물이 준비된 상태에서 실행합니다.

## 구조

```text
docs/       제작 규칙, 검토 기준, 새 캐릭터 템플릿
scripts/    측정, 파츠 구성, Cubism 패키징, 검증 자동화
tools/      로컬 검토 도구와 데이터 서버
requirements.txt  Python 의존성
```

## 리소스 정책

다음 자료는 저작권, 개인정보, 용량 문제 때문에 저장소에서 제외합니다.

- 원본 캐릭터 이미지와 사용자 제공 이미지
- 생성 이미지, PNG/PSD/ZIP, 브라우저 출력물
- 임시 분석 데이터와 모델 캐시
- Python 가상환경 및 컴파일 캐시

필요한 로컬 경로와 산출물 형식은 문서와 템플릿에만 기록합니다.

## 문서

- [Reference-first pipeline](docs/01_reference_first_pipeline.md)
- [Part taxonomy](docs/02_part_taxonomy.md)
- [Production playbook](docs/06_production_playbook.md)
- [Detailed face rigging](docs/07_detailed_face_rigging.md)
- [Front-hair acceptance protocol](docs/10_source_guide_acceptance_protocol.md)
- [Anime eye landmark and visible-bound review](docs/11_anime_eye_landmark_review_protocol.md)
- [Reference-first part separation standard](docs/14_reference_first_part_separation_standard.md)
- [Hair generation and rigging standard](docs/15_hair_generation_and_rigging_standard.md)
- [Hair construction reference standard](docs/16_hair_construction_reference_standard.md)
- [Front/back hair generation and placement rules](docs/18_front_back_hair_generation_rules.md)
- [Reference-first iteration and assembly direction](docs/19_reference_first_iteration_and_assembly.md)
- [Current production and Anime2.5D review standard](docs/20_current_production_and_anime25d_review.md)
- [Update postmortem](docs/varsity_bob_update_postmortem.md)

## 상태

이 프로젝트는 제작 파이프라인과 검토 도구를 정리하는 단계입니다. 생성된 파츠나 브라우저 프리뷰는 최종 Live2D 모델을 뜻하지 않으며, Cubism에서의 ArtMesh·Deformer 작업과 최종 검증이 별도로 필요합니다.
