"""Runs the real window and real FFmpeg encodes on tiny generated clips."""

import glob
import json
import os
import subprocess
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

from core.config import DEFAULT_SETTINGS, SETTINGS_VERSION
from core.ffmpeg import find_executable, probe_audio, probe_video_stream
from ui.main_window import VideoConverterWindow

FFMPEG, FFPROBE = find_executable("ffmpeg"), find_executable("ffprobe")


def make_clip(path, seconds=1, size="320x240", rate=25, codec=("-c:v", "mpeg4")):
    subprocess.run(
        [FFMPEG, "-v", "error", "-nostdin", "-f", "lavfi",
         "-i", f"testsrc2=s={size}:r={rate}:d={seconds}", *codec, "-y", path],
        check=True,
    )


def nvenc_works():
    return FFMPEG and subprocess.run(
        [FFMPEG, "-v", "quiet", "-nostdin", "-f", "lavfi", "-i", "color=s=640x360:d=0.2",
         "-c:v", "h264_nvenc", "-f", "null", "-"],
    ).returncode == 0


@unittest.skipUnless(FFMPEG and FFPROBE, "FFmpeg is not installed")
class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = os.path.join(tmp.name, "niño & ñandú 日本")
        self.out = os.path.join(tmp.name, "out")
        os.mkdir(self.src)
        self.ini = os.path.join(tmp.name, "settings.ini")
        self.win = self.new_window()
        self.win.out_dir_edit.setText(self.out)
        self.win.encoder_combo.setCurrentIndex(1)  # CPU, works on every machine
        # Never open a real dialog; tests that expect one replace this answer
        self.win._confirm_overwrite = mock.Mock(return_value=True)

    def new_window(self):
        return VideoConverterWindow(QSettings(self.ini, QSettings.Format.IniFormat))

    def clip(self, name, **kwargs):
        path = os.path.join(self.src, name)
        make_clip(path, **kwargs)
        return path

    def wait(self, condition, timeout=30):
        end = time.monotonic() + timeout
        while not condition():
            self.assertLess(time.monotonic(), end, "timed out")
            self.app.processEvents()
            time.sleep(0.005)

    def convert(self):
        self.win._start_conversion()
        self.wait(self.win.start_btn.isEnabled)

    def status(self, row):
        return self.win.table.item(row, 4).text()

    def test_converts_a_dropped_folder(self):
        self.clip("a.mov")
        self.clip("b.mkv")
        self.win._add_paths([self.src])
        self.assertEqual(self.win.table.item(0, 1).text(), "320x240")
        self.convert()
        self.assertIn("Done", self.status(0))
        self.assertIn("Done", self.status(1))
        self.assertEqual(sorted(os.listdir(self.out)), ["a.mp4", "b.mp4"])
        meta = probe_video_stream(os.path.join(self.out, "a.mp4"), FFPROBE)
        self.assertEqual((meta["pix_fmt"], meta["color_space"]), ("yuv420p", "bt709"))

    def test_same_names_and_same_folder_keep_every_video(self):
        for name in ("a.mov", "a.mkv", "a.mp4"):
            self.clip(name)
        before = os.path.getsize(os.path.join(self.src, "a.mp4"))
        self.win.out_dir_edit.setText(self.src)
        self.win._add_paths([self.src])
        self.convert()
        self.assertEqual(len(os.listdir(self.src)), 6)
        self.assertEqual(os.path.getsize(os.path.join(self.src, "a.mp4")), before)

    def test_failed_encode_keeps_previous_output(self):
        os.mkdir(self.out)
        old = os.path.join(self.out, "bad.mp4")
        with open(old, "w") as f:
            f.write("previous")
        bad = os.path.join(self.src, "bad.mov")
        with open(bad, "w") as f:
            f.write("not a video")
        self.win._add_paths([bad, self.clip("good.mov")])
        self.convert()
        self.assertIn("Failed", self.status(0))
        self.assertIn("Done", self.status(1))
        self.assertEqual(sorted(os.listdir(self.out)), ["bad.mp4", "good.mp4"])
        with open(old) as f:
            self.assertEqual(f.read(), "previous")

    def test_existing_output_needs_confirmation(self):
        self.win._add_paths([self.clip("a.mov")])
        self.convert()
        self.win._confirm_overwrite.assert_not_called()
        self.win._confirm_overwrite.return_value = False
        before = os.stat(os.path.join(self.out, "a.mp4")).st_mtime_ns
        self.win._start_conversion()
        self.assertTrue(self.win.start_btn.isEnabled())
        self.assertEqual(os.stat(os.path.join(self.out, "a.mp4")).st_mtime_ns, before)

    def test_existing_part_file_is_kept(self):
        part = self.clip("a.part.mp4")
        size = os.path.getsize(part)
        self.win.out_dir_edit.setText(self.src)
        self.win._add_paths([self.clip("a.mov")])
        self.convert()
        self.assertEqual(sorted(os.listdir(self.src)), ["a.mov", "a.mp4", "a.part.mp4"])
        self.assertEqual(os.path.getsize(part), size)

    @unittest.skipUnless(os.name == "nt", "Windows file locking")
    def test_output_in_use_keeps_the_new_encode(self):
        os.mkdir(self.out)
        self.win._add_paths([self.clip("a.mov")])
        with open(os.path.join(self.out, "a.mp4"), "w") as f:
            f.write("previous")
            f.flush()
            self.convert()
        self.assertIn("Done", self.status(0))
        self.assertEqual(len(os.listdir(self.out)), 2)
        self.assertFalse(glob.glob(os.path.join(self.out, "*.part.mp4")))

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_source_is_safe_through_a_junction(self):
        source = self.clip("a.mp4")
        size = os.path.getsize(source)
        link = self.src + "_link"
        subprocess.run(["cmd", "/c", "mklink", "/J", link, self.src], check=True, capture_output=True)
        self.addCleanup(os.rmdir, link)
        self.win.out_dir_edit.setText(link)
        self.win._add_paths([source])
        self.convert()
        self.assertEqual(os.path.getsize(source), size)
        self.assertEqual(sorted(os.listdir(self.src)), ["a.mp4", "a_converted.mp4"])

    def test_error_shows_the_cause(self):
        path = os.path.join(self.src, "a.mov")
        with open(path, "w") as f:
            f.write("not a video")
        self.win._add_paths([path])
        self.convert()
        self.assertIn("moov atom not found", self.status(0))

    def test_after_effects_render(self):
        """ProRes 4444 with alpha and PCM audio, as rendered by After Effects."""
        self.win._add_paths([self.clip("ae.mov", codec=(
            "-f", "lavfi", "-i", "sine=r=48000:d=1", "-c:a", "pcm_s16le",
            "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"))])
        self.win.audio_cb.setChecked(True)
        self.convert()
        out = os.path.join(self.out, "ae.mp4")
        self.assertEqual(probe_audio(out, FFPROBE)[0], "aac")
        self.assertEqual(probe_video_stream(out, FFPROBE)["pix_fmt"], "yuv420p")

    def test_aac_is_copied(self):
        path = self.clip("a.mov", codec=(
            "-f", "lavfi", "-i", "sine=r=48000:d=1", "-c:v", "mjpeg", "-c:a", "aac", "-b:a", "64k"))
        self.win._add_paths([path])
        self.win.audio_cb.setChecked(True)
        self.convert()

        def audio_hash(p):
            return subprocess.run([FFMPEG, "-v", "error", "-i", p, "-map", "0:a", "-c", "copy",
                                   "-f", "md5", "-"], check=True, capture_output=True).stdout

        self.assertEqual(audio_hash(os.path.join(self.out, "a.mp4")), audio_hash(path))

    def test_every_real_frame_survives_30_to_25(self):
        for rounding in ("near", "up", "down", "zero"):
            path = self.clip(f"{rounding}.mov", seconds=4, codec=(
                "-vf", f"fps=30:round={rounding}", "-c:v", "libx264", "-qp", "0"))
            self.win._add_paths([path])
        self.win.decimate_cb.setChecked(True)
        self.win.qp_slider.setValue(1)
        self.convert()
        for rounding in ("near", "up", "down", "zero"):
            frames = subprocess.run(
                [FFMPEG, "-v", "error", "-i", os.path.join(self.out, f"{rounding}.mp4"),
                 "-vf", "mpdecimate=max=0:hi=200:lo=100:frac=0.01", "-f", "framemd5", "-"],
                check=True, capture_output=True, text=True,
            ).stdout.splitlines()
            count = sum(not line.startswith("#") for line in frames)
            self.assertGreaterEqual(count, 99, rounding)

    def test_output_is_fully_tagged_bt709(self):
        self.win._add_paths([self.clip("a.mov", codec=("-c:v", "qtrle"))])
        self.convert()
        res = subprocess.run(
            [FFPROBE, "-v", "error", "-show_streams", "-of", "json", os.path.join(self.out, "a.mp4")],
            check=True, capture_output=True, text=True,
        )
        stream = json.loads(res.stdout)["streams"][0]
        for tag in ("color_space", "color_transfer", "color_primaries"):
            self.assertEqual(stream.get(tag), "bt709", tag)
        self.assertEqual(stream["color_range"], "tv")

    def test_folder_without_write_permission(self):
        user = os.environ["USERNAME"]
        os.makedirs(self.out, exist_ok=True)
        subprocess.run(["icacls", self.out, "/deny", f"{user}:(W)"], check=True, capture_output=True)
        self.addCleanup(subprocess.run, ["icacls", self.out, "/remove:d", user], capture_output=True)
        self.win._add_paths([self.clip("a.mov")])
        self.convert()
        self.assertIn("Failed", self.status(0))

    def test_cancel_leaves_no_files(self):
        self.win._add_paths([self.clip("long.mov", seconds=20, size="1920x1080"), self.clip("b.mov")])
        self.win._start_conversion()
        self.assertFalse(self.win.remove_btn.isEnabled())
        self.assertFalse(self.win.clear_btn.isEnabled())
        self.assertFalse(self.win.add_files_btn.isEnabled())
        self.assertFalse(self.win.acceptDrops())
        self.wait(lambda: glob.glob(os.path.join(self.out, "long.*.part.mp4")))
        self.win._cancel_conversion()
        self.wait(self.win.start_btn.isEnabled)
        self.assertEqual([self.status(0), self.status(1)], ["⏹ Cancelled"] * 2)
        self.assertEqual(os.listdir(self.out), [])
        self.assertTrue(self.win.remove_btn.isEnabled())

    def test_size_cap(self):
        noise = ("-vf", "noise=alls=60:allf=t", "-c:v", "mjpeg", "-q:v", "2")
        self.win._add_paths([self.clip("noisy.mov", seconds=12, size="1280x720", codec=noise)])
        self.win.cap_size_cb.setChecked(True)
        self.win.cap_mb_spin.setValue(10)
        self.convert()
        size = os.path.getsize(os.path.join(self.out, "noisy.mp4")) / 1024**2
        self.assertTrue(7 < size <= 10, size)

    def test_size_cap_counts_pcm_audio(self):
        path = self.clip("pcm.mov", seconds=20, size="1280x720", codec=(
            "-f", "lavfi", "-i", "anoisesrc=r=48000:d=20", "-ac", "2", "-c:a", "pcm_s24le",
            "-vf", "noise=alls=60:allf=t", "-c:v", "mjpeg", "-q:v", "2"))
        self.win._add_paths([path])
        self.win.audio_cb.setChecked(True)
        self.win.cap_size_cb.setChecked(True)
        self.win.cap_mb_spin.setValue(15)
        self.convert()
        self.assertLessEqual(os.path.getsize(os.path.join(self.out, "pcm.mp4")) / 1024**2, 15)

    def test_resize_and_30_to_25_fps(self):
        self.win._add_paths([self.clip("a.mov", seconds=2, rate=30)])
        self.win.resize_cb.setChecked(True)
        self.win.width_spin.setValue(201)
        self.win.height_spin.setValue(101)
        self.win.decimate_cb.setChecked(True)
        self.convert()
        meta = probe_video_stream(os.path.join(self.out, "a.mp4"), FFPROBE)
        self.assertEqual((meta["width"], meta["height"], meta["fps"]), (200, 100, 25.0))

    def test_best_quality_works_on_cpu(self):
        self.win._add_paths([self.clip("a.mov")])
        self.win.qp_slider.setValue(0)
        self.convert()
        self.assertIn("Done", self.status(0))

    @unittest.skipUnless(nvenc_works(), "NVENC is not available")
    def test_nvenc(self):
        self.win.encoder_combo.setCurrentIndex(0)
        self.win._add_paths([self.clip("a.mov")])
        self.convert()
        self.assertIn("Done", self.status(0))

    def test_settings_are_remembered(self):
        self.win.qp_slider.setValue(30)
        self.win.close()
        again = self.new_window()
        self.assertEqual(again.qp_slider.value(), 30)
        self.assertEqual(again.encoder_combo.currentIndex(), 1)

    def test_old_settings_move_to_new_defaults(self):
        old = QSettings(self.ini, QSettings.Format.IniFormat)
        old.setValue("settings_version", SETTINGS_VERSION - 1)
        old.setValue("qp", 18)
        old.setValue("output_dir", self.out)
        old.sync()
        win = self.new_window()
        self.assertEqual(win.qp_slider.value(), DEFAULT_SETTINGS["qp"])
        self.assertEqual(win.out_dir_edit.text(), self.out)

    def test_damaged_settings_do_not_block_the_start(self):
        for key, bad in (("qp", "abc"), ("keyframes", "99999999999"), ("geometry", "xx"),
                         ("settings_version", "")):
            ini = QSettings(self.ini, QSettings.Format.IniFormat)
            ini.clear()
            ini.setValue("settings_version", SETTINGS_VERSION)
            ini.setValue(key, bad)
            ini.sync()
            win = self.new_window()
            self.assertEqual(win.qp_slider.value(), DEFAULT_SETTINGS["qp"], key)

    def test_defaults_reset_the_preset(self):
        self.win.preset_combo.setCurrentIndex(3)
        self.win.preset_combo.activated.emit(3)
        self.assertEqual(self.win.height_spin.value(), 1620)
        self.win._reset_to_defaults()
        self.assertEqual((self.win.preset_combo.currentIndex(), self.win.height_spin.value()), (0, 1080))

    def test_log_escapes_html(self):
        self.win._log("a <b>& c</b>")
        self.assertIn("a <b>& c</b>", self.win.log_console.toPlainText())


if __name__ == "__main__":
    unittest.main()
