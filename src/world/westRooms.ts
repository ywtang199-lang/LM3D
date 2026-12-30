import { Color3, LoadAssetContainerAsync, MeshBuilder, StandardMaterial,
  type AbstractMesh, type AssetContainer, type Mesh, type Scene } from "@babylonjs/core";
import { blenderToBabylon, type Vec3Tuple } from "./coords";
import { applyV2MaterialRules, buildBakedCollider } from "./loadCampus";
import { resolvePublicAssetUrl } from "./modelUrls";

interface Room {
  building?: string;
  level: "F1" | "F2";
  bounds: [number, number, number, number, number];
  height: number;
  door: [Vec3Tuple, Vec3Tuple];
}

interface Resident {
  container: AssetContainer;
  blocker: Mesh;
}

// Only the isolated V4.3 build supplies this manifest. Floors, landings, window
// seals and thresholds stay in the exterior even during a network failure.
export function installWestRooms(scene: Scene, rooms: Room[], sync: (probes: AbstractMesh[]) => void) {
  const wood = new StandardMaterial("west-closed-door", scene);
  wood.diffuseColor = Color3.FromHexString("#864831");
  wood.specularColor.setAll(.08);
  const slots = rooms.map(room => {
    const [[x,y,z],[u,v,w]] = room.door;
    const gate = MeshBuilder.CreateBox("COLLIDE_WEST_DOOR_"+(room.building ?? "")+room.level,
      {width:u-x, height:w-z, depth:.055}, scene);
    gate.position.copyFrom(blenderToBabylon([(x+u)/2,(y+v)/2,(z+w)/2]));
    gate.bakeCurrentTransformIntoVertices();
    gate.material = wood;
    gate.isPickable = false;
    gate.checkCollisions = true;
    gate.collisionGroup = 1;
    gate.collisionMask = 0;
    // The streamed room ceiling is decorative in the exterior. Its underside
    // must stay solid even while furniture is unloaded or still being parsed.
    const [l,s,r,n,floor] = room.bounds;
    const slab = MeshBuilder.CreateBox("COLLIDE_WEST_CEILING_"+(room.building ?? "")+room.level,
      {width:r-l, height:.20, depth:n-s}, scene);
    slab.position.copyFrom(blenderToBabylon([(l+r)/2,(s+n)/2,floor+room.height-.10]));
    slab.bakeCurrentTransformIntoVertices();
    slab.isVisible = slab.isPickable = false;
    slab.checkCollisions = true;
    slab.collisionGroup = 1;
    slab.collisionMask = 0;
    return {room, gate, slab, current:null as Resident|null, request:null as AbortController|null,
      error:"", attempts:0, failures:0, retryAt:0, near:false};
  });
  type Slot = typeof slots[number];
  function refresh() {
    sync(slots.flatMap(slot => [slot.slab, slot.current?.blocker ?? slot.gate]));
  }
  refresh();

  function clear(slot: Slot) {
    slot.request?.abort();
    slot.request = null;
    slot.error = "";
    slot.failures = 0;
    slot.retryAt = 0;
    if (!slot.current) return;
    const {container,blocker} = slot.current;
    slot.current = null;
    slot.gate.setEnabled(true);
    refresh();
    blocker.dispose();
    container.removeAllFromScene();
    container.dispose();
  }

  async function open(slot: Slot) {
    const request = new AbortController();
    const timeout = window.setTimeout(() => request.abort(), 15000);
    slot.request = request;
    slot.attempts++;
    slot.error = "";
    const {level,bounds:[x,y,u,v,z]} = slot.room;
    let container: AssetContainer | undefined;
    let blocker: Mesh | null = null;
    try {
      const prefix = slot.room.building ? slot.room.building+"-" : "";
      const response = await fetch(resolvePublicAssetUrl("models/west-"+prefix+level+".glb"), {signal:request.signal});
      if (!response.ok) throw Error("HTTP "+response.status);
      const bytes = new Uint8Array(await response.arrayBuffer());
      if (slot.request !== request) return;
      request.signal.throwIfAborted();
      container = await LoadAssetContainerAsync(bytes, scene, {pluginExtension:".glb"});
      if (slot.request !== request) return;
      request.signal.throwIfAborted();
      applyV2MaterialRules(container.materials);
      let visible = 0;
      for (const mesh of container.meshes) {
        if (!mesh.getTotalVertices()) continue;
        mesh.isPickable = false;
        mesh.computeWorldMatrix(true);
        const {minimumWorld:a, maximumWorld:b} = mesh.getBoundingInfo().boundingBox;
        if (!(a.x >= -u-.02 && b.x <= -x+.02 && a.z >= -v-.02 && b.z <= -y+.02 &&
              a.y >= z-.02 && b.y <= z+slot.room.height)) throw Error("Invalid room bounds: "+mesh.name);
        if (mesh.name.startsWith("COLLIDE_PROXY_V43_"+level)) {
          if (blocker) throw Error("Duplicate classroom collision proxy");
          mesh.isVisible = false;
          mesh.checkCollisions = true;
          mesh.collisionGroup = 2;
          mesh.collisionMask = 0;
          blocker = buildBakedCollider(mesh,scene);
          blocker?.setEnabled(false);
        } else if (mesh.name.startsWith("DECOR_V43_"+level)) visible++;
        else throw Error("Unexpected classroom mesh: "+mesh.name);
      }
      if (!visible || !blocker) throw Error("Missing classroom geometry");
      // No await between activation, opening the door and replacing the probe list.
      container.addAllToScene();
      blocker.setEnabled(true);
      slot.current = {container,blocker};
      slot.gate.setEnabled(false);
      refresh();
      container = undefined;
      blocker = null;
    } catch (err) {
      if (slot.request === request) {
        slot.current = null;
        slot.gate.setEnabled(true);
        slot.error = String(err);
        slot.failures++;
        slot.retryAt = performance.now()+1500;
        refresh();
      }
    } finally {
      window.clearTimeout(timeout);
      blocker?.dispose();
      container?.removeAllFromScene();
      container?.dispose();
      if (slot.request === request) slot.request = null;
    }
  }

  function update(pos: readonly number[], outside: boolean, rescue: (p: Vec3Tuple) => void) {
    let prompt = "";
    for (const slot of slots) {
      const [[x,y,z],[u]] = slot.room.door;
      const distance = Math.hypot(pos[0]-(x+u)/2, pos[1]-y);
      const [l,s,r,n] = slot.room.bounds;
      const inside = pos[0]>=l && pos[0]<=r && pos[1]>=s && pos[1]<=n;
      // A raised player or free camera can be well above the walking plane.
      const occupied = inside && pos[2]>=z-.08 && pos[2]<z+slot.room.height-.08;
      const near = outside && (occupied ||
        (Math.abs(pos[2]-z)<1.5 && distance < (slot.near ? 8 : 6)));
      if (outside && occupied && slot.error && !slot.current) rescue([(x+u)/2,y-1.4,z]);
      if (!near) {
        if (slot.near) clear(slot);
        slot.near = false;
        continue;
      }
      slot.near = true;
      if (!slot.current && !slot.request && (!slot.error ||
          (distance<2 && slot.failures<3 && performance.now()>=slot.retryAt))) {
        void open(slot);
      }
      if (!slot.current && distance<2)
        prompt = slot.failures>=3 ? "教室暂时无法打开，请远离后再靠近" :
          slot.error ? "教室加载失败，正在重试。也可以退回走廊" : "正在准备教室…";
    }
    return prompt;
  }
  function state() {
    return slots.map(s => ({building:s.room.building, level:s.room.level, pending:!!s.request, active:!!s.current,
      closed:s.gate.isEnabled(), attempts:s.attempts, error:s.error}));
  }
  return {update,state};
}
