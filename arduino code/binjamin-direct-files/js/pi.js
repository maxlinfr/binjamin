export let active = false;
export let session = -1;
let canvas, ctx, video, cameraTask;
let desired = {state:'idle', targetSide:null};
let ready = false;
let generation = 0;
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function poll() {
  try {
    const r = await fetch('/api/presence', {cache:'no-store', signal:AbortSignal.timeout(1500)});
    if (!r.ok) throw Error('Presence unavailable');
    const p = await r.json();
    if (p.error) console.error(p.error);
    if (session !== p.session || active !== p.active) {
      generation++; ready = false;
      desired = {state:'idle',targetSide:null};
      if (ctx) ctx.clearRect(0,0,640,480);
    }
    session = p.session; active = p.active;
  } catch(e) { if(active) generation++; active=false; ready=false; }
  return active;
}
export function setState(state, info={}) {
  desired = {state, targetSide:info.targetSide || null};
}
export async function heartbeat() {
  while(true) {
    if(active) {
      try { await fetch('/api/state', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...desired, session}),signal:AbortSignal.timeout(1000)}); } catch(e) { console.warn(e); }
    }
    await sleep(150);
  }
}
async function frames() {
  while(true) {
    if(active) {
      const g = generation;
      try {
        const r = await fetch('/api/frame',{cache:'no-store',signal:AbortSignal.timeout(1500)});
        if(!r.ok) ready=false;
        if(r.ok) {
          const bitmap = await createImageBitmap(await r.blob());
          if(active && g===generation) {ctx.drawImage(bitmap,0,0,640,480); ready=true;}
          bitmap.close();
        }
      } catch(e) { ready=false; }
    }
    await sleep(66);
  }
}
export function frameReady(){return active && ready;}
export async function startCamera(el) {
  if(!cameraTask) {
    video=el; canvas=document.createElement('canvas'); canvas.width=640; canvas.height=480;
    ctx=canvas.getContext('2d'); ctx.fillRect(0,0,640,480);
    video.muted=true; video.playsInline=true; video.srcObject=canvas.captureStream(15);
    cameraTask=frames();
  }
  await video.play();
  const until=performance.now()+10000;
  while(!frameReady() && performance.now()<until) await sleep(100);
  if(!frameReady()) throw Error('No camera frames. Stand near proximity sensor.');
}
