# Body Construction Reference

이 문서는 사용자 제공 인체 도형화 자료를 Live2DFactoryV3의 몸 파츠 설계 기준으로 연결한다. 자료는 원본 캐릭터를 대체하지 않고, 새 원본 이미지의 좌표 가이드와 큰 파츠 bbox를 정할 때 보조 기준으로 사용한다.

## Reference Files

- `references/body_construction/body_construction_pose_progression.png`: 도형화 스케치, 선화, 채색 결과가 함께 있는 진행 예시다. 어깨선, 중심선, 골반선, 팔/다리 큰 실루엣 전개를 본다.
- `references/body_construction/body_construction_female_cylinder_notes.png`: 여성 인체 도형화 주석 자료다. 골반에서 무릎으로 이어지는 허벅지 뼈 흐름, 무릎 대각선, 정강이 외곽과 안쪽 실루엣 기준을 본다.
- `references/body_construction/body_construction_simplified_blocks.png`: 머리, 목, 어깨/가슴, 허리, 배/골반, 팔/다리를 단순 입체로 나누는 자료다.
- `references/body_construction/body_construction_colored_mannequin_outline.png`: 원본 아웃라인을 따라 신체를 색상 도형으로 나누는 기준이다. 이 자료를 기준으로 박스가 아니라 관절 도형화 마네킹을 먼저 만든다.
- `references/body_construction/body_construction_front_side_mannequin.png`: 정면/측면 여성 마네킹 도형화 기준이다. 머리 축, 어깨 관절, 흉곽/가슴, 골반, 팔/다리 원통을 본다.
- `references/body_construction/body_construction_pose_sketch_study.png`: 의상과 포즈가 있어도 내부 인체 축을 먼저 잡는 스케치 방식 참고다.
- `references/body_construction/body_construction_skeleton_mannequin_overlay.png`: 골격 위에 도형화 마네킹을 얹는 방식이다. 관절과 골격 흐름을 외곽보다 우선한다.

## Corrected Rule

파츠 생성 전에 반드시 원본 A포즈의 외곽선을 기준으로 신체 도형화를 먼저 만든다. 이 도형화는 단순 bbox가 아니며, 머리, 목, 흉곽, 복부, 골반, 상완, 전완, 손, 허벅지, 종아리, 발의 덩어리와 관절 위치를 포함해야 한다.

박스형 source guide만으로 파츠를 만들면 실패로 본다. 파츠 bbox는 도형화 마네킹에서 파생되어야 한다.

옷, 머리카락, 소매, 치마의 큰 실루엣에 끌려가면 실패로 본다. 먼저 내부 인체 축과 관절 체적을 잡고, 의상/머리카락은 그 위에 별도 레이어로 얹는다.

## Source-Only Rule

수동 좌표 감각이나 임의 추정으로 관절을 찍지 않는다. 원본 소스의 피부, 의상 경계, 양말/구두 경계처럼 실제 픽셀 근거가 있는 지점만 표시한다.

가려진 어깨, 팔꿈치, 골반처럼 원본에서 확인할 수 없는 관절은 표시하지 않는다. 표시하지 않은 관절은 `not_marked`로 기록하고, 사용자가 확인 가능한 근거를 추가하기 전까지 도형화나 파츠 생성에 사용하지 않는다.

## Guide Usage

source guide를 만들 때 다음 좌표를 우선 기록한다.

- shoulder_line: 양 어깨의 기울기와 폭
- torso_centerline: 목 아래에서 골반 중심까지 이어지는 몸통 축
- ribcage_box: 어깨/가슴 덩어리의 큰 박스
- waist_box: 허리 덩어리와 몸통 꺾임
- pelvis_box: 골반 덩어리, 골반선 기울기, 다리 시작점
- knee_axis: 무릎 대각선과 좌우 높이
- shin_axis: 정강이 중심선과 바깥쪽 종아리 곡선
- ankle_axis: 발목 위치와 발 방향

## Live2D Part Implications

초기 파츠 분리는 몸을 과하게 잘게 쪼개지 않는다.

- `body_upper`: 목이 불안정하면 목을 포함한다. 어깨/가슴/허리 흐름을 한 덩어리로 검수한다.
- `body_lower`: 골반부터 발목까지 한 덩어리로 시작한다. 무릎과 정강이 흐름은 텍스처/선화 설계 기준으로만 먼저 둔다.
- `arm_left`, `arm_right`: 어깨 관절, 팔꿈치, 손목 anchor를 기록하되, 초기에는 팔 전체 흐름과 손 위치를 우선 맞춘다.
- `leg_left`, `leg_right`: 리깅이 필요해질 때만 허벅지/종아리/발 분리를 검토한다.

## Rejection Rules

- 레퍼런스의 비율을 새 원본 캐릭터에 그대로 덮어씌우지 않는다.
- 허벅지나 정강이를 비율 깨짐으로 늘려서 source guide에 맞추지 않는다.
- 골반선, 무릎선, 발목선이 원본 포즈와 충돌하면 원본 포즈를 우선한다.
- 도형화 자료는 구조 기준이며, 최종 미소녀 체형과 얼굴/머리 비율 검수는 별도로 진행한다.
- 원본 아웃라인에 맞춘 신체 도형화 없이 바로 파츠 bbox를 잡지 않는다.
