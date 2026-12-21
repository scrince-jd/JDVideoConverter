"""FFmpeg / FFprobe helpers. No Qt here, so everything can be tested headless."""

import json
import os
import shutil
import subprocess
from typing import Dict, Iterable, List, Optional, Tuple

from core.config import DEFAULT_SETTINGS, SUPPORTED_EXTENSIONS

MIN_VIDEO_KBPS = 200
# After Effects writes PCM audio, which many editors and players cannot read in an MP4
COPY_AUDIO_CODECS = ("aac", "mp3")
AAC_KBPS = 320
SWS_FLAGS = "lanczos+accurate_rnd+full_chroma_int+full_chroma_inp"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_executable(name: str) -> Optional[str]:
    """Finds an executable in PATH or in the usual Windows install folders."""
    path = shutil.which(name)
    if path:
        return path

    if os.name == "nt":
        for folder in (r"C:\Program Files\ffmpeg\bin", r"C:\ffmpeg\bin", r"D:\ffmpeg\bin"):
            candidate = os.path.join(folder, f"{name}.exe")
            if os.path.isfile(candidate):
                return candidate
    return None


def probe_video_stream(file_path: str, ffprobe_exe: Optional[str]) -> Dict[str, object]:
    """
    Reads duration, dimensions, fps, pix_fmt and color_space with ffprobe.
    Returns zeros / empty strings when the file cannot be read.
    """
    meta: Dict[str, object] = {
        "duration": 0.0,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "pix_fmt": "",
        "color_space": "",
    }
    if not ffprobe_exe:
        return meta

    try:
        res = subprocess.run(
            [
                ffprobe_exe,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries",
                "stream=width,height,r_frame_rate,pix_fmt,color_space:format=duration",
                "-of", "json",
                file_path,
            ],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
        )
        data = json.loads(res.stdout)

        if "duration" in data.get("format", {}):
            meta["duration"] = float(data["format"]["duration"])

        if data.get("streams"):
            stream = data["streams"][0]
            meta["width"] = int(stream.get("width", 0))
            meta["height"] = int(stream.get("height", 0))
            meta["pix_fmt"] = str(stream.get("pix_fmt", "")).lower()
            meta["color_space"] = str(stream.get("color_space", "")).lower()
            num, _, den = stream.get("r_frame_rate", "0/1").partition("/")
            if den and float(den) != 0:
                meta["fps"] = float(num) / float(den)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return meta


def probe_audio(file_path: str, ffprobe_exe: Optional[str]) -> Tuple[str, int]:
    """
    Codec of the first audio track ("" without audio) and its bitrate in the output:
    AAC and MP3 are copied, anything else is encoded at AAC_KBPS.
    """
    try:
        res = subprocess.run(
            [
                ffprobe_exe or "ffprobe",
                "-v", "error",
                "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,bit_rate",
                "-of", "json",
                file_path,
            ],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
        )
        streams = json.loads(res.stdout).get("streams")
        if not streams:
            return "", 0
        codec = streams[0].get("codec_name", "unknown")
        if codec in COPY_AUDIO_CODECS:
            return codec, int(streams[0].get("bit_rate", AAC_KBPS * 1000)) // 1000 + 1
        return codec, AAC_KBPS
    except (OSError, ValueError, subprocess.SubprocessError):
        return "unknown", AAC_KBPS


def is_rgb_pix_fmt(pix_fmt: str) -> bool:
    """Returns True when the FFmpeg pixel format holds RGB/GBR data."""
    return pix_fmt.startswith(("rgb", "bgr", "argb", "abgr", "gbr", "0rgb", "0bgr"))


def expand_video_paths(paths: Iterable[str]) -> List[str]:
    """Turns a mix of files and folders into a flat list of supported videos."""
    videos = []
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs.sort()
                videos.extend(os.path.join(root, name) for name in sorted(names))
        else:
            videos.append(path)
    return [
        v for v in videos
        if os.path.splitext(v)[1].lower() in SUPPORTED_EXTENSIONS and os.path.isfile(v)
    ]


def _path_key(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def plan_output_paths(inputs: List[str], output_dir: str) -> List[str]:
    """
    Picks one .mp4 path per input. An output never lands on a source video of the
    batch, nor on the output of another one (a.mov and a.webm, for example).
    """
    taken = {_path_key(p) for p in inputs}
    outputs = []
    for path in inputs:
        base = os.path.splitext(os.path.basename(path))[0]
        candidate = os.path.join(output_dir, f"{base}.mp4")
        n = 1
        while _path_key(candidate) in taken:
            suffix = "_converted" if n == 1 else f"_converted{n}"
            candidate = os.path.join(output_dir, f"{base}{suffix}.mp4")
            n += 1
        taken.add(_path_key(candidate))
        outputs.append(candidate)
    return outputs


def size_cap_bitrate_kbps(duration: float, target_mb: float, audio_kbps: int = 0) -> int:
    """
    Average video bitrate that keeps a file of this duration under target_mb.
    MIN_VIDEO_KBPS means that the limit may be impossible to meet.
    """
    safe_target_mb = max(target_mb - 25, target_mb * 0.95)
    video_bits = safe_target_mb * 1024 * 1024 * 8 - audio_kbps * 1000 * duration
    # build_ffmpeg_cmd() allows a 2 second rate buffer on top of the average
    return max(int(video_bits / (duration + 2) / 1000), MIN_VIDEO_KBPS)


def _color_scale_options(meta: Dict[str, object]) -> str:
    """Options for the scale filter so the output is always BT.709, TV range."""
    options = f"out_color_matrix=bt709:out_range=tv:flags={SWS_FLAGS}"
    is_hd = int(meta.get("width", 0)) >= 1280 or int(meta.get("height", 0)) >= 720
    untagged = meta.get("color_space", "") in ("", "unknown")
    if untagged and is_hd and not is_rgb_pix_fmt(str(meta.get("pix_fmt", ""))):
        # Untagged HD YUV is BT.709 in practice; FFmpeg would assume BT.601.
        options = f"in_color_matrix=bt709:{options}"
    return options


def build_ffmpeg_cmd(
    ffmpeg_exe: str,
    input_file: str,
    output_file: str,
    settings: dict,
    meta: Dict[str, object],
    target_bitrate_kbps: Optional[int] = None,
) -> List[str]:
    """Builds the encode command. target_bitrate_kbps replaces the CQ/CRF quality."""
    encoder = settings.get("encoder", "h264_nvenc")
    quality = str(settings.get("qp", DEFAULT_SETTINGS["qp"]))

    cmd = [
        ffmpeg_exe,
        "-v", "error",
        "-nostdin",
        "-i", input_file,
        "-sws_flags", SWS_FLAGS,
        "-map", "0:v:0",
        "-c:v", encoder,
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-color_range", "tv",
        "-g", str(settings.get("keyframes", DEFAULT_SETTINGS["keyframes"])),
        "-profile:v", "high",
        "-bf", "0",
    ]

    if encoder == "h264_nvenc":
        cmd += [
            "-preset", "p7",
            "-tune", "hq",
            "-multipass", "fullres",
            "-rc-lookahead", "20",
            "-spatial_aq", "1",
            "-aq-strength", "8",
            "-rc", "vbr",
        ]
    else:
        cmd += ["-preset", "slow"]

    if target_bitrate_kbps is not None:
        # maxrate above the average would eat the margin of size_cap_bitrate_kbps()
        cmd += [
            "-b:v", f"{target_bitrate_kbps}k",
            "-maxrate", f"{target_bitrate_kbps}k",
            "-bufsize", f"{target_bitrate_kbps * 2}k",
        ]
    elif encoder == "h264_nvenc":
        cmd += ["-cq", quality, "-b:v", "0"]
    else:
        cmd += ["-crf", quality]

    # Filters: BT.709 conversion, optional resize and 30→25 fps
    scale = _color_scale_options(meta)
    if settings.get("resize"):
        # YUV420p and NVENC need even dimensions
        w = max(2, int(settings.get("width", 1920)) // 2 * 2)
        h = max(2, int(settings.get("height", 1080)) // 2 * 2)
        filters = [f"scale={w}:{h}:{scale}", "setsar=1"]
    else:
        filters = [f"scale={scale}"]
    if settings.get("decimate"):
        # From 30 fps, drop the repeated frame of every 6. fps=25 picks frames by time
        # only, so depending on the export it could drop real ones instead.
        is_30 = 29.9 < float(meta.get("fps", 0)) < 30.1
        filters.append("decimate=cycle=6" if is_30 else "fps=25")
    # The encoder options above do not replace tags that come from the source
    filters.append("setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    cmd += ["-vf", ",".join(filters)]

    if settings.get("audio"):
        cmd += ["-map", "0:a:0?"]
        if meta.get("audio_codec") in COPY_AUDIO_CODECS:
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:a", "aac", "-b:a", f"{AAC_KBPS}k"]
    else:
        cmd.append("-an")

    cmd += [
        "-map_metadata", "0",
        "-map_metadata:s:v", "0:s:v",
        "-movflags", "+use_metadata_tags+write_colr+faststart",
    ]
    if settings.get("decimate"):
        cmd += ["-r", "25"]
    else:
        cmd += ["-fps_mode:v", "passthrough"]

    return cmd + ["-y", output_file]


def ffmpeg_error_lines(stderr: str) -> List[str]:
    """Lines printed by "ffmpeg -v error". The first one is normally the cause."""
    lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
    return lines or ["Unknown error"]
