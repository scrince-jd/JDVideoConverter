# Just Dance Video Converter

A Windows desktop app (**PyQt6 + FFmpeg**) that batch-converts the `.mov` files rendered in **After Effects** to H.264 MP4, ready to edit in programs such as **VEGAS Pro**. I made it for my **Just Dance** mods, so it also handles 1920x1620 coach videos with an alpha mask. It encodes on the GPU with **NVIDIA NVENC**, or on the CPU with **x264**.

![Main window](docs/screenshot.png)

## Features

- Batch queue with drag and drop of files and folders, per-file status, log and cancel.
- Constant quality (CQ / CRF) or a target file size limit in MB.
- BT.709 output from ProRes, RGB and untagged HD sources, with Lanczos scaling. HDR sources are not tone-mapped.
- A keyframe every 25 frames by default and no B-frames, so the timeline is quick to scrub in an editor.
- Optional audio: AAC and MP3 are copied, and other formats, such as the PCM audio of After Effects, are converted to AAC 320 kbps.
- Optional resize with presets, and 30 → 25 fps conversion for 25 fps material exported at 30 fps.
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

## From After Effects to VEGAS Pro

1. Render from After Effects to `.mov`, for example ProRes 422 or 4444.
2. Drop the files, or the whole folder, on the app and start the conversion.
3. Import the `.mp4` files into VEGAS Pro.

Turn on **Include Audio** if the render has sound: it is off by default. H.264 has no transparency, so the alpha channel of a ProRes 4444 or Animation render is lost. Render the mask as a separate black and white video if you need it.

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

## Encoding settings

The FFmpeg command started from the one that **Topaz Video** uses, and was then modified for this workflow: a 25-frame keyframe interval, constant quality with variable bitrate, full-resolution multipass, a lower AQ strength, and BT.709 output. This project is not affiliated with Topaz Labs, Adobe, VEGAS or Ubisoft.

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

## License

Copyright (C) 2026 scrince. Released under the [GNU General Public License v3.0](LICENSE).
