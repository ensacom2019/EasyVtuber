from __future__ import annotations

import hashlib
import json
from pathlib import Path

from chisa_model_rules import FACE_RIG_BOXES, HEAD_LAYERS, PREVIEW_RENDERER, PREVIEW_RULES, RIG_RULES_VERSION


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
MANIFEST_PATH = PACKAGE_DIR / "cubism_layer_manifest.json"
PARAMETER_GUIDE_PATH = PACKAGE_DIR / "parameter_keyform_guide.json"
IDLE_MOTION_PATH = PACKAGE_DIR / "motions" / "idle_blink_sway.motion3.json"
HEAD_MOTION_PATH = PACKAGE_DIR / "motions" / "head_xy_test.motion3.json"
FACE_MOTION_PATH = PACKAGE_DIR / "motions" / "face_rig_test.motion3.json"
PREVIEW_HTML = PACKAGE_DIR / "chisa_rig_preview.html"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def script_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def layer_asset_revisions(manifest: dict) -> dict[str, str]:
    revisions = {}
    for layer in manifest["layers"]:
        path = PACKAGE_DIR / layer["full_canvas_png"]
        revisions[layer["name"]] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return revisions


def html_text(manifest: dict, parameter_guide: dict, idle_motion: dict, head_motion: dict, face_motion: dict) -> str:
    data = {
        "canvas": manifest["canvas"],
        "layers": manifest["layers"],
        "asset_revisions": layer_asset_revisions(manifest),
        "parameters": parameter_guide["parameters"],
        "rig_rules": {
            "version": RIG_RULES_VERSION,
            "head_layers": list(HEAD_LAYERS),
            "face_rig_boxes": FACE_RIG_BOXES,
            "renderer": PREVIEW_RENDERER,
            "preview": PREVIEW_RULES,
        },
        "motions": {
            "idle": idle_motion,
            "head": head_motion,
            "face": face_motion,
        },
    }
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chisa Rig Preview</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #151719;
      --panel: #202327;
      --panel-2: #292d32;
      --line: #3c424a;
      --text: #f2f4f6;
      --muted: #aab2bc;
      --accent: #e94f64;
      --accent-2: #34c7b0;
      --warn: #f0b84a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: Arial, "Segoe UI", sans-serif;
      letter-spacing: 0;
    }}
    main {{
      display: grid;
      grid-template-columns: minmax(360px, 1fr) 360px;
      height: 100vh;
      min-height: 100vh;
      overflow: hidden;
    }}
    .stage {{
      display: grid;
      place-items: center;
      min-height: 0;
      padding: 18px;
      background:
        linear-gradient(45deg, #24282d 25%, transparent 25%),
        linear-gradient(-45deg, #24282d 25%, transparent 25%),
        linear-gradient(45deg, transparent 75%, #24282d 75%),
        linear-gradient(-45deg, transparent 75%, #24282d 75%);
      background-size: 32px 32px;
      background-position: 0 0, 0 16px, 16px -16px, -16px 0;
    }}
    canvas {{
      width: min(100%, calc((100vh - 36px) * 0.6667));
      max-height: calc(100vh - 36px);
      aspect-ratio: 2 / 3;
      background: rgba(255,255,255,0.05);
      border: 1px solid var(--line);
    }}
    aside {{
      height: 100vh;
      border-left: 1px solid var(--line);
      background: var(--panel);
      padding: 16px;
      overflow: auto;
    }}
    h1 {{
      margin: 0 0 14px;
      font-size: 20px;
      font-weight: 700;
    }}
    .toolbar {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 8px;
      margin-bottom: 14px;
    }}
    .toolbar.view {{ grid-template-columns: repeat(2, 1fr); }}
    .toolbar.visemes {{ grid-template-columns: repeat(5, 1fr); }}
    button {{
      min-height: 38px;
      border: 1px solid var(--line);
      background: var(--panel-2);
      color: var(--text);
      border-radius: 6px;
      font: inherit;
      cursor: pointer;
    }}
    button.active {{
      border-color: var(--accent);
      background: #3a242b;
    }}
    .readout {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      align-items: center;
      padding: 10px;
      margin-bottom: 14px;
      background: #181b1f;
      border: 1px solid var(--line);
      border-radius: 6px;
      color: var(--muted);
      font-size: 13px;
    }}
    .sliders {{
      display: grid;
      gap: 10px;
    }}
    label {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      padding: 10px;
      background: #181b1f;
      border: 1px solid var(--line);
      border-radius: 6px;
      font-size: 13px;
    }}
    input[type="range"] {{
      grid-column: 1 / -1;
      width: 100%;
      accent-color: var(--accent-2);
    }}
    .value {{
      color: var(--accent-2);
      font-variant-numeric: tabular-nums;
    }}
    .warn {{
      margin-top: 14px;
      padding: 10px;
      border: 1px solid #5c4a20;
      border-radius: 6px;
      color: #f5d58b;
      background: #241f14;
      font-size: 13px;
      line-height: 1.35;
    }}
    @media (max-width: 900px) {{
      main {{ grid-template-columns: 1fr; height: auto; overflow: visible; }}
      aside {{ height: auto; border-left: 0; border-top: 1px solid var(--line); overflow: visible; }}
      canvas {{ width: min(100%, 620px); max-height: none; }}
    }}
  </style>
</head>
<body>
  <main>
    <section class="stage">
      <canvas id="stage" width="{manifest['canvas'][0]}" height="{manifest['canvas'][1]}"></canvas>
    </section>
    <aside>
      <h1>Chisa Rig Preview</h1>
      <div class="toolbar">
        <button id="idle" class="active" type="button">Idle</button>
        <button id="head" type="button">Head</button>
        <button id="face" type="button">Face</button>
        <button id="manual" type="button">Manual</button>
      </div>
      <div class="toolbar view">
        <button id="view-full" type="button">Full</button>
        <button id="view-face" class="active" type="button">Face zoom</button>
      </div>
      <div class="toolbar visemes">
        <button type="button" data-viseme="ParamMouthA">A</button>
        <button type="button" data-viseme="ParamMouthI">I</button>
        <button type="button" data-viseme="ParamMouthU">U</button>
        <button type="button" data-viseme="ParamMouthE">E</button>
        <button type="button" data-viseme="ParamMouthO">O</button>
      </div>
      <div class="readout">
        <span id="mode">Idle</span>
        <span id="time">0.00s</span>
      </div>
      <div id="sliders" class="sliders"></div>
    </aside>
  </main>
  <script id="rig-data" type="application/json">{script_json(data)}</script>
  <script>
    const data = JSON.parse(document.getElementById("rig-data").textContent);
    const rigRules = data.rig_rules;
    const canvas = document.getElementById("stage");
    const displayCtx = canvas.getContext("2d");
    const frameCanvas = document.createElement("canvas");
    const clipContentCanvas = document.createElement("canvas");
    const clipMaskCanvas = document.createElement("canvas");
    for (const surface of [frameCanvas, clipContentCanvas, clipMaskCanvas]) {{
      surface.width = canvas.width;
      surface.height = canvas.height;
    }}
    const ctx = frameCanvas.getContext("2d");
    const clipContentCtx = clipContentCanvas.getContext("2d");
    const clipMaskCtx = clipMaskCanvas.getContext("2d");
    const slidersEl = document.getElementById("sliders");
    const modeEl = document.getElementById("mode");
    const timeEl = document.getElementById("time");
    const buttons = {{
      idle: document.getElementById("idle"),
      head: document.getElementById("head"),
      face: document.getElementById("face"),
      manual: document.getElementById("manual"),
    }};
    const viewButtons = {{
      full: document.getElementById("view-full"),
      face: document.getElementById("view-face"),
    }};

    const paramDefs = new Map(data.parameters.map((p) => [p.id, p]));
    const params = {{}};
    for (const p of data.parameters) params[p.id] = p.default;

    const layerImages = new Map();
    let loaded = 0;
    let animationFrame = null;
    for (const layer of data.layers) {{
      const img = new Image();
      img.onload = () => {{
        loaded += 1;
        scheduleRender();
      }};
      const revision = data.asset_revisions[layer.name];
      img.src = `${{layer.full_canvas_png}}?v=${{encodeURIComponent(revision)}}`;
      layerImages.set(layer.name, img);
    }}

    let mode = "idle";
    let viewMode = "face";
    let startTime = performance.now();

    function setMode(next) {{
      mode = next;
      startTime = performance.now();
      for (const [key, button] of Object.entries(buttons)) button.classList.toggle("active", key === next);
      modeEl.textContent = next === "idle" ? "Idle" : next === "head" ? "Head" : next === "face" ? "Face rig" : "Manual";
      if (next === "face") setViewMode("face");
      scheduleRender();
    }}
    function setViewMode(next) {{
      viewMode = next;
      for (const [key, button] of Object.entries(viewButtons)) button.classList.toggle("active", key === next);
      scheduleRender();
    }}
    function resetParamsToDefaults() {{
      for (const p of data.parameters) params[p.id] = p.default;
      syncSliders();
    }}
    buttons.idle.addEventListener("click", () => setMode("idle"));
    buttons.head.addEventListener("click", () => setMode("head"));
    buttons.face.addEventListener("click", () => setMode("face"));
    buttons.manual.addEventListener("click", () => {{
      resetParamsToDefaults();
      setMode("manual");
    }});
    viewButtons.full.addEventListener("click", () => setViewMode("full"));
    viewButtons.face.addEventListener("click", () => setViewMode("face"));

    const visibleParams = data.parameters.map((parameter) => parameter.id);
    for (const id of visibleParams) {{
      const def = paramDefs.get(id);
      if (!def) continue;
      const label = document.createElement("label");
      const name = document.createElement("span");
      name.textContent = id;
      const value = document.createElement("span");
      value.className = "value";
      const input = document.createElement("input");
      input.type = "range";
      input.min = def.min;
      input.max = def.max;
      input.step = Math.abs(def.max - def.min) <= 2 ? 0.01 : 0.5;
      input.value = def.default;
      input.addEventListener("input", () => {{
        params[id] = Number(input.value);
        value.textContent = Number(input.value).toFixed(2);
        setMode("manual");
      }});
      value.textContent = Number(input.value).toFixed(2);
      label.append(name, value, input);
      slidersEl.append(label);
      def.input = input;
      def.valueEl = value;
    }}

    const visemeIds = ["ParamMouthA", "ParamMouthI", "ParamMouthU", "ParamMouthE", "ParamMouthO"];
    for (const button of document.querySelectorAll("[data-viseme]")) {{
      button.addEventListener("click", () => {{
        resetParamsToDefaults();
        params[button.dataset.viseme] = 1;
        syncSliders();
        setViewMode("face");
        setMode("manual");
      }});
    }}

    function parseSegments(segments) {{
      const keys = [];
      if (!segments || segments.length < 2) return keys;
      keys.push({{ time: segments[0], value: segments[1] }});
      for (let i = 2; i + 2 < segments.length; i += 3) {{
        keys.push({{ time: segments[i + 1], value: segments[i + 2] }});
      }}
      return keys;
    }}

    function motionValue(curve, t, fallback) {{
      const keys = parseSegments(curve.Segments);
      if (keys.length === 0) return fallback;
      if (t <= keys[0].time) return keys[0].value;
      for (let i = 0; i < keys.length - 1; i++) {{
        const a = keys[i];
        const b = keys[i + 1];
        if (t >= a.time && t <= b.time) {{
          const f = (t - a.time) / Math.max(0.0001, b.time - a.time);
          return a.value + (b.value - a.value) * f;
        }}
      }}
      return keys[keys.length - 1].value;
    }}

    function applyMotion(now) {{
      if (mode === "manual") return 0;
      const motion = data.motions[mode];
      const duration = motion.Meta.Duration || 1;
      const t = ((now - startTime) / 1000) % duration;
      for (const p of data.parameters) params[p.id] = p.default;
      for (const curve of motion.Curves || []) {{
        if (curve.Target === "Parameter") params[curve.Id] = motionValue(curve, t, params[curve.Id] ?? 0);
      }}
      syncSliders();
      return t;
    }}

    function syncSliders() {{
      for (const id of visibleParams) {{
        const def = paramDefs.get(id);
        if (!def || !def.input) continue;
        def.input.value = params[id] ?? def.default;
        def.valueEl.textContent = Number(params[id] ?? def.default).toFixed(2);
      }}
    }}

    function clamp(value, minimum = 0, maximum = 1) {{
      return Math.max(minimum, Math.min(maximum, value));
    }}

    function mouthState() {{
      const rule = rigRules.preview.mouth;
      const weights = Object.fromEntries(visemeIds.map((id) => [id, clamp(params[id] || 0)]));
      const total = Object.values(weights).reduce((sum, value) => sum + value, 0);
      if (total > 1) for (const id of visemeIds) weights[id] /= total;
      let open = params.ParamMouthOpenY || 0;
      let sx = 1 + (params.ParamMouthForm || 0) * rule.form_scale_x;
      let sy = 1;
      let teeth = 0;
      let tongue = 0;
      for (const id of visemeIds) {{
        const preset = rule.visemes[id];
        open = Math.max(open, weights[id] * preset.open);
        sx += weights[id] * (preset.sx - 1);
        sy += weights[id] * (preset.sy - 1);
        teeth += weights[id] * preset.teeth;
        tongue += weights[id] * preset.tongue;
      }}
      const visemeTotal = Object.values(weights).reduce((sum, value) => sum + value, 0);
      return {{
        open: clamp(open),
        sx: Math.max(0.45, sx),
        sy: Math.max(0.25, sy),
        form: params.ParamMouthForm || 0,
        weights,
        visemeTotal,
        teeth: visemeTotal ? teeth : 0.62,
        tongue: visemeTotal ? tongue : 0.55,
      }};
    }}

    const layerByName = new Map(data.layers.map((layer) => [layer.name, layer]));
    const headLayer = layerByName.get("head_face_base") || {{}};
    const headPivot = headLayer.pivot_canvas || [canvas.width / 2, canvas.height / 9];
    const headAttachmentPivot = [
      headPivot[0],
      (headLayer.placed_bbox ? headLayer.placed_bbox[3] : headPivot[1]) + rigRules.preview.head.attachment_y_from_head_bottom_px
    ];
    const bodyPivot = (layerByName.get("body_merged") || {{}}).pivot_canvas || [canvas.width / 2, canvas.height / 2];
    const headLayerNames = new Set(rigRules.head_layers);
    const hairCommonLayerNames = new Set(["hair_back", "hair_crown", "hair_front", "accessory_hair_ribbon"]);
    const clippingGroups = new Map();
    for (const layer of data.layers) {{
      if (!layer.clipping_layer) continue;
      if (!clippingGroups.has(layer.clipping_layer)) {{
        clippingGroups.set(layer.clipping_layer, {{ maskName: layer.clipping_layer, layers: [], flushOrder: layer.order }});
      }}
      const group = clippingGroups.get(layer.clipping_layer);
      group.layers.push(layer);
      group.flushOrder = Math.max(group.flushOrder, layer.order);
    }}
    const clippingGroupsByFlushOrder = new Map();
    for (const group of clippingGroups.values()) {{
      const groups = clippingGroupsByFlushOrder.get(group.flushOrder) || [];
      groups.push(group);
      clippingGroupsByFlushOrder.set(group.flushOrder, groups);
    }}

    function sharedPivotFor(layer) {{
      const name = layer.name;
      for (const prefix of ["face_eye_viewer_left_", "face_eye_viewer_right_"]) {{
        if (!name.startsWith(prefix)) continue;
        const component = name.slice(prefix.length);
        const pivotComponent = ["iris", "pupil", "highlight"].includes(component) ? "iris" : "sclera";
        const pivotLayer = layerByName.get(`${{prefix}}${{pivotComponent}}`);
        return (pivotLayer && pivotLayer.pivot_canvas) || layer.pivot_canvas;
      }}
      if (name.startsWith("face_mouth_")) {{
        const box = rigRules.face_rig_boxes && rigRules.face_rig_boxes.mouth_closed;
        if (box) return [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
      }}
      if (name === "hair_front" || name === "hair_back" || name === "accessory_hair_ribbon") {{
        const ruleName = name === "accessory_hair_ribbon" ? "ribbon" : name;
        const pivot = rigRules.preview[ruleName] && rigRules.preview[ruleName].pivot_canvas;
        if (pivot) return pivot;
      }}
      return layer.pivot_canvas || [canvas.width / 2, canvas.height / 2];
    }}

    function bodyTransform() {{
      const rule = rigRules.preview.body;
      const breath = params.ParamBreath || 0;
      const angleY = params.ParamBodyAngleY || 0;
      return {{
        pivot: bodyPivot,
        x: (params.ParamBodyAngleX || 0) * rule.angle_x_px_per_unit,
        y: angleY * rule.angle_y_px_per_unit + breath * rule.breath_y_px,
        r: (params.ParamBodyAngleZ || 0) * rule.angle_z_rad_per_unit,
        sx: 1,
        sy: 1 + angleY * rule.angle_y_scale_per_unit + breath * rule.breath_scale_y
      }};
    }}

    function headTransform() {{
      const rule = rigRules.preview.head;
      const txHead = (params.ParamAngleX || 0) / 30;
      const tyHead = (params.ParamAngleY || 0) / 30;
      const rzHead = (params.ParamAngleZ || 0) / 30;
      const breath = params.ParamBreath || 0;
      return {{
        pivot: headAttachmentPivot,
        x: txHead * rule.angle_x_px,
        y: tyHead * rule.angle_y_px + breath * rule.breath_secondary_y_px,
        r: rzHead * rule.angle_z_rad,
        sx: 1,
        sy: 1 - tyHead * rule.angle_y_scale
      }};
    }}

    function hairCommonTransform() {{
      const rule = rigRules.preview.hair_common;
      const sway = params.ParamHairCommonSway || 0;
      return {{
        pivot: headAttachmentPivot,
        x: sway * rule.sway_x_px,
        y: Math.abs(sway) * rule.sway_y_px,
        r: sway * rule.sway_rotation_rad,
        sx: 1,
        sy: 1
      }};
    }}

    function transformFor(layer) {{
      const name = layer.name;
      const txHead = (params.ParamAngleX || 0) / 30;
      const tyHead = (params.ParamAngleY || 0) / 30;
      const breath = params.ParamBreath || 0;
      const t = {{ x: 0, y: 0, r: 0, sx: 1, sy: 1, alpha: layer.default_opacity ?? 1, parents: [] }};

      if (name === "body_merged" || name === "accessory_necktie" || headLayerNames.has(name)) {{
        t.parents.push(bodyTransform());
      }}
      if (headLayerNames.has(name)) t.parents.push(headTransform());
      if (hairCommonLayerNames.has(name)) t.parents.push(hairCommonTransform());
      if (name.startsWith("face_")) {{
        t.x += txHead * rigRules.preview.face.angle_x_parallax_px;
        t.y += tyHead * rigRules.preview.face.angle_y_parallax_px;
      }}
      if (name === "hair_front") {{
        const rule = rigRules.preview.hair_front;
        t.x += (params.ParamHairFrontSway || 0) * rule.sway_x_px;
        t.r += (params.ParamHairFrontSway || 0) * rule.sway_rotation_rad;
        t.y += tyHead * rule.angle_y_counter_px;
        t.y += breath * rule.breath_lag_y_px;
      }}
      if (name === "hair_back") {{
        const rule = rigRules.preview.hair_back;
        t.x += (params.ParamHairBackSway || 0) * rule.sway_x_px;
        t.r += (params.ParamHairBackSway || 0) * rule.sway_rotation_rad;
        t.r += (params.ParamBodyAngleZ || 0) * rule.body_angle_z_counter_rad_per_unit;
      }}
      if (name === "accessory_hair_ribbon") {{
        const rule = rigRules.preview.ribbon;
        t.x += (params.ParamRibbonSway || 0) * rule.sway_x_px;
        t.r += (params.ParamRibbonSway || 0) * rule.sway_rotation_rad;
      }}
      if (name === "accessory_necktie") {{
        const rule = rigRules.preview.necktie;
        t.x += (params.ParamNecktieSway || 0) * rule.sway_x_px;
        t.r += (params.ParamNecktieSway || 0) * rule.sway_rotation_rad;
      }}
      if (name.startsWith("face_eye_viewer_left_") || name.startsWith("face_eye_viewer_right_")) {{
        const rule = rigRules.preview.eye;
        const isLeft = name.startsWith("face_eye_viewer_left_");
        const prefix = isLeft ? "face_eye_viewer_left_" : "face_eye_viewer_right_";
        const component = name.slice(prefix.length);
        const baseEyeOpen = clamp(params[isLeft ? "ParamEyeLOpen" : "ParamEyeROpen"] ?? 1);
        const smile = clamp(params[isLeft ? "ParamEyeLSmile" : "ParamEyeRSmile"] || 0);
        const eyeOpen = clamp(baseEyeOpen * (1 - smile * rule.smile_close_bias));
        const close = 1 - baseEyeOpen;
        if (component === "sclera" || component === "shadow") {{
          t.sy *= rule.closed_scale_y + (1 - rule.closed_scale_y) * eyeOpen;
          t.alpha = clamp(eyeOpen * 1.5);
        }} else if (["iris", "pupil", "highlight"].includes(component)) {{
          t.x += (params.ParamEyeBallX || 0) * rule.gaze_x_px;
          t.y += (params.ParamEyeBallY || 0) * rule.gaze_y_px;
          const formScale = 1 + (params.ParamEyeBallForm || 0) * rule.ball_form_scale;
          t.sx *= formScale;
          t.sy *= formScale;
          t.alpha = clamp(eyeOpen * 1.35);
        }} else if (component === "upper_lash") {{
          t.y += close * rule.upper_lid_close_y_px;
          t.alpha = clamp(eyeOpen * 1.5);
        }} else if (component === "lower_lash") {{
          t.y += close * rule.lower_lid_close_y_px;
          t.alpha = clamp(eyeOpen * 1.5);
        }} else if (component === "eyelid") {{
          t.alpha = clamp(close * (1 - smile));
        }} else if (component === "smile") {{
          t.alpha = smile;
        }}
      }}
      if (name === "face_brow_viewer_left") {{
        const rule = rigRules.preview.brow;
        t.y += (params.ParamBrowLY || 0) * rule.move_y_px;
        t.r += (params.ParamBrowLY || 0) * rule.rotation_rad;
      }}
      if (name === "face_brow_viewer_right") {{
        const rule = rigRules.preview.brow;
        t.y += (params.ParamBrowRY || 0) * rule.move_y_px;
        t.r -= (params.ParamBrowRY || 0) * rule.rotation_rad;
      }}
      if (name.startsWith("face_mouth_")) {{
        const rule = rigRules.preview.mouth;
        const state = mouthState();
        const component = name.slice("face_mouth_".length);
        const neutralWeight = clamp(1 - state.visemeTotal);
        if (component.startsWith("viseme_")) {{
          const parameterId = `ParamMouth${{component.slice(-1).toUpperCase()}}`;
          t.alpha = state.weights[parameterId] || 0;
          return t;
        }}
        t.sx *= state.sx;
        if (["cavity", "teeth", "tongue"].includes(component)) {{
          t.sy *= state.sy * Math.max(0.08, state.open);
          const visibility = component === "cavity" ? 1 : state[component];
          t.alpha = clamp(state.open * visibility * 1.5) * neutralWeight;
        }} else if (component === "upper_lip") {{
          t.y -= state.open * rule.lip_open_y_px;
          t.alpha *= neutralWeight;
        }} else if (component === "lower_lip") {{
          t.y += state.open * rule.lip_open_y_px;
          t.alpha *= neutralWeight;
        }} else if (component.startsWith("corner_")) {{
          t.y += state.form * rule.corner_smile_y_px;
          t.alpha *= neutralWeight;
        }}
      }}
      return t;
    }}

    function drawLayerTo(targetCtx, layer, alphaOverride = null) {{
      const img = layerImages.get(layer.name);
      if (!img || !img.complete) return;
      const pivot = sharedPivotFor(layer);
      const tr = transformFor(layer);
      targetCtx.save();
      targetCtx.globalAlpha = alphaOverride === null ? tr.alpha : alphaOverride;
      for (const parent of tr.parents) {{
        const pp = parent.pivot;
        targetCtx.translate(pp[0] + parent.x, pp[1] + parent.y);
        targetCtx.rotate(parent.r);
        targetCtx.scale(parent.sx, parent.sy);
        targetCtx.translate(-pp[0], -pp[1]);
      }}
      targetCtx.translate(pivot[0] + tr.x, pivot[1] + tr.y);
      targetCtx.rotate(tr.r);
      targetCtx.scale(tr.sx, tr.sy);
      targetCtx.drawImage(img, -pivot[0], -pivot[1]);
      targetCtx.restore();
    }}

    function drawClippedGroup(group) {{
      const maskLayer = layerByName.get(group.maskName);
      if (!maskLayer) return;
      clipContentCtx.globalCompositeOperation = "source-over";
      clipContentCtx.clearRect(0, 0, clipContentCanvas.width, clipContentCanvas.height);
      clipMaskCtx.globalCompositeOperation = "source-over";
      clipMaskCtx.clearRect(0, 0, clipMaskCanvas.width, clipMaskCanvas.height);
      for (const layer of group.layers) drawLayerTo(clipContentCtx, layer);
      drawLayerTo(clipMaskCtx, maskLayer, 1);
      clipContentCtx.globalCompositeOperation = "destination-in";
      clipContentCtx.drawImage(clipMaskCanvas, 0, 0);
      clipContentCtx.globalCompositeOperation = "source-over";
      ctx.drawImage(clipContentCanvas, 0, 0);
    }}

    function drawLayer(layer) {{
      if (!layer.clipping_layer) drawLayerTo(ctx, layer);
      for (const group of clippingGroupsByFlushOrder.get(layer.order) || []) drawClippedGroup(group);
    }}

    function scheduleRender() {{
      if (animationFrame === null) animationFrame = requestAnimationFrame(render);
    }}

    function render(now) {{
      animationFrame = null;
      const t = applyMotion(now);
      timeEl.textContent = mode === "manual" ? "manual" : `${{t.toFixed(2)}}s`;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.save();
      if (viewMode === "face") {{
        const box = {{ left: 420, top: 65, right: 610, bottom: 275 }};
        const width = box.right - box.left;
        const height = box.bottom - box.top;
        const scale = Math.min(canvas.width / width, canvas.height / height) * 0.92;
        const centerX = (box.left + box.right) / 2;
        const centerY = (box.top + box.bottom) / 2;
        ctx.translate(canvas.width / 2, canvas.height / 2);
        ctx.scale(scale, scale);
        ctx.translate(-centerX, -centerY);
      }}
      for (const layer of data.layers) drawLayer(layer);
      ctx.restore();
      displayCtx.globalCompositeOperation = "copy";
      displayCtx.drawImage(frameCanvas, 0, 0);
      displayCtx.globalCompositeOperation = "source-over";
      if (mode !== "manual") scheduleRender();
    }}
    scheduleRender();
  </script>
</body>
</html>
"""


def main() -> None:
    manifest = read_json(MANIFEST_PATH)
    parameter_guide = read_json(PARAMETER_GUIDE_PATH)
    idle_motion = read_json(IDLE_MOTION_PATH)
    head_motion = read_json(HEAD_MOTION_PATH)
    face_motion = read_json(FACE_MOTION_PATH)
    PREVIEW_HTML.write_text(html_text(manifest, parameter_guide, idle_motion, head_motion, face_motion), encoding="utf-8")
    print(json.dumps({"preview": str(PREVIEW_HTML), "layers": len(manifest["layers"])}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
