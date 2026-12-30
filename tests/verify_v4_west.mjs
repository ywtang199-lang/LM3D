// Local readback verification for V4 west sample (.cache/campus/v4-west/west.glb + west.json).
// Run: node tests/verify_v4_west.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { NullEngine, Scene, SceneLoader } from '@babylonjs/core';
import '@babylonjs/loaders/glTF/index.js';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const DIR = join(ROOT, '.cache/campus/v4-west');
const GLB_PATH = join(DIR, 'west.glb');
const JSON_PATH = join(DIR, 'west.json');
const EPS = 0.005;

/** Blender Z-up (x, y, z) -> Babylon Y-up (-x, z, -y) per AGENTS.md. */
function b2bab([x, y, z]) {
  return [-x, z, -y];
}

function getWorldAabb(mesh) {
  mesh.computeWorldMatrix(true);
  mesh.refreshBoundingInfo(true);
  const { minimumWorld: min, maximumWorld: max } = mesh.getBoundingInfo().boundingBox;
  return {
    min: [min.x, min.y, min.z],
    max: [max.x, max.y, max.z],
  };
}

function boxOverlapsInterior(a, b, eps = EPS) {
  return (
    a.min[0] + eps < b.max[0] && a.max[0] - eps > b.min[0] &&
    a.min[1] + eps < b.max[1] && a.max[1] - eps > b.min[1] &&
    a.min[2] + eps < b.max[2] && a.max[2] - eps > b.min[2]
  );
}

const data = JSON.parse(readFileSync(JSON_PATH, 'utf8'));
const { plan } = data;
const surfaceEntries = Object.entries(plan.surfaces);
const doorEntries = Object.entries(plan.openings).filter(([k]) => k.toLowerCase().includes('door'));

const engine = new NullEngine();
const scene = new Scene(engine);
try {
  const url = 'data:base64,' + readFileSync(GLB_PATH).toString('base64');
  const { meshes } = await SceneLoader.ImportMeshAsync(null, '', url, scene, null, '.glb');
  const geomMeshes = meshes.filter((m) => m.getTotalVertices() > 0);
  const groundMeshes = geomMeshes.filter((m) => m.name.startsWith('GROUND_'));
  const collideMeshes = geomMeshes.filter((m) => m.name.startsWith('COLLIDE_'));

  // 1. Verify GROUND count matches plan.surfaces
  assert.equal(
    groundMeshes.length,
    surfaceEntries.length,
    `GROUND count mismatch: got ${groundMeshes.length}, expected ${surfaceEntries.length}`,
  );

  // 2. Verify coordinate system (-x, z, -y) & world bounds for every surface
  assert.equal(doorEntries.length, 2);
  const byName = new Map(geomMeshes.map(m => [m.name, m]));
  function verifyBounds(name, min, max) {
    const mesh = byName.get(name);
    assert.ok(mesh, `Missing ${name}`);
    const actual = getWorldAabb(mesh);
    const expected = [...min, ...max];
    assert.ok([...actual.min, ...actual.max].every((v, i) => Math.abs(v - expected[i]) <= EPS),
              `World bounds mismatch for ${name}`);
  }
  for (const [key, [x0, y0, x1, y1, z]] of surfaceEntries) {
    const tag = key.startsWith('entry.') ? 'STEPS' : key.startsWith('well.') ? 'STAIR_W'
              : key.endsWith('.landing') ? 'LANDING' : 'DECK';
    verifyBounds(`GROUND_${plan.building}_${tag}_${key}`, b2bab([x1,y1,z]), b2bab([x0,y0,z]));
  }
  for (const [key, [[x0,y0,z0], [x1,y1,z1]]] of Object.entries(plan.solids)) {
    const prefix = key.includes('.slab.') ? 'DECOR' : 'COLLIDE';
    verifyBounds(`${prefix}_${plan.building}_${key}`, b2bab([x1,y1,z0]), b2bab([x0,y0,z1]));
  }

  // 3. Verify no COLLIDE_* blocks any doorway opening interior
  const collideAabbs = collideMeshes.map((m) => ({ name: m.name, aabb: getWorldAabb(m) }));
  const blockers = [];
  for (const [key, opening] of doorEntries) {
    const [b0, b1] = opening.bounds;
    const p0 = b2bab(b0);
    const p1 = b2bab(b1);
    const doorBox = {
      min: [Math.min(p0[0], p1[0]), Math.min(p0[1], p1[1]), Math.min(p0[2], p1[2])],
      max: [Math.max(p0[0], p1[0]), Math.max(p0[1], p1[1]), Math.max(p0[2], p1[2])],
    };
    for (const c of collideAabbs) {
      if (boxOverlapsInterior(doorBox, c.aabb)) {
        blockers.push(`${key} blocked by ${c.name}`);
      }
    }
  }
  assert.equal(blockers.length, 0, `Doorways blocked: ${blockers.join('; ')}`);

  console.log(
    `PASS: west.glb readback verified | meshes=${geomMeshes.length} GROUND=${groundMeshes.length}/${surfaceEntries.length} COLLIDE=${collideMeshes.length} doors=${doorEntries.length} clear`,
  );
} finally {
  scene.dispose();
  engine.dispose();
}
