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

// Split the seam cell when a periodic grid translates by a fractional
// number of cells. Keep the native samples intact in both visible pieces.
function worldColumns(nx, offset) {
  const shift = ((offset % nx) + nx) % nx;
  const first = Math.ceil(shift);
  const gap = first - shift;
  const count = nx + (gap > 0 ? 1 : 0);
  return {
    count,
    source: i => (i + nx - first) % nx,
    edge: i => Math.min(nx, Math.max(0, i - gap))
  };
}

// Orthographic projection. Traverse each axis from far to near, painting
// only outward-facing exposed quads. Both views share the same camera.
function drawVolume(canvas, data, counts, yaw, pitch, cutoff, solo, layers=counts?.[1], depth=counts?.[2], offset=0) {
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0,0,960,540);
  if (!data) return '';
  const [x,y,z] = counts;
  const c = Math.cos(yaw), s = Math.sin(yaw), up = Math.sin(pitch), level = Math.cos(pitch);
  const scale = Math.min(890/(Math.abs(c)*x+Math.abs(s)*z),
    478/(level*y+up*(Math.abs(s)*x+Math.abs(c)*z)));
  const axes = [[c,s*up], [0,-level], [-s,c*up]];
  const sign = [s<0?-1:1,1,c<0?-1:1];
  const columns = worldColumns(x, offset);
  const limits = [columns.count,layers,depth];
  function point(p, grid=false) {
    let u=480, v=270;
    for (let i=0;i<3;i++) {
      const d=((grid && i===0 ? columns.edge(p[i]) : p[i])-counts[i]/2)*scale;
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
  for (let k=0;k<depth;k++) for (let j=0;j<layers;j++) for (let i=0;i<columns.count;i++) {
    p[0]=sign[0]>0?i:columns.count-1-i; p[1]=j; p[2]=sign[2]>0?k:depth-1-k;
    const idx=columns.source(p[0])+x*(p[1]+y*p[2]);
    if (!occupied(data[idx])) continue;
    const colors=data[idx]===255?solid:phase;
    if (p[0]<x) {
      if (colors===solid) solids++; else count++;
    }
    for (let a=0;a<3;a++) {
      const next=p[a]+sign[a];
      if (next>=0 && next<limits[a]) {
        const neighbor = a===0 ? columns.source(next)+x*(p[1]+y*p[2]) : idx+sign[a]*(a===1?x:x*y);
        if (occupied(data[neighbor])) continue;
      }
      const q=p.slice();
      if (sign[a]>0) q[a]++;
      ctx.beginPath(); ctx.moveTo(...point(q,true));
      q[(a+1)%3]++; ctx.lineTo(...point(q,true));
      q[(a+2)%3]++; ctx.lineTo(...point(q,true));
      q[(a+1)%3]--; ctx.lineTo(...point(q,true)); ctx.closePath();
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
// Dataset files use the same renderer as paired replay. Only the selected field
// crosses the file route. Unrelated fields in each frame stay on disk.
function openGrid(spec, size, fetchRange) {
  const {counts, spacing, frames, frame_bytes: stride, step_seconds: dt} = spec;
  if (spec.format !== 'masked-f32le-v1' || !Array.isArray(counts) || counts.length !== 3 ||
      !counts.every(n => Number.isInteger(n) && n > 0 && n <= 4096) ||
      !Number.isFinite(spacing) || spacing <= 0 || !counts.every(n => Number.isFinite(n * spacing)) ||
      !Number.isInteger(frames) || frames < 1 || frames > 10000 ||
      !Number.isFinite(dt * frames) || dt <= 0) throw Error('Invalid voxel grid or time axis.');
  const header = spec.periodic_x_translation ? 16 : 8;
  const cells = counts.reduce((a,b) => a*b), length = header + cells*4;
  if (cells > 4000000 || !Number.isInteger(stride) || stride < length ||
      !Number.isSafeInteger(size) || size !== cells + frames*stride) {
    throw Error('Missing frames or file size does not match this grid.');
  }
  async function bytes(start, n, signal) {
    const data = await fetchRange(start, start+n-1, signal);
    if (data.byteLength !== n) throw Error('Incomplete voxel data.');
    return data;
  }
  let mask;
  return async (index, signal) => {
    if (!Number.isInteger(index) || index < 0 || index >= frames) throw Error('Missing voxel frame.');
    if (!mask) {
      const raw = new Uint8Array(await bytes(0, cells, signal));
      if (raw.some(v => v > 1)) throw Error('Invalid solid mask.');
      mask = raw;
    }
    const data = new DataView(await bytes(cells+index*stride, length, signal));
    const seconds = data.getFloat64(0, true);
    if (!Number.isFinite(seconds) || Math.abs(seconds-index*dt) > dt*1e-6) throw Error('Unexpected frame time.');
    const dx = spec.periodic_x_translation ? data.getFloat64(8,true) : 0;
    if (!Number.isFinite(dx / spacing)) throw Error('Invalid grid displacement.');
    const field = new Uint8Array(cells);
    // Bin down so a value just below the cutoff cannot become visible by rounding.
    const below = new Float64Array(255);
    let sum = 0;
    for (let i=0; i<cells; i++) {
      const value = data.getFloat32(header+4*i, true);
      if (!(value>=0 && value<=1)) throw Error('Invalid fraction in voxel field.');
      field[i] = mask[i] ? 255 : Math.floor(value*254);
      if (!mask[i]) {
        sum += value;
        below[field[i]] += value;
      }
    }
    for (let i=1; i<below.length; i++) below[i]+=below[i-1];
    return {field, seconds, dx, volume: sum*spacing**3,
      hiddenShare: cut => sum ? below[cut-1]/sum : 0};
  };
}

async function gridBytes(url, size, first, last, signal) {
  const response = await fetch(url, {headers:{Range:'bytes='+first+'-'+last}, signal, cache:'no-store'});
  if (response.status !== 206 || response.headers.get('Content-Range') !== 'bytes '+first+'-'+last+'/'+size) {
    await response.body?.cancel();
    throw Error('Cannot read this frame. Check the product and your session.');
  }
  return response.arrayBuffer();
}

// Orthogonal XY plane at the selected depth. Mixed cells retain their shade
// even when neither the surface nor a change in total volume reveals them.
function drawFractionSlice(canvas, sample, [nx,ny], depth, spacing) {
  const ctx=canvas.getContext('2d');
  ctx.clearRect(0,0,canvas.width,canvas.height);
  if (!sample) return;
  const columns=worldColumns(nx,sample.dx/spacing);
  const scale=Math.min(canvas.width/nx,canvas.height/ny);
  const x0=(canvas.width-scale*nx)/2, y0=(canvas.height-scale*ny)/2;
  const shades=Array.from({length:255}, (_,i) => {
    const t=i/254;
    return 'rgb('+Math.round(16+34*t)+','+Math.round(32+143*t)+','+Math.round(47+173*t)+')';
  });
  shades.push('#ec9d47');
  for (let j=0;j<ny;j++) {
    const row=nx*(j+ny*(depth-1));
    const top=Math.round(y0+scale*(ny-j-1)), bottom=Math.round(y0+scale*(ny-j));
    if (bottom===top) continue;
    for (let i=0;i<columns.count;i++) {
      const left=Math.round(x0+scale*columns.edge(i)), right=Math.round(x0+scale*columns.edge(i+1));
      ctx.fillStyle=shades[sample.field[row+columns.source(i)]];
      ctx.fillRect(left,top,right-left,bottom-top);
    }
  }
}

function datasetVolume(el, record, url, state) {
  const h = window.LabCharts.h;
  const m = record.volume, [phase, other, solid] = m.labels;
  const read = openGrid(m, record.bytes, (a,b,signal) => gridBytes(url, record.bytes, a,b,signal));
  const number = n => Number(n.toPrecision(6));
  const clock = i => number(i*m.step_seconds)+' s';
  const wrap = h('div','grid-volume');
  const info = h('div','small', m.counts.join(' × ')+' cells · '+number(m.spacing*1000)+' mm per edge · '+
    m.counts.map(n=>number(n*m.spacing)).join(' × ')+' m');
  const canvas = h('canvas');
  canvas.width=960; canvas.height=540;
  const legend = h('div','grid-key');
  const phaseKey=h('span','phase'), otherKey=h('span','other');
  const slice=h('input');
  slice.type='checkbox'; slice.checked=!!state.slice;
  const toggle=h('label',null,'Fraction slice');
  toggle.prepend(slice);
  legend.append(toggle,phaseKey,otherKey,h('span','solid',solid));
  const detail=h('div','small');
  detail.setAttribute('aria-live','off');
  const status = h('div','small');
  status.setAttribute('role','status');
  const timeline = h('div','grid-clock'), play = h('button','btn sm','Play'), stamp = h('output');
  play.type='button';
  function slider(label, min, max, value) {
    const input = h('input');
    input.type='range'; input.min=min; input.max=max; input.value=value;
    input.setAttribute('aria-label',label);
    return input;
  }
  const time = slider('Physical time',0,m.frames-1,state.index);
  timeline.append(play, time, stamp);
  const controls = h('div','grid-controls');
  const orbit = slider('Orbit',-180,180,state.orbit), tilt = slider('Tilt',1,89,state.tilt);
  const cut = slider(phase+' cutoff',1,254,state.cut), limit = slider('Layers from bottom',1,m.counts[1],state.layers);
  const section = slider('Depth from back',1,m.counts[2],state.depth ?? m.section_z ?? m.counts[2]);
  const depth = h('output');
  const solo = h('input'); solo.type='checkbox'; solo.checked=state.solo;
  const cutoff = h('output'), layers = h('output');
  for (const [text,input,out] of [['Orbit',orbit],['Tilt',tilt],['Cutoff',cut,cutoff],['Layers',limit,layers],['Depth',section,depth],['Solids only',solo]]) {
    const label = h('label',null,text);
    label.appendChild(input);
    if (out) label.appendChild(out);
    controls.appendChild(label);
  }
  wrap.append(info, canvas, timeline, legend, controls, detail, status);
  el.appendChild(wrap);
  let sample, pending, timer, playing=false, drag;
  function paint() {
    Object.assign(state,{orbit:+orbit.value,tilt:+tilt.value,cut:+cut.value,layers:+limit.value,depth:+section.value,solo:solo.checked});
    state.slice=slice.checked;
    cutoff.textContent=(state.cut/254).toFixed(3).replace(/0$/, '');
    depth.textContent=state.depth+'/'+m.counts[2]+(state.depth<m.counts[2]?' · cutaway':'');
    layers.textContent=state.layers+'/'+m.counts[1];
    detail.textContent='';
    if (state.slice) {
      depth.textContent=state.depth+'/'+m.counts[2];
      drawFractionSlice(canvas,sample,m.counts,state.depth,m.spacing);
      if (sample) detail.textContent='XY plane at Z layer '+state.depth+' · Colour shows '+phase+' fraction from 0 to 1 · No cutoff';
      return;
    }
    if (sample && sample.volume>0 && !state.solo) {
      const share=sample.hiddenShare(state.cut);
      detail.textContent=phase+' below cutoff · '+number(100*share)+'% of the full-grid total';
    }
    drawVolume(canvas, sample?.field, m.counts, state.orbit*Math.PI/180, state.tilt*Math.PI/180,
      state.cut, state.solo, state.layers, state.depth, (sample?.dx ?? 0)/m.spacing);
  }
  function stop() {
    clearTimeout(timer);
    playing=false;
    play.textContent='Play';
  }
  async function seek() {
    pending?.abort();
    const task = pending = new AbortController(), i = state.index = +time.value;
    // While playing, leave the physical clock on the last displayed frame until the next one arrives.
    function showTime() {
      stamp.textContent=clock(i)+' / '+clock(m.frames-1);
      time.setAttribute('aria-valuetext',clock(i));
    }
    if (!playing) { sample=null; paint(); showTime(); status.textContent='Reading frame…'; }
    try {
      const next=await read(i,task.signal);
      if (pending!==task) return;
      sample=next;
      showTime(); paint();
      status.textContent='Frame '+(i+1)+' of '+m.frames+' · '+phase+' volume '+number(sample.volume)+' m³ (full grid)'+
        (m.periodic_x_translation ? ' · Grid X shift '+number(sample.dx)+' m' : '');
      if (i===m.frames-1) stop();
      if (playing) timer=setTimeout(() => {
        if (!wrap.isConnected || document.hidden) { stop(); return; }
        time.value=i+1;
        seek();
      }, Math.max(30,m.step_seconds*1000));
    } catch (error) {
      if (pending!==task) return;
      stop(); sample=null; showTime(); paint();
      status.textContent=clock(i)+' · '+error.message;
    }
  }
  time.oninput=()=>{ stop(); seek(); };
  play.disabled=m.frames===1;
  play.onclick=()=>{
    if (playing) { stop(); return; }
    playing=true;
    play.textContent='Pause';
    time.value=(+time.value+1)%m.frames;
    seek();
  };
  for (const control of [orbit,tilt,cut,limit,section,solo]) control.oninput=paint;
  function mode() {
    for (const control of [orbit,tilt,cut,limit,solo]) control.disabled=slice.checked;
    phaseKey.textContent=slice.checked ? '100% '+phase : phase+' · Drag to rotate';
    otherKey.textContent=slice.checked ? '100% '+other : other+' / below cutoff';
    canvas.setAttribute('aria-label',slice.checked ? phase+' fraction slice. Use Depth to select Z layer.' :
      '3D voxel view. Drag to rotate or use the camera controls.');
    canvas.style.cursor=slice.checked ? 'default' : '';
    paint();
  }
  slice.onchange=mode;
  mode();
  canvas.onpointerdown=e=>{
    if (slice.checked) return;
    canvas.setPointerCapture(e.pointerId);
    drag=[e.clientX,e.clientY,+orbit.value,+tilt.value];
  };
  canvas.onlostpointercapture=()=>{ drag=null; };
  canvas.onpointermove=e=>{
    if (!drag) return;
    orbit.value=((drag[2]+(e.clientX-drag[0])*0.6+540)%360+360)%360-180;
    tilt.value=drag[3]+(e.clientY-drag[1])*0.4;
    paint();
  };
  seek();
}

if (typeof document!=='undefined' && document.getElementById('jump')) mountVolumes();
if (typeof module!=='undefined') module.exports={openVolume,openGrid,gridBytes,worldColumns};
