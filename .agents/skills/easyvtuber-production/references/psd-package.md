# 전체 캔버스 PNG → PSD 계약

`scripts/package_psd.py`는 **이미 분리·배치된** PNG를 평면 PSD로 포장한다.
새 형상을 만들거나 마스킹·배율·이동·회전을 수행하지 않는다. 오프셋 없이 같은 크기의 캔버스를 사용해 위치 이동을 방지한다.

## 입력

JSON의 `layers` 순서는 뒤에서 앞으로다. 파일 경로는 JSON이 있는 폴더 기준이며 그 폴더 내부의 PNG만 허용한다.
모든 PNG는 RGBA, 같은 캔버스 크기, 비어 있지 않은 알파를 가져야 한다. 레이어 이름은 중복될 수 없다.
다음은 형식 예시이며 실제 제작에서는 눈 차분·머리·몸 등 필요한 모든 파츠를 포함한다.

```json
{
  "canvas": [1024, 1536],
  "layers": [
    {"name": "face", "file": "parts/face.png"},
    {"name": "eyewhite", "file": "parts/eyewhite.png"},
    {"name": "mouth_open", "file": "parts/mouth_open.png", "visible": false},
    {"name": "mouth_close", "file": "parts/mouth_close.png"}
  ]
}
```

지원 이름은 공용 `rigger.js` 슬롯에 대응한다: `back hair`, `back hair fixed`, `bottomwear`, `neck`, `topwear`, `handwear`, `earwear`, `ears`, `face`, `facedetail`, `headwear`, `mouth_close`, `mouth_open`, `nose`, `eyewhite`, `eyebrow`, `irides`, `eyelash`, `eye_close`, `side hair`, `front hair`, `ahoge`.
독립 가닥은 `_1`, `_2` 같은 숫자 접미사를 쓴다. face/eye 앵커용 정식 이름을 무작정 숫자 접미사로 대체하지 않는다.

## 실행과 출력

```powershell
python .agents/skills/easyvtuber-production/scripts/package_psd.py path/to/package.json path/to/model-v2.psd
```

기존 PSD 또는 같은 이름의 `.report.json`이 있으면 덮어쓰지 않고 실패한다. 새 버전 경로를 사용한다.
입력을 모두 검사한 후 임시 PSD를 작성하고 다시 읽어 레이어 수와 캔버스를 확인한 뒤 결과를 저장한다.
출력은 `model-v2.psd`와 `model-v2.report.json`이다. 보고서에는 입력 파일 해시·알파 bbox·레이어 순서·출력 해시를 기록한다.
PSD가 GitHub 일반 파일 제한에 걸리지 않도록 100 MiB 미만만 출력한다.

이 검사는 파일 계약과 조립 과정만 검사한다. 생성 전 계획, 원본 대비 오차, 미적 품질, 권리 상태, 브라우저/Cubism 리그를 자동 승인하지 않는다.
변환 이후에는 갤러리 파서/리거와 실제 화면 검사를 별도로 수행한다.
