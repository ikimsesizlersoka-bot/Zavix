// Run from repository root: node gpu_worker/test_ui.mjs
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import vm from 'node:vm';
import {randomUUID, webcrypto} from 'node:crypto';

const py=spawnSync('python',['-c','from dkvideo_local_video import LOCAL_JS; print(LOCAL_JS)'],{encoding:'utf8'});
assert.equal(py.status,0,py.stderr);const script=py.stdout;
const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve()};
function fixture(ready, stored=null){
 const nodes=new Map(),calls=[],timers=new Map();let serial=0,answer='running',lastId=null;
 function el(id){
  if(!nodes.has(id))nodes.set(id,{id,hidden:false,disabled:false,value:'',checked:false,textContent:'',
   addEventListener(event,fn){this[event]=fn},removeAttribute(k){delete this[k]},load(){},pause(){}});
  return nodes.get(id);
 }
 for(const [id,val] of Object.entries({'tv-prompt':'Bir kuş uçuyor','tv-language':'tr','tv-style':'Sinematik','tv-motion':'normal','tv-duration':'10','tv-csrf':'private-test'}))el(id).value=val;
 el('tv-consent').checked=true;const radio={value:'9:16'};
 const response=(json,code=200)=>({ok:code>=200&&code<300,status:code,json:async()=>json});
 const storage=new Map();if(stored)storage.set('dkvideo_local_job_v1',stored);
 async function fetch(url,options){
  calls.push({url,options});
  assert(url.startsWith('/studio-beta/story/local/'),'No external API called');
  if(url.endsWith('/health'))return response({ready,message:ready?'GPU hazır':'GPU yok'});
  if(url.endsWith('/jobs')){const d=JSON.parse(options.body);lastId=d.request_id;return response({id:lastId,status:'queued'},202)}
  if(url.endsWith('/cancel')){answer='canceled';return response({cancel_requested:true})}
  if(answer==='succeeded')return response({status:'succeeded',video:{duration:10,width:468,height:832,fps:16}})
  if(answer==='canceled')return response({status:'canceled',phase:'İşlem iptal edildi.'});
  return response({status:'running',phase:'Sahne 1/2',progress:40});
 }
 vm.runInNewContext(script,{document:{getElementById:el,querySelector:()=>radio,querySelectorAll:()=>[radio]},
   crypto:{randomUUID,getRandomValues:webcrypto.getRandomValues.bind(webcrypto)},fetch,AbortSignal,Error,JSON,Array,Math,Number,String,encodeURIComponent,
   sessionStorage:{setItem(k,v){storage.set(k,v)},getItem(k){return storage.get(k)},removeItem(k){storage.delete(k)}},
   setTimeout(fn){const id=++serial;timers.set(id,fn);return id},clearTimeout(id){timers.delete(id)}});
 async function tick(){const item=timers.entries().next().value;assert(item);timers.delete(item[0]);await item[1]();await flush()}
 return {el,calls,storage,answer(v){answer=v},tick,getId:()=>lastId};
}
const off=fixture(false);await flush();assert(off.el('tv-go').disabled);assert.equal(off.el('tv-health').textContent,'GPU yok');await off.el('tv-go').onclick();assert.equal(off.calls.length,1);
const on=fixture(true);await flush();assert(!on.el('tv-go').disabled);assert.equal(on.el('tv-duration-note').textContent,'2 ayrı sahne · toplam 10 saniye');
await on.el('tv-go').onclick();assert(on.el('tv-go').disabled);assert.equal(JSON.parse(on.calls[1].options.body).duration,10);assert.equal(JSON.parse(on.calls[1].options.body).language,'tr');assert.equal(JSON.parse(on.calls[1].options.body).motion,'normal');assert.equal(on.storage.get('dkvideo_local_job_v1'),on.getId());
await on.el('tv-go').onclick();assert.equal(on.calls.length,2);await on.tick();assert.equal(on.el('tv-progress').value,40);assert(!on.el('tv-cancel').hidden);
on.answer('succeeded');await on.tick();assert.equal(on.el('tv-progress').value,100);assert(!on.el('tv-result').hidden);assert(on.el('tv-result').src.endsWith('/video'));assert.equal(on.el('tv-result').src,on.el('tv-save').href);assert(on.el('tv-status').textContent.includes('10 sn'));assert.equal(on.storage.get('dkvideo_local_job_v1'),on.getId());
const resume=fixture(true,on.getId());resume.answer('succeeded');await flush();await resume.tick();assert(!resume.el('tv-save').hidden);assert.equal(resume.calls.filter(c=>c.options.method==='POST').length,0);
const canceled=fixture(true);await flush();await canceled.el('tv-go').onclick();await canceled.tick();await canceled.el('tv-cancel').onclick();await canceled.tick();assert(canceled.el('tv-cancel').hidden);assert.equal(canceled.storage.get('dkvideo_local_job_v1'),undefined);
console.log('PASS: disabled without GPU, Turkish prompt, 10-second configuration, no duplicate or paid submissions, progress, same-origin preview/download, reload and cancel.');
