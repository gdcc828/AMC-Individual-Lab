#!/usr/bin/env python3
"""Verify that two OpenCode sessions recorded identical user prompts."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def extract_prompt(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    prompts = []

    for message in data.get("messages", []):
        if message.get("info", {}).get("role") != "user":
            continue

        for part in message.get("parts", []):
            if part.get("type") == "text":
                prompts.append(part.get("text", ""))

    if len(prompts) != 1:
        raise ValueError(
            f"{path}: expected exactly one user prompt, found {len(prompts)}"
        )

    return prompts[0]


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("session_a")
    parser.add_argument("session_b")
    args = parser.parse_args()

    try:
        prompt_a = extract_prompt(args.session_a)
        prompt_b = extract_prompt(args.session_b)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    hash_a = sha256(prompt_a)
    hash_b = sha256(prompt_b)

    print("Session A SHA-256:", hash_a)
    print("Session B SHA-256:", hash_b)

    if hash_a == hash_b:
        print("Prompt consistency: PASS")
        return 0

    print("Prompt consistency: FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
