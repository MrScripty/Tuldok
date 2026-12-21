// A file holds a shared physical clock, then one fixed-size pair per sample.
// A null digest reserves a missing slot so later times never slide backwards.
async function openVolume(file) {
  const length = new DataView(await file.slice(0, 4).arrayBuffer()).getUint32(0, true);
  if (length > 2097152 || length + 4 > file.size) throw Error('Invalid volume index size.');
  const offset = length + 4;
  const m = JSON.parse(await file.slice(4, offset).text());
  const hash = s => typeof s === 'string' && /^[0-9a-f]{64}$/.test(s);
  const triple = m?.counts;
  if (m?.format !== 'paired-volume-v1' || !Array.isArray(triple) || triple.length !== 3 ||
      !triple.every(v => Number.isInteger(v) && v > 0 && v <= 4096) ||
      !Number.isFinite(m.spacing) || m.spacing <= 0 ||
      !Number.isFinite(m.threshold) || m.threshold < 0 ||
      !Array.isArray(m.labels) || m.labels.length !== 2 ||
      ![...m.labels, m.case, m.metric].every(s => typeof s === 'string' && s.length && s.length <= 160) ||
      !hash(m.source) || !hash(m.checkpoint) || !Array.isArray(m.frames) ||
      !m.frames.length || m.frames.length > 10000) throw Error('Invalid paired volume metadata.');
  const cells = triple.reduce((a,b) => a*b);
  if (cells > 4000000 || !triple.every(n => Number.isFinite(n*m.spacing))) throw Error('Unsupported volume size.');
  let previous = -1;
  for (const f of m.frames) {
    if (!Number.isFinite(f?.seconds) || f.seconds < 0 || f.seconds <= previous ||
        !Number.isFinite(f.error) || f.error < 0 ||
        !(hash(f.sha256) || f.sha256 === null)) throw Error('Invalid physical time or sample metadata.');
    previous = f.seconds;
  }
  const failure = m.frames.findIndex(f => f.error > m.threshold);
  async function read(i) {
    const start = offset + i*2*cells;
    const end = start + 2*cells;
    if (!m.frames[i]?.sha256 || end > file.size) throw Error('Missing paired frame.');
    const data = new Uint8Array(await file.slice(start, end).arrayBuffer());
    const digest = await crypto.subtle.digest('SHA-256', data);
    const hex = Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2,'0')).join('');
    if (hex !== m.frames[i].sha256) throw Error('Damaged paired frame.');
    return [data.subarray(0,cells), data.subarray(cells)];
  }
  return {m, failure, read};
}

// Orthographic projection. Traverse each axis from far to near, painting
// only outward-facing exposed quads. Both views share the same camera.
function drawVolume(canvas, data, counts, yaw, pitch, cutoff, solo) {
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0,0,960,540);
  if (!data) return '';
  const [x,y,z] = counts;
  const c = Math.cos(yaw), s = Math.sin(yaw), up = Math.sin(pitch), level = Math.cos(pitch);
  const scale = Math.min(890/(Math.abs(c)*x+Math.abs(s)*z),
    478/(level*y+up*(Math.abs(s)*x+Math.abs(c)*z)));
  const axes = [[c,s*up], [0,-level], [-s,c*up]];
  const sign = [s<0?-1:1,1,c<0?-1:1];
  const stride = [1,x,x*y];
  function point(p) {
    let u=480, v=270;
    for (let i=0;i<3;i++) {
      const d=(p[i]-counts[i]/2)*scale;
      u+=d*axes[i][0]; v+=d*axes[i][1];
    }
    return [u,v];
  }
  ctx.lineWidth=1;
  ctx.strokeStyle='#526779';
  for (let n=0;n<8;n++) {
    const p=counts.map((a,i) => (n & (1<<i)) ? a : 0);
    for (let i=0;i<3;i++) if (!p[i]) {
      const q=p.slice(); q[i]=counts[i];
      ctx.beginPath(); ctx.moveTo(...point(p)); ctx.lineTo(...point(q)); ctx.stroke();
    }
  }
  const solid=['#b97731','#ffcf7c','#ec9d47'], phase=['#197baf','#82e4fd','#32afdc'];
  const occupied = v => v===255 || (!solo && v>=cutoff);
  let count=0, solids=0;
  const p=[0,0,0];
  for (let k=0;k<z;k++) for (let j=0;j<y;j++) for (let i=0;i<x;i++) {
    p[0]=sign[0]>0?i:x-1-i; p[1]=j; p[2]=sign[2]>0?k:z-1-k;
    const idx=p[0]+x*(p[1]+y*p[2]);
    if (!occupied(data[idx])) continue;
    const colors=data[idx]===255?solid:phase;
    if (colors===solid) solids++; else count++;
    for (let a=0;a<3;a++) {
      const next=p[a]+sign[a];
      if (next>=0 && next<counts[a] && occupied(data[idx+sign[a]*stride[a]])) continue;
      const q=p.slice();
      if (sign[a]>0) q[a]++;
      ctx.beginPath(); ctx.moveTo(...point(q));
      q[(a+1)%3]++; ctx.lineTo(...point(q));
      q[(a+2)%3]++; ctx.lineTo(...point(q));
      q[(a+1)%3]--; ctx.lineTo(...point(q)); ctx.closePath();
      ctx.fillStyle=ctx.strokeStyle=colors[a]; ctx.fill(); ctx.stroke();
    }
  }
  return count+' phase cells, '+solids+' solid cells';
}

function mountVolumes() {
  const el = id => document.getElementById(id);
  const views = [...document.querySelectorAll('canvas')];
  const main = document.querySelector('main');
  let volume, pair, revision=0;
  function paint() {
    views.forEach((view,i) => {
      const desc=drawVolume(view,pair?.[i],volume?.m.counts,
        el('orbit').value*Math.PI/180,el('tilt').value*Math.PI/180,+el('cut').value,el('solo').checked);
      view.previousElementSibling.textContent=(volume?.m.labels[i] || '')+(desc?' · '+desc:'');
    });
    el('cut').setAttribute('aria-valuetext',(+el('cut').value/254).toFixed(3));
  }
  async function seek() {
    const id=++revision, i=+el('time').value;
    const {m}=volume, f=m.frames[i];
    pair=null; paint();
    el('stamp').textContent=f.seconds+' s';
    el('time').setAttribute('aria-valuetext',f.seconds+' seconds');
    el('error').textContent=m.metric+' = '+f.error.toPrecision(4)+' · tolerance '+m.threshold+
      (f.error>m.threshold?' · exceeded':' · within tolerance');
    el('status').textContent='Reading pair…';
    try {
      const data=await volume.read(i);
      if (revision!==id) return;
      pair=data; paint(); el('status').textContent='Selected pair matches the file index.';
    } catch(e) {
      if (revision===id) el('status').textContent=f.seconds+' s · '+e.message;
    }
  }
  el('file').onchange=async event => {
    const id=++revision;
    volume=pair=null; main.hidden=true; paint();
    el('status').textContent='Select a paired volume.';
    const file=event.target.files[0];
    if (!file) return;
    try {
      const opened=await openVolume(file);
      if (revision!==id) return;
      volume=opened;
      const {m,failure}=volume;
      el('name').textContent=m.case;
      el('scale').textContent=m.counts.join(' × ')+' cells · '+m.spacing+' m per edge · '+
        m.counts.map(n=>Number((n*m.spacing).toPrecision(6))).join(' × ')+' m';
      el('source').textContent='Reference SHA-256 '+m.source+' · Checkpoint SHA-256 '+m.checkpoint;
      el('time').max=m.frames.length-1; el('time').value=0;
      el('jump').disabled=failure<0;
      el('jump').textContent=failure<0?'No crossing':'First failure · '+m.frames[failure].seconds+' s';
      main.hidden=false;
      seek();
    } catch(e) {
      if (revision===id) el('status').textContent='Cannot open volume. '+e.message;
    }
  };
  el('time').oninput=seek;
  el('jump').onclick=()=>{el('time').value=volume.failure; seek();};
  for (const id of ['orbit','tilt','cut','solo']) el(id).oninput=paint;
}
if (typeof document!=='undefined') mountVolumes();
if (typeof module!=='undefined') module.exports={openVolume};
