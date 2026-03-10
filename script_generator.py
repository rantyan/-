#!/usr/bin/env python3
"""
台本生成ツール (Script Generator)

コンテンツ構成を入力すると、トータル約20分になるように
時間配分された台本テンプレートを生成します。

使い方:
  1. 対話モード:     python script_generator.py
  2. ファイル入力:   python script_generator.py -f 構成.txt
  3. 総時間を変更:   python script_generator.py -t 30
  4. 出力ファイル指定: python script_generator.py -f 構成.txt -o 台本.md

構成ファイルの書式 (構成.txt):
  # タイトル
  ## セクション名 [weight]
  - トピック説明

  weightは省略可（デフォルト1）。大きいほど長い時間が割り当てられる。
  例: ## メイン解説 [3]  → 他のセクションの3倍の時間

対話モードでは、セクション名を1行ずつ入力してください。
"""

import argparse
import math
import re
import sys
import textwrap
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


# --- 定数 ---
DEFAULT_TOTAL_MINUTES = 20
CHARS_PER_MINUTE = 300  # 日本語の話速: 約300文字/分
WORDS_PER_MINUTE = 150  # 英語の話速目安


@dataclass
class Section:
    """台本の1セクション"""
    name: str
    weight: float = 1.0
    topics: list[str] = field(default_factory=list)
    minutes: float = 0.0
    char_target: int = 0


@dataclass
class Script:
    """台本全体"""
    title: str = ""
    sections: list[Section] = field(default_factory=list)
    total_minutes: float = DEFAULT_TOTAL_MINUTES


def parse_structure_text(text: str) -> Script:
    """構成テキストをパースしてScriptオブジェクトに変換"""
    script = Script()
    current_section = None

    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue

        # タイトル行: # タイトル
        if line.startswith("# ") and not line.startswith("## "):
            script.title = line[2:].strip()
            continue

        # セクション行: ## セクション名 [weight]
        match = re.match(r"^##\s+(.+?)(?:\s*\[(\d+(?:\.\d+)?)\])?\s*$", line)
        if match:
            name = match.group(1).strip()
            weight = float(match.group(2)) if match.group(2) else 1.0
            current_section = Section(name=name, weight=weight)
            script.sections.append(current_section)
            continue

        # トピック行: - 内容
        if line.startswith("- ") and current_section:
            current_section.topics.append(line[2:].strip())
            continue

        # それ以外はセクション名として扱う（簡易入力対応）
        if not line.startswith("#"):
            match = re.match(r"^(.+?)(?:\s*\[(\d+(?:\.\d+)?)\])?\s*$", line)
            if match:
                name = match.group(1).strip()
                weight = float(match.group(2)) if match.group(2) else 1.0
                current_section = Section(name=name, weight=weight)
                script.sections.append(current_section)

    return script


def allocate_time(script: Script, total_minutes: float) -> None:
    """各セクションに時間を配分"""
    if not script.sections:
        return

    script.total_minutes = total_minutes
    total_weight = sum(s.weight for s in script.sections)

    for section in script.sections:
        section.minutes = round((section.weight / total_weight) * total_minutes, 1)
        section.char_target = int(section.minutes * CHARS_PER_MINUTE)

    # 端数調整: 合計が total_minutes に近づくように最後のセクションで調整
    allocated = sum(s.minutes for s in script.sections)
    diff = round(total_minutes - allocated, 1)
    if diff != 0 and script.sections:
        script.sections[-1].minutes = round(script.sections[-1].minutes + diff, 1)
        script.sections[-1].char_target = int(script.sections[-1].minutes * CHARS_PER_MINUTE)


def format_time(minutes: float) -> str:
    """分を MM:SS 形式に変換"""
    m = int(minutes)
    s = int((minutes - m) * 60)
    return f"{m:02d}:{s:02d}"


def generate_script_markdown(script: Script) -> str:
    """台本をMarkdown形式で生成"""
    lines = []
    title = script.title or "無題の台本"
    now = datetime.now().strftime("%Y-%m-%d")

    # ヘッダー
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"> 生成日: {now}  ")
    lines.append(f"> 総時間: 約 {format_time(script.total_minutes)}（{script.total_minutes}分）  ")
    lines.append(f"> 話速目安: {CHARS_PER_MINUTE}文字/分")
    lines.append("")

    # タイムテーブル
    lines.append("## タイムテーブル")
    lines.append("")
    lines.append("| # | セクション | 時間 | 目安文字数 |")
    lines.append("|---|-----------|------|-----------|")

    elapsed = 0.0
    for i, sec in enumerate(script.sections, 1):
        time_range = f"{format_time(elapsed)} - {format_time(elapsed + sec.minutes)}"
        lines.append(f"| {i} | {sec.name} | {time_range} ({sec.minutes}分) | 約{sec.char_target}字 |")
        elapsed += sec.minutes

    lines.append(f"| | **合計** | **{format_time(script.total_minutes)}** | **約{sum(s.char_target for s in script.sections)}字** |")
    lines.append("")

    # 各セクションの台本テンプレート
    lines.append("---")
    lines.append("")

    elapsed = 0.0
    for i, sec in enumerate(script.sections, 1):
        lines.append(f"## {i}. {sec.name}")
        lines.append("")
        lines.append(f"> ⏱ {format_time(elapsed)} - {format_time(elapsed + sec.minutes)} （{sec.minutes}分 / 約{sec.char_target}字）")
        lines.append("")

        if sec.topics:
            lines.append("**話すポイント:**")
            for topic in sec.topics:
                lines.append(f"- {topic}")
            lines.append("")

        # 台本記入エリア
        lines.append("**台本:**")
        lines.append("")
        lines.append(f"<!-- ここに台本を記入（目安: 約{sec.char_target}字） -->")
        lines.append("")
        lines.append("")
        lines.append("")

        elapsed += sec.minutes

    # フッター
    lines.append("---")
    lines.append("")
    lines.append("## メモ")
    lines.append("")
    lines.append("- ")
    lines.append("")

    return "\n".join(lines)


def interactive_mode(total_minutes: float) -> Script:
    """対話モードで構成を入力"""
    print("=" * 50)
    print("  台本生成ツール (Script Generator)")
    print(f"  総時間: {total_minutes}分")
    print("=" * 50)
    print()

    title = input("タイトルを入力してください: ").strip()
    if not title:
        title = "無題の台本"

    print()
    print("セクションを入力してください。")
    print("  書式: セクション名 [重み]")
    print("  重みは省略可（デフォルト1）。大きいほど長い時間配分。")
    print("  例: メイン解説 [3]")
    print("  空行で入力完了。")
    print()

    script = Script(title=title)

    section_num = 1
    while True:
        raw = input(f"  セクション {section_num}: ").strip()
        if not raw:
            if not script.sections:
                print("  ※ 最低1つのセクションを入力してください。")
                continue
            break

        match = re.match(r"^(.+?)(?:\s*\[(\d+(?:\.\d+)?)\])?\s*$", raw)
        if match:
            name = match.group(1).strip()
            weight = float(match.group(2)) if match.group(2) else 1.0
            section = Section(name=name, weight=weight)

            # トピック入力
            print(f"    トピック（話すポイント）を入力。空行で次のセクションへ:")
            while True:
                topic = input(f"    - ").strip()
                if not topic:
                    break
                section.topics.append(topic)

            script.sections.append(section)
            section_num += 1
            print()

    return script


def main():
    parser = argparse.ArgumentParser(
        description="コンテンツ構成から台本を生成するツール（デフォルト: 約20分）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            構成ファイルの書式例:
              # 動画タイトル
              ## オープニング
              - 挨拶
              - 今日のテーマ紹介
              ## メイン解説 [3]
              - ポイント1の説明
              - ポイント2の説明
              ## まとめ
              - 振り返り
              - 次回予告
        """),
    )
    parser.add_argument("-f", "--file", type=str, help="構成ファイルのパス")
    parser.add_argument("-o", "--output", type=str, help="出力ファイルのパス（省略時は標準出力）")
    parser.add_argument(
        "-t", "--total", type=float, default=DEFAULT_TOTAL_MINUTES,
        help=f"台本の総時間（分）。デフォルト: {DEFAULT_TOTAL_MINUTES}分",
    )

    args = parser.parse_args()

    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"エラー: ファイルが見つかりません: {args.file}", file=sys.stderr)
            sys.exit(1)
        text = path.read_text(encoding="utf-8")
        script = parse_structure_text(text)
        if not script.sections:
            print("エラー: セクションが見つかりません。構成ファイルの書式を確認してください。", file=sys.stderr)
            sys.exit(1)
    else:
        script = interactive_mode(args.total)

    # 時間配分
    allocate_time(script, args.total)

    # 台本生成
    result = generate_script_markdown(script)

    if args.output:
        out_path = Path(args.output)
        out_path.write_text(result, encoding="utf-8")
        print(f"台本を保存しました: {out_path}")
    else:
        print()
        print(result)


if __name__ == "__main__":
    main()
