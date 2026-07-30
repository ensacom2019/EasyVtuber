# Reference-First Pipeline

## Mandatory Gate: New Characters Use A-Pose Sources

새 캐릭터를 생성할 때의 기준 원화는 반드시 전신 A 포즈여야 한다. 서 있는 정면 또는 거의 정면 구도에서 양팔을 몸통에서 살짝 벌리고, 손·팔·몸통·치마 또는 하의가 서로 가려지지 않게 만든다. 무기와 분리 가능한 장식은 본체에 들려 있지 않도록 별도 자료로 둔다.

다음 상태에서는 이후 단계를 진행하지 않는다.

- 상반신만 있거나 발이 잘린 이미지
- 팔이 몸통에 붙어 있거나 한쪽 팔이 완전히 가려진 포즈
- 과도한 원근, 앉은 자세, 동작 중인 자세, 큰 측면 회전
- 머리카락·의상·액세서리 때문에 신체 경계를 판별할 수 없는 구도

A 포즈 원화가 사용자 검토로 승인되기 전에는 source guide, 파츠 후보, Cubism 입력 파일을 생성하지 않는다.

## Stage 0: Reference Intake

사용자 첨부 PNG, 사용자 링크, Live2D/Cubism/VTube Studio 제약, 캐릭터 원본 이미지를 한곳에 모은다. 입력 레퍼런스는 수정하지 않는다.

## Stage 1: Character Analysis

원본 캐릭터를 투입하면 바로 crop하거나 파츠화하지 않는다. 먼저 얼굴형, 눈매, 눈 색, 머리 모양, 앞머리/옆머리/뒷머리 구조, 체형, 의상, 장식, 색 팔레트, 전체 비율을 기록한다. 이 단계의 목표는 바뀌면 안 되는 캐릭터 특징과 변형 가능한 포즈 요소를 분리하는 것이다.

## Stage 2: Character Consistency Sheet

분석 결과를 캐릭터 일관화 기준으로 정리한다. 쌍테일 위치, 앞머리 갈라짐, 눈 색, 의상 형태, 허리/골반 비율, 장식 위치처럼 캐릭터 식별에 중요한 요소를 고정한다. 이후 생성되는 A포즈 이미지와 파츠 후보는 이 기준을 벗어나면 실패 처리한다.

## Stage 3: A-Pose Redraw

원본 캐릭터의 특징을 유지한 채 Live2D 작업에 적합한 A포즈 기준 이미지를 다시 그린다. 팔은 몸통과 분리될 수 있을 만큼 살짝 벌리고, 머리카락과 장식은 레이어 분리가 가능하도록 겹침 관계를 명확히 한다. 목적은 예쁜 단일 일러스트가 아니라 `body_upper`, `body_lower`, `hair_front`, `hair_side`, `hair_back`, `head_face_base`, `face_features`, `accessory`로 분리하기 쉬운 작업용 표준 원본을 만드는 것이다.

## Stage 4: Source Guide

A포즈 기준 이미지를 source of truth로 삼아 캔버스, 캐릭터 bbox, 중심선, 머리 꼭대기, 턱, 눈선, 코선, 입선, 목, 어깨, 가슴, 허리, 치마/골반, 발 위치를 기록한다. 인체 도형화 자료를 참고해 어깨선, 몸통 중심축, 흉곽 박스, 허리 박스, 골반선, 무릎축, 정강이축, 발목축도 함께 기록한다.

## Stage 5: Coarse Decomposition

큰 파츠를 먼저 분리한다. 기본 그룹은 `hair_back`, `body_upper`, `body_lower`, `head_face_base`, `hair_side`, `hair_front`, `accessory`, `face_features`다.

## Stage 6: Face Design

얼굴은 segmentation 결과만 믿지 않는다. 미소녀 얼굴 기준으로 눈 크기, 눈 간격, 눈선, 코 위치, 입 위치, 턱 위치를 정량화하고 배치한다.

## Stage 7: Part Generation

각 파츠는 bbox, anchor, overlap, layer order, intended motion을 가진 뒤 생성한다. 생성 파츠는 비율 고정으로만 스케일하고, 비율이 깨지면 실패 처리한다.

## Stage 8: Compose And Validate

후보 파츠를 원본 캔버스에 합성한다. foreground-aware SSIM, MAE similarity, mask IoU/recall, OpenCV NCC, diff preview, 사람 눈 검수를 같이 본다.

## Stage 9: Promote

통과한 파츠만 `outputs/accepted`로 승격한다. 실패 후보는 `outputs/rejected`에 사유와 함께 보관하거나 폐기한다.
