---
name: easyvtuber-production
description: EasyVtuber 캐릭터의 원본 기준 파츠 제작·검수, 레이어 PSD 패키징, Anime2.5DRig 테스트 화면 등록을 수행한다. 기존 PSD 등록만 요청받으면 재생성하지 않으며 Cubism 완성 리그와 구분한다.
---

# EasyVtuber 제작

이 저장소의 캐릭터 제작 방식과 배포 계약이다. 명령은 저장소 루트에서 실행한다.
개인 PC 경로, 전역 설치 스킬, 과거 대화 없이 사용할 수 있도록 필요한 기준을 아래 참고 문서에 포함한다.

## 작업 종류를 먼저 구분

- **신규 제작 / 파츠 수정:** [제작 기준](references/production.md)을 읽고 실제 원본, 프로젝트 방향, 기존 검수 기록을 확인한다. `docs/00_direction.md`도 읽는다. 원본이나 검수용 좌표가 없으면 새 좌표를 추측해 확정하지 않는다.
- **기존 PSD 추가 / 캐릭터 교체:** [갤러리 연결](references/gallery.md)만 읽고 기존 승인 상태와 파츠 위치를 유지한다. 활성 프리뷰도 최종 승인 모델이라는 뜻은 아니다.
- **분리 PNG → PSD:** [패키지 계약](references/psd-package.md)을 읽고 `scripts/package_psd.py`를 사용한다. 이 코드는 레이어 조립기이며 이미지 생성기·자동 분리기·품질 승인기가 아니다.

## 유지할 경계

1. 원본 기준 가이드 → 생성 전 계획 → 후보 파츠 → 원래 캔버스 조립 → 수치·시각 검수 → 승인 순서다. 눈·코·입을 캔버스 중앙이나 좌우 강제 대칭으로 맞추지 않는다.
2. 생성 이미지는 검수 전까지 후보다. 재시작 요청 시 실패 파츠를 재사용하지 않는다. 보관 모델을 테스트에 추가하는 요청은 별개이며, 보관/후보 표시를 유지한다.
3. 이미 있는 PSD 등록에서는 PSD를 그대로 복사하고 SHA-256을 대조한다. 별도 변경 요청 없이 파츠를 다시 생성하거나 보정하지 않는다.
4. 브라우저 자동 2.5D 리그와 Cubism의 ArtMesh/Deformer, `.moc3`, VTube Studio 완성품을 구분한다.
5. 스킬 사용은 Git 업로드 권한이 아니다. 사용자가 업로드를 요청한 경우에만 목적 저장소·변경 목록을 확인하고 커밋/푸시한다. 생성 캐시, 비밀정보, 원본 전체, 실패 후보를 일괄 추가하지 않는다.

## 반복 실행 코드

```powershell
# PNG 파츠 패키징에만 필요. 갤러리는 npm/pip 설치 없이 정적 서버로 동작한다.
python -m pip install Pillow psd-tools
python .agents/skills/easyvtuber-production/scripts/package_psd.py path/to/package.json path/to/new-model.psd

# 현재 배포 모델 및 비동기 로딩 회귀 검사
node scripts/test_character_gallery.cjs
node scripts/test_gallery_loading.cjs

# 패키저의 위치·픽셀·레이어 순서·덮어쓰기 방지 검사
python .agents/skills/easyvtuber-production/scripts/test_package_psd.py

# 사용자 요청이 있을 때 테스트 화면 실행
python -m http.server 8025 --bind 127.0.0.1
```

브라우저에서 `http://127.0.0.1:8025/test/`를 열어 확인한다. HTTP 성공이나 파싱 통과만으로 시각 검수를 대체하지 않는다.
카메라·마이크 권한은 자동으로 켜지 않는다. 사용자에게 테스트 화면을 켜 달라는 요청을 받았다면 서버와 탭을 인계하고 주소를 알려준다.

## 완료 보고

변경된 캐릭터 목록, 원본 보존 여부, 실제 수행한 검사, 남은 모델 제한을 구분해 보고한다.
푸시했다면 원격 커밋을 확인하고 알려준다. 가이드 검수/이미지 생성/실제 브라우저 검사를 수행하지 않았으면 완료했다고 주장하지 않는다.
