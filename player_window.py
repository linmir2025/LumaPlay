import config

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QSlider,
    QLabel,
    QFileDialog,
    QSizePolicy,
)


class DragBar(QWidget):
    """顶部拖动栏：按住空白处可以拖动整个窗口"""

    def __init__(self, parent):
        super().__init__(parent)
        self._parent = parent
        self._drag_pos = None

        self.setFixedHeight(38)
        self.setStyleSheet(f"background: {config.BG_COLOR};")
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(12, 0, 8, 0)
        self.layout.setSpacing(8)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPosition().toPoint()
                - self._parent.frameGeometry().topLeft()
            )
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and (
            event.buttons() & Qt.MouseButton.LeftButton
        ):
            self._parent.move(
                event.globalPosition().toPoint() - self._drag_pos
            )
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


class PlayerWindow(QWidget):
    def __init__(self):
        super().__init__()

        self._set_window_flags()
        self.setStyleSheet(
            f"QWidget {{ background: {config.BG_COLOR}; "
            f"font-family: '{config.FONT_FAMILY}'; }}"
        )
        self.resize(config.WINDOW_WIDTH, config.WINDOW_HEIGHT)

        self._build_ui()
        self._setup_player()
        self._center()

    def _set_window_flags(self):
        flags = Qt.WindowType.Window

        if config.FRAMELESS:
            flags |= Qt.WindowType.FramelessWindowHint

        if config.ALWAYS_ON_TOP:
            flags |= Qt.WindowType.WindowStaysOnTopHint

        self.setWindowFlags(flags)
        self.setWindowTitle(config.APP_TITLE)

    def _button_style(self):
        return f"""
        QPushButton {{
            background: {config.ACCENT};
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 12px;
            font-family: '{config.FONT_FAMILY}';
            font-size: 13px;
        }}
        QPushButton:hover {{
            background: {config.ACCENT_DARK};
        }}
        QPushButton:pressed {{
            background: #27408B;
        }}
        """

    def _slider_style(self):
        return f"""
        QSlider::groove:horizontal {{
            height: 4px;
            background: #D9E6F2;
            border-radius: 2px;
        }}
        QSlider::sub-page:horizontal {{
            background: {config.ACCENT};
            border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            width: 12px;
            margin: -4px 0;
            background: {config.ACCENT};
            border-radius: 6px;
        }}
        """

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 顶部拖动栏
        self.top_bar = DragBar(self)

        title = QLabel("视频播放器（拖动空白处移动窗口）")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title.setStyleSheet(
            f"color: {config.TEXT_COLOR}; font-size: 13px;"
        )
        self.top_bar.layout.addWidget(title)
        self.top_bar.layout.addStretch(1)

        self.close_btn = QPushButton(config.CLOSE_TEXT)
        self.close_btn.setFixedSize(64, 26)
        self.close_btn.setStyleSheet(self._button_style())
        self.close_btn.clicked.connect(QApplication.instance().quit)
        self.top_bar.layout.addWidget(self.close_btn)

        main_layout.addWidget(self.top_bar)

        # 视频显示区域
        self.video_widget = QVideoWidget()
        self.video_widget.setStyleSheet(
            f"background: {config.VIDEO_BG};"
        )
        self.video_widget.setAspectRatioMode(
            Qt.AspectRatioMode.KeepAspectRatio
        )
        self.video_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        main_layout.addWidget(self.video_widget, 1)

        # 控制栏
        controls = QHBoxLayout()
        controls.setContentsMargins(12, 8, 12, 10)
        controls.setSpacing(8)

        self.open_btn = QPushButton("打开视频")
        self.open_btn.setStyleSheet(self._button_style())
        self.open_btn.clicked.connect(self.open_file)
        controls.addWidget(self.open_btn)

        self.play_btn = QPushButton("播放")
        self.play_btn.setStyleSheet(self._button_style())
        self.play_btn.clicked.connect(self.toggle_play)
        controls.addWidget(self.play_btn)

        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setRange(0, 0)
        self.progress.setStyleSheet(self._slider_style())
        controls.addWidget(self.progress, 1)

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet(
            f"color: {config.TEXT_COLOR}; font-size: 12px;"
        )
        controls.addWidget(self.time_label)

        volume_label = QLabel("音量")
        volume_label.setStyleSheet(
            f"color: {config.TEXT_COLOR}; font-size: 12px;"
        )
        controls.addWidget(volume_label)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setFixedWidth(90)
        self.volume_slider.setStyleSheet(self._slider_style())
        controls.addWidget(self.volume_slider)

        main_layout.addLayout(controls)

    def _setup_player(self):
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.7)

        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)

        self.player.positionChanged.connect(self._on_position)
        self.player.durationChanged.connect(self._on_duration)
        self.player.playbackStateChanged.connect(self._on_state)
        self.player.mediaStatusChanged.connect(self._on_status)

        self.progress.sliderMoved.connect(self.player.setPosition)
        self.progress.sliderReleased.connect(
            lambda: self.player.setPosition(self.progress.value())
        )

        self.volume_slider.valueChanged.connect(
            lambda value: self.audio_output.setVolume(value / 100.0)
        )

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择视频",
            "",
            "视频文件 (*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm);;所有文件 (*)",
        )

        if not path:
            return

        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

    def toggle_play(self):
        if self.player.source().isEmpty():
            return

        if (
            self.player.playbackState()
            == QMediaPlayer.PlaybackState.PlayingState
        ):
            self.player.pause()
        else:
            self.player.play()

    def _on_position(self, position):
        if not self.progress.isSliderDown():
            self.progress.setValue(position)

        self.time_label.setText(
            f"{self._fmt(position)} / {self._fmt(self.player.duration())}"
        )

    def _on_duration(self, duration):
        self.progress.setRange(0, max(0, duration))
        self._on_position(self.player.position())

    def _on_state(self, state):
        playing = (
            state == QMediaPlayer.PlaybackState.PlayingState
        )
        self.play_btn.setText("暂停" if playing else "播放")

    def _on_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_btn.setText("播放")

    @staticmethod
    def _fmt(ms):
        seconds = max(0, ms // 1000)
        hours, seconds = divmod(seconds, 3600)
        minutes, seconds = divmod(seconds, 60)

        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        return f"{minutes:02d}:{seconds:02d}"

    def _center(self):
        screen = QApplication.primaryScreen().availableGeometry()
        x = screen.x() + (screen.width() - self.width()) // 2
        y = screen.y() + (screen.height() - self.height()) // 2
        self.move(x, y)