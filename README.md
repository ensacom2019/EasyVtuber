# EasyVtuber

**한국어** | [English](README.en.md)

EasyVtuber는 캐릭터 이미지를 Live2D 제작에 필요한 작업 단위로 정리하고, Cubism과 브라우저 프리뷰에서 확인할 수 있는 산출물을 만들어 주는 로컬 제작 도구입니다.

캐릭터 원본, 참고 이미지, 중간 결과물을 바탕으로 파츠 이미지, PSD, 레이어 매니페스트, 리깅 참고 자료, 검토용 프리뷰를 생성합니다. 최종 Live2D 모델을 자동으로 완성하는 프로그램은 아니며, Cubism에서 ArtMesh와 Deformer를 편집하기 전까지 필요한 준비물을 빠르게 만드는 데 초점을 둡니다.

## 미리보기

### 캐릭터 선택 테스트

**오사게 소녀, SD 소녀(Teal Coral), Fox Mage, Varsity Bob**의 PSD와 선택형 테스트 화면을 포함합니다.
저장소를 내려받은 뒤 루트에서 실행하세요. 별도 프런트엔드 설치는 필요 없습니다.

```powershell
python -m http.server 8025 --bind 127.0.0.1
```

[로컬 테스트 화면 열기](http://127.0.0.1:8025/test/) → 상단 캐릭터 선택 → 눈 감기 / 입 열기 / 고개 돌리기.

PSD: [오사게 소녀](test/models/osage_sickly_girl.psd) · [SD 소녀](test/models/teal_coral_chibi.psd) · [Fox Mage](test/models/fox_mage.psd) · [Varsity Bob](test/models/varsity_bob.psd)

네 모델 모두 검토용 브라우저 리그입니다. Varsity Bob은 보관 모델이며 시선 이동은 지원하지 않습니다. Chisa는 현재 테스트 배포에서 제외했습니다. 자세한 제한과 실행법은 [테스트 가이드](test/README.md)를 참고하세요.

### 작동 예시

![EasyVtuber 작동 예시](assets/easyvtuber-demo.gif)

### 파츠 및 조립 프리뷰

![EasyVtuber 파츠 및 조립 프리뷰](docs/images/reference_first_assembly_overview.png)

## 주요 기능

- 캐릭터별 작업 폴더와 산출물 구조 생성
- 원본 이미지 기반 파츠 후보, 레이어 이미지, 매니페스트 생성
- Live2D Cubism에서 열 수 있는 PSD 패키지 생성
- Anime2.5DRig 브라우저 프리뷰용 PSD와 HTML 출력 생성
- 얼굴, 머리, 의상, 액세서리 등 주요 파츠의 미리보기 이미지 생성
- 정적 합성, 차이 이미지, 접촉 시트 등 검토용 이미지 생성
- VTube Studio 전달용 파일 구조와 체크리스트 생성

## 입력과 출력

입력 자료는 로컬 작업 폴더에 둡니다.

- 캐릭터 원본 이미지
- 사용자 참고 이미지
- 캐릭터별 작업 명세 JSON
- 필요할 경우 PSD, PNG, 수동 검토 자료

주요 출력물은 `outputs/` 아래에 생성됩니다.

- Cubism 입력용 PSD
- 브라우저 리깅 프리뷰 HTML
- Anime2.5DRig 호환 PSD
- 파츠별 PNG
- 레이어 매핑 JSON
- 검토용 프리뷰 이미지
- VTube Studio 패키징 보조 문서

원본 이미지, 생성 이미지, PSD, ZIP, 브라우저 출력물은 용량과 권리 문제 때문에 기본적으로 Git에 포함하지 않습니다. 예외로 위 네 캐릭터의 테스트용 PSD만 명시적으로 포함합니다.

## 설치

### 저장소 내 제작 스킬

[easyvtuber-production](.agents/skills/easyvtuber-production/SKILL.md)에 원본 기준 파츠 제작·검수, PSD 패키징, 테스트 화면 등록 방식을 포함했습니다. Codex에서 이 저장소를 열고 `$easyvtuber-production`으로 요청할 수 있습니다. 자동 발견이 안 되는 환경에서는 해당 `SKILL.md`를 직접 지정하세요.

스킬 안에는 위치를 바꾸지 않는 PNG→PSD 패키저와 회귀 테스트가 포함됩니다. 원본 이미지·생성 중간 결과는 별도 입력이며, 스킬만으로 과거 캐릭터 생성 전체를 재현하는 것은 아닙니다.

```powershell
python .agents/skills/easyvtuber-production/scripts/package_psd.py path/to/package.json path/to/new-model.psd
python .agents/skills/easyvtuber-production/scripts/test_package_psd.py
```

패키저는 Python 3.11 이상, Pillow와 psd-tools가 필요합니다. 입력 계약은 [PSD 패키지 문서](.agents/skills/easyvtuber-production/references/psd-package.md)를 참고하세요.

### Python 제작 도구

Python 3.11 이상을 권장합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

일부 스크립트는 별도 데스크톱 앱을 함께 사용합니다.

- Live2D Cubism: PSD를 열고 ArtMesh, Deformer, 파라미터를 편집할 때 사용
- VTube Studio: Cubism에서 내보낸 모델을 최종 확인할 때 사용
- Anime2.5DRig: 브라우저에서 빠른 2.5D 움직임을 확인할 때 사용

## 빠른 시작

프로젝트 상태와 로컬 입력이 준비된 상태에서 검증 스크립트를 실행할 수 있습니다.

```powershell
python scripts/validate_project.py
```

캐릭터별 패키지 생성 스크립트는 `scripts/` 아래에 있습니다. 예를 들어 Chisa 작업물은 다음 스크립트들이 Cubism 패키지, 브라우저 프리뷰, 모션 프리뷰 생성에 사용됩니다.

```powershell
python scripts/build_chisa_cubism_package.py
python scripts/build_chisa_anime25d_preview.py
python scripts/generate_chisa_motion_previews.py
```

생성된 HTML 프리뷰는 로컬 서버로 열어 확인합니다.

```powershell
cd outputs/live2d/chisa_anime25d_preview
python -m http.server 8025 --bind 127.0.0.1
```

브라우저에서 `http://127.0.0.1:8025/`를 열면 Anime2.5DRig 프리뷰를 확인할 수 있습니다.

## 폴더 구조

```text
docs/          프로그램 문서와 캐릭터 작업 템플릿
scripts/       파츠 생성, PSD 생성, 프리뷰 생성, 검증 스크립트
tools/         외부 런타임과 로컬 검토 도구
schemas/       작업 명세와 매니페스트 스키마
workspace/     캐릭터별 로컬 작업 자료
outputs/       생성된 PSD, PNG, HTML, JSON, 검토 이미지
references/    참고 자료
```

`workspace/`와 `outputs/`는 실제 제작 과정에서 큰 이미지 파일이 많이 생기는 영역입니다. 공개 저장소에는 코드, 문서, 템플릿만 올리고 작업용 이미지와 결과물은 로컬에서 관리하는 구성을 권장합니다.

## 대표 산출물

캐릭터 작업이 진행되면 보통 다음과 같은 파일이 만들어집니다.

```text
outputs/live2d/<character>/active/anime25d/
outputs/live2d/<character>/active/cubism/
outputs/live2d/<character>/active/previews/
outputs/generated/<character>/
```

Chisa 예시는 다음 위치에서 확인할 수 있습니다.

```text
outputs/live2d/chisa_cubism_import/
outputs/live2d/chisa_anime25d_preview/
outputs/generated/chisa/
```

## 현재 상태

이 저장소는 Live2D 제작 준비와 검토를 돕는 자동화 도구 모음입니다. 캐릭터 이미지를 넣으면 Cubism 작업 전 단계의 PSD, 파츠 이미지, 브라우저 프리뷰, 검토 리포트를 만들 수 있습니다.

최종 모델 품질은 Cubism에서의 ArtMesh 구성, Deformer 설정, 파라미터 키폼, 물리 설정, VTube Studio 테스트를 거쳐 확정됩니다.

## 사용 프로젝트 및 크레딧

EasyVtuber에 연결된 외부 런타임과 코드에서 사용하는 라이브러리입니다. 제작자와 기여자 여러분께 감사드립니다.

| 프로젝트 | 사용 용도 |
| --- | --- |
| [Anime2.5DRig / 852wa](https://github.com/852wa/Anime2.5DRig) | 브라우저 2.5D 프리뷰에 사용하는 외부 런타임과 호환 PSD 레이어 형식. |
| [anime-face-detector / hysts](https://github.com/hysts/anime-face-detector) | 애니메이션 얼굴과 랜드마크 후보 검출에 사용하는 의존성. |
| [psd-tools](https://github.com/psd-tools/psd-tools) | PSD 파일 처리에 사용하는 의존성. |

각 프로젝트의 코드와 에셋에는 해당 프로젝트의 라이선스와 이용 조건이 적용됩니다.
