/**
 * Unified runtime asset URL resolver.
 *
 * Resolution order:
 * 1. Inline single-file asset resolver (window.__CAMPUS_INLINE_ASSET_RESOLVER__),
 *    which lazily decodes gzip payloads into cached Blob URLs on demand.
 * 2. Legacy single-file inline GLB URL (window.__CAMPUS_INLINE_GLB_URL__).
 * 3. Relative public asset URL based on import.meta.env.BASE_URL and document.baseURI,
 *    so subpath deployments such as /campus/ work without hard-coded roots.
 */

export interface InlineAssetResolver {
  has?(relativePath: string): boolean;
  resolve(relativePath: string): string | Promise<string>;
  release?(relativePath?: string): void;
  releaseAll?(): void;
}

declare global {
  interface Window {
    __CAMPUS_INLINE_ASSET_RESOLVER__?: InlineAssetResolver;
    __CAMPUS_INLINE_GLB_URL__?: string;
  }
}

export interface ResolvedAssetUrl {
  url: string;
  inline: boolean;
}

export interface GlbLoadTarget extends ResolvedAssetUrl {
  rootUrl: string;
  sceneFilename: string;
  isInline: boolean;
}

function cleanRelativePath(relativePath: string): string {
  return relativePath.replace(/^\/+/, "");
}

function getInlineResolver(): InlineAssetResolver | null {
  const resolver = window.__CAMPUS_INLINE_ASSET_RESOLVER__;
  if (!resolver || typeof resolver.resolve !== "function") return null;
  return resolver;
}

function hasLegacyInlineGlb(cleanedPath: string): boolean {
  return Boolean(
    window.__CAMPUS_INLINE_GLB_URL__ &&
      (cleanedPath === "models/campus_exterior.glb" || cleanedPath === "models/campus.glb"),
  );
}

export function resolvePublicAssetUrl(relativePath: string): string {
  const cleaned = cleanRelativePath(relativePath);
  const base = import.meta.env.BASE_URL || "./";
  const baseWithSlash = base.endsWith("/") ? base : `${base}/`;
  const documentBase =
    typeof document !== "undefined" && document.baseURI ? document.baseURI : window.location.href;
  return new URL(`${baseWithSlash}${cleaned}`, documentBase).href;
}

export function hasInlineAsset(relativePath: string): boolean {
  const cleaned = cleanRelativePath(relativePath);
  const resolver = getInlineResolver();
  if (resolver) {
    return typeof resolver.has === "function" ? resolver.has(cleaned) : true;
  }
  return hasLegacyInlineGlb(cleaned);
}

export async function resolveAssetUrl(relativePath: string): Promise<ResolvedAssetUrl> {
  const cleaned = cleanRelativePath(relativePath);
  const resolver = getInlineResolver();
  if (resolver) {
    const available = typeof resolver.has === "function" ? resolver.has(cleaned) : true;
    if (available) {
      const url = await resolver.resolve(cleaned);
      if (!url) throw new Error(`Inline asset resolver returned an empty URL for ${cleaned}`);
      return { url, inline: true };
    }
  }
  if (hasLegacyInlineGlb(cleaned)) {
    const legacy = window.__CAMPUS_INLINE_GLB_URL__ as string;
    return { url: legacy, inline: true };
  }
  return { url: resolvePublicAssetUrl(cleaned), inline: false };
}

/**
 * Resolve a GLB path into SceneLoader arguments.
 * Inline blob URLs are passed as rootUrl with an empty sceneFilename (same convention
 * as the legacy single-file build); network assets are split into directory + filename.
 */
export async function resolveGlbLoadTarget(relativePath: string): Promise<GlbLoadTarget> {
  const cleaned = cleanRelativePath(relativePath);
  const resolver = getInlineResolver();
  if (resolver) {
    const available = typeof resolver.has === "function" ? resolver.has(cleaned) : true;
    if (available) {
      const url = await resolver.resolve(cleaned);
      if (!url) throw new Error(`Inline asset resolver returned an empty URL for ${cleaned}`);
      return { rootUrl: url, sceneFilename: "", isInline: true, inline: true, url };
    }
  }
  if (hasLegacyInlineGlb(cleaned)) {
    const legacy = window.__CAMPUS_INLINE_GLB_URL__ as string;
    return { rootUrl: legacy, sceneFilename: "", inline: true, isInline: true, url: legacy };
  }
  const url = resolvePublicAssetUrl(cleaned);
  const slash = url.lastIndexOf("/");
  return {
    rootUrl: url.slice(0, slash + 1),
    sceneFilename: url.slice(slash + 1),
    inline: false,
    isInline: false,
    url,
  };
}

export function releaseInlineAsset(relativePath?: string): void {
  const resolver = getInlineResolver();
  if (!resolver) return;
  try {
    if (relativePath) resolver.release?.(cleanRelativePath(relativePath));
    else resolver.releaseAll?.();
  } catch {
    // Best effort cleanup only.
  }
}
