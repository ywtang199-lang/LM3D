#!/usr/bin/env python3
"""Offline V3 Multimodal Audio Asset Generator (MiniMax Speech + MiniMax Music + Piano Samples).

- Uses MINIMAX_API_KEY from environment (never hardcoded or logged).
- Generates:
  1. assets/audio/broadcast/{welcome,break_time,evening}.mp3  (MiniMax speech-2.8-hd)
  2. assets/audio/music/{luming_recital,meixihu_radio_bgm}.mp3 (MiniMax music_generation instrumental)
  3. assets/audio/piano/{c2,a2,fs3,ds4,c5,a5,fs6}.mp3          (Salamander Grand Piano Yamaha C5 anchors)
- Normalizes & encodes cleanly with ffmpeg to keep dist/audio/ lightweight (~1.5 MiB total, 0 cold-start reqs).
- Prints SHA-256 table for docs/V2_ASSET_LICENSES.md.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
AUDIO_ROOT = ROOT / "assets" / "audio"
API_HOST = os.environ.get("MINIMAX_API_HOST", "https://api.minimaxi.com").rstrip("/")
API_KEY = os.environ.get("MINIMAX_API_KEY", "").strip()
FFMPEG = shutil.which("ffmpeg")

SPEECH_SPECS = [
    {
        "id": "welcome",
        "voice_id": "female-shaonv",
        "speed": 0.96,
        "text": "同学们好，欢迎收听麓山梅溪湖实验中学「校园之声」广播站。<#0.4#>阳光正好，微风拂过红砖连廊，愿你在这里度过一段轻松愉快的校园时光。",
    },
    {
        "id": "break_time",
        "voice_id": "female-shaonv",
        "speed": 1.0,
        "text": "阳光大课间时间到了！<#0.35#>请同学们暂时放下书本，有序前往田径场与蓝红篮球场舒展身心，祝大家运动愉快！",
    },
    {
        "id": "evening",
        "voice_id": "female-shaonv",
        "speed": 0.92,
        "text": "晚风轻拂梅溪湖畔，今天的校园也染上了温柔的暮色。<#0.4#>祝同学们一路平安，明天校园见。",
    },
]

MUSIC_SPECS = [
    {
        "id": "luming_recital",
        "title": "鹿鸣·报告厅真钢独奏",
        "prompt": (
            "Solo acoustic concert grand piano instrumental, no vocals, no drums, no percussion, "
            "warm luminous Japanese-Chinese youth film piano recital, gentle C major and pentatonic "
            "flowing arpeggios, expressive touch, natural warm concert hall acoustics, peaceful sunlit school auditorium morning"
        ),
        "max_sec": 52,
    },
    {
        "id": "meixihu_radio_bgm",
        "title": "梅溪湖畔·午后电台",
        "prompt": (
            "Pure instrumental campus afternoon radio background music, no vocals, warm acoustic fingerstyle guitar, "
            "soft mellow upright piano, gentle airy light brush rhythm, breezy nostalgic lakeside high school sunset, "
            "uplifting, calm, clean studio mix"
        ),
        "max_sec": 52,
    },
]

SALAMANDER_BASE = "https://tonejs.github.io/audio/salamander"
PIANO_ANCHORS = [
    ("c2", 36, "C2.mp3"),
    ("a2", 45, "A2.mp3"),
    ("fs3", 54, "Fs3.mp3"),
    ("ds4", 63, "Ds4.mp3"),
    ("c5", 72, "C5.mp3"),
    ("a5", 81, "A5.mp3"),
    ("fs6", 90, "Fs6.mp3"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def post_json(endpoint: str, payload: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
    url = f"{API_HOST}{endpoint}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_ffmpeg(args: list[str]) -> None:
    if not FFMPEG:
        raise RuntimeError("ffmpeg not found in PATH")
    res = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {res.stderr.strip()}")


def generate_speech(tmp: Path) -> list[dict[str, Any]]:
    out_dir = AUDIO_ROOT / "broadcast"
    out_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for spec in SPEECH_SPECS:
        dest = out_dir / f"{spec['id']}.mp3"
        print(f"[speech] generating {spec['id']} via speech-2.8-hd ...")
        body = post_json(
            "/v1/t2a_v2",
            {
                "model": "speech-2.8-hd",
                "text": spec["text"],
                "stream": False,
                "voice_setting": {
                    "voice_id": spec["voice_id"],
                    "speed": spec["speed"],
                    "vol": 1.0,
                    "pitch": 0,
                },
                "audio_setting": {
                    "sample_rate": 32000,
                    "bitrate": 128000,
                    "format": "mp3",
                    "channel": 1,
                },
                "output_format": "hex",
            },
            timeout=60,
        )
        st = body.get("base_resp") or {}
        if st.get("status_code") != 0:
            raise RuntimeError(f"speech {spec['id']} failed: {st}")
        audio_hex = (body.get("data") or {}).get("audio")
        if not audio_hex:
            raise RuntimeError(f"speech {spec['id']} missing audio payload")

        raw_path = tmp / f"{spec['id']}_raw.mp3"
        raw_path.write_bytes(bytes.fromhex(audio_hex))
        run_ffmpeg([
            "-i", str(raw_path),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "24000", "-ac", "1", "-b:a", "64k",
            str(dest),
        ])
        size_kb = dest.stat().st_size / 1024
        digest = sha256_file(dest)
        print(f"  -> {dest.relative_to(ROOT)} ({size_kb:.1f} KiB, sha256={digest[:12]}...)")
        records.append({
            "path": dest.relative_to(ROOT).as_posix(),
            "source": "MiniMax Multimodal API (speech-2.8-hd)",
            "size": dest.stat().st_size,
            "sha256": digest,
        })
    return records


def generate_music(tmp: Path) -> list[dict[str, Any]]:
    out_dir = AUDIO_ROOT / "music"
    out_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    candidate_models = ["music-2.5+", "music-2.5", "music-2.0", "music-3.0", "music-1.5"]
    working_model: str | None = None

    for spec in MUSIC_SPECS:
        dest = out_dir / f"{spec['id']}.mp3"
        body: dict[str, Any] | None = None
        models_to_try = [working_model] if working_model else candidate_models

        for model in models_to_try:
            assert model is not None
            print(f"[music] generating {spec['id']} via {model} ...")
            payload: dict[str, Any] = {
                "model": model,
                "prompt": spec["prompt"],
                "is_instrumental": True,
                "output_format": "url",
                "audio_setting": {
                    "sample_rate": 44100,
                    "bitrate": 128000,
                    "format": "mp3",
                },
            }
            # Older music-2.0/1.5 may accept instrumental lyrics tag if is_instrumental unsupported
            if model in ("music-2.0", "music-1.5"):
                payload["lyrics"] = "[Instrumental]\n[Intro]\n[Verse]\n[Chorus]\n[Outro]"
            try:
                resp = post_json("/v1/music_generation", payload, timeout=240)
            except urllib.error.HTTPError as e:
                err_txt = e.read().decode("utf-8", "ignore")[:240]
                print(f"  [music] {model} HTTP {e.code}: {err_txt}")
                continue
            except Exception as e:
                print(f"  [music] {model} ERR: {e}")
                continue

            st = resp.get("base_resp") or {}
            if st.get("status_code") == 0 and (resp.get("data") or {}).get("audio"):
                working_model = model
                body = resp
                break
            print(f"  [music] {model} rejected: {st}")

        if not body or not working_model:
            print(f"  [WARN] music generation skipped for {spec['id']} (no supported model on key)")
            continue

        audio_val: str = body["data"]["audio"]
        raw_path = tmp / f"{spec['id']}_raw.mp3"
        if audio_val.startswith("http://") or audio_val.startswith("https://"):
            urllib.request.urlretrieve(audio_val, raw_path)
        else:
            raw_path.write_bytes(bytes.fromhex(audio_val))

        max_sec = int(spec["max_sec"])
        fade_out_start = max(10, max_sec - 3)
        run_ffmpeg([
            "-i", str(raw_path),
            "-t", str(max_sec),
            "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start}:d=2.8,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "32000", "-ac", "2", "-b:a", "96k",
            str(dest),
        ])
        size_kb = dest.stat().st_size / 1024
        digest = sha256_file(dest)
        print(f"  -> {dest.relative_to(ROOT)} ({size_kb:.1f} KiB, model={working_model}, sha256={digest[:12]}...)")
        records.append({
            "path": dest.relative_to(ROOT).as_posix(),
            "source": f"MiniMax Multimodal API ({working_model})",
            "size": dest.stat().st_size,
            "sha256": digest,
        })
    return records


def fetch_piano_anchors(tmp: Path) -> list[dict[str, Any]]:
    out_dir = AUDIO_ROOT / "piano"
    out_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for slug, midi, filename in PIANO_ANCHORS:
        dest = out_dir / f"{slug}.mp3"
        url = f"{SALAMANDER_BASE}/{filename}"
        print(f"[piano] fetching Yamaha C5 anchor {slug} (midi={midi}) from {url} ...")
        raw_path = tmp / filename
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "lsmxh-campus-audio-builder/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_path.write_bytes(resp.read())
        except Exception as e:
            print(f"  [WARN] could not fetch {url}: {e}")
            continue

        # Trim crisp 2.5s single-note decay & encode 64kbps mono (~19 KiB/note, ~135 KiB total!)
        run_ffmpeg([
            "-i", str(raw_path),
            "-t", "2.5",
            "-af", "afade=t=out:st=2.05:d=0.45,volume=1.15",
            "-ar", "32000", "-ac", "1", "-b:a", "64k",
            str(dest),
        ])
        size_kb = dest.stat().st_size / 1024
        digest = sha256_file(dest)
        print(f"  -> {dest.relative_to(ROOT)} ({size_kb:.1f} KiB, sha256={digest[:12]}...)")
        records.append({
            "path": dest.relative_to(ROOT).as_posix(),
            "source": f"Salamander Grand Piano V3 (Alexander Holm, CC-BY 3.0) {url}",
            "midi": midi,
            "size": dest.stat().st_size,
            "sha256": digest,
        })
    return records


def main() -> int:
    if not API_KEY:
        print("ERROR: MINIMAX_API_KEY is not set in environment.", file=sys.stderr)
        return 1
    if not FFMPEG:
        print("ERROR: ffmpeg not found in PATH.", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="lsmxh_audio_") as td:
        tmp = Path(td)
        all_records: list[dict[str, Any]] = []
        all_records.extend(generate_speech(tmp))
        all_records.extend(generate_music(tmp))
        all_records.extend(fetch_piano_anchors(tmp))

    manifest_path = ROOT / "data" / "audio-provenance.json"
    manifest_path.write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    total_kb = sum(r["size"] for r in all_records) / 1024
    print(f"\nDONE: {len(all_records)} audio files ready ({total_kb:.1f} KiB total).")
    print(f"Provenance saved to: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
