import {
  Color3,
  Mesh,
  MeshBuilder,
  Scene,
  StandardMaterial,
} from "@babylonjs/core";
import { blenderToBabylon } from "../world/coords";

export interface CheckinLandmark {
  id: string;
  label: string;
  desc: string;
  pos: [number, number, number];
  radius: number;
}

export const CHECKIN_LANDMARKS: CheckinLandmark[] = [
  {
    id: "main_gate",
    label: "主校门",
    desc: "四片白鳍门楼与开放式值班室",
    pos: [2.0, -82.0, 0.0],
    radius: 8.5,
  },
  {
    id: "motto_pond",
    label: "校训石·镜面水池",
    desc: "“学会生存 学会关心”华文行楷石刻与喷泉",
    pos: [1.5, -55.0, 0.0],
    radius: 8.0,
  },
  {
    id: "lushan_hall",
    label: "麓山楼",
    desc: "挑高玻璃门厅与行政办公主楼",
    pos: [22.0, -62.0, 0.0],
    radius: 9.5,
  },
  {
    id: "deer_garden",
    label: "鹿苑花园",
    desc: "八层木瓦攒尖方亭与四只梅花鹿",
    pos: [90.0, -32.0, 0.0],
    radius: 9.5,
  },
  {
    id: "auditorium_door",
    label: "麓艺楼·报告厅",
    desc: "门前按 E 键走进 1F–2F 贯通报告厅",
    pos: [78.5, 19.0, 0.02],
    radius: 8.5,
  },
  {
    id: "flag_terrace",
    label: "升旗台·足球场",
    desc: "抬高 0.9m 的田径操场与三杆仪仗旗台",
    pos: [-59.0, -52.5, 0.9],
    radius: 10.0,
  },
  {
    id: "morning_pond",
    label: "晨池",
    desc: "篮球场东侧三层跌水丹霞池与游鱼",
    pos: [5.0, 45.5, 0.0],
    radius: 9.0,
  },
  {
    id: "nw_complex_door",
    label: "麓行楼·体育馆食堂",
    desc: "门前按 E 键进入一楼食堂或二楼体育馆",
    pos: [-44.0, 64.0, 2.725],
    radius: 10.5,
  },
  {
    id: "confucius_plaza",
    label: "孔子像广场",
    desc: "操场与麓问/麓思楼间草坪的孔子铜像与石书卷",
    pos: [6.8, 6.5, 0.0],
    radius: 8.5,
  },
  {
    id: "back_gate_boulder",
    label: "后门风雨连廊",
    desc: "红砖门卫室、人脸闸机与校名巨石",
    pos: [-1.0, 82.0, 0.0],
    radius: 10.0,
  },
];

const STORAGE_KEY = "lsmxh_campus_checkins_v1";

function loadVisited(): Set<string> {
  const out = new Set<string>();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return out;
    const arr = JSON.parse(raw);
    if (Array.isArray(arr)) {
      const valid = new Set(CHECKIN_LANDMARKS.map((l) => l.id));
      for (const item of arr) {
        if (typeof item === "string" && valid.has(item)) out.add(item);
      }
    }
  } catch {
    // Ignore storage restriction on file:// or private mode.
  }
  return out;
}

function saveVisited(visited: Set<string>): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(visited)));
  } catch {
    // Ignore storage restriction.
  }
}

export class CheckinSystem {
  private readonly visited: Set<string>;
  private readonly markers = new Map<string, { mesh: Mesh; baseY: number; phase: number }>();
  private readonly matUnvisited: StandardMaterial;
  private inInterior = false;
  private elapsed = 0;
  private readonly onVisit?: (landmark: CheckinLandmark, count: number, total: number) => void;

  constructor(
    scene: Scene,
    onVisit?: (landmark: CheckinLandmark, count: number, total: number) => void,
  ) {
    this.visited = loadVisited();
    this.onVisit = onVisit;

    this.matUnvisited = new StandardMaterial("MAT_CHECKIN_DIAMOND", scene);
    this.matUnvisited.disableLighting = true;
    this.matUnvisited.emissiveColor = new Color3(0.98, 0.78, 0.28);
    this.matUnvisited.alpha = 0.86;

    CHECKIN_LANDMARKS.forEach((lm, idx) => {
      const diamond = MeshBuilder.CreatePolyhedron(
        `CHECKIN_PIN_${lm.id}`,
        { type: 1, size: 0.36 },
        scene,
      );
      diamond.scaling.set(0.82, 1.38, 0.82);
      const pos = blenderToBabylon([lm.pos[0], lm.pos[1], lm.pos[2] + 3.25]);
      diamond.position.copyFrom(pos);
      diamond.material = this.matUnvisited;
      diamond.isPickable = false;
      diamond.checkCollisions = false;
      diamond.setEnabled(!this.visited.has(lm.id));
      this.markers.set(lm.id, { mesh: diamond, baseY: pos.y, phase: idx * 0.85 });
    });
  }

  setInInterior(inInterior: boolean): void {
    this.inInterior = inInterior;
    for (const lm of CHECKIN_LANDMARKS) {
      const entry = this.markers.get(lm.id);
      if (entry) {
        entry.mesh.setEnabled(!inInterior && !this.visited.has(lm.id));
      }
    }
  }

  update(dt: number, playerBlenderPos: [number, number, number], active: boolean): void {
    if (this.inInterior) return;
    this.elapsed += Math.min(Math.max(dt, 0), 0.1);
    const pulse = 0.5 + 0.5 * Math.sin(this.elapsed * 2.8);
    this.matUnvisited.alpha = 0.65 + pulse * 0.28;

    for (const lm of CHECKIN_LANDMARKS) {
      const entry = this.markers.get(lm.id);
      if (entry && entry.mesh.isEnabled()) {
        entry.mesh.position.y = entry.baseY + Math.sin(this.elapsed * 2.2 + entry.phase) * 0.26;
        entry.mesh.rotation.y += dt * 1.1;
      }
      if (!active || this.visited.has(lm.id)) continue;
      const dx = playerBlenderPos[0] - lm.pos[0];
      const dy = playerBlenderPos[1] - lm.pos[1];
      if (dx * dx + dy * dy <= lm.radius * lm.radius) {
        this.visited.add(lm.id);
        saveVisited(this.visited);
        if (entry) entry.mesh.setEnabled(false);
        this.onVisit?.(lm, this.visited.size, CHECKIN_LANDMARKS.length);
      }
    }
  }

  hasVisited(id: string): boolean {
    return this.visited.has(id);
  }

  getVisitedIds(): string[] {
    return Array.from(this.visited);
  }

  getProgress(): { count: number; total: number; visited: string[] } {
    return {
      count: this.visited.size,
      total: CHECKIN_LANDMARKS.length,
      visited: this.getVisitedIds(),
    };
  }

  reset(): void {
    this.visited.clear();
    saveVisited(this.visited);
    for (const lm of CHECKIN_LANDMARKS) {
      const entry = this.markers.get(lm.id);
      if (entry) entry.mesh.setEnabled(!this.inInterior);
    }
  }
}
