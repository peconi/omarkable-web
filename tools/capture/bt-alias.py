#!/usr/bin/python3
"""bt-alias.py: neutral names for the Bluetooth devices the tablet knows, while the site's pictures are taken.

    python3 bt-alias.py on     every device BlueZ knows gets a demo alias from its kind (Headphones, Keyboard,
                               Mouse, Phone, Speaker, Device); the old aliases go to /run/omk-site-bt-alias.json
    python3 bt-alias.py off    the aliases from that file put back (an alias that was the device's own name
                               is reset, so BlueZ follows the name again), the file removed

Run as root on the tablet by tools/capture-site-shots.sh around the scenes, so the bar's Bluetooth panel,
Settings > Bluetooth and bluetui show no owner's device name. Only BlueZ's Alias property changes; pairing,
trust and connections stay as they are. Audio already playing keeps the name its sink was given when it
connected (PipeWire reads the alias then), which the run checks by looking at the pictures.
"""
import json
import os
import re
import subprocess
import sys

STATE = "/run/omk-site-bt-alias.json"
KINDS = [("audio-head", "Headphones"), ("audio-card", "Speaker"), ("input-keyboard", "Keyboard"),
         ("input-mouse", "Mouse"), ("input-tablet", "Tablet"), ("input-gaming", "Game controller"), ("phone", "Phone"),
         ("computer", "Laptop")]


def busctl(*a):
    return subprocess.run(["busctl", "--system"] + list(a), capture_output=True, text=True, timeout=20)


def prop(path, name):
    r = busctl("get-property", "org.bluez", path, "org.bluez.Device1", name)
    if r.returncode != 0:
        return None
    m = re.match(r'^\S+\s+"(.*)"\s*$', r.stdout.strip()) or re.match(r"^\S+\s+(\S+)\s*$", r.stdout.strip())
    return m.group(1) if m else None


def set_alias(path, alias):
    return busctl("set-property", "org.bluez", path, "org.bluez.Device1", "Alias", "s", alias).returncode == 0


def devices():
    r = busctl("tree", "--list", "org.bluez")
    return [p.strip() for p in r.stdout.splitlines() if re.fullmatch(r"/org/bluez/hci\d+/dev(_[0-9A-F]{2}){6}", p.strip())]


def on():
    if os.path.exists(STATE):
        off()
    saved, used = {}, {}
    for path in devices():
        name, alias, icon = prop(path, "Name"), prop(path, "Alias"), prop(path, "Icon") or ""
        demo = next((label for key, label in KINDS if icon.startswith(key)), "Device")
        used[demo] = used.get(demo, 0) + 1
        if used[demo] > 1:
            demo = "%s %d" % (demo, used[demo])
        saved[path] = {"name": name, "alias": alias}
        if set_alias(path, demo):
            print("bt-alias: a device -> %s" % demo)
    with open(STATE, "w") as f:
        json.dump(saved, f)
    print("bt-alias: %d devices" % len(saved))


def off():
    if not os.path.exists(STATE):
        return
    with open(STATE) as f:
        saved = json.load(f)
    left = set(devices())
    for path, d in saved.items():
        if path not in left:
            continue
        set_alias(path, "" if d["alias"] in (None, d["name"]) else d["alias"])
    os.remove(STATE)
    print("bt-alias: %d devices put back" % len(saved))


if __name__ == "__main__":
    {"on": on, "off": off}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__.strip()))()
