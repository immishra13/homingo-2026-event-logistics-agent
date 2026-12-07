#!/usr/bin/env python3
"""CLI: convert a WhatsApp chat export (.txt) into an Excel logistics sheet.

Usage:
    python cli.py sample_chat.txt
    python cli.py chat.txt -o logistics.xlsx
    python cli.py chat.txt --sheet "Mehta Wedding"
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from event_logistics import parse_chat, write_xlsx


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Turn WhatsApp-style event messages into an .xlsx logistics sheet."
    )
    parser.add_argument("chat_file", help="Path to the .txt WhatsApp chat export")
    parser.add_argument("-o", "--output", default=None,
                        help="Output .xlsx path (default: <chat-file>_logistics.xlsx)")
    parser.add_argument("--sheet", default="Logistics Sheet",
                        help="Worksheet title (default: 'Logistics Sheet')")
    args = parser.parse_args(argv)

    chat_path = Path(args.chat_file)
    if not chat_path.exists():
        print(f"Error: file not found: {chat_path}", file=sys.stderr)
        return 1

    text = chat_path.read_text(encoding="utf-8", errors="replace")
    rows = parse_chat(text)
    if not rows:
        print("No messages found to parse.", file=sys.stderr)
        return 1

    output = args.output or str(chat_path.with_name(chat_path.stem + "_logistics.xlsx"))
    write_xlsx(rows, output)

    counts = Counter(row["category"] for row in rows)
    print(f"Parsed {len(rows)} messages -> {output}")
    for category, count in counts.most_common():
        print(f"  {category}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
