# Just Dance Video Converter

A Windows desktop app (**PyQt6 + FFmpeg**) that batch-converts videos to H.264 MP4 with settings suited to **Just Dance** modding, such as 1920x1620 coach videos with an alpha mask. It encodes on the GPU with **NVIDIA NVENC**, or on the CPU with **x264**.

![Main window](docs/screenshot.png)

## Features

- Batch queue with drag and drop of files and folders, per-file status, log and cancel.
- Constant quality (CQ / CRF) or a target file size limit in MB.
- BT.709 output from ProRes, RGB and untagged HD sources, with Lanczos scaling. HDR sources are not tone-mapped.
- Fixed keyframe interval (25 frames by default) and no B-frames.
- Optional resize with presets, audio copy, and 30 → 25 fps conversion for 25 fps material exported at 30 fps.
- Videos in the queue are never overwritten, and a cancelled or failed encode leaves no broken file. The app asks before it replaces a file in the output folder.
- Options and output folder are remembered.

Input formats: `.mov` `.webm` `.mp4` `.mkv` `.avi` `.flv` `.m4v` `.wmv` `.ts`

## Requirements

- Windows 10 or 11 with Python 3.9 or newer
- [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) 5.1 or newer (`ffmpeg` and `ffprobe` in `PATH`)
- An NVIDIA GPU for NVENC. Without one, choose **CPU Software (libx264)** in *Engine*.

## Install and run

1. Download or clone this repository.
2. Run `install_dependencies.bat` once.
3. Start the app with `run.bat`.

Or from a terminal:

```
py -m pip install -r requirements.txt
py main.py
```

## Choosing the quality

Lower numbers mean better quality and bigger files. The default is **21**.

| Value | Use |
|---|---|
| 1–16 | Near lossless, large files |
| 17–21 | High quality, recommended |
| 22–27 | Smaller files |
| 28–51 | Low quality |

The output is 8-bit 4:2:0 video. Colored edges can look slightly softer than in a ProRes 4:2:2 or 4:4:4 source at any quality value.

### The MP4 looks blurrier than the MOV in MPC-HC

This can be the player and not the file. MPC Video Renderer may scale hardware-decoded MP4 video with the softer D3D11 video processor, while it scales ProRes with shaders. In the MPC Video Renderer settings, turn off **NV12** under *Use D3D11 Video Processor for*, then compare again. `Ctrl+J` shows which scaler is active.

## Project layout

```
main.py             entry point
core/config.py      default options
core/ffmpeg.py      FFmpeg commands, probing and output names (no GUI code)
ui/main_window.py   window
ui/worker.py        background conversion thread
ui/theme.py         dark theme
tests/              automated tests
```

Run the tests with `py -m unittest`. They encode tiny generated clips and do not touch your saved options.
