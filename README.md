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
- [Update postmortem](docs/varsity_bob_update_postmortem.md)

## 상태

이 프로젝트는 제작 파이프라인과 검토 도구를 정리하는 단계입니다. 생성된 파츠나 브라우저 프리뷰는 최종 Live2D 모델을 뜻하지 않으며, Cubism에서의 ArtMesh·Deformer 작업과 최종 검증이 별도로 필요합니다.
