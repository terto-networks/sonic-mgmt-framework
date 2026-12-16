#!/usr/bin/env python3
"""Every klish command that opens a configuration session must check the role.

`access="netadmin"` in the XML only hides the command in klish; the role is
enforced by `tertoos-cli gate netadmin` in the ACTION. A command that runs
`tertoos-cli candidate begin` without that gate lets a read-only user open a
configuration session (that is how `configure exclusive` was missing it).

Usage: check_config_gate.py [xml-dir]   (default: the directory above this file)
Exit 0 when every such command is gated, 1 otherwise.
"""
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

BEGIN = re.compile(r"\btertoos-cli\s+candidate\s+begin\b")
GATE = re.compile(r"\btertoos-cli\s+gate\s+netadmin\s*&&")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def check(xml_dir):
    problems = []
    checked = 0
    for path in sorted(pathlib.Path(xml_dir).glob("*.xml")):
        root = ET.parse(path).getroot()
        for cmd in root.iter():
            if local(cmd.tag) != "COMMAND":
                continue
            for action in cmd:
                if local(action.tag) != "ACTION":
                    continue
                text = action.text or ""
                if not BEGIN.search(text):
                    continue
                checked += 1
                before_begin = text[: BEGIN.search(text).start()]
                if not GATE.search(before_begin):
                    problems.append(f"{path.name}: command '{cmd.get('name')}' opens a configuration session without 'tertoos-cli gate netadmin &&' before it")
    return checked, problems


def main():
    xml_dir = sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
    checked, problems = check(xml_dir)
    for p in problems:
        print("FAIL", p)
    if checked == 0:
        print("FAIL no command with 'tertoos-cli candidate begin' was found: wrong directory?")
        return 1
    print(f"{checked} configuration command(s) checked, {len(problems)} without the role gate")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
