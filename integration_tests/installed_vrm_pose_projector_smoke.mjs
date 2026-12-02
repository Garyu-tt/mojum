import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

if (process.argv.length !== 3) throw new Error('expected exported module path');
const {createVrmPoseProjector} = await import(pathToFileURL(process.argv[2]).href);

const left = {rotation: {x: 0.1, y: 0, z: 0}};
let rightY = 0.2;
let failNext = false;
const rightRotation = {x: 0, z: 0};
Object.defineProperty(rightRotation, 'y', {
  enumerable: true,
  get() { return rightY; },
  set(value) {
    if (failNext) { failNext = false; throw new Error('synthetic renderer failure'); }
    rightY = value;
  },
});
const nodes = {leftUpperArm: left, rightUpperArm: {rotation: rightRotation}};
const vrm = {humanoid: {getNormalizedBoneNode: bone => nodes[bone]}};
const projector = createVrmPoseProjector(vrm, [
  {id: 'left', bone: 'leftUpperArm', axis: 'x'},
  {id: 'right', bone: 'rightUpperArm', axis: 'y'},
]);
const revision = 'a'.repeat(64);
const packet = (tick, time, a, b) => ({
  schema: 'mojum.vrm-measured-pose/1', revision, tick,
  simulation_time_ns: time,
  joints: [{id: 'left', angle_rad: a}, {id: 'right', angle_rad: b}],
});

assert.deepEqual(projector.apply(packet(0, 1, 0.3, 0.4)), {
  schema: 'mojum.vrm-measured-pose/1', tick: 0, applied_joints: 2,
  visual_only: true,
});
assert.equal(left.rotation.x, 0.3);
assert.equal(rightY, 0.4);
assert.throws(() => projector.apply(packet(0, 2, 0.5, 0.6)), /stale/);
assert.equal(left.rotation.x, 0.3);
assert.equal(rightY, 0.4);

projector.resetReplay();
assert.equal(left.rotation.x, 0.1);
assert.equal(rightY, 0.2);
failNext = true;
assert.throws(() => projector.apply(packet(0, 1, 0.7, 0.8)), /synthetic renderer failure/);
assert.equal(left.rotation.x, 0.1);
assert.equal(rightY, 0.2);

assert.throws(() => projector.apply({...packet(0, 1, 0.7, 0.8), joints: []}), /incomplete/);
assert.equal(left.rotation.x, 0.1);
assert.equal(rightY, 0.2);
console.log('INSTALLED_VRM_POSE_PROJECTOR_OK joints=2 visual_only=true');
