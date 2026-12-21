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
