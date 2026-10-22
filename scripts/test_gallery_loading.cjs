// Exercise async selection without a browser or network, using a tiny DOM adapter.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const models = require('../test/characters.json');
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    value:'', dataset:{}, events:{}, disabled:false, hidden:false,
    addEventListener(event, handler) { this.events[event] = handler; },
    replaceChildren() {}, add() {}, click() {},
    removeAttribute(key) { delete this[key]; },
  });
  return elements.get(id);
}
const loads = [], pending = new Map(), body = {dataset:{}};
const window = {addEventListener() {}, characterRuntime:{
  reset() {}, load(buffer) {
    if (buffer === 'bad') throw new Error('Invalid PSD');
    loads.push(buffer);
    return {layers:[], canvas:{w:1,h:1}};
  },
}};
const context = {document:{getElementById:element,body},window,AbortController,
  location:{protocol:'http:'},Option:function(){},
  fetch(url) {
    if (url === 'characters.json') return Promise.resolve({ok:true,json:async()=>models});
    // Deliberately ignore abort to verify request-id protection as well.
    return new Promise(resolve => pending.set(url, resolve));
  },
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../test/gallery.js'),'utf8'), context);
const settle = () => new Promise(resolve => setImmediate(resolve));
const resolve = (id, body=id, ok=true) => pending.get(`models/${id}.psd`)({ok,status:404,arrayBuffer:async()=>body});
async function choose(id) {element('characterSelect').value=id;const task=element('characterSelect').events.change();await settle();return {task};}
(async()=>{
  await settle(); resolve('osage_sickly_girl'); await settle();
  assert.equal(body.dataset.character,'osage_sickly_girl');
  const fox=await choose('fox_mage'); const varsity=await choose('varsity_bob');
  resolve('varsity_bob'); await varsity.task;
  resolve('fox_mage'); await fox.task;
  assert.equal(body.dataset.character,'varsity_bob','late request must not overwrite current model');
  assert.equal(element('pEyeX').disabled,true);
  assert.equal(element('downloadPsd').href,'models/varsity_bob.psd');
  const failed=await choose('osage_sickly_girl');resolve('osage_sickly_girl','',false);await failed.task;
  assert.equal(body.dataset.character,'varsity_bob');
  assert.equal(element('characterSelect').value,'varsity_bob');
  assert.equal(element('characterStatus').dataset.state,'error');
  const malformed=await choose('fox_mage');resolve('fox_mage','bad');await malformed.task;
  assert.equal(body.dataset.character,'varsity_bob');
  const valid=await choose('fox_mage');resolve('fox_mage');await valid.task;
  assert.equal(element('pEyeX').disabled,false);
  assert.equal(element('characterStatus').dataset.state,'ready');
  await element('fileInput').events.change({target:{files:[{name:'local.psd',size:100,arrayBuffer:async()=>'local'}]}});
  assert.equal(body.dataset.character,'');
  assert.equal(element('downloadPsd').hidden,true);
  const sd=await choose('teal_coral_chibi');resolve('teal_coral_chibi');await sd.task;
  assert.equal(body.dataset.character,'teal_coral_chibi');
  assert.equal(element('downloadPsd').href,'models/teal_coral_chibi.psd');
  assert.deepEqual(loads,['osage_sickly_girl','varsity_bob','fox_mage','local','teal_coral_chibi']);
  console.log('PASS latest-request-wins, HTTP/parse failure preservation, retry, gaze capability, local PSD and download identity');
})().catch(error=>{console.error(error);process.exitCode=1;});
