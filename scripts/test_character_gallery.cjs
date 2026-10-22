// No npm dependencies: use the exact parser/rigger shipped with the gallery.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../test');
const agPsd = require(path.join(root, 'lib/ag-psd.min.js'));
const rigger = require(path.join(root, 'lib/rigger.js'));
const gp = require(path.join(root, 'lib/genericparts.js'));
agPsd.initializeCanvas(() => { throw new Error('Unexpected canvas use'); },
  (width, height) => ({width, height, data: new Uint8ClampedArray(width * height * 4)}));
const models = JSON.parse(fs.readFileSync(path.join(root, 'characters.json'), 'utf8'));
assert.deepEqual(models.map(m => m.id), ['osage_sickly_girl', 'teal_coral_chibi', 'fox_mage', 'varsity_bob']);
assert(!fs.existsSync(path.join(root, 'models/chisa.psd')));
for (const model of models) {
  const buffer = fs.readFileSync(path.join(root, model.psd));
  assert(buffer.length < 100 * 1024 * 1024, 'GitHub file size limit');
  const psd = agPsd.readPsd(buffer, {useImageData: true, skipThumbnail: true});
  assert.deepEqual([psd.width, psd.height], model.canvas);
  const names = psd.children.map(c => c.name);
  for (const name of ['face', 'eyewhite', 'mouth_open', 'mouth_close']) assert(names.includes(name), `${model.id}: missing ${name}`);
  if (!model.noseBaked) assert(names.includes('nose'), `${model.id}: missing nose`);
  rigger.cleanPsdLayers(psd);
  const rig = rigger.buildRig(psd, {generic: {eyeL: gp.get('eyeL'), eyeR: gp.get('eyeR'), mouth: gp.get('mouth')}});
  for (const key of ['face', 'eyeL', 'eyeR', 'mouth', 'neckPivot']) {
    assert(rig.anchors[key], `${model.id}: missing ${key}`);
    for (const value of Object.values(rig.anchors[key])) assert(Number.isFinite(value), `${model.id}: invalid ${key}`);
  }
  assert.equal(names.includes('irides'), model.gaze);
  assert.equal(rig.synth.eye, model.id === 'varsity_bob');
  assert.equal(rig.synth.mouth, false);
  if (model.ahoge) assert(rig.layers.some(layer => rigger.baseName(layer.name) === 'ahoge' && layer.depth === 1.28));
  assert.equal(rig.warnings.length, model.id === 'varsity_bob' ? 1 : 0, rig.warnings.join('\n'));
  for (const layer of rig.layers) assert(layer.w > 0 && layer.h > 0 && layer.img.data.some((v, i) => i % 4 === 3 && v > 0));
  console.log(`PASS ${model.name}: ${psd.width}x${psd.height}, ${psd.children.length} PSD layers, ${rig.layers.length} rig parts, ${(buffer.length/1048576).toFixed(2)} MiB`);
}
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
for (const script of html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)) if (script[1].trim()) new vm.Script(script[1]);
new vm.Script(fs.readFileSync(path.join(root, 'gallery.js'), 'utf8'));
for (const match of html.matchAll(/<script src="([^"]+)"/g)) assert(fs.existsSync(path.join(root, match[1])));
console.log('PASS JavaScript syntax and bundled script paths');
const ahoge = require(path.join(root, 'lib/ahoge-motion.js'));
const contract = models.find(m=>m.ahoge).ahoge;
assert.deepEqual(ahoge.offset(...contract.root,...contract.root,contract.tipY,0.1),[0,0]);
assert.deepEqual(ahoge.offset(489,140,...contract.root,contract.tipY,0.1),[0,0]);
assert(ahoge.offset(489,contract.tipY,...contract.root,contract.tipY,0.1)[0]>0);
const spring={angle:0,velocity:0};
for(let i=0;i<200;i++) assert(Math.abs(ahoge.step(spring,0.08,1/60))<=0.1);
assert(Math.abs(spring.angle-0.08)<0.001);
console.log('PASS SD crown-lock fixed root and bounded spring');
