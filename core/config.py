"""Recommended defaults and supported formats."""

APP_VERSION = "1.1.0"

# Raise this number when DEFAULT_SETTINGS changes: on the next start the saved
# encoding options are replaced once by the new defaults (the output folder and
# the window geometry are kept).
SETTINGS_VERSION = 4

DEFAULT_SETTINGS = {
    "encoder_index": 0,      # 0 = NVIDIA NVENC GPU (h264_nvenc), 1 = CPU (libx264)
    "qp": 21,                # CQ (NVENC VBR) / CRF (x264)
    "cap_size": False,       # Off by default to avoid bitrate starvation
    "cap_size_mb": 500,
    "keyframes": 25,         # 1 sec @ 25 fps
    "resize": False,
    "width": 1920,
    "height": 1080,
    "audio": False,
    "decimate": False,
}

# 0 is left out on purpose: libx264 refuses CRF 0 with the High profile, and
# NVENC gives the same result for CQ 0 and CQ 1.
MIN_QUALITY = 1
MAX_QUALITY = 51

SUPPORTED_EXTENSIONS = {
    ".mov", ".webm", ".mp4", ".mkv", ".avi", ".flv", ".m4v", ".wmv", ".ts"
}
