"""Fetch & lock curated Poly Haven CC0 1K glTF models for the V2 campus build.

Usage:
    python blender/scripts/fetch_cc0.py --lock
    python blender/scripts/fetch_cc0.py --lock --asset tree_small_02

The script reads asset ids / resolution / enabled flags from ``data/cc0-assets.json``.
For each asset it requests ``https://api.polyhaven.com/files/<id>``, selects
``gltf[<resolution>].gltf`` and every recursively declared ``include`` file,
validates hosts / relative paths / glTF buffer+image URIs, verifies server
md5 + size, and caches the verified set under::

    .cache/campus/<id>/<resolution>/<combined_sha256>/

The combined SHA-256 is computed exactly per ``docs/V2_UPGRADE_PLAN.md``:
sort files by relative POSIX path, build ``path + TAB + file_sha256 + LF`` for
each file, concatenate as UTF-8 and SHA-256 the result.

``--lock`` writes newly computed hashes into ``data/cc0-assets.json`` (never
overwriting an existing non-null hash that drifted) and refreshes
``docs/V2_ASSET_LICENSES.md``.

Only the Python standard library is required (runs outside Blender too).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import posixpath
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
CACHE_ROOT = ROOT / ".cache" / "campus"
MANIFEST_PATH = ROOT / "data" / "cc0-assets.json"
LICENSES_PATH = ROOT / "docs" / "V2_ASSET_LICENSES.md"
LEDGER_PATH = CACHE_ROOT / "fetch_ledger.json"

USER_AGENT = "lsmxh-campus-v2/1.0"
API_BASE = "https://api.polyhaven.com"
PATH_PAGE = "https://polyhaven.com/a/"
ALLOWED_HOST_SUFFIXES = ("polyhaven.org", "polyhaven.com")
CACHE_MANIFEST_NAME = "_fetch_manifest.json"

# Human-readable processing notes recorded in docs/V2_ASSET_LICENSES.md.
PROCESS_NOTES: dict[str, str] = {
    "tree_small_02": "长沙香樟主景树；Poly Haven 树干/枝干骨架减面保留 + 项目自有 α 镂空叶簇卡片（MASK 双面，香樟绿）；另派生红枫变体（[0.58,0.16,0.14] 叶色）用于鹿苑；底心归一 6.2m；≤2200 面",
    "jacaranda_tree": "去除蓝花楹紫色花簇：Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片校色为常绿香樟绿 [0.18,0.40,0.16]；底心归一 7.6m；≤2200 面；叶片 MASK 双面",
    "island_tree_01": "西侧绿带/晨池滨水阔叶树；Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片调色 [0.24,0.45,0.19]；底心归一 5.0m；≤2200 面；叶片 MASK 双面",
    "island_tree_02": "西侧绿带/晨池滨水阔叶树；Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片调色 [0.24,0.45,0.19]；底心归一 5.0m；≤2200 面；叶片 MASK 双面",
    "fir_tree_01": "校园外围/鹿苑雪松针叶树；Poly Haven 树干骨架（c LOD0）减面保留 + 项目自有 α 镂空针叶簇卡片（深雪松绿 [0.14,0.30,0.14]，圆锥分层）；底心归一 8.2m；≤2200 面；叶片 MASK 双面",
    "shrub_01": "庭院花境灌木球：因 Poly Haven 原始灌木为稀疏野枝/百万面真叶，母版采用项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + 鹿苑 Plum Loropetalum 红花檵木变体 [0.30,0.14,0.22]；底心归一 0.85m；≤350 面",
    "shrub_02": "庭院花境灌木球：项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + Loropetalum/花簇变体；底心归一 0.85m；≤350 面",
    "shrub_03": "庭院花境灌木球：项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + 粉花变体；底心归一 0.85m；≤350 面",
    "pachira_aquatica_01": "接待室发财树（编织树干+掌状叶）；底心归一 1.32m；≤800 面；叶片 MASK 双面",
    "potted_plant_01": "入口/台阶陶盆绿植；Poly Haven 陶盆+茎干减面保留（陶土色覆盖）+ 项目自有 α 镂空叶簇卡片；底心归一 0.92m；≤800 面；叶片 MASK 双面",
    "potted_plant_02": "连廊栏杆小盆栽；底心归一 0.55m；≤800 面",
    "potted_plant_04": "连廊栏杆小盆栽；底心归一 0.55m；≤800 面",
    "planter_box_01": "广场/寝室箱式花箱；外观校色为深石板灰/深雪松；底心归一 0.68m；≤800 面",
    "modular_street_seating": "庭院/广场/鹿苑座椅（直段模块）；深炭灰金属腿 + 暖柚木条；底心归一 0.78m；≤1200 面",
    "security_camera_01": "校园监控摄像头（后门门卫室/东连廊/主门卫室）；清洁白/银外壳；底心归一 0.18m；≤600 面",
    "exterior_aircon_unit": "室外分体空调外机；浅灰喷涂钢板；底心归一 0.60m；≤600 面",
    "fire_hydrant": "校园消防栓；市政猩红 [0.78,0.12,0.10]；底心归一 0.82m；≤600 面",
    "SchoolDesk_01": "教室课桌（20 张实例化共享网格）；桌面覆盖为石板天蓝 [0.24,0.46,0.66]；底心归一 0.74m；≤300 面",
    "SchoolChair_01": "教室学生椅（20 把实例化共享网格）；椅壳校色至 desk_blue [0.24,0.46,0.66]；底心归一 0.76m；≤300 面",
    "wooden_stool_01": "画室画架后学生木凳（12 张实例化共享网格）；浅蜜松木色调 [0.74,0.56,0.36]；底心归一 0.44m；≤600 面",
    "modern_arm_chair_01": "接待室扶手椅（3 把实例化共享网格）；软垫覆盖为奶油象牙白 [0.90,0.88,0.83]，扶手校色为红胡桃木 [0.36,0.17,0.11]；底心归一 0.88m；≤600 面",
    "chinese_tea_table": "接待室茶几（2 张）；深胡桃木漆面 [0.34,0.16,0.10]；底心归一 0.62m；≤600 面",
    "modern_coffee_table_01": "接待室中央茶几；深胡桃木框 + 烟灰玻璃/石材台面；底心归一 0.48m；≤600 面",
    "tea_set_01": "接待室白瓷茶具；覆盖为洁净白瓷（roughness 0.18）；底心归一 0.12m；≤600 面",
    "wall_clock": "教室挂钟（智慧黑板右侧）；白盘深框；底心归一 0.42m；≤600 面",
    "book_encyclopedia_set_01": "教室课本/百科书堆（课桌桌面）；底心归一 0.13m；≤600 面",
    "boulder_01": "晨池滨岸/假山石块；丹霞赭黄砂岩校色 [0.76,0.52,0.28]；底心归一 0.62m；≤500 面",
    "rock_moss_set_01": "鹿苑/岸线苔石；冷银灰花岗岩 + 苔藓顶；底心归一 0.65m；≤500 面",
    "fern_02": "晨池/鹿苑/树池背阴蕨类（精选节点 `fern_02_a`）；512px 烘焙贴图，双面 α 镂空 `MASK`（cutoff 0.42）；底心归一 0.46m；≤600 面",
    "calathea_orbifolia_01": "主门花坛/孔子像背侧/南草坪阔叶地被（精选节点 `calathea_orbifolia_01_d`）；512px 烘焙贴图，双面 α 镂空 `MASK`（cutoff 0.42）；底心归一 0.48m；≤650 面",
    "korean_fire_extinguisher_01": "B2–B6 走廊/门卫室/车棚与垃圾站灭火器；512px 烘焙红罐贴图；底心归一 0.54m；≤550 面",
    "outdoor_table_chair_set_01": "鹿苑读书角/院落/艺术馆草坪户外折叠桌椅（全 3 节点合并）；变体 `campus_teak_charcoal`（暖柚木条 + 深炭灰钢架）；512px 贴图；底心归一 0.76m；≤1400 面",
    "standing_chalkboard_01": "户外美术展廊/食堂外侧/B6 宣传角立式黑板导览牌；变体 `campus_walnut_board`（暖胡桃木框 + 深石板黑板）；512px 贴图；底心归一 1.16m；≤600 面",
}

LICENSE_HEADER = """# V2 资源来源与许可台账（V2_ASSET_LICENSES.md）

> 本文件由 `blender/scripts/fetch_cc0.py` 自动维护（`--lock`）。
> 基线为 Phase 19 旧资源台账（见 `docs/ASSET_LICENSES.md`），V2 新增资源逐件登记如下。
> 获取日期为 UTC 日期；组合 SHA-256 算法见 `docs/V2_UPGRADE_PLAN.md`（相对 POSIX 路径排序后 `路径\\t文件SHA256\\n` 整体 SHA-256）。

## 1. Poly Haven CC0 3D 模型（1K glTF，缓存于 `.cache/campus/`）

| Asset ID | 作者 | 来源（Poly Haven, CC0 1.0） | 分辨率 | 获取日期 (UTC) | 组合 SHA-256 | 状态 | 加工 / 调色说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
"""

STATIC_SECTIONS = """
## 2. 程序化倒角母版（项目自有，Blender 5.3 Python 生成）

| 母版 | 文件 | 来源 | 许可证 | 说明 |
| --- | --- | --- | --- | --- |
| 自行车 `bicycle` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（5 色车架材质变体共享网格） | 项目自有 | 倒角轮胎 Ø0.66m、轮毂/辐条、菱形管车架、弯把、坐垫、牙盘/脚踏、脚撑；≤1,800 面；由 `build_campus.py` 复现 |
| 立式钢琴 `piano` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模 | 项目自有 | 1.54×0.62×1.32m 倒角箱体、52 白键+36 黑键、斜置谱架与乐谱、3 黄铜踏板、黄铜合页；≤5,000 面 |
| 双臂现代路灯 `street_lamp_double` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（照片校准：现代深炭灰 #24282C 市政路灯） | 项目自有 | 4.9m 锥形灯杆、双臂弧臂、斜置 LED 灯头与自发光灯罩；≤700 面 |
| 庭院矮柱灯 `street_lamp_bollard` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模 | 项目自有 | 0.72m 深炭灰圆柱矮柱灯 + 暖光百叶环；≤250 面 |
| 现代双分类垃圾桶 `recycling_bin_pair` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（替换主广场与庭院旧纯色方块） | 项目自有 | 0.94m 深炭灰喷涂钢外框 + 弧形防雨顶盖 + 蓝/绿双内胆与不锈钢投口；复用 `metal_coated` PBR；≤460 面 |

> 照片校准结论：Poly Haven `street_lamp_01`/`02` 为维多利亚铸铁灯笼，与本校园现代路灯不符，故灯杆类全部采用上述程序化母版，未启用 `street_lamp_01`/`02`。

## 3. 自定义覆盖件槽位（用户/本地提供 GLB，不随仓库分发）

| 槽位 | 文件（投放路径） | 要求 | 许可证 |
| --- | --- | --- | --- |
| `confucius` | `assets/custom_models/confucius.glb` | 静态自包含 GLB，高度 2.65m，≤30,000 面 | 投放者须在 `data/custom-models.json` 的 `licenseRef` 登记可追溯授权 |
| `deer` | `assets/custom_models/deer.glb` | 静态自包含 GLB，高度 1.25m，≤6,000 面 | 同上 |
| `lion` | `assets/custom_models/lion.glb` | 静态自包含 GLB，高度 2.25m，≤10,000 面 | 同上 |
| `rockery` | `assets/custom_models/rockery.glb` | 静态自包含 GLB，高度 3.64m，≤20,000 面 | 同上 |
| `bicycle` | `assets/custom_models/bicycle.glb` | 静态自包含 GLB，高度 1.08m，≤1,800 面 | 同上 |
| `piano` | `assets/custom_models/piano.glb` | 静态自包含 GLB，高度 1.32m，≤12,000 面 | 同上 |
| `student_avatar` | `assets/custom_models/student_avatar.glb` | 自包含 GLB（可含骨架/动画 idle/walk/run/jump/sit），高度 1.72m，≤35,000 面，运行时不导入 Blender | 同上 |

## 4. 现有 V1 资源（沿用）

砖石/铺装/路面/草坪/树皮/岩石 PBR 贴图、晴空 HDRI 与程序化贴图/植物透贴的来源与许可见 [ASSET_LICENSES.md](ASSET_LICENSES.md)。
"""


class AssetError(RuntimeError):
    """Base error for a single asset."""


class AssetUnavailable(AssetError):
    """Asset has no usable glTF package for the requested resolution."""


class IntegrityError(AssetError):
    """Downloaded bytes failed size / md5 / path / URI validation."""


class HashDriftError(AssetError):
    """Computed combined hash differs from the locked hash in cc0-assets.json."""


def _now_utc_date() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")


def validate_relpath(rel: str) -> str:
    """Validate a relative POSIX path; reject absolute paths, traversal and Windows tricks."""
    if not isinstance(rel, str) or not rel:
        raise IntegrityError(f"invalid relative path: {rel!r}")
    if "\\" in rel or "\x00" in rel or ":" in rel:
        raise IntegrityError(f"unsafe relative path characters: {rel!r}")
    if rel.startswith("/") or rel.endswith("/"):
        raise IntegrityError(f"absolute or directory-style relative path: {rel!r}")
    parts = rel.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise IntegrityError(f"path traversal segment in {rel!r}")
        if any(ord(ch) < 32 for ch in part):
            raise IntegrityError(f"control character in path {rel!r}")
    norm = posixpath.normpath(rel)
    if norm != rel:
        raise IntegrityError(f"non-normalized relative path {rel!r} -> {norm!r}")
    return rel


def validate_url(url: str) -> str:
    """Only allow HTTPS URLs on trusted Poly Haven hosts."""
    if not isinstance(url, str) or not url:
        raise IntegrityError(f"invalid url: {url!r}")
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise IntegrityError(f"non-https url rejected: {url!r}")
    host = (parts.hostname or "").lower()
    if not any(host == suffix or host.endswith("." + suffix) for suffix in ALLOWED_HOST_SUFFIXES):
        raise IntegrityError(f"untrusted host rejected: {host!r} in {url!r}")
    if parts.username or parts.password or parts.port not in (None, 443):
        raise IntegrityError(f"unexpected url authority: {url!r}")
    return url


def http_get(url: str, timeout: float = 180.0) -> bytes:
    validate_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        final_url = resp.geturl()
        validate_url(final_url)
        return resp.read()


def get_json(path_or_url: str, timeout: float = 40.0) -> dict:
    url = path_or_url if path_or_url.startswith("https://") else f"{API_BASE}{path_or_url}"
    data = http_get(url, timeout=timeout)
    try:
        return json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise AssetError(f"invalid JSON from {url}: {exc}") from exc


def _expand_include(include: dict, out: dict[str, dict]) -> None:
    if not isinstance(include, dict):
        raise IntegrityError("include block is not an object")
    for raw_rel, meta in include.items():
        rel = validate_relpath(raw_rel)
        if not isinstance(meta, dict) or "url" not in meta:
            raise IntegrityError(f"include entry {rel!r} missing url")
        url = validate_url(str(meta["url"]))
        size = meta.get("size")
        md5 = meta.get("md5")
        if not isinstance(size, int) or size < 0:
            raise IntegrityError(f"include entry {rel!r} missing integer size")
        if not isinstance(md5, str) or len(md5) != 32:
            raise IntegrityError(f"include entry {rel!r} missing md5")
        if rel in out:
            raise IntegrityError(f"duplicate include path {rel!r}")
        out[rel] = {"url": url, "size": size, "md5": md5.lower(), "sha256": None}
        nested = meta.get("include")
        if nested:
            _expand_include(nested, out)


def _check_gltf_document(gltf_bytes: bytes, known_relpaths: set[str]) -> None:
    """Parse the glTF JSON and verify every buffer/image URI is relative and included."""

    def _reject_constant(token: str):
        raise IntegrityError(f"non-finite JSON constant {token!r} in glTF")

    try:
        doc = json.loads(gltf_bytes.decode("utf-8"), parse_constant=_reject_constant)
    except IntegrityError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise IntegrityError(f"glTF JSON parse failed: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("asset", {}).get("version", "").split(".")[0] != "2":
        raise IntegrityError("not a glTF 2.x document")

    for kind in ("buffers", "images"):
        for idx, item in enumerate(doc.get(kind, []) or []):
            uri = item.get("uri")
            if uri is None:
                continue  # GLB-embedded bufferView / binary chunk
            if not isinstance(uri, str):
                raise IntegrityError(f"{kind}[{idx}] uri is not a string")
            if uri.startswith("data:"):
                continue  # self-contained inline payload
            parts = urlsplit(uri)
            if parts.scheme or parts.netloc:
                raise IntegrityError(f"{kind}[{idx}] external URI rejected: {uri!r}")
            rel = validate_relpath(uri)
            if rel not in known_relpaths:
                raise IntegrityError(f"{kind}[{idx}] URI {rel!r} missing from include list")


def compute_combined_sha256(files: dict[str, dict]) -> str:
    """Combined deterministic hash: sorted relpath + TAB + file sha256 + LF, then SHA-256."""
    h = hashlib.sha256()
    for rel in sorted(files.keys()):
        line = f"{rel}\t{files[rel]['sha256']}\n".encode("utf-8")
        h.update(line)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def _cache_dir(asset_id: str, resolution: str, combined: str) -> Path:
    return CACHE_ROOT / asset_id / resolution / combined


def _cached_result(asset_id: str, resolution: str, combined: str) -> dict | None:
    """Return cached fetch info if the locked cache dir is complete, else None."""
    cdir = _cache_dir(asset_id, resolution, combined)
    mpath = cdir / CACHE_MANIFEST_NAME
    if not mpath.is_file():
        return None
    try:
        meta = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception:
        return None
    if meta.get("combined_sha256") != combined:
        return None
    files = meta.get("files")
    if not isinstance(files, dict) or not files:
        return None
    for rel, info in files.items():
        try:
            validate_relpath(rel)
        except IntegrityError:
            return None
        fp = cdir / Path(*rel.split("/"))
        if not fp.is_file() or fp.stat().st_size != info.get("size"):
            return None
    return {"sha256": combined, "dir": cdir, "gltf_rel": meta.get("main_file"), "files": files}


def fetch_asset(asset_id: str, resolution: str, locked_sha: str | None = None) -> dict:
    """Download + validate one asset; returns a dict with sha256, dir, gltf_rel, files."""
    files_json = get_json(f"/files/{asset_id}")
    gltf_node = (files_json.get("gltf") or {}).get(resolution, {}).get("gltf")
    if not isinstance(gltf_node, dict) or not gltf_node.get("url"):
        raise AssetUnavailable(f"no glTF package for resolution {resolution!r}")
    main_url = validate_url(str(gltf_node["url"]))
    main_size = gltf_node.get("size")
    main_md5 = gltf_node.get("md5")
    if not isinstance(main_size, int) or not isinstance(main_md5, str) or len(main_md5) != 32:
        raise IntegrityError("server metadata for main glTF missing size/md5")
    main_rel = validate_relpath(posixpath.basename(urlsplit(main_url).path))
    if not main_rel.lower().endswith(".gltf"):
        raise IntegrityError(f"unexpected main file name {main_rel!r}")

    entries: dict[str, dict] = {
        main_rel: {"url": main_url, "size": main_size, "md5": main_md5.lower(), "sha256": None}
    }
    _expand_include(gltf_node.get("include") or {}, entries)

    if locked_sha:
        cached = _cached_result(asset_id, resolution, locked_sha)
        if cached is not None:
            cached["gltf_path"] = cached["dir"] / Path(*cached["gltf_rel"].split("/"))
            return cached

    parent = CACHE_ROOT / asset_id / resolution
    parent.mkdir(parents=True, exist_ok=True)
    staging = parent / f".staging-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        downloaded: dict[str, dict] = {}
        for rel in sorted(entries.keys()):
            info = entries[rel]
            data = http_get(info["url"])
            if len(data) != info["size"]:
                raise IntegrityError(f"{rel}: size mismatch (got {len(data)}, expected {info['size']})")
            got_md5 = _md5_bytes(data)
            if got_md5 != info["md5"]:
                raise IntegrityError(f"{rel}: md5 mismatch (got {got_md5}, expected {info['md5']})")
            dest = staging / Path(*rel.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            downloaded[rel] = {
                "url": info["url"],
                "size": info["size"],
                "md5": info["md5"],
                "sha256": _sha256_bytes(data),
            }
            if rel == main_rel:
                _check_gltf_document(data, set(entries.keys()))

        combined = compute_combined_sha256(downloaded)
        if locked_sha and combined != locked_sha:
            raise HashDriftError(
                f"combined SHA-256 drift for {asset_id}: locked {locked_sha}, computed {combined}"
            )
        meta = {
            "asset_id": asset_id,
            "resolution": resolution,
            "source": f"{PATH_PAGE}{asset_id}",
            "license": "CC0-1.0",
            "combined_sha256": combined,
            "main_file": main_rel,
            "files": downloaded,
        }
        (staging / CACHE_MANIFEST_NAME).write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
        final = _cache_dir(asset_id, resolution, combined)
        if final.exists():
            # Verified identical locked content already present; drop the staging copy.
            if _cached_result(asset_id, resolution, combined) is None:
                shutil.rmtree(final)
                os.replace(staging, final)
            else:
                shutil.rmtree(staging)
        else:
            os.replace(staging, final)
        return {
            "sha256": combined,
            "dir": final,
            "gltf_rel": main_rel,
            "gltf_path": final / Path(*main_rel.split("/")),
            "files": downloaded,
        }
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise


def load_ledger() -> dict:
    if LEDGER_PATH.is_file():
        try:
            data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_ledger(ledger: dict) -> None:
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _render_texture_section() -> str:
    tex_manifest_path = ROOT / "assets" / "textures" / "cc0" / "manifest.json"
    header = [
        "## 4. Poly Haven CC0 PBR 贴图（`assets/textures/cc0/`，共 19 套）",
        "",
        "> 既有 V1 晴空 HDRI 与程序化贴图/植物透贴来源另见 [ASSET_LICENSES.md](ASSET_LICENSES.md)。",
        "",
        "| Local Key | Poly Haven Slug | 许可证 | 通道与分辨率 | 文件 SHA-256（diff / nor / rough） | 调色 / 派生说明 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    if not tex_manifest_path.is_file():
        header.append("| _待生成_ | — | CC0 1.0 | — | 请先运行 `python blender/scripts/fetch_cc0_assets.py` | — |")
        return "\n".join(header)
    data = json.loads(tex_manifest_path.read_text(encoding="utf-8"))
    for key, entry in data.items():
        slug = entry.get("slug", key)
        src = entry.get("source") or f"{PATH_PAGE}{slug}"
        meta = entry.get("files") or {}
        dims = []
        shas = []
        for tag in ("diff", "nor", "rough"):
            fm = meta.get(tag)
            if isinstance(fm, dict):
                dims.append(f"{tag}:{fm.get('dim', '?')}")
                shas.append(f"{tag}:`{str(fm.get('sha256', ''))[:16]}…`")
        for dkey, fm in (entry.get("derived") or {}).items():
            if isinstance(fm, dict):
                dims.append(f"{dkey}:{fm.get('dim', '?')}")
                shas.append(f"{dkey}:`{str(fm.get('sha256', ''))[:16]}…`")
        note = str(entry.get("grading") or "—").replace("|", "\\|")
        header.append(
            f"| `{key}` | [{slug}]({src}) | CC0 1.0 | {' / '.join(dims)} | {'<br>'.join(shas)} | {note} |"
        )
    return "\n".join(header)


def render_licenses(manifest: dict, ledger: dict) -> str:
    # Preserve Section 5 (V3 lazy audio ledger) verbatim so --lock never deletes it.
    preserved_tail = ""
    if LICENSES_PATH.is_file():
        existing = LICENSES_PATH.read_text(encoding="utf-8")
        marker = "\n## 5. V3 按需懒加载音频资源"
        idx = existing.find(marker)
        if idx != -1:
            preserved_tail = existing[idx:].rstrip("\n")

    lines = [LICENSE_HEADER.rstrip("\n")]
    for asset_id, entry in manifest["assets"].items():
        meta = ledger.get(asset_id, {})
        author = meta.get("author") or "Poly Haven 贡献者"
        source = f"[{asset_id}]({PATH_PAGE}{asset_id}) · CC0 1.0"
        res = entry.get("resolution", "1k")
        date = meta.get("fetched_date") or "—"
        sha = entry.get("sha256")
        sha_cell = f"`{sha}`" if sha else "—"
        if entry.get("enabled") and sha:
            status = "已锁定 / 启用"
        elif not entry.get("enabled"):
            reason = meta.get("reason") or "缺少可用 1k glTF"
            status = f"已停用（{reason}）"
        else:
            status = "待锁定（运行 --lock）"
        note = PROCESS_NOTES.get(asset_id, meta.get("note") or "")
        lines.append(f"| `{asset_id}` | {author} | {source} | {res} | {date} | {sha_cell} | {status} | {note} |")

    # Split STATIC_SECTIONS before legacy Section 4 so we emit the live 19-set table instead.
    sec23 = STATIC_SECTIONS.split("## 4. 现有 V1 资源", 1)[0].rstrip("\n")
    lines.append(sec23)
    lines.append("")
    lines.append(_render_texture_section())
    if preserved_tail:
        lines.append(preserved_tail)
    return "\n".join(lines) + "\n"


def verify_cache_offline(manifest: dict) -> int:
    """Offline cache audit: recompute every cached file's SHA-256 and combined hash (no network)."""
    errors: list[str] = []
    ok = 0
    skipped = 0
    for asset_id, entry in manifest["assets"].items():
        if not entry.get("enabled"):
            print(f"[SKIP] {asset_id}: disabled in manifest")
            skipped += 1
            continue
        locked = entry.get("sha256")
        if not locked:
            errors.append(f"{asset_id}: enabled but locked sha256 is null")
            continue
        resolution = entry.get("resolution", "1k")
        cdir = _cache_dir(asset_id, resolution, locked)
        mpath = cdir / CACHE_MANIFEST_NAME
        if not mpath.is_file():
            errors.append(f"{asset_id}: missing cache directory {cdir}")
            continue
        try:
            meta = json.loads(mpath.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{asset_id}: unreadable cache manifest: {exc}")
            continue
        if meta.get("combined_sha256") != locked:
            errors.append(
                f"{asset_id}: combined SHA-256 drift (manifest {locked}, cache manifest {meta.get('combined_sha256')})"
            )
            continue
        files = meta.get("files")
        if not isinstance(files, dict) or not files:
            errors.append(f"{asset_id}: cache manifest has no files")
            continue
        recomputed: dict[str, dict] = {}
        file_err = None
        for rel, info in files.items():
            try:
                validate_relpath(rel)
            except IntegrityError as exc:
                file_err = f"{asset_id}: unsafe cache path {rel!r}: {exc}"
                break
            fp = cdir / Path(*rel.split("/"))
            if not fp.is_file():
                file_err = f"{asset_id}: missing cached file {rel}"
                break
            data = fp.read_bytes()
            if len(data) != info.get("size"):
                file_err = f"{asset_id}: size drift for {rel}"
                break
            h = hashlib.sha256(data).hexdigest()
            if h != info.get("sha256"):
                file_err = f"{asset_id}: SHA-256 drift for cached file {rel}"
                break
            recomputed[rel] = {"sha256": h}
        if file_err:
            errors.append(file_err)
            continue
        combined = compute_combined_sha256(recomputed)
        if combined != locked:
            errors.append(f"{asset_id}: recomputed combined SHA-256 {combined} != locked {locked}")
            continue
        ok += 1
        print(f"[CACHE OK] {asset_id}: {locked[:12]}… ({len(files)} files, {sum(i['size'] for i in files.values()) / 1e6:.1f} MB)")
    print(f"CACHE SUMMARY: ok={ok} skipped={skipped} errors={len(errors)}")
    for e in errors:
        print(f"[ERR] {e}")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch & lock Poly Haven CC0 1k glTF assets")
    parser.add_argument("--lock", action="store_true", help="Write computed SHA-256 hashes into data/cc0-assets.json")
    parser.add_argument("--asset", action="append", default=None, help="Limit run to specific asset id(s)")
    parser.add_argument("--no-licenses", action="store_true", help="Skip rewriting docs/V2_ASSET_LICENSES.md")
    parser.add_argument("--verify-cache", action="store_true", help="Offline: recompute cached hashes against locked manifest (no network)")
    args = parser.parse_args(argv)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if args.verify_cache:
        return verify_cache_offline(manifest)
    assets: dict = manifest["assets"]
    ledger = load_ledger()
    selected = set(args.asset) if args.asset else None
    if selected:
        unknown = selected - set(assets.keys())
        if unknown:
            print(f"[ERR] unknown asset id(s) in --asset: {sorted(unknown)}")
            return 2

    changed = False
    errors: list[str] = []
    ok = 0
    disabled = 0
    skipped = 0
    today = _now_utc_date()

    for asset_id, entry in assets.items():
        if selected is not None and asset_id not in selected:
            continue
        if not entry.get("enabled") and entry.get("sha256") is None and not args.lock:
            print(f"[SKIP] {asset_id}: disabled in manifest")
            skipped += 1
            continue
        if not entry.get("enabled") and entry.get("sha256") is None and args.lock:
            # Already cleanly disabled by a previous run; re-try only when explicitly requested.
            if asset_id not in (selected or set()):
                print(f"[SKIP] {asset_id}: disabled in manifest ({ledger.get(asset_id, {}).get('reason', 'missing 1k glTF')})")
                skipped += 1
                continue
            entry["enabled"] = True

        resolution = entry.get("resolution", "1k")
        locked_sha = entry.get("sha256")
        info_author = None
        try:
            try:
                info = get_json(f"/info/{asset_id}")
                authors = info.get("authors") or {}
                if isinstance(authors, dict) and authors:
                    info_author = ", ".join(str(k) for k in authors.keys())
                elif isinstance(info.get("name"), str):
                    info_author = "Poly Haven"
            except Exception:
                pass

            result = fetch_asset(asset_id, resolution, locked_sha=locked_sha)
            sha = result["sha256"]
            if locked_sha is None:
                if args.lock:
                    entry["sha256"] = sha
                    changed = True
                    print(f"[LOCK] {asset_id}: {sha} ({len(result['files'])} files)")
                else:
                    print(f"[WARN] {asset_id}: fetched {sha} but manifest sha256 is null (re-run with --lock)")
            elif locked_sha == sha:
                print(f"[OK]   {asset_id}: {sha[:12]}… cached ({len(result['files'])} files)")
            else:
                raise HashDriftError(f"combined SHA-256 drift for {asset_id}: locked {locked_sha}, computed {sha}")
            prev = ledger.get(asset_id, {})
            ledger[asset_id] = {
                "author": info_author or prev.get("author") or "Poly Haven 贡献者",
                "source": f"{PATH_PAGE}{asset_id}",
                "license": "CC0-1.0",
                "resolution": resolution,
                "fetched_date": prev.get("fetched_date") or today,
                "sha256": sha,
                "files": len(result["files"]),
                "status": "enabled",
            }
            ok += 1
        except HashDriftError as exc:
            errors.append(f"{asset_id}: {exc}")
            print(f"[ERR]  {asset_id}: {exc}")
        except Exception as exc:  # noqa: BLE001
            reason = str(exc)
            print(f"[ERR]  {asset_id}: {reason}")
            if args.lock:
                entry["enabled"] = False
                entry["sha256"] = None
                changed = True
            prev = ledger.get(asset_id, {})
            ledger[asset_id] = {
                "author": info_author or prev.get("author") or "Poly Haven 贡献者",
                "source": f"{PATH_PAGE}{asset_id}",
                "license": "CC0-1.0",
                "resolution": resolution,
                "fetched_date": prev.get("fetched_date") or today,
                "sha256": None,
                "status": "disabled",
                "reason": reason,
            }
            disabled += 1

    if args.lock and changed:
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[WRITE] {MANIFEST_PATH}")

    save_ledger(ledger)

    if not args.no_licenses and (args.lock or changed):
        LICENSES_PATH.write_text(render_licenses(manifest, ledger), encoding="utf-8")
        print(f"[WRITE] {LICENSES_PATH}")

    nulls = [aid for aid, e in assets.items() if e.get("enabled") and not e.get("sha256")]
    print(
        f"SUMMARY: ok={ok} disabled={disabled} skipped={skipped} errors={len(errors)} "
        f"enabled_without_hash={len(nulls)}"
    )
    if nulls:
        print(f"[WARN] enabled assets without locked sha256: {', '.join(nulls)}")
    if errors:
        return 1
    if args.lock and nulls:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
