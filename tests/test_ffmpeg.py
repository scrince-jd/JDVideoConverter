import os
import tempfile
import unittest

from core.ffmpeg import (
    build_ffmpeg_cmd,
    expand_video_paths,
    ffmpeg_error_lines,
    plan_output_paths,
    size_cap_bitrate_kbps,
)

HD_TAGGED = {"width": 1920, "height": 1620, "pix_fmt": "yuv422p10le", "color_space": "bt709"}


def build(meta=HD_TAGGED, bitrate=None, **settings):
    return build_ffmpeg_cmd("ffmpeg", "in.mov", "out.mp4", settings, meta, bitrate)


def value(cmd, option):
    return cmd[cmd.index(option) + 1]


class CommandTests(unittest.TestCase):
    def test_nvenc_defaults(self):
        cmd = build(encoder="h264_nvenc")
        self.assertEqual(value(cmd, "-rc"), "vbr")
        self.assertEqual(value(cmd, "-cq"), "21")
        self.assertEqual(value(cmd, "-b:v"), "0")
        self.assertEqual(value(cmd, "-multipass"), "fullres")
        self.assertEqual(value(cmd, "-aq-strength"), "8")
        self.assertEqual(value(cmd, "-bf"), "0")
        self.assertEqual(value(cmd, "-g"), "25")
        self.assertIn("-an", cmd)
        self.assertEqual(cmd[-1], "out.mp4")

    def test_x264_uses_crf_and_no_nvenc_options(self):
        cmd = build(encoder="libx264", qp=18)
        self.assertEqual(value(cmd, "-crf"), "18")
        for option in ("-cq", "-rc", "-multipass", "-spatial_aq"):
            self.assertNotIn(option, cmd)

    def test_bitrate_replaces_quality(self):
        for encoder in ("h264_nvenc", "libx264"):
            cmd = build(encoder=encoder, bitrate=1000)
            self.assertEqual(value(cmd, "-b:v"), "1000k")
            self.assertEqual(value(cmd, "-maxrate"), "1000k")
            self.assertNotIn("-cq", cmd)
            self.assertNotIn("-crf", cmd)

    def test_input_matrix_is_forced_only_for_untagged_hd_yuv(self):
        self.assertNotIn("in_color_matrix", value(build(), "-vf"))
        untagged = {**HD_TAGGED, "color_space": ""}
        self.assertIn("in_color_matrix=bt709", value(build(untagged), "-vf"))
        rgb = {**untagged, "pix_fmt": "gbrp"}
        self.assertNotIn("in_color_matrix", value(build(rgb), "-vf"))
        sd = {**untagged, "width": 640, "height": 480}
        self.assertNotIn("in_color_matrix", value(build(sd), "-vf"))

    def test_resize_is_always_even(self):
        self.assertIn("scale=1278:718:", value(build(resize=True, width=1279, height=719), "-vf"))

    def test_decimate(self):
        cmd = build({**HD_TAGGED, "fps": 30000 / 1001}, decimate=True)
        self.assertIn(",decimate=cycle=6,", value(cmd, "-vf"))
        self.assertIn(",fps=25,", value(build({**HD_TAGGED, "fps": 60.0}, decimate=True), "-vf"))
        self.assertNotIn("-fps_mode:v", cmd)


class HelperTests(unittest.TestCase):
    def test_size_cap_stays_under_target(self):
        for duration, mb in ((200, 500), (60, 10), (400, 100)):
            kbps = size_cap_bitrate_kbps(duration, mb)
            self.assertLess(kbps * 1000 * duration / 8, mb * 1024 * 1024)

    def test_outputs_never_collide(self):
        folder = os.path.abspath("videos")
        inputs = [os.path.join(folder, n) for n in ("a.mov", "a.webm", "a.mp4", "b.mov")]
        outputs = plan_output_paths(inputs, folder)
        self.assertEqual(
            [os.path.basename(o) for o in outputs],
            ["a_converted.mp4", "a_converted2.mp4", "a_converted3.mp4", "b.mp4"],
        )

    def test_folders_are_expanded(self):
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, "sub"))
            for name in ("a.MOV", "notes.txt", os.path.join("sub", "b.mp4")):
                open(os.path.join(folder, name), "w").close()
            names = [os.path.relpath(p, folder) for p in expand_video_paths([folder])]
            self.assertEqual(names, ["a.MOV", os.path.join("sub", "b.mp4")])

    def test_error_line(self):
        self.assertEqual(ffmpeg_error_lines("cause\n\nConversion failed!\n")[0], "cause")
        self.assertEqual(ffmpeg_error_lines(""), ["Unknown error"])


if __name__ == "__main__":
    unittest.main()
