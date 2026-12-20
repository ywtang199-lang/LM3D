/// <reference types="vite/client" />

declare module "virtual:campus-v2-manifest" {
  export interface CampusAvatarSlotManifest {
    heightM: number;
    forward: "+X" | "-X" | "+Y" | "-Y";
    yawDeg: number;
    maxTris: number;
  }

  export const hasCustomAvatar: boolean;
  export const avatarSlot: CampusAvatarSlotManifest;

  const manifest: {
    hasCustomAvatar: boolean;
    avatarSlot: CampusAvatarSlotManifest;
  };
  export default manifest;
}
