#!/usr/bin/env python3
"""
ポモドーロタイマー GUI版
PySide6を使用したグラフィカルインターフェース
"""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QGroupBox,
    QFormLayout,
)

LOG_FILE = Path(__file__).parent / "pomodoro_log.json"

# モダンカラーパレット
COLORS = {
    "bg_dark": "#1a1a2e",
    "bg_card": "#16213e",
    "accent_work": "#ff6b6b",
    "accent_break": "#4ecdc4",
    "accent_start": "#00d9a5",
    "accent_pause": "#ffd93d",
    "accent_reset": "#6c757d",
    "accent_skip": "#a855f7",
    "text_primary": "#ffffff",
    "text_secondary": "#a0aec0",
    "border": "#2d3748",
}

GLOBAL_STYLE = f"""
    QMainWindow {{
        background-color: {COLORS["bg_dark"]};
    }}
    QWidget {{
        background-color: {COLORS["bg_dark"]};
        color: {COLORS["text_primary"]};
    }}
    QGroupBox {{
        background-color: {COLORS["bg_card"]};
        border: 1px solid {COLORS["border"]};
        border-radius: 12px;
        margin-top: 12px;
        padding: 15px;
        font-size: 13px;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 15px;
        padding: 0 8px;
        color: {COLORS["text_secondary"]};
    }}
    QSpinBox {{
        background-color: {COLORS["bg_dark"]};
        border: 1px solid {COLORS["border"]};
        border-radius: 6px;
        padding: 8px;
        color: {COLORS["text_primary"]};
        font-size: 14px;
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        background-color: {COLORS["bg_card"]};
        border: none;
        width: 20px;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {COLORS["border"]};
    }}
    QLabel {{
        background-color: transparent;
    }}
    QMessageBox {{
        background-color: {COLORS["bg_card"]};
    }}
    QMessageBox QLabel {{
        color: {COLORS["text_primary"]};
    }}
    QMessageBox QPushButton {{
        background-color: {COLORS["accent_start"]};
        color: {COLORS["bg_dark"]};
        border: none;
        border-radius: 6px;
        padding: 8px 20px;
        font-weight: bold;
    }}
"""


class PomodoroTimer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ポモドーロタイマー")
        self.setFixedSize(420, 540)

        # タイマー設定
        self.work_minutes = 25
        self.break_minutes = 5
        self.long_break_minutes = 15
        self.cycles_for_long_break = 4

        # タイマー状態
        self.remaining_seconds = 0
        self.total_seconds = 0
        self.is_running = False
        self.is_work_session = True
        self.completed_pomodoros = 0

        # セッション記録用
        self.session_start_time = None

        # QTimer
        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)

        self.setup_ui()
        self.reset_timer()

    def setup_ui(self):
        self.setStyleSheet(GLOBAL_STYLE)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(16)
        layout.setContentsMargins(32, 32, 32, 32)

        # ステータスラベル
        self.status_label = QLabel("作業")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setFont(QFont("Hiragino Sans", 20, QFont.Bold))
        self.status_label.setStyleSheet(f"""
            color: {COLORS["accent_work"]};
            letter-spacing: 8px;
        """)
        layout.addWidget(self.status_label)

        # ポモドーロカウント
        self.count_label = QLabel("セッション #1")
        self.count_label.setAlignment(Qt.AlignCenter)
        self.count_label.setFont(QFont("Hiragino Sans", 13))
        self.count_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        layout.addWidget(self.count_label)

        # タイマー表示
        self.time_label = QLabel("25:00")
        self.time_label.setAlignment(Qt.AlignCenter)
        self.time_label.setFont(QFont("Menlo", 72, QFont.Bold))
        self.time_label.setStyleSheet(f"color: {COLORS['accent_work']};")
        layout.addWidget(self.time_label)

        # プログレスバー
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(8)
        self.update_progress_style(COLORS["accent_work"])
        layout.addWidget(self.progress_bar)

        layout.addSpacing(8)

        # ボタン
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)

        self.start_button = QPushButton("開始")
        self.start_button.setFont(QFont("Hiragino Sans", 14, QFont.Bold))
        self.start_button.setMinimumHeight(52)
        self.start_button.setCursor(Qt.PointingHandCursor)
        self.start_button.clicked.connect(self.toggle_timer)
        self.set_start_button_style()
        button_layout.addWidget(self.start_button)

        self.reset_button = QPushButton("リセット")
        self.reset_button.setFont(QFont("Hiragino Sans", 14, QFont.Bold))
        self.reset_button.setMinimumHeight(52)
        self.reset_button.setCursor(Qt.PointingHandCursor)
        self.reset_button.clicked.connect(self.reset_timer)
        self.reset_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS["accent_reset"]};
                color: white;
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{
                background-color: #7f8c8d;
            }}
            QPushButton:pressed {{
                background-color: #5a6268;
            }}
        """)
        button_layout.addWidget(self.reset_button)

        self.skip_button = QPushButton("スキップ")
        self.skip_button.setFont(QFont("Hiragino Sans", 14, QFont.Bold))
        self.skip_button.setMinimumHeight(52)
        self.skip_button.setCursor(Qt.PointingHandCursor)
        self.skip_button.clicked.connect(self.skip_session)
        self.skip_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS["accent_skip"]};
                color: white;
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{
                background-color: #b976f5;
            }}
            QPushButton:pressed {{
                background-color: #9333ea;
            }}
        """)
        button_layout.addWidget(self.skip_button)

        layout.addLayout(button_layout)

        # 設定グループ
        settings_group = QGroupBox("設定")
        settings_layout = QFormLayout()
        settings_layout.setSpacing(12)

        label_style = f"color: {COLORS['text_secondary']}; font-size: 13px;"

        work_label = QLabel("作業時間")
        work_label.setStyleSheet(label_style)
        self.work_spinbox = QSpinBox()
        self.work_spinbox.setRange(1, 60)
        self.work_spinbox.setValue(self.work_minutes)
        self.work_spinbox.setSuffix(" 分")
        self.work_spinbox.valueChanged.connect(self.update_settings)
        settings_layout.addRow(work_label, self.work_spinbox)

        break_label = QLabel("休憩時間")
        break_label.setStyleSheet(label_style)
        self.break_spinbox = QSpinBox()
        self.break_spinbox.setRange(1, 30)
        self.break_spinbox.setValue(self.break_minutes)
        self.break_spinbox.setSuffix(" 分")
        self.break_spinbox.valueChanged.connect(self.update_settings)
        settings_layout.addRow(break_label, self.break_spinbox)

        long_break_label = QLabel("長休憩")
        long_break_label.setStyleSheet(label_style)
        self.long_break_spinbox = QSpinBox()
        self.long_break_spinbox.setRange(1, 60)
        self.long_break_spinbox.setValue(self.long_break_minutes)
        self.long_break_spinbox.setSuffix(" 分")
        self.long_break_spinbox.valueChanged.connect(self.update_settings)
        settings_layout.addRow(long_break_label, self.long_break_spinbox)

        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)

        # 統計ラベル
        self.stats_label = QLabel("今日: 0 セッション完了")
        self.stats_label.setAlignment(Qt.AlignCenter)
        self.stats_label.setFont(QFont("Hiragino Sans", 12))
        self.stats_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        layout.addWidget(self.stats_label)

        self.update_stats_display()

    def update_progress_style(self, color: str):
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS["bg_card"]};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {color}, stop:1 {color}aa);
                border-radius: 4px;
            }}
        """)

    def set_start_button_style(self):
        self.start_button.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS["accent_start"]}, stop:1 #00b894);
                color: {COLORS["bg_dark"]};
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #00f0b5, stop:1 #00d9a5);
            }}
            QPushButton:pressed {{
                background-color: #00b894;
            }}
        """)

    def set_pause_button_style(self):
        self.start_button.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLORS["accent_pause"]}, stop:1 #f6c90e);
                color: {COLORS["bg_dark"]};
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #ffe066, stop:1 #ffd93d);
            }}
            QPushButton:pressed {{
                background-color: #f6c90e;
            }}
        """)

    def update_settings(self):
        self.work_minutes = self.work_spinbox.value()
        self.break_minutes = self.break_spinbox.value()
        self.long_break_minutes = self.long_break_spinbox.value()
        if not self.is_running:
            self.reset_timer()

    def toggle_timer(self):
        if self.is_running:
            self.pause_timer()
        else:
            self.start_timer()

    def start_timer(self):
        self.is_running = True
        self.start_button.setText("一時停止")
        self.set_pause_button_style()
        if self.session_start_time is None:
            self.session_start_time = datetime.now()
        self.timer.start(1000)

    def pause_timer(self):
        self.is_running = False
        self.start_button.setText("開始")
        self.set_start_button_style()
        self.timer.stop()

    def reset_timer(self):
        self.timer.stop()
        self.is_running = False
        self.is_work_session = True
        self.session_start_time = None

        self.remaining_seconds = self.work_minutes * 60
        self.total_seconds = self.remaining_seconds

        self.update_display()
        self.start_button.setText("開始")
        self.set_start_button_style()
        self.status_label.setText("作業")
        self.status_label.setStyleSheet(f"color: {COLORS['accent_work']}; letter-spacing: 8px;")
        self.time_label.setStyleSheet(f"color: {COLORS['accent_work']};")
        self.update_progress_style(COLORS["accent_work"])

    def skip_session(self):
        self.save_session(completed=False)
        self.session_complete()

    def tick(self):
        self.remaining_seconds -= 1
        self.update_display()

        if self.remaining_seconds <= 0:
            self.timer.stop()
            self.save_session(completed=True)
            self.session_complete()

    def update_display(self):
        minutes = self.remaining_seconds // 60
        seconds = self.remaining_seconds % 60
        self.time_label.setText(f"{minutes:02d}:{seconds:02d}")

        if self.total_seconds > 0:
            progress = int(((self.total_seconds - self.remaining_seconds) / self.total_seconds) * 100)
            self.progress_bar.setValue(progress)

        self.count_label.setText(f"セッション #{self.completed_pomodoros + 1}")

    def session_complete(self):
        self.session_start_time = None

        if self.is_work_session:
            self.completed_pomodoros += 1
            self.update_stats_display()

            if self.completed_pomodoros % self.cycles_for_long_break == 0:
                self.remaining_seconds = self.long_break_minutes * 60
                self.status_label.setText("長休憩")
                self.notify("ポモドーロ", f"お疲れ様！長休憩です（{self.long_break_minutes}分）")
            else:
                self.remaining_seconds = self.break_minutes * 60
                self.status_label.setText("休憩")
                self.notify("ポモドーロ", f"作業完了！休憩しましょう（{self.break_minutes}分）")

            self.status_label.setStyleSheet(f"color: {COLORS['accent_break']}; letter-spacing: 8px;")
            self.time_label.setStyleSheet(f"color: {COLORS['accent_break']};")
            self.update_progress_style(COLORS["accent_break"])
            self.is_work_session = False
        else:
            self.remaining_seconds = self.work_minutes * 60
            self.status_label.setText("作業")
            self.status_label.setStyleSheet(f"color: {COLORS['accent_work']}; letter-spacing: 8px;")
            self.time_label.setStyleSheet(f"color: {COLORS['accent_work']};")
            self.update_progress_style(COLORS["accent_work"])
            self.is_work_session = True
            self.notify("ポモドーロ", "休憩終了！作業を始めましょう")

        self.total_seconds = self.remaining_seconds
        self.update_display()
        self.is_running = False
        self.start_button.setText("開始")
        self.set_start_button_style()

    def notify(self, title: str, message: str):
        try:
            subprocess.run([
                "osascript", "-e",
                f'display notification "{message}" with title "{title}"'
            ], check=True, capture_output=True)
        except subprocess.CalledProcessError:
            pass

    def load_history(self) -> dict:
        if LOG_FILE.exists():
            try:
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {"sessions": []}
        return {"sessions": []}

    def save_session(self, completed: bool):
        if self.session_start_time is None:
            return

        session_type = "work" if self.is_work_session else "break"
        if not self.is_work_session and self.completed_pomodoros % self.cycles_for_long_break == 0:
            session_type = "long_break"

        session_data = {
            "date": self.session_start_time.strftime("%Y-%m-%d"),
            "start": self.session_start_time.strftime("%H:%M:%S"),
            "end": datetime.now().strftime("%H:%M:%S"),
            "type": session_type,
            "completed": completed
        }

        history = self.load_history()
        history["sessions"].append(session_data)
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)

    def update_stats_display(self):
        history = self.load_history()
        today = datetime.now().strftime("%Y-%m-%d")
        today_count = sum(
            1 for s in history.get("sessions", [])
            if s.get("date") == today and s.get("type") == "work" and s.get("completed")
        )
        self.stats_label.setText(f"今日: {today_count} セッション完了")

    def closeEvent(self, event):
        if self.is_running:
            reply = QMessageBox.question(
                self,
                "終了確認",
                "タイマーが動作中です。終了しますか？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.save_session(completed=False)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # ダークパレット設定
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(COLORS["bg_dark"]))
    palette.setColor(QPalette.WindowText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Base, QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.Text, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Button, QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.ButtonText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Highlight, QColor(COLORS["accent_start"]))
    app.setPalette(palette)

    window = PomodoroTimer()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
