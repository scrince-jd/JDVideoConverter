"""Background thread that runs the FFmpeg encodes one after another."""

import os
import subprocess
import tempfile
import threading
from typing import List, Optional, Tuple

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from core.ffmpeg import (
    CREATE_NO_WINDOW,
    MIN_VIDEO_KBPS,
    build_ffmpeg_cmd,
    ffmpeg_error_lines,
    plan_output_paths,
    probe_audio,
    probe_video_stream,
    size_cap_bitrate_kbps,
)


class VideoConvertWorker(QThread):
    log_signal = pyqtSignal(str, str)  # (text, color)
    file_started = pyqtSignal(int, str)  # (row, filename)
    file_finished = pyqtSignal(int, str, bool, str)  # (row, filename, success, message)
    overall_progress = pyqtSignal(int, int)  # (current, total)
    all_finished = pyqtSignal(int, int, int)  # (succeeded, failed, cancelled)

    def __init__(
        self,
        files: List[Tuple[int, str]],  # (row, file_path)
        output_dir: str,
        settings: dict,
        ffmpeg_exe: str,
        ffprobe_exe: str,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.files = files
        self.output_dir = output_dir
        self.settings = settings
        self.ffmpeg_exe = ffmpeg_exe
        self.ffprobe_exe = ffprobe_exe
        self._lock = threading.Lock()
        self._is_cancelled = False
        self._process: Optional[subprocess.Popen] = None

    def cancel(self):
        """Stops the batch and kills the running FFmpeg process."""
        with self._lock:
            self._is_cancelled = True
            if self._process:
                self._process.kill()

    def run(self):
        total = len(self.files)
        succeeded = failed = cancelled = 0
        self._log_header(total)
        outputs = plan_output_paths([path for _, path in self.files], self.output_dir)

        for idx, ((row, file_path), out_path) in enumerate(zip(self.files, outputs)):
            name = os.path.basename(file_path)
            if self._is_cancelled:
                self.file_finished.emit(row, name, False, "Cancelled")
                cancelled += 1
                continue

            self.overall_progress.emit(idx, total)
            self.file_started.emit(row, name)
            self.log_signal.emit(f"\n▶ [{idx + 1}/{total}] Encoding: {name}", "#38bdf8")

            try:
                error, out_path = self._convert(file_path, out_path)
            except Exception as e:
                error = str(e) or type(e).__name__

            if error is None:
                size_mb = os.path.getsize(out_path) / (1024 * 1024)
                out_name = os.path.basename(out_path)
                self.log_signal.emit(f"  ✓ Finished: {out_name} ({size_mb:.2f} MB)", "#4ade80")
                self.file_finished.emit(row, out_name, True, f"{size_mb:.1f} MB")
                succeeded += 1
            elif self._is_cancelled:
                self.log_signal.emit("⏹ Batch conversion cancelled by user.", "#f87171")
                self.file_finished.emit(row, name, False, "Cancelled")
                cancelled += 1
            else:
                self.log_signal.emit(f"  ✗ Error encoding {name}: {error}", "#f87171")
                self.file_finished.emit(row, name, False, error)
                failed += 1

        if not cancelled:
            self.overall_progress.emit(total, total)
        self._log_footer(succeeded, failed, cancelled)
        self.all_finished.emit(succeeded, failed, cancelled)

    def _convert(self, file_path: str, out_path: str) -> Tuple[Optional[str], str]:
        """Encodes one file. Returns (error or None, path of the result)."""
        meta = probe_video_stream(file_path, self.ffprobe_exe)
        audio_kbps = 0
        if self.settings.get("audio"):
            meta["audio_codec"], audio_kbps = probe_audio(file_path, self.ffprobe_exe)
        bitrate = self._size_cap_bitrate(meta, audio_kbps) if self.settings.get("cap_size") else None

        # Encode to a new temporary file, so a cancelled or failed encode never leaves a
        # broken .mp4 behind nor destroys the previous version of the output.
        base = os.path.splitext(out_path)[0]
        fd, part_path = tempfile.mkstemp(
            prefix=os.path.basename(base) + ".", suffix=".part.mp4", dir=self.output_dir
        )
        os.close(fd)
        try:
            cmd = build_ffmpeg_cmd(
                self.ffmpeg_exe, file_path, part_path, self.settings, meta, bitrate
            )
            with self._lock:
                if self._is_cancelled:
                    return "Cancelled", out_path
                self._process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                )
            _, stderr = self._process.communicate()
            if self._process.returncode != 0:
                lines = ffmpeg_error_lines(stderr)
                if not self._is_cancelled:
                    for line in lines[:8]:
                        self.log_signal.emit(f"    {line}", "#94a3b8")
                return lines[0], out_path
            try:
                os.replace(part_path, out_path)
            except OSError:
                # The previous version is probably open in a player: keep both
                out_path = part_path.replace(".part.mp4", ".mp4")
                os.rename(part_path, out_path)
                self.log_signal.emit(
                    "  ↳ The previous file is in use, so the new one was saved with another name",
                    "#fbbf24",
                )
            return None, out_path
        finally:
            with self._lock:
                self._process = None
            if os.path.exists(part_path):
                os.remove(part_path)

    def _size_cap_bitrate(self, meta: dict, audio_kbps: int) -> int:
        duration = float(meta["duration"])
        if duration <= 0:
            self.log_signal.emit(
                "  ↳ Unable to read duration, falling back to 2500 kbps (size not guaranteed)",
                "#fbbf24",
            )
            return 2500
        target_mb = self.settings["cap_size_mb"]
        kbps = size_cap_bitrate_kbps(duration, target_mb, audio_kbps)
        if kbps == MIN_VIDEO_KBPS:
            self.log_signal.emit("  ↳ The size limit is too low and may not be met", "#fbbf24")
        self.log_signal.emit(
            f"  ↳ Size cap target: ~{kbps} kbps (Duration: {duration:.1f}s, Target: {target_mb} MB)",
            "#94a3b8",
        )
        return kbps

    def _log_header(self, total: int):
        s = self.settings
        label = "CQ" if s["encoder"] == "h264_nvenc" else "CRF"
        quality = f"{s['cap_size_mb']} MB cap" if s.get("cap_size") else f"{label} {s['qp']}"
        self.log_signal.emit("=" * 56, "#e94560")
        self.log_signal.emit(f"🚀 STARTING BATCH CONVERSION — {total} item(s)", "#5eead4")
        self.log_signal.emit(
            f"Encoder: {s['encoder']} | Quality: {quality} | Color: BT.709 (Lanczos) | "
            f"GOP: {s['keyframes']} | "
            f"Audio: {'Yes' if s.get('audio') else 'No'} | "
            f"Decimate (30→25): {'On' if s.get('decimate') else 'Off'}",
            "#94a3b8",
        )
        self.log_signal.emit("=" * 56, "#e94560")

    def _log_footer(self, succeeded: int, failed: int, cancelled: int):
        text = f"{succeeded} succeeded, {failed} failed"
        if cancelled:
            text += f", {cancelled} cancelled"
        self.log_signal.emit("\n" + "=" * 56, "#e94560")
        self.log_signal.emit(
            f"🏁 BATCH {'CANCELLED' if cancelled else 'COMPLETED'} — {text}",
            "#fbbf24" if failed or cancelled else "#4ade80",
        )
        self.log_signal.emit("=" * 56, "#e94560")
