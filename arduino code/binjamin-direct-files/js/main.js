import { CONFIG, settings, saveSettings, resetSettings, otherSide, toUserX } from './config.js';
import * as V from './vision.js';
import { UI, toast } from './ui.js';
import { Brain, STATES } from './brain.js';
import { Setup } from './setup.js';
import { Debug } from './debug.js';
import { preloadArt } from './art.js';
import { initClip, classifyClip } from './clip.js';
import * as Pi from './pi.js';
const video=document.getElementById('cam');
const ui=new UI();
const params=new URLSearchParams(location.search);
let visionReady=false, modelsDone=false, modelTask=null, mode='boot';
let lastRawHand=null, lastVideoTime=-1, frameN=0, busy=false;
// Allow more time for CPU inference on Pi; tune after benchmarking.
CONFIG.timing.examineMs=3000;
CONFIG.face.every=5;
const classify = async n => {
  if (!Pi.active || busy || !visionReady || !modelsDone) return null;
  if(n===0) V.forgetObject();
  if(!V.cropHeld(video,lastRawHand?.box,n)) return null;
  busy=true;
  try {return await classifyClip(V.lastCrop);} finally {busy=false;}
};
class PiBrain extends Brain {
  go(state,info={},now=performance.now()) {
    super.go(state,info,now);
    Pi.setState(state,info);
  }
}
const brain=new PiBrain(ui,classify);
function resetBrain(){
  const examId=(brain.examId||0)+1;
  Object.assign(brain,new PiBrain(ui,classify));
  brain.examId=examId; brain.sampling=false;
  lastRawHand=null; lastVideoTime=-1; V.forgetObject();
  brain.go(modelsDone?'idle':'loading');
}
async function startCamera(){await Pi.startCamera(video);}
const setup=new Setup({video,startCamera,onDone:()=>{mode='run';resetBrain();}});
function openSetup(){mode='setup';resetBrain();setup.open();}
function command(cmd){
  if(cmd==='auto'){brain.setAuto(true);toast('auto mode');}
  if(cmd==='setup')openSetup();
  if(cmd==='flip'){settings.recycleSide=otherSide(settings.recycleSide);saveSettings();toast(`Recycling: ${settings.recycleSide}`);if(mode==='run')brain.force(brain.state);}
  if(cmd==='reset'){resetSettings();location.reload();}
}
const debug=new Debug({video,brain,onCommand:command});
function loop(now){
  requestAnimationFrame(loop);
  if(!Pi.frameReady())return;
  if(video.readyState<2 || video.currentTime===lastVideoTime)return;
  lastVideoTime=video.currentTime; frameN++;debug.countFrame(now);
  let h=null,face=null;
  if(visionReady && modelsDone){
    try{h=V.detectHands(video,now);}catch(e){console.warn(e);return;}
    if(mode==='run' && brain.state!=='examining' && frameN%CONFIG.face.every===0){try{face=V.detectFace(video,now);}catch(e){console.warn(e);}}
  }
  if(h?.present)lastRawHand=h;
  const hand=h?.present?{present:true,x:toUserX(h.cx),y:h.cy,size:Math.max(h.box.x1-h.box.x0,h.box.y1-h.box.y0),raw:h}:{present:false};
  const p={hand,face};
  if(mode==='setup')setup.onFrame(now,p);
  else if(mode==='run' && modelsDone && visionReady)brain.tick(now,p);
  debug.draw(now,p);
}
const keys=Object.fromEntries(STATES.map((s,i)=>[String((i+1)%10),s]));
window.addEventListener('keydown',e=>{
  if(mode==='setup')return;
  if(keys[e.key])brain.force(keys[e.key]);
  else if(e.key==='a')command('auto');
  else if(e.key==='s')command('setup');
  else if(e.key==='f')command('flip');
  else if(e.key==='d')debug.toggle();
  else return;
  e.preventDefault();
});
function multiTap(el,fn){let times=[];el.addEventListener('pointerdown',()=>{const t=performance.now();times=times.filter(x=>t-x<700).concat(t);if(times.length>=3){times=[];fn();}});}
multiTap(document.getElementById('corner-tl'),()=>debug.toggle());
multiTap(document.getElementById('corner-tr'),openSetup);
const wake=document.getElementById('wake');
wake.addEventListener('click',async()=>{try{await startCamera();wake.hidden=true;}catch(e){toast(e.message);}});
async function loadModels(){
  if(params.has('novision')){modelsDone=true;if(Pi.active && mode==='run')resetBrain();return;}
  try {
    await V.initVision(msg=>ui.status(msg));
    await initClip(msg=>ui.status(msg));
    visionReady=true;modelsDone=true;
  } catch(e){console.error(e);toast(`Model loading failed: ${e.message}`,10000);modelTask=null;return;}
  if(Pi.active && mode==='run')resetBrain();
}
async function presenceLoop(){
  let previous=false, previousSession=-1;
  while(true){
    await Pi.poll();
    if(Pi.active && (!previous || previousSession!==Pi.session)){
      resetBrain();
      startCamera().catch(e=>{console.warn(e);wake.hidden=false;});
      if(!modelTask)modelTask=loadModels();
    }else if(!Pi.active && previous){resetBrain();brain.go('idle');ui.status('Standby');}
    previous=Pi.active;previousSession=Pi.session;
    await Pi.sleep(200);
  }
}
async function boot(){
  // Remove old service workers so no camera frame can be cached.
  if('serviceWorker' in navigator){for(const reg of await navigator.serviceWorker.getRegistrations())await reg.unregister();}
  if('caches' in window){for(const key of await caches.keys())if(key.startsWith('binjamin-'))await caches.delete(key);}
  await preloadArt();ui.init();brain.go('idle');
  if(!settings.setupDone)openSetup();else mode='run';
  requestAnimationFrame(loop);Pi.heartbeat();presenceLoop();
}
boot();
