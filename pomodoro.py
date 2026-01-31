#!/usr/bin/env python3
"""
ポモドーロタイマー CLI
25分作業 → 5分休憩のサイクルで集中力を維持するタイマー
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# ログファイルのパス
LOG_FILE = Path(__file__).parent / "pomodoro_log.json"


def parse_args():
    """CLI引数を解析する"""
    parser = argparse.ArgumentParser(
        description="ポモドーロタイマー - 集中力を維持するためのタイマー"
    )
    parser.add_argument(
        "-w", "--work",
        type=int,
        default=25,
        help="作業時間（分）デフォルト: 25"
    )
    parser.add_argument(
        "-b", "--break",
        type=int,
        default=5,
        dest="break_time",
        help="休憩時間（分）デフォルト: 5"
    )
    parser.add_argument(
        "-l", "--long",
        type=int,
        default=15,
        dest="long_break",
        help="長休憩時間（分）デフォルト: 15"
    )
    parser.add_argument(
        "-c", "--cycles",
        type=int,
        default=4,
        help="長休憩までのサイクル数 デフォルト: 4"
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="統計情報を表示して終了"
    )
    return parser.parse_args()


def notify(title: str, message: str):
    """macOSデスクトップ通知を送信する"""
    try:
        subprocess.run([
            "osascript", "-e",
            f'display notification "{message}" with title "{title}"'
        ], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        # 通知に失敗しても処理は続行
        pass


def load_history() -> dict:
    """セッション履歴を読み込む"""
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {"sessions": []}
    return {"sessions": []}


def save_session(session_data: dict):
    """セッションをJSONに保存する"""
    history = load_history()
    history["sessions"].append(session_data)
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def format_time(seconds: int) -> str:
    """秒を MM:SS 形式にフォーマットする"""
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes:02d}:{secs:02d}"


def create_progress_bar(progress: float, width: int = 20) -> str:
    """プログレスバーを作成する"""
    filled = int(width * progress)
    empty = width - filled
    return f"[{'█' * filled}{'░' * empty}]"


def countdown(minutes: int, label: str, pomodoro_num: int, session_type: str) -> bool:
    """
    カウントダウンを表示する

    Returns:
        bool: 正常に完了した場合はTrue、中断された場合はFalse
    """
    total_seconds = minutes * 60
    start_time = datetime.now()

    session_data = {
        "date": start_time.strftime("%Y-%m-%d"),
        "start": start_time.strftime("%H:%M:%S"),
        "end": None,
        "type": session_type,
        "duration_minutes": minutes,
        "completed": False
    }

    try:
        for remaining in range(total_seconds, -1, -1):
            progress = 1 - (remaining / total_seconds)
            percentage = int(progress * 100)
            progress_bar = create_progress_bar(progress)
            time_str = format_time(remaining)

            # ターミナル上書き更新
            print(f"\r🍅 ポモドーロ #{pomodoro_num} - {label}", end="")
            print(f"\n   残り時間: {time_str}", end="")
            print(f"\n   {progress_bar} {percentage}%", end="")
            # カーソルを上に戻す
            print("\033[2A", end="", flush=True)

            if remaining > 0:
                time.sleep(1)

        # 完了時に改行してカーソル位置を調整
        print("\n\n")

        session_data["end"] = datetime.now().strftime("%H:%M:%S")
        session_data["completed"] = True
        save_session(session_data)
        return True

    except KeyboardInterrupt:
        print("\n\n")
        session_data["end"] = datetime.now().strftime("%H:%M:%S")
        session_data["completed"] = False
        save_session(session_data)
        return False


def show_stats():
    """統計情報を表示する"""
    history = load_history()
    sessions = history.get("sessions", [])

    if not sessions:
        print("まだセッション記録がありません。")
        return

    total_work = 0
    total_break = 0
    completed_work = 0
    completed_break = 0

    for session in sessions:
        completed = session.get("completed", False)
        session_type = session.get("type", "")

        if session_type == "work":
            total_work += 1
            if completed:
                completed_work += 1
        elif session_type in ("break", "long_break"):
            total_break += 1
            if completed:
                completed_break += 1

    print("📊 ポモドーロ統計")
    print("-" * 30)
    print(f"作業セッション: {completed_work}/{total_work} 完了")
    print(f"休憩セッション: {completed_break}/{total_break} 完了")

    # 日別統計
    from collections import defaultdict
    daily_stats = defaultdict(int)
    for session in sessions:
        if session.get("type") == "work" and session.get("completed"):
            date = session.get("date", "不明")
            daily_stats[date] += 1

    if daily_stats:
        print("\n📅 日別作業セッション（完了）")
        for date in sorted(daily_stats.keys(), reverse=True)[:7]:
            count = daily_stats[date]
            print(f"  {date}: {'🍅' * count} ({count})")


def main():
    """メインループ"""
    args = parse_args()

    if args.stats:
        show_stats()
        return

    print("🍅 ポモドーロタイマー")
    print(f"   作業: {args.work}分 | 休憩: {args.break_time}分 | 長休憩: {args.long_break}分")
    print(f"   {args.cycles}サイクルごとに長休憩")
    print("-" * 40)
    print("Ctrl+C で終了\n")

    pomodoro_count = 0

    try:
        while True:
            pomodoro_count += 1

            # 作業セッション
            print(f"\n🔔 作業を開始します（{args.work}分）")
            notify("ポモドーロ", f"作業を開始します（{args.work}分）")

            if not countdown(args.work, "作業中", pomodoro_count, "work"):
                raise KeyboardInterrupt

            print("✅ 作業完了！")

            # 休憩セッション
            if pomodoro_count % args.cycles == 0:
                # 長休憩
                break_time = args.long_break
                break_type = "long_break"
                print(f"\n🎉 {args.cycles}ポモドーロ達成！長休憩です（{break_time}分）")
                notify("ポモドーロ", f"お疲れ様！長休憩です（{break_time}分）")
            else:
                # 通常休憩
                break_time = args.break_time
                break_type = "break"
                print(f"\n☕ 休憩時間です（{break_time}分）")
                notify("ポモドーロ", f"休憩時間です（{break_time}分）")

            if not countdown(break_time, "休憩中", pomodoro_count, break_type):
                raise KeyboardInterrupt

            print("✅ 休憩終了！")
            notify("ポモドーロ", "休憩終了！次のポモドーロを始めましょう")

    except KeyboardInterrupt:
        print("\n\n👋 ポモドーロタイマーを終了します")
        print(f"   完了したポモドーロ: {pomodoro_count - 1}")
        show_stats()


if __name__ == "__main__":
    main()
