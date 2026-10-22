# 캐릭터 테스트 / Character test

저장소 루트에서 아래 명령을 실행한 뒤 http://127.0.0.1:8025/test/ 를 엽니다.

```
python -m http.server 8025 --bind 127.0.0.1
```

별도 npm 설치나 빌드가 필요 없습니다. index.html을 직접 여는 file:// 방식은 지원하지 않습니다.

## 사용법

1. 상단에서 오사게 소녀, SD 소녀(Teal Coral), Fox Mage, Varsity Bob을 선택합니다.
2. 준비됨 표시를 확인한 뒤 정면 초기화, 눈 감기, 입 열기, 고개 돌리기를 눌러 확인합니다.
3. 오른쪽 슬라이더로 세부 조절합니다. 마우스 휠은 확대, 드래그는 화면 이동입니다.
4. 선택한 원본 PSD는 상단 다운로드 버튼으로 받습니다. 내 PSD 열기는 브라우저 안에서만 처리합니다.

기본은 자동 움직임이 없는 정면 상태입니다. 자동 깜빡임·대기 동작·물리는 오른쪽에서 조절할 수 있습니다.
카메라와 마이크는 기본 꺼짐입니다. 카메라 추적을 직접 켜면 MediaPipe 파일을 jsDelivr에서 불러옵니다.
그 외 기본 캐릭터 테스트는 서버에 포함된 파일만 사용합니다.

## 포함한 PSD와 제한

- 오사게 소녀: 활성 face v6 / body-up-4px v4 PSD를 그대로 복사했습니다. 코 음영은 얼굴에 포함되며 땋은 머리 물리와 고정 후두부를 구분합니다.
- SD 소녀(Teal Coral): 활성 v10 PSD를 그대로 복사했습니다. 독립 삐침머리의 기존 뿌리 좌표와 스프링, head depth 1.28, 전용 물리 기본값을 유지합니다. 동공과 하이라이트는 홍채에 포함되고 입은 열림/닫힘 두 상태입니다.
- Fox Mage: 활성 Anime2.5DRig v3 어댑터 PSD를 그대로 복사했습니다. 한쪽 눈은 반전 파츠입니다.
- Varsity Bob: 보관된 v2.66의 전체 캔버스 PNG를 좌표 변경 없이 12개 런타임 레이어로 묶었습니다. 몸은 사용자 원본을 보존하고 얼굴·머리는 이전에 생성한 파츠입니다. 원래 눈 통합 파츠를 사용하므로 시선 이동·동공 크기 조절은 비활성화됩니다. 감은 눈은 범용 차분, 입은 기존 A/닫힘 파츠입니다. 숨겨진 mouth_open 레이어도 런타임에서는 애니메이션 상태로 읽습니다.

이 모델들은 검토용 후보입니다. 보관 모델을 최종 승인 모델로 승격하지 않았으며 이번 추가에서 파츠를 다시 그리거나 위치를 보정하지 않았습니다. 브라우저 리그는 자동 추정된 2.5D 변형이며 Cubism ArtMesh/Deformer, .moc3, VTube Studio 완성 리그가 아닙니다. 극단적인 각도에서는 틈이나 왜곡이 생길 수 있습니다.

런타임은 로딩 중 작은 알파 잡음을 정리하지만 다운로드되는 원본 PSD를 수정하지 않습니다. '경량 PSD 저장'은 이 전처리가 적용된 별도 PSD를 저장합니다.

## 검증 / Validation

```
node scripts/test_character_gallery.cjs
node scripts/test_gallery_loading.cjs
```

Each PSD is parsed with the bundled browser parser and passed through the same rigger. Tests verify dimensions, essential anchors, model capabilities, and the absence of empty/unknown layers. The gallery is static and can also be served under a subdirectory; no hosting settings are automatically changed.

## 출처 및 권리

Anime2.5DRig runtime: https://github.com/852wa/Anime2.5DRig — MIT, see LICENSE.Anime2.5DRig. This copy includes local preview adaptations and the EasyVtuber selector. Third-party parser notices are in THIRD_PARTY_NOTICES.md.

The four character PSDs are user-requested project test assets. Chisa is excluded from this distribution; its original local asset and Git history are retained. Runtime software licenses do not grant rights to the depicted characters or original artwork. No additional artwork license is asserted here; confirm applicable rights before redistribution or commercial use.
