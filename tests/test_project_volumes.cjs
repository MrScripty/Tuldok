const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {openVolume} = require('../static/project-workspace/volumes.js');

function recording(change = () => {}, count=3) {
  const data = Buffer.from([10,255,234,255]);
  const sha256 = createHash('sha256').update(data).digest('hex');
  const meta = {format:'paired-volume-v1', case:'sample', labels:['A','B'],
    counts:[2,1,1], spacing:0.01, threshold:1, metric:'distance', source:sha256, checkpoint:sha256,
    frames:[0,0.06,1.5].map((seconds,error)=>({seconds,error,sha256}))};
  change(meta);
  const header = Buffer.from(JSON.stringify(meta));
  const size = Buffer.alloc(4);
  size.writeUInt32LE(header.length);
  return new Blob([size,header,...Array(count).fill(data)]);
}

test('strict first crossing on irregular clock and exactly one paired read', async () => {
  const file = recording();
  const reads = [];
  const index = await openVolume({size:file.size, slice(a,b) {
    reads.push([a,b]);
    return file.slice(a,b);
  }});
  assert.equal(index.failure,2);
  assert.equal(index.m.frames[index.failure].seconds,1.5);
  assert.equal(reads.length,2);
  assert.equal(reads[1][1],file.size-12);
  const [left,right] = await index.read(2);
  assert.deepEqual([...left],[10,255]);
  assert.deepEqual([...right],[234,255]);
  assert.deepEqual(reads.slice(2),[[file.size-4,file.size]]);
});

test('gaps keep their time, corruption and truncation never return a nearby pair', async () => {
  const gap = await openVolume(recording(m=>{m.frames[1].sha256=null;}));
  await assert.rejects(gap.read(1),/Missing/);
  assert.equal((await gap.read(2))[0][0],10);
  const truncated = await openVolume(recording(undefined,2));
  await assert.rejects(truncated.read(2),/Missing/);
  const corrupt = await openVolume(recording(m=>{m.frames[0].sha256='0'.repeat(64);}));
  await assert.rejects(corrupt.read(0),/Damaged/);
});

test('reject ambiguous clocks and oversized geometry before rendering', async () => {
  await assert.rejects(openVolume(recording(m=>{m.frames[1].seconds=0;})),/physical time/);
  await assert.rejects(openVolume(recording(m=>{m.counts=[500,500,500];})),/size/);
  assert.equal((await openVolume(recording(m=>{m.threshold=2;}))).failure,-1);
});

const {openGrid, gridBytes} = require('../static/project-workspace/volumes.js');
function grid() {
  const spec = {format:'masked-f32le-v1', counts:[3,1,1], spacing:0.5, frames:2, frame_bytes:32, step_seconds:0.1};
  const data = Buffer.alloc(67, 0);
  data[2]=1;
  data.writeDoubleLE(0.1,35);
  data.writeFloatLE(0.5,43);
  data.writeFloatLE(1,47);
  const requests=[];
  const range = async (a,b) => {
    requests.push([a,b]);
    return Uint8Array.from(data.subarray(a,b+1)).buffer;
  };
  return {spec, data, requests, range};
}

test('volume dataset reads one mask, skips trailing fields and uses the saved physical clock', async () => {
  const {spec,data,requests,range}=grid();
  const read=openGrid(spec,data.length,range);
  const second=await read(1);
  assert.equal(second.seconds,0.1);
  assert.equal(second.volume,1.5/8);
  assert.deepEqual([...second.field],[127,254,255]);
  assert.deepEqual([...(await read(0)).field],[0,0,255]);
  assert.deepEqual(requests,[[0,2],[35,54],[3,22]]);
});

test('reject malformed or missing grid frames without displaying the wrong sample', async () => {
  const {spec,data,range}=grid();
  assert.throws(()=>openGrid(spec,66,range),/Missing frames/);
  assert.throws(()=>openGrid({...spec,frame_bytes:19},41,range),/size/);
  assert.throws(()=>openGrid({...spec,counts:[500,500,500]},67,range),/size/);
  const read=openGrid(spec,data.length,range);
  await assert.rejects(read(2),/Missing/);
  data.writeDoubleLE(0.2,35);
  await assert.rejects(read(1),/time/);
  data.writeFloatLE(NaN,11);
  await assert.rejects(read(0),/fraction/);
  data[2]=9;
  await assert.rejects(openGrid(spec,data.length,range)(0),/mask/);
  await assert.rejects(openGrid(spec,data.length,async()=>new ArrayBuffer(0))(0),/Incomplete/);
});

test('refuse whole-file responses when a frame range was requested', async () => {
  await assert.rejects(gridBytes('data:application/octet-stream;base64,YQ==',1,0,0),/Cannot read/);
});
