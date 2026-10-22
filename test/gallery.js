'use strict';
(() => {
  const select = document.getElementById('characterSelect');
  const status = document.getElementById('characterStatus');
  const note = document.getElementById('characterNote');
  const download = document.getElementById('downloadPsd');
  const fileInput = document.getElementById('fileInput');
  let characters = [], requestId = 0, controller = null, current = null;

  function begin(name) {
    controller?.abort();
    controller = new AbortController();
    const id = ++requestId;
    status.textContent = `${name} 불러오는 중…${current ? ` (현재 화면: ${current.name})` : ''}`;
    status.dataset.state = 'loading';
    return {id, signal: controller.signal};
  }
  function show(model, buffer, id) {
    if (id !== requestId) return;
    const rig = window.characterRuntime.load(buffer, model);
    window.characterRuntime.reset();
    current = model;
    document.body.dataset.character = model.id;
    select.value = model.id;
    const gaze = model.gaze ?? rig.layers.some(layer => layer.name.startsWith('irides'));
    for (const key of ['pEyeX', 'pEyeY', 'pIrisScale']) {
      const el = document.getElementById(key);
      el.disabled = !gaze;
      el.title = gaze ? '' : '이 모델에는 독립 동공 파츠가 없습니다.';
    }
    download.hidden = !model.psd;
    if (model.psd) {
      download.href = model.psd;
      download.download = `${model.id}.psd`;
      download.textContent = `${model.name} PSD 다운로드`;
    } else download.removeAttribute('href');
    note.textContent = `${model.status} — ${model.note}`;
    status.textContent = `${model.name} · 준비됨 (${rig.canvas.w} × ${rig.canvas.h})`;
    status.dataset.state = 'ready';
  }
  function fail(error, id) {
    if (id !== requestId || error.name === 'AbortError') return;
    status.dataset.state = 'error';
    status.textContent = `불러오기 실패: ${error.message}${current ? ` · ${current.name} 화면 유지` : ''}`;
    if (current) select.value = current.id;
  }
  async function loadSelected() {
    const model = characters.find(item => item.id === select.value);
    if (!model) return;
    const {id, signal} = begin(model.name);
    try {
      const response = await fetch(model.psd, {signal});
      if (!response.ok) throw new Error(`PSD HTTP ${response.status}`);
      const buffer = await response.arrayBuffer();
      show(model, buffer, id);
    } catch (error) { fail(error, id); }
  }
  async function loadLocal(file) {
    if (!file) return;
    const {id} = begin(file.name);
    try {
      if (!/\.psd$/i.test(file.name)) throw new Error('PSD 파일을 선택하세요.');
      if (file.size > 100 * 1024 * 1024) throw new Error('테스트 화면은 100 MiB 이하 PSD를 지원합니다.');
      show({id: '', name: file.name, status: '로컬 PSD', note: '브라우저에서만 처리하며 서버에 업로드하지 않습니다.'}, await file.arrayBuffer(), id);
    } catch (error) { fail(error, id); }
    fileInput.value = '';
  }
  select.addEventListener('change', loadSelected);
  document.getElementById('reloadCharacter').addEventListener('click', () => {
    if (select.value) loadSelected(); else fileInput.click();
  });
  document.getElementById('btnSample').addEventListener('click', loadSelected);
  document.getElementById('openLocal').addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', event => loadLocal(event.target.files[0]));
  window.addEventListener('drop', event => loadLocal(event.dataTransfer?.files[0]));
  async function initialize() {
    try {
      if (location.protocol === 'file:') throw new Error('python -m http.server 8025 실행 후 http://127.0.0.1:8025/test/ 를 여세요.');
      const response = await fetch('characters.json');
      if (!response.ok) throw new Error(`캐릭터 목록 HTTP ${response.status}`);
      characters = await response.json();
      if (!Array.isArray(characters) || !characters.length) throw new Error('캐릭터 목록이 비었습니다.');
      select.replaceChildren(new Option('내 PSD / 캐릭터 선택', ''));
      for (const model of characters) {
        if (!/^[a-z_]+$/.test(model.id) || model.psd !== `models/${model.id}.psd`) throw new Error('잘못된 캐릭터 경로');
        select.add(new Option(model.name, model.id));
      }
      select.disabled = false;
      select.value = characters[0].id;
      await loadSelected();
    } catch (error) { fail(error, requestId); }
  }
  initialize();
})();
