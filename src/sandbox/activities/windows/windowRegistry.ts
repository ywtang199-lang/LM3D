import { Vector3 } from "@babylonjs/core";
import { blenderToBabylon, type Vec3Tuple } from "../../../world/coords";

export type WindowRoomId =
  | "classroom"
  | "canteen"
  | "gym"
  | "art_studio"
  | "office"
  | "dorm";

export type WindowWallSide = "west" | "east" | "north";

/**
 * - `full`: frameless opening in GLB -> build full deep outer reveal frame + beveled sill + mullions + latch(es)
 * - `inner_upgrade`: existing dark outer frame & mullions in GLB -> add recessed inner trims + transom + latch + sill
 * - `gym_roller`: existing tall dark frame & upper blue roller shade -> add recessed liner + safety transom + roller weighted bar & pull cord + sill
 * - `open_backdrop`: dorm open balcony vista behind railing -> glassless parallax backdrop only (no frame/sill/shaft)
 */
export type WindowHardwareStyle =
  | "full"
  | "inner_upgrade"
  | "gym_roller"
  | "open_backdrop";

export interface WindowWallBasis {
  /** Babylon unit vector pointing right when standing indoors facing the window. */
  readonly right: Vector3;
  /** Babylon unit vector pointing up. */
  readonly up: Vector3;
  /** Babylon unit vector pointing outward from the room through the glass. */
  readonly outward: Vector3;
}

export interface WindowSpec {
  readonly id: string;
  /** Portal plane center in Blender world coordinates (already offset +8mm inward, or +40mm for dorm). */
  readonly centerBlender: Vec3Tuple;
  /** Portal glass width (along `right`) and height (along `up`) in meters. */
  readonly width: number;
  readonly height: number;
  /** Vertical bay divider count (1 = none, 2 = center stile, 3 = two stiles). */
  readonly verticalCols: 1 | 2 | 3;
  /** Horizontal transom center ratio from bottom (0..1); <= 0 omits transom. */
  readonly transomRatioY: number;
  /**
   * Optional normalized offset (0..0.5) of the two vertical mullions from pane center when `verticalCols === 3`.
   * Defaults to 1/6 (equal thirds). Used for office's wider central executive bay.
   */
  readonly mullionSplitNorm?: number;
  /** Exact height of bottom sill top face relative to pane bottom (m); overrides default when aligning below an existing GLB bar. */
  readonly sillOffsetBelowBottom?: number;
  /** Outer reveal frame depth extending inward from glass plane `d = 0` (m). */
  readonly frameDepthInward: number;
  /** Outer reveal frame depth extending outward from glass plane `d = 0` (m) to wrap GLB window slab. */
  readonly frameDepthOutward: number;
  /** Sill ledge protrusion inward past glass plane `d = 0` (m). */
  readonly sillProtrusionInward: number;
  /** Add top curtain rod + end wall brackets (classroom west wall). */
  readonly hasCurtainRod?: boolean;
  /** Wrap existing top/bottom GLB bars by 5mm vertically (art_studio east wall). */
  readonly wrapExistingTopBottomBars?: boolean;
  /** Exact Blender Z of roller shade weighted bottom bar (gym). */
  readonly rollerBarBlenderZ?: number;
  /** Exact Blender Z of horizontal safety bar (gym). */
  readonly safetyTransomBlenderZ?: number;
  /** Exact Blender Z of top curtain rod (classroom). */
  readonly curtainRodBlenderZ?: number;
  /** Exact Blender inward offset from glass plane for curtain rod center (classroom). */
  readonly curtainRodInward?: number;
  /** Whether to spawn volumetric daylight shafts inside this window. */
  readonly hasShafts: boolean;
}

export interface WindowWallGroup {
  readonly wallId: string;
  readonly side: WindowWallSide;
  readonly hardwareStyle: WindowHardwareStyle;
  /** Shared world anchor in Blender coords so all windows on this wall show one continuous outdoor vista. */
  readonly wallOriginBlender: Vec3Tuple;
  /** 0=2F courtyard, 1=1F shaded walkway, 2=2F high gym sky, 3=2F sunlit art garden, 4=dorm open balcony. */
  readonly vistaProfile: 0 | 1 | 2 | 3 | 4;
  readonly vistaSeed: number;
  /** 1.0 for glazed windows, 0.0 for dorm open balcony parallax backdrop. */
  readonly glassStrength: number;
  readonly windows: readonly WindowSpec[];
}

export interface RoomWindowConfig {
  readonly roomId: WindowRoomId;
  readonly wallGroups: readonly WindowWallGroup[];
}

export const WINDOW_ROOM_IDS: readonly WindowRoomId[] = [
  "classroom",
  "canteen",
  "gym",
  "art_studio",
  "office",
  "dorm",
];

/**
 * Exact Blender -> Babylon orthonormal window wall bases (src/world/coords.ts: (-bx, bz, -by)).
 * All three satisfy det([right, up, outward]) = +1.
 */
export function getWallBasis(side: WindowWallSide): WindowWallBasis {
  switch (side) {
    case "west":
      return {
        right: new Vector3(0, 0, -1),
        up: new Vector3(0, 1, 0),
        outward: new Vector3(1, 0, 0),
      };
    case "east":
      return {
        right: new Vector3(0, 0, 1),
        up: new Vector3(0, 1, 0),
        outward: new Vector3(-1, 0, 0),
      };
    case "north":
      return {
        right: new Vector3(-1, 0, 0),
        up: new Vector3(0, 1, 0),
        outward: new Vector3(0, 0, -1),
      };
  }
}

export function getWindowCenterBabylon(spec: WindowSpec): Vector3 {
  return blenderToBabylon(spec.centerBlender);
}

export function getWallOriginBabylon(group: WindowWallGroup): Vector3 {
  return blenderToBabylon(group.wallOriginBlender);
}

const CLASSROOM_WEST_WINDOWS: readonly WindowSpec[] = [257.4, 260.8, 263.6].map((by, idx) => ({
  id: `W${idx + 1}`,
  centerBlender: [555.788, by, 2.0],
  width: 2.16,
  height: 1.96,
  verticalCols: 2,
  // Transom at bz = 2.52 => (2.52 - 1.02) / 1.96 = 0.7653
  transomRatioY: (2.52 - 1.02) / 1.96,
  // Sill top flush cleanly below bottom outer frame (bz = 0.974, 0.046m below portal bottom 1.02)
  sillOffsetBelowBottom: 0.046,
  // Outer frame spans bx ∈ [555.715, 555.866] relative to glass 555.788
  frameDepthOutward: 0.073,
  frameDepthInward: 0.078,
  // Sill protrudes to bx = 555.925 (0.137m past glass, 0.145m past int_daylight_win)
  sillProtrusionInward: 0.137,
  hasCurtainRod: true,
  curtainRodBlenderZ: 3.21,
  curtainRodInward: 0.072,
  hasShafts: true,
}));

const CANTEEN_NORTH_WINDOWS: readonly WindowSpec[] = [356, 360, 364, 368, 372, 376].map(
  (bx, idx) => ({
    id: `N${idx + 1}`,
    centerBlender: [bx, 270.912, 2.35],
    width: 2.92,
    height: 2.3,
    verticalCols: 2,
    // Transom at bz = 2.92 => (2.92 - 1.20) / 2.30 = 0.7478
    transomRatioY: (2.92 - 1.2) / 2.3,
    // Existing dark bottom bar spans bz ∈ [1.135, 1.225]; place sill cleanly below at bz ∈ [1.075, 1.132]
    sillOffsetBelowBottom: 0.068,
    frameDepthOutward: 0.068,
    frameDepthInward: 0.04,
    sillProtrusionInward: 0.142,
    hasShafts: true,
  }),
);

const CANTEEN_EAST_WINDOWS: readonly WindowSpec[] = [254, 259, 264].map((by, idx) => ({
  id: `E${idx + 1}`,
  centerBlender: [378.912, by, 2.35],
  width: 3.62,
  height: 2.32,
  verticalCols: 3,
  // Transom at bz = 2.92 => (2.92 - 1.19) / 2.32 = 0.7457
  transomRatioY: (2.92 - 1.19) / 2.32,
  // Stiles at cy ± 0.60 => 0.60 / 3.62
  mullionSplitNorm: 0.6 / 3.62,
  // Sill top flush cleanly below bottom outer frame (bz = 1.144, 0.046m below portal bottom 1.19)
  sillOffsetBelowBottom: 0.046,
  frameDepthOutward: 0.068,
  frameDepthInward: 0.088,
  sillProtrusionInward: 0.15,
  hasShafts: true,
}));

// SKIP west wy = -7.2 (cy = 252.8) — fully occluded by black LED stage display wall (by ∈ [249.7, 255.1]).
const GYM_WEST_WINDOWS: readonly WindowSpec[] = [256.4, 263.6, 267.2].map((by, idx) => ({
  id: `GW${idx + 1}`,
  centerBlender: [411.088, by, 2.58],
  width: 1.33,
  height: 2.53,
  verticalCols: 1,
  // Horizontal safety bar at bz = 2.32 => (2.32 - 1.315) / 2.53 = 0.3972
  transomRatioY: (2.32 - 1.315) / 2.53,
  // Existing bottom bar spans bz ∈ [1.24, 1.32]; place sill cleanly below at bz ∈ [1.182, 1.236]
  sillOffsetBelowBottom: 0.079,
  frameDepthOutward: 0.0,
  frameDepthInward: 0.02,
  sillProtrusionInward: 0.135,
  rollerBarBlenderZ: 3.9,
  safetyTransomBlenderZ: 2.32,
  hasShafts: true,
}));

const GYM_EAST_WINDOWS: readonly WindowSpec[] = [252.8, 256.4, 263.6, 267.2].map((by, idx) => ({
  id: `GE${idx + 1}`,
  centerBlender: [438.912, by, 2.58],
  width: 1.33,
  height: 2.53,
  verticalCols: 1,
  transomRatioY: (2.32 - 1.315) / 2.53,
  sillOffsetBelowBottom: 0.079,
  frameDepthOutward: 0.0,
  frameDepthInward: 0.02,
  sillProtrusionInward: 0.135,
  rollerBarBlenderZ: 3.9,
  safetyTransomBlenderZ: 2.32,
  hasShafts: true,
}));

const ART_STUDIO_EAST_WINDOWS: readonly WindowSpec[] = [256.8, 260.2, 263.6].map((by, idx) => ({
  id: `A${idx + 1}`,
  centerBlender: [525.412, by, 2.05],
  width: 2.31,
  height: 2.1,
  verticalCols: 2,
  // Transom at bz = 2.62 => (2.62 - 1.00) / 2.10 = 0.7714
  transomRatioY: (2.62 - 1.0) / 2.1,
  // Existing bottom bar spans bz ∈ [0.92, 1.00]; frame wraps down to 0.915, sill sits at bz ∈ [0.855, 0.915]
  sillOffsetBelowBottom: 0.085,
  frameDepthOutward: 0.073,
  frameDepthInward: 0.085,
  sillProtrusionInward: 0.145,
  wrapExistingTopBottomBars: true,
  hasShafts: true,
}));

const OFFICE_EAST_WINDOWS: readonly WindowSpec[] = [
  {
    id: "O1",
    centerBlender: [604.412, 260.0, 1.9],
    width: 3.62,
    height: 1.92,
    verticalCols: 3,
    // Transom at bz = 2.42 => (2.42 - 0.94) / 1.92 = 0.7708
    transomRatioY: (2.42 - 0.94) / 1.92,
    // Executive 3-bay layout: stiles at by = 259.30 & 260.70 (±0.70m around center)
    mullionSplitNorm: 0.7 / 3.62,
    // Sill top flush cleanly below bottom outer frame (bz = 0.894, 0.046m below portal bottom 0.94)
    sillOffsetBelowBottom: 0.046,
    frameDepthOutward: 0.073,
    frameDepthInward: 0.09,
    sillProtrusionInward: 0.15,
    hasShafts: true,
  },
];

const DORM_NORTH_BACKDROP: readonly WindowSpec[] = [
  {
    id: "D1",
    // Bottom edge drops to bz = 3.25 - 5.55 = -2.30m (< -1.95m old GLB brick_warm bottom),
    // while dorm wallOriginBlender stays at bz = 4.1 so upper building/tree framing is untouched.
    centerBlender: [480.0, 269.46, 3.25],
    width: 16.0,
    height: 11.1,
    verticalCols: 1,
    transomRatioY: 0,
    frameDepthOutward: 0,
    frameDepthInward: 0,
    sillProtrusionInward: 0,
    hasShafts: false,
  },
];

export const ROOM_WINDOW_REGISTRY: Readonly<Record<WindowRoomId, RoomWindowConfig>> = {
  classroom: {
    roomId: "classroom",
    wallGroups: [
      {
        wallId: "west",
        side: "west",
        hardwareStyle: "full",
        wallOriginBlender: [555.788, 260.5, 2.0],
        vistaProfile: 0,
        vistaSeed: 1.37,
        glassStrength: 1.0,
        windows: CLASSROOM_WEST_WINDOWS,
      },
    ],
  },
  canteen: {
    roomId: "canteen",
    wallGroups: [
      {
        wallId: "north",
        side: "north",
        hardwareStyle: "inner_upgrade",
        wallOriginBlender: [366.0, 270.912, 2.35],
        vistaProfile: 1,
        vistaSeed: 3.11,
        glassStrength: 1.0,
        windows: CANTEEN_NORTH_WINDOWS,
      },
      {
        wallId: "east",
        side: "east",
        hardwareStyle: "full",
        wallOriginBlender: [378.912, 259.0, 2.35],
        vistaProfile: 1,
        vistaSeed: 5.47,
        glassStrength: 1.0,
        windows: CANTEEN_EAST_WINDOWS,
      },
    ],
  },
  gym: {
    roomId: "gym",
    wallGroups: [
      {
        wallId: "west",
        side: "west",
        hardwareStyle: "gym_roller",
        wallOriginBlender: [411.088, 262.4, 2.58],
        vistaProfile: 2,
        vistaSeed: 7.23,
        glassStrength: 1.0,
        windows: GYM_WEST_WINDOWS,
      },
      {
        wallId: "east",
        side: "east",
        hardwareStyle: "gym_roller",
        wallOriginBlender: [438.912, 260.0, 2.58],
        vistaProfile: 2,
        vistaSeed: 9.81,
        glassStrength: 1.0,
        windows: GYM_EAST_WINDOWS,
      },
    ],
  },
  art_studio: {
    roomId: "art_studio",
    wallGroups: [
      {
        wallId: "east",
        side: "east",
        hardwareStyle: "full",
        wallOriginBlender: [525.412, 260.2, 2.05],
        vistaProfile: 3,
        vistaSeed: 12.19,
        glassStrength: 1.0,
        windows: ART_STUDIO_EAST_WINDOWS,
      },
    ],
  },
  office: {
    roomId: "office",
    wallGroups: [
      {
        wallId: "east",
        side: "east",
        hardwareStyle: "full",
        wallOriginBlender: [604.412, 260.0, 1.9],
        vistaProfile: 0,
        vistaSeed: 15.63,
        glassStrength: 1.0,
        windows: OFFICE_EAST_WINDOWS,
      },
    ],
  },
  dorm: {
    roomId: "dorm",
    wallGroups: [
      {
        wallId: "north",
        side: "north",
        hardwareStyle: "open_backdrop",
        wallOriginBlender: [480.0, 269.46, 4.1],
        vistaProfile: 4,
        vistaSeed: 18.91,
        glassStrength: 0.0,
        windows: DORM_NORTH_BACKDROP,
      },
    ],
  },
};

export function isWindowRoomId(id: string): id is WindowRoomId {
  return (WINDOW_ROOM_IDS as readonly string[]).includes(id);
}
