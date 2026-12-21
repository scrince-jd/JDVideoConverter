# Changelog

## v1.1.1

- Fixed: converting to an output folder without write permission never ended, and Cancel did nothing. It now shows the error.

## v1.1.0

- PCM audio, as in After Effects renders, is converted to AAC. It was copied into the MP4, which many editors and players cannot read. AAC and MP3 are still copied.
- The README explains the After Effects to VEGAS Pro workflow and where the encoding settings come from.

## v1.0.0

First release as a standalone project. Compared with the original `simplified_video_converter.py` script:

- **Quality:** NVENC uses variable bitrate with constant quality (CQ 21), full-resolution multipass and AQ strength 8, instead of constant QP 18.
- **Color:** the output is always converted to and tagged as BT.709 TV range. RGB sources were converted with the BT.601 matrix before.
- **Scaling:** Lanczos instead of spline.
- **Interface:** *Defaults* button and wider number fields.
- **30 → 25 fps:** from 30 fps sources, the repeated frame of every 6 is removed. Before, frames were picked by time and some real ones could be lost.
- Removed the dependency on `jd_config`. The output folder starts empty and is remembered once chosen.

Fixed:

- Dropping a folder on the window did nothing.
- Two sources with the same name (`a.mov` and `a.webm`) overwrote each other, and an output could overwrite a video that was still in the queue.
- Files that already existed in the output folder were replaced without asking.
- Errors showed only "Conversion failed!" instead of the cause.
- *Defaults* and the resize presets could get out of step.
- Cancelling left a broken `.mp4` in the output folder.
- Removing rows during a conversion showed the status on the wrong file.
- Quality 0 always failed on the CPU encoder. The slider now starts at 1.
- The size limit left too little margin and could be exceeded with very detailed videos or uncompressed audio.
