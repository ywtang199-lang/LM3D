import assert from "node:assert/strict";
import { Matrix, Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector.js";

// The exterior tree masters are Y-up glTF meshes. Project the actual crown
// along campus north, including the rotation and scale of each instance.
export function westTreeClearance(root, plans, adjust = false) {
  const changes = [];
  for (const node of root.listNodes()) {
    if (!node.getMesh() || !/^INST_.*tree_/i.test(node.getName())) continue;
    const group = node.getExtension("EXT_mesh_gpu_instancing");
    const translations = group?.getAttribute("TRANSLATION");
    for (let i = 0; i < (translations?.getCount() ?? 1); i++) {
      const t = translations?.getElement(i, []) ?? node.getTranslation().slice();
      const nearby = plans.filter(p => {
        const [l,,r] = p.surfaces["F1.room"];
        return t[0] > l-5 && t[0] < r+5 && Math.abs(-t[2]-p.south)<21;
      });
      if (!nearby.length) continue;
      const parent = group ? node : node.getParentNode();
      if (parent) assert.deepEqual(parent.getWorldMatrix(), Array.from(Matrix.Identity().m));
      const rot = group?.getAttribute("ROTATION")?.getElement(i, []) ?? node.getRotation();
      const scale = group?.getAttribute("SCALE")?.getElement(i, []) ?? node.getScale();
      const m = Matrix.Compose(Vector3.FromArray(scale),Quaternion.FromArray(rot),Vector3.FromArray(t)).m;
      let south=Infinity, north=-Infinity;
      for (const prim of node.getMesh().listPrimitives()) {
        const a = prim.getAttribute("POSITION");
        for (let k=0;k<a.getCount();k++) {
          const [x,y,z]=a.getElement(k,[]);
          const v=-(x*m[2]+y*m[6]+z*m[10]+m[14]);
          south=Math.min(south,v);
          north=Math.max(north,v);
        }
      }
      for (const plan of nearby) {
        const back = plan.openings["F1.rearWindow"].bounds[1][1];
        const gap = -t[2] >= back ? south-back : plan.south-north;
        if (gap >= .20) continue;
        assert(adjust, node.getName()+" crown overlaps "+plan.building+" by "+(-gap));
        assert(-t[2]>=back || -t[2]<=plan.south, "Tree base inside wing");
        const shift = (.30-gap)*(-t[2]>=back ? 1 : -1);
        assert(Math.abs(shift)<3,"Check tree location before relocating");
        changes.push({name:node.getName(),i,building:plan.building,shift});
        t[2]-=shift;
        south+=shift;
        north+=shift;
        if (translations) translations.setElement(i,t);
        else node.setTranslation(t);
      }
    }
  }
  return changes;
}
