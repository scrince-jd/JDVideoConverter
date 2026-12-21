"""Main window."""

import html
import os
from typing import List, Optional

from PyQt6.QtCore import QByteArray, QSettings, Qt, QUrl, pyqtSlot
from PyQt6.QtGui import QColor, QDesktopServices, QDragEnterEvent, QDropEvent, QTextCursor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import DEFAULT_SETTINGS, MAX_QUALITY, MIN_QUALITY, SETTINGS_VERSION
from core.ffmpeg import (
    expand_video_paths,
    find_executable,
    plan_output_paths,
    probe_video_stream,
)
from ui.theme import DARK_THEME_QSS
from ui.worker import VideoConvertWorker


class VideoConverterWindow(QMainWindow):
    def __init__(self, settings: Optional[QSettings] = None):
        super().__init__()
        self._settings = settings or QSettings("JustDanceModding", "VideoConverter")
        self.setWindowTitle("Just Dance Video Converter · High Quality GPU / MP4")
        self.resize(940, 740)
        self.setMinimumSize(760, 580)

        self.ffmpeg_exe = find_executable("ffmpeg")
        self.ffprobe_exe = find_executable("ffprobe")
        self.worker: Optional[VideoConvertWorker] = None

        self.setAcceptDrops(True)
        self._init_ui()
        self._load_settings()
        self._check_executables()

    # ── Drag & Drop Events ────────────────────────────────────────────────────
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        paths = [u.toLocalFile() for u in urls if u.isLocalFile()]
        self._add_paths(paths)

    # ── UI Construction ───────────────────────────────────────────────────────
    def _init_ui(self):
        self.setStyleSheet(DARK_THEME_QSS)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(8)

        # ── Header Banner ─────────────────────────────────────────────────────
        header_frame = QFrame()
        header_frame.setObjectName("header")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(12, 6, 12, 6)

        title_lbl = QLabel("⬡  Just Dance Video Converter")
        title_lbl.setStyleSheet("font-size: 11pt; font-weight: bold; color: #ffffff;")
        header_layout.addWidget(title_lbl)

        header_layout.addStretch()

        enc_lbl = QLabel("Engine:")
        enc_lbl.setStyleSheet("color: #94a3b8; font-weight: 600; font-size: 8.5pt;")
        header_layout.addWidget(enc_lbl)

        self.encoder_combo = QComboBox()
        self.encoder_combo.addItems([
            "NVIDIA NVENC GPU (h264_nvenc)",
            "CPU Software (libx264)",
        ])
        self.encoder_combo.setFixedWidth(245)
        self.encoder_combo.currentIndexChanged.connect(self._on_encoder_changed)
        header_layout.addWidget(self.encoder_combo)

        reset_btn = QPushButton("↺ Defaults")
        reset_btn.setToolTip("Restore recommended defaults (NVENC VBR CQ 21, Multipass, AQ 8, Lanczos, BT.709)")
        reset_btn.clicked.connect(self._reset_to_defaults)
        header_layout.addWidget(reset_btn)

        main_layout.addWidget(header_frame)

        # ── 2-Column Settings Card ────────────────────────────────────────────
        settings_container = QWidget()
        settings_layout = QHBoxLayout(settings_container)
        settings_layout.setContentsMargins(0, 0, 0, 0)
        settings_layout.setSpacing(8)

        # Left Column: Quality & Bitrate
        left_box = QGroupBox("QUALITY && BITRATE")
        left_layout = QGridLayout(left_box)
        left_layout.setContentsMargins(10, 12, 10, 10)
        left_layout.setHorizontalSpacing(10)
        left_layout.setVerticalSpacing(8)

        # CQ / CRF Slider Row
        self.quality_lbl = QLabel("Quality (CQ):")
        left_layout.addWidget(self.quality_lbl, 0, 0)
        qp_sub = QHBoxLayout()
        qp_sub.setSpacing(6)
        self.qp_slider = QSlider(Qt.Orientation.Horizontal)
        self.qp_slider.setRange(MIN_QUALITY, MAX_QUALITY)
        self.qp_slider.setValue(DEFAULT_SETTINGS["qp"])
        self.qp_slider.valueChanged.connect(self._on_qp_changed)
        qp_sub.addWidget(self.qp_slider)

        self.qp_val_lbl = QLabel(str(DEFAULT_SETTINGS["qp"]))
        self.qp_val_lbl.setStyleSheet("font-family: Consolas, monospace; font-size: 10pt; font-weight: bold; color: #4ade80;")
        self.qp_val_lbl.setFixedWidth(24)
        qp_sub.addWidget(self.qp_val_lbl)
        left_layout.addLayout(qp_sub, 0, 1)

        self.qp_tier_lbl = QLabel("High Quality / Recommended (Rec: 20–21)")
        self.qp_tier_lbl.setStyleSheet("color: #94a3b8; font-size: 8pt;")
        left_layout.addWidget(self.qp_tier_lbl, 1, 1)

        # Size Limit Row
        left_layout.addWidget(QLabel("Size Limit:"), 2, 0)
        size_sub = QHBoxLayout()
        size_sub.setSpacing(6)
        self.cap_size_cb = QCheckBox("Cap file size to:")
        self.cap_size_cb.toggled.connect(self._on_size_cap_toggled)
        size_sub.addWidget(self.cap_size_cb)

        self.cap_mb_spin = QSpinBox()
        self.cap_mb_spin.setRange(10, 10000)
        self.cap_mb_spin.setValue(DEFAULT_SETTINGS["cap_size_mb"])
        self.cap_mb_spin.setSuffix(" MB")
        self.cap_mb_spin.setEnabled(False)
        self.cap_mb_spin.setFixedWidth(96)
        size_sub.addWidget(self.cap_mb_spin)
        size_sub.addStretch()
        left_layout.addLayout(size_sub, 2, 1)

        size_note = QLabel("Dynamic VBR via ffprobe duration (overrides CQ/CRF)")
        size_note.setStyleSheet("color: #64748b; font-size: 8pt;")
        left_layout.addWidget(size_note, 3, 1)

        settings_layout.addWidget(left_box, 1)

        # Right Column: Resolution, Audio & GOP
        right_box = QGroupBox("RESOLUTION && STREAMS")
        right_layout = QGridLayout(right_box)
        right_layout.setContentsMargins(10, 12, 10, 10)
        right_layout.setHorizontalSpacing(10)
        right_layout.setVerticalSpacing(8)

        # Resize Row
        right_layout.addWidget(QLabel("Resize:"), 0, 0)
        res_sub = QHBoxLayout()
        res_sub.setSpacing(6)
        self.resize_cb = QCheckBox("Enable")
        self.resize_cb.toggled.connect(self._on_resize_toggled)
        res_sub.addWidget(self.resize_cb)

        self.preset_combo = QComboBox()
        self.preset_combo.addItems([
            "Preset...",
            "1920x1080 FHD",
            "1280x720 HD",
            "1920x1620 Alpha+Mask",
            "1280x1080 Ext Alpha",
        ])
        self.preset_combo.setEnabled(False)
        self.preset_combo.activated.connect(self._on_preset_selected)
        res_sub.addWidget(self.preset_combo)

        res_sub.addWidget(QLabel("W:"))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(16, 7680)
        self.width_spin.setValue(DEFAULT_SETTINGS["width"])
        self.width_spin.setFixedWidth(84)
        self.width_spin.setEnabled(False)
        res_sub.addWidget(self.width_spin)

        res_sub.addWidget(QLabel("H:"))
        self.height_spin = QSpinBox()
        self.height_spin.setRange(16, 4320)
        self.height_spin.setValue(DEFAULT_SETTINGS["height"])
        self.height_spin.setFixedWidth(84)
        self.height_spin.setEnabled(False)
        res_sub.addWidget(self.height_spin)
        right_layout.addLayout(res_sub, 0, 1)

        # Keyframe GOP Row
        right_layout.addWidget(QLabel("Keyframes:"), 1, 0)
        gop_sub = QHBoxLayout()
        gop_sub.setSpacing(6)
        self.gop_spin = QSpinBox()
        self.gop_spin.setRange(1, 1000)
        self.gop_spin.setValue(DEFAULT_SETTINGS["keyframes"])
        self.gop_spin.setFixedWidth(78)
        gop_sub.addWidget(self.gop_spin)
        gop_lbl = QLabel("frames (GOP interval, e.g. 25 = 1 sec @ 25fps)")
        gop_lbl.setStyleSheet("color: #94a3b8; font-size: 8pt;")
        gop_sub.addWidget(gop_lbl)
        gop_sub.addStretch()
        right_layout.addLayout(gop_sub, 1, 1)

        # Audio & Decimate Row
        right_layout.addWidget(QLabel("Options:"), 2, 0)
        opt_sub = QHBoxLayout()
        opt_sub.setSpacing(12)
        self.audio_cb = QCheckBox("Include Audio")
        self.audio_cb.setToolTip("AAC and MP3 are copied. Other formats, such as the PCM of After Effects, become AAC.")
        self.audio_cb.setChecked(DEFAULT_SETTINGS["audio"])
        opt_sub.addWidget(self.audio_cb)

        self.decimate_cb = QCheckBox("Remove Duplicate Frames (30→25 fps)")
        self.decimate_cb.setChecked(DEFAULT_SETTINGS["decimate"])
        opt_sub.addWidget(self.decimate_cb)
        opt_sub.addStretch()
        right_layout.addLayout(opt_sub, 2, 1)

        settings_layout.addWidget(right_box, 1)
        main_layout.addWidget(settings_container)

        # ── Files & Queue Table ───────────────────────────────────────────────
        files_group = QGroupBox("VIDEO QUEUE (DRAG && DROP FILES OR FOLDERS)")
        files_layout = QVBoxLayout(files_group)
        files_layout.setContentsMargins(10, 12, 10, 10)
        files_layout.setSpacing(6)

        # Toolbar above table
        tbl_tools = QHBoxLayout()
        tbl_tools.setSpacing(6)

        self.add_files_btn = QPushButton("＋ Add Videos...")
        self.add_files_btn.clicked.connect(self._browse_videos)
        tbl_tools.addWidget(self.add_files_btn)

        self.add_folder_btn = QPushButton("📁 Add Folder...")
        self.add_folder_btn.clicked.connect(self._browse_folder)
        tbl_tools.addWidget(self.add_folder_btn)

        self.remove_btn = QPushButton("－ Remove Selected")
        self.remove_btn.clicked.connect(self._remove_selected)
        tbl_tools.addWidget(self.remove_btn)

        self.clear_btn = QPushButton("🗑 Clear All")
        self.clear_btn.clicked.connect(self._clear_queue)
        tbl_tools.addWidget(self.clear_btn)

        tbl_tools.addStretch()

        self.queue_count_lbl = QLabel("0 item(s)")
        self.queue_count_lbl.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 8.5pt;")
        tbl_tools.addWidget(self.queue_count_lbl)
        files_layout.addLayout(tbl_tools)

        # Table Widget
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "File Name", "Resolution", "Duration", "File Size", "Status"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(150)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        files_layout.addWidget(self.table)

        # Output Folder Row
        out_layout = QHBoxLayout()
        out_layout.setSpacing(6)
        out_lbl = QLabel("Output Folder:")
        out_lbl.setStyleSheet("font-weight: 600; font-size: 8.5pt;")
        out_layout.addWidget(out_lbl)

        self.out_dir_edit = QLineEdit()
        self.out_dir_edit.setPlaceholderText("Select destination folder for converted MP4s...")
        out_layout.addWidget(self.out_dir_edit)

        browse_out_btn = QPushButton("Browse...")
        browse_out_btn.clicked.connect(self._browse_output)
        out_layout.addWidget(browse_out_btn)

        open_out_btn = QPushButton("Open Folder")
        open_out_btn.clicked.connect(self._open_output_dir)
        out_layout.addWidget(open_out_btn)
        files_layout.addLayout(out_layout)

        main_layout.addWidget(files_group, 2)

        # ── Action Bar & Progress ─────────────────────────────────────────────
        action_layout = QHBoxLayout()
        action_layout.setSpacing(8)

        self.start_btn = QPushButton("▶  Start Conversion")
        self.start_btn.setObjectName("primaryActionBtn")
        self.start_btn.clicked.connect(self._start_conversion)
        action_layout.addWidget(self.start_btn)

        self.cancel_btn = QPushButton("⏹  Stop / Cancel")
        self.cancel_btn.setObjectName("cancelBtn")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel_conversion)
        action_layout.addWidget(self.cancel_btn)

        action_layout.addSpacing(10)

        self.status_lbl = QLabel("Ready")
        self.status_lbl.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 8.5pt;")
        action_layout.addWidget(self.status_lbl)
        action_layout.addStretch()
        main_layout.addLayout(action_layout)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m (%p%)")
        main_layout.addWidget(self.progress_bar)

        # ── Compact Activity Log ──────────────────────────────────────────────
        log_group = QGroupBox("ACTIVITY && ENCODER LOG")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(6, 10, 6, 6)

        self.log_console = QTextEdit()
        self.log_console.setObjectName("logConsole")
        self.log_console.setReadOnly(True)
        self.log_console.setMinimumHeight(80)
        self.log_console.setMaximumHeight(130)
        log_layout.addWidget(self.log_console)
        main_layout.addWidget(log_group, 0)

    # ── Executable & Diagnostic Check ─────────────────────────────────────────
    def _check_executables(self):
        if not self.ffmpeg_exe or not self.ffprobe_exe:
            self._log("⚠️ WARNING: FFmpeg or FFprobe was not found in PATH or standard directories.", "#f87171")
            self._log("Install FFmpeg, add its bin folder to PATH and restart the program.", "#f87171")
            QMessageBox.critical(
                self,
                "FFmpeg Missing",
                "FFmpeg / FFprobe executable not found in PATH!\n\n"
                "Please make sure FFmpeg is installed so video conversion can run.",
            )
        else:
            self._log(f"FFmpeg located: {self.ffmpeg_exe}", "#94a3b8")
            self._log(f"FFprobe located: {self.ffprobe_exe}", "#94a3b8")

    # ── UI Event Handlers ─────────────────────────────────────────────────────
    def _on_encoder_changed(self, index: int):
        if index == 0:
            self.quality_lbl.setText("Quality (CQ):")
        else:
            self.quality_lbl.setText("Quality (CRF):")
        if not self.cap_size_cb.isChecked():
            self._on_qp_changed(self.qp_slider.value())

    def _on_qp_changed(self, val: int):
        self.qp_val_lbl.setText(str(val))
        if val <= 16:
            self.qp_val_lbl.setStyleSheet("font-family: Consolas, monospace; font-size: 10pt; font-weight: bold; color: #38bdf8;")
            self.qp_tier_lbl.setText("Near Lossless (Large files)")
        elif val <= 21:
            self.qp_val_lbl.setStyleSheet("font-family: Consolas, monospace; font-size: 10pt; font-weight: bold; color: #4ade80;")
            self.qp_tier_lbl.setText("High Quality / Recommended (Rec: 20–21)")
        elif val <= 27:
            self.qp_val_lbl.setStyleSheet("font-family: Consolas, monospace; font-size: 10pt; font-weight: bold; color: #fbbf24;")
            self.qp_tier_lbl.setText("Balanced / Medium Quality")
        else:
            self.qp_val_lbl.setStyleSheet("font-family: Consolas, monospace; font-size: 10pt; font-weight: bold; color: #f87171;")
            self.qp_tier_lbl.setText("Low Bitrate Quality")

    def _on_size_cap_toggled(self, checked: bool):
        self.cap_mb_spin.setEnabled(checked)
        self.qp_slider.setEnabled(not checked)
        if checked:
            self.qp_tier_lbl.setText("(Disabled — Bitrate auto-calculated for Size Limit)")
        else:
            self._on_qp_changed(self.qp_slider.value())

    def _on_resize_toggled(self, checked: bool):
        self.width_spin.setEnabled(checked)
        self.height_spin.setEnabled(checked)
        self.preset_combo.setEnabled(checked)

    def _on_preset_selected(self, index: int):
        if index == 1:  # 1920x1080
            self.width_spin.setValue(1920)
            self.height_spin.setValue(1080)
        elif index == 2:  # 1280x720
            self.width_spin.setValue(1280)
            self.height_spin.setValue(720)
        elif index == 3:  # 1920x1620
            self.width_spin.setValue(1920)
            self.height_spin.setValue(1620)
        elif index == 4:  # 1280x1080
            self.width_spin.setValue(1280)
            self.height_spin.setValue(1080)

    def _apply_recommended_defaults(self):
        self.encoder_combo.setCurrentIndex(DEFAULT_SETTINGS["encoder_index"])
        self._on_encoder_changed(DEFAULT_SETTINGS["encoder_index"])
        self.qp_slider.setValue(DEFAULT_SETTINGS["qp"])
        self._on_qp_changed(DEFAULT_SETTINGS["qp"])
        self.cap_size_cb.setChecked(DEFAULT_SETTINGS["cap_size"])
        self.cap_mb_spin.setValue(DEFAULT_SETTINGS["cap_size_mb"])
        self._on_size_cap_toggled(DEFAULT_SETTINGS["cap_size"])
        self.gop_spin.setValue(DEFAULT_SETTINGS["keyframes"])
        self.resize_cb.setChecked(DEFAULT_SETTINGS["resize"])
        self.preset_combo.setCurrentIndex(0)
        self.width_spin.setValue(DEFAULT_SETTINGS["width"])
        self.height_spin.setValue(DEFAULT_SETTINGS["height"])
        self._on_resize_toggled(DEFAULT_SETTINGS["resize"])
        self.audio_cb.setChecked(DEFAULT_SETTINGS["audio"])
        self.decimate_cb.setChecked(DEFAULT_SETTINGS["decimate"])

    def _reset_to_defaults(self):
        self._apply_recommended_defaults()
        self._save_settings()
        self._log("↺ Restored recommended defaults (NVENC VBR CQ 21, Multipass, AQ 8, Lanczos, BT.709).", "#5eead4")

    # ── Queue Management ──────────────────────────────────────────────────────
    def _browse_videos(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Video Files to Convert",
            "",
            "Video Files (*.mov *.webm *.mp4 *.mkv *.avi *.flv *.m4v *.wmv *.ts);;All Files (*.*)",
        )
        if files:
            self._add_paths(files)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder Containing Videos")
        if folder:
            self._add_paths([folder])

    def _add_paths(self, paths: List[str]):
        new_count = 0
        existing_paths = {self.table.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in range(self.table.rowCount())}

        for path in expand_video_paths(paths):
            path = os.path.normpath(path)
            if path in existing_paths:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)

            # Metadata probe
            meta = probe_video_stream(path, self.ffprobe_exe)
            duration, w, h = meta["duration"], meta["width"], meta["height"]
            size_mb = os.path.getsize(path) / (1024 * 1024)

            # Item 0: File Name
            name_item = QTableWidgetItem(os.path.basename(path))
            name_item.setData(Qt.ItemDataRole.UserRole, path)
            name_item.setToolTip(path)
            self.table.setItem(row, 0, name_item)

            # Item 1: Resolution
            res_text = f"{w}x{h}" if w > 0 and h > 0 else "—"
            res_item = QTableWidgetItem(res_text)
            res_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 1, res_item)

            # Item 2: Duration
            dur_text = f"{duration:.1f}s" if duration > 0 else "—"
            dur_item = QTableWidgetItem(dur_text)
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 2, dur_item)

            # Item 3: File Size
            size_item = QTableWidgetItem(f"{size_mb:.1f} MB")
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 3, size_item)

            # Item 4: Status
            status_item = QTableWidgetItem("Pending")
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item.setForeground(QColor("#94a3b8"))
            self.table.setItem(row, 4, status_item)

            existing_paths.add(path)
            new_count += 1

        self.queue_count_lbl.setText(f"{self.table.rowCount()} item(s)")
        if new_count > 0:
            self._log(f"→ Added {new_count} video(s) to queue.", "#94a3b8")

    def _remove_selected(self):
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()), reverse=True)
        for r in selected_rows:
            self.table.removeRow(r)
        self.queue_count_lbl.setText(f"{self.table.rowCount()} item(s)")

    def _clear_queue(self):
        self.table.setRowCount(0)
        self.queue_count_lbl.setText("0 item(s)")

    def _browse_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Directory", self.out_dir_edit.text())
        if folder:
            self.out_dir_edit.setText(folder)
            self._save_settings()

    def _open_output_dir(self):
        d = self.out_dir_edit.text().strip()
        if d and os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            QMessageBox.warning(self, "Folder Not Found", "Output folder path does not exist.")

    # ── Conversion Execution ──────────────────────────────────────────────────
    def _start_conversion(self):
        if not self.ffmpeg_exe or not self.ffprobe_exe:
            self._check_executables()
            return

        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "Empty Queue", "No video files have been added to the queue.")
            return

        out_dir = self.out_dir_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "Output Folder Required", "Please select an output folder before converting.")
            return

        if not os.path.exists(out_dir):
            try:
                os.makedirs(out_dir, exist_ok=True)
            except Exception as e:
                QMessageBox.critical(self, "Directory Error", f"Could not create output folder:\n{e}")
                return

        encoder_choice = "h264_nvenc" if self.encoder_combo.currentIndex() == 0 else "libx264"
        settings = {
            "encoder": encoder_choice,
            "qp": self.qp_slider.value(),
            "cap_size": self.cap_size_cb.isChecked(),
            "cap_size_mb": self.cap_mb_spin.value(),
            "keyframes": self.gop_spin.value(),
            "resize": self.resize_cb.isChecked(),
            "width": self.width_spin.value(),
            "height": self.height_spin.value(),
            "audio": self.audio_cb.isChecked(),
            "decimate": self.decimate_cb.isChecked(),
        }

        sources = [
            self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
            for r in range(self.table.rowCount())
        ]
        existing = [p for p in plan_output_paths(sources, out_dir) if os.path.exists(p)]
        if existing and not self._confirm_overwrite(existing):
            return

        # Build list of files to process
        files_to_convert = []
        for r in range(self.table.rowCount()):
            path = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
            files_to_convert.append((r, path))
            # Reset status badge
            status_item = self.table.item(r, 4)
            status_item.setText("Pending")
            status_item.setForeground(QColor("#94a3b8"))

        self._set_converting(True)
        self.progress_bar.setRange(0, len(files_to_convert))
        self.progress_bar.setValue(0)
        self.status_lbl.setText(f"Converting 0 / {len(files_to_convert)}…")
        self.status_lbl.setStyleSheet("color: #38bdf8; font-weight: bold;")

        self.worker = VideoConvertWorker(
            files=files_to_convert,
            output_dir=out_dir,
            settings=settings,
            ffmpeg_exe=self.ffmpeg_exe,
            ffprobe_exe=self.ffprobe_exe,
        )
        self.worker.log_signal.connect(self._log)
        self.worker.file_started.connect(self._on_file_started)
        self.worker.file_finished.connect(self._on_file_finished)
        self.worker.overall_progress.connect(self._on_overall_progress)
        self.worker.all_finished.connect(self._on_all_finished)
        self.worker.start()

    def _confirm_overwrite(self, paths: List[str]) -> bool:
        names = "\n".join(os.path.basename(p) for p in paths[:10])
        if len(paths) > 10:
            names += f"\n… and {len(paths) - 10} more"
        reply = QMessageBox.question(
            self,
            "Replace Existing Files",
            f"These files already exist in the output folder and will be replaced:\n\n{names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        return reply == QMessageBox.StandardButton.Yes

    def _set_converting(self, active: bool):
        self.start_btn.setEnabled(not active)
        self.cancel_btn.setEnabled(active)
        # The worker plans the output names and reports by row number, so the queue
        # must not change while it runs
        self.setAcceptDrops(not active)
        self.add_files_btn.setEnabled(not active)
        self.add_folder_btn.setEnabled(not active)
        self.remove_btn.setEnabled(not active)
        self.clear_btn.setEnabled(not active)

    def _cancel_conversion(self):
        if self.worker and self.worker.isRunning():
            self.cancel_btn.setEnabled(False)
            self.status_lbl.setText("Stopping worker…")
            self.worker.cancel()

    @pyqtSlot(int, str)
    def _on_file_started(self, row: int, filename: str):
        item = self.table.item(row, 4)
        if item:
            item.setText("Converting…")
            item.setForeground(QColor("#38bdf8"))
        self.status_lbl.setText(f"Encoding: {filename}")

    @pyqtSlot(int, str, bool, str)
    def _on_file_finished(self, row: int, filename: str, success: bool, msg: str):
        item = self.table.item(row, 4)
        if item:
            if success:
                item.setText(f"✓ Done ({msg})")
                item.setForeground(QColor("#4ade80"))
            else:
                cancelled = msg == "Cancelled"
                item.setText("⏹ Cancelled" if cancelled else f"✗ Failed ({msg})")
                item.setForeground(QColor("#fbbf24" if cancelled else "#f87171"))

    @pyqtSlot(int, int)
    def _on_overall_progress(self, current: int, total: int):
        self.progress_bar.setValue(current)
        self.status_lbl.setText(f"Processing {current} / {total}…")

    @pyqtSlot(int, int, int)
    def _on_all_finished(self, succeeded: int, failed: int, cancelled: int):
        self._set_converting(False)

        if cancelled:
            text, color = f"Cancelled ({succeeded} completed)", "#fbbf24"
        elif failed:
            text, color = f"Finished with {failed} error(s)", "#fbbf24"
        else:
            text, color = "All Completed Successfully ✓", "#4ade80"
        self.status_lbl.setText(text)
        self.status_lbl.setStyleSheet(f"color: {color}; font-weight: bold;")

    def _log(self, text: str, color_hex: str = "#cbd5e1"):
        body = html.escape(text).replace("\n", "<br>")
        self.log_console.append(f'<span style="color: {color_hex};">{body}</span>')
        self.log_console.moveCursor(QTextCursor.MoveOperation.End)

    # ── Persistence / Settings ────────────────────────────────────────────────
    def _save_settings(self):
        settings = self._settings
        settings.setValue("settings_version", SETTINGS_VERSION)
        settings.setValue("output_dir", self.out_dir_edit.text())
        settings.setValue("qp", self.qp_slider.value())
        settings.setValue("cap_size", self.cap_size_cb.isChecked())
        settings.setValue("cap_size_mb", self.cap_mb_spin.value())
        settings.setValue("keyframes", self.gop_spin.value())
        settings.setValue("resize", self.resize_cb.isChecked())
        settings.setValue("width", self.width_spin.value())
        settings.setValue("height", self.height_spin.value())
        settings.setValue("audio", self.audio_cb.isChecked())
        settings.setValue("decimate", self.decimate_cb.isChecked())
        settings.setValue("encoder_index", self.encoder_combo.currentIndex())
        settings.setValue("geometry", self.saveGeometry())

    def _load_settings(self):
        settings = self._settings
        geom = settings.value("geometry")
        if isinstance(geom, QByteArray):
            self.restoreGeometry(geom)
        self.out_dir_edit.setText(str(settings.value("output_dir", "")))

        try:
            self._load_encoding_options(settings)
        except (TypeError, ValueError, OverflowError):
            # Damaged settings must not keep the program from starting
            self._apply_recommended_defaults()

    def _load_encoding_options(self, settings: QSettings):
        saved_version = int(settings.value("settings_version", 1))
        if saved_version < SETTINGS_VERSION:
            # First run after the defaults changed: apply the new ones
            # while keeping the user's saved output directory and window geometry.
            self._apply_recommended_defaults()
            self._save_settings()
            return

        encoder_idx = int(settings.value("encoder_index", DEFAULT_SETTINGS["encoder_index"]))
        self.encoder_combo.setCurrentIndex(encoder_idx)
        self._on_encoder_changed(encoder_idx)

        qp = int(settings.value("qp", DEFAULT_SETTINGS["qp"]))
        self.qp_slider.setValue(qp)
        self._on_qp_changed(qp)

        cap_size = settings.value("cap_size", DEFAULT_SETTINGS["cap_size"], type=bool)
        self.cap_size_cb.setChecked(cap_size)
        self.cap_mb_spin.setValue(int(settings.value("cap_size_mb", DEFAULT_SETTINGS["cap_size_mb"])))
        self._on_size_cap_toggled(cap_size)

        self.gop_spin.setValue(int(settings.value("keyframes", DEFAULT_SETTINGS["keyframes"])))

        resize = settings.value("resize", DEFAULT_SETTINGS["resize"], type=bool)
        self.resize_cb.setChecked(resize)
        self.width_spin.setValue(int(settings.value("width", DEFAULT_SETTINGS["width"])))
        self.height_spin.setValue(int(settings.value("height", DEFAULT_SETTINGS["height"])))
        self._on_resize_toggled(resize)

        self.audio_cb.setChecked(settings.value("audio", DEFAULT_SETTINGS["audio"], type=bool))
        self.decimate_cb.setChecked(settings.value("decimate", DEFAULT_SETTINGS["decimate"], type=bool))

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Conversion in Progress",
                "A video conversion is currently active. Cancel and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.cancel()
                self.worker.wait()
            else:
                event.ignore()
                return

        self._save_settings()
        event.accept()
