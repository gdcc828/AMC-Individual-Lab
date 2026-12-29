#!/usr/bin/env python3
"""Analyze tool execution metrics from an OpenCode session export."""

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from cli_safety_audit import audit_session


def analyze_session(path):
    with path.open(encoding="utf-8") as file:
        data = json.load(file)

    messages = data["messages"]
    tools = []

    for message in messages:
        for part in message.get("parts", []):
            if part.get("type") != "tool":
                continue

            state = part.get("state", {})
            timing = state.get("time", {})

            start = timing.get("start")
            end = timing.get("end")

            duration = None

            if (
                isinstance(start, (int, float))
                and not isinstance(start, bool)
                and isinstance(end, (int, float))
                and not isinstance(end, bool)
                and end >= start
            ):
                duration = (end - start) / 1000

            tools.append({
                "name": part.get("tool", "unknown"),
                "status": state.get("status", "unknown"),
                "start": start,
                "end": end,
                "duration": duration,
            })

    return messages, tools


def print_report(messages, tools):
    print("\n=== AMC OpenCode Session Analysis ===")

    print(f"\nMessages: {len(messages)}")
    print(f"Tool calls: {len(tools)}")

    print("\n=== Tool Usage ===")

    for name, count in Counter(t["name"] for t in tools).items():
        print(f"{name}: {count}")

    print("\n=== Execution Status ===")

    for status, count in Counter(t["status"] for t in tools).items():
        print(f"{status}: {count}")

    print("\n=== Tool Execution Times ===")

    valid_tools = []

    for index, tool in enumerate(tools, start=1):
        duration = tool["duration"]

        if duration is None:
            print(f"{index:02d}. {tool['name']}: N/A")
            continue

        valid_tools.append(tool)

        print(
            f"{index:02d}. "
            f"{tool['name']:<35} "
            f"{duration:.3f} s"
        )

    if not valid_tools:
        print("\nNo valid timing data available.")
        return

    total_execution = sum(t["duration"] for t in valid_tools)

    first_start = min(t["start"] for t in valid_tools)
    last_end = max(t["end"] for t in valid_tools)

    elapsed = (last_end - first_start) / 1000

    print("\n=== Timing Summary ===")

    print(f"Measured calls: {len(valid_tools)}")
    print(f"Sum of tool durations: {total_execution:.3f} s")
    print(f"First-to-last tool elapsed: {elapsed:.3f} s")

    print(
        "First tool started:",
        datetime.fromtimestamp(first_start / 1000).isoformat()
    )

    print(
        "Last tool finished:",
        datetime.fromtimestamp(last_end / 1000).isoformat()
    )

    print("\nNote: This is not the full AI diagnosis duration.")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze an exported OpenCode session."
    )

    parser.add_argument(
        "session_file",
        type=Path,
        help="Path to the exported OpenCode JSON session.",
    )

    parser.add_argument(
        "--audit",
        action="store_true",
        help="Audit recorded CLI commands.",
    )

    args = parser.parse_args()

    messages, tools = analyze_session(args.session_file)

    print_report(messages, tools)

    if args.audit:
        with args.session_file.open(encoding="utf-8") as file:
            data = json.load(file)

        result = audit_session(data)

        print("\n=== AMC Operational Safety Audit ===")
        print(f"CLI tool calls: {result['cli_calls']}")
        print(f"Individual CLI commands: {result['commands']}")

        print("\nCommand categories:")
        for category, count in sorted(result["categories"].items()):
            print(f"  {category}: {count}")

        print(f"\nSafety assessment: {result['assessment']}")
        print("Scope: recorded CLI inputs only.")


if __name__ == "__main__":
    main()
