#!/usr/bin/python3
"""tools/capture/wifi-standin.py: stands in for /usr/local/bin/omarkable-settings-root during the bar-wifi scene.

tools/capture-site-shots.sh bind-mounts it over the helper (root only, removed right after the picture) and runs the
real helper from a copy, /run/omk-site-real-sr (a bind mount of the real file would show the stand-in too: mounts
propagate to their peers). The bar's Wi-Fi panel then shows:
- the network in use under its own name only when it is named in /run/omk-site-wifi-ok (the capture's OMK_SITE_WIFI,
  a network made for pictures), otherwise as "Cloud Propeller" (the owner, 2026-12-28: the Cloud Propeller stand-in network);
- documentation addresses (192.0.2.x) in place of the tablet's address and gateway;
- in place of the networks in range and the saved ones (they name the owner's and the neighbours' networks): the
  network in use and two demo networks, "Library" (saved) and "Garden Cafe" (open).
Every other call goes to the real helper unchanged.
"""
import json
import os
import subprocess
import sys

REAL = "/run/omk-site-real-sr"
args = sys.argv[1:]
if os.environ.get("OMK_SITE_STANDIN"):      # never call itself: answer nothing rather than loop
    sys.exit("wifi-standin: called from itself")
os.environ["OMK_SITE_STANDIN"] = "1"
if args[:1] != ["wifi"] or len(args) < 2 or args[1] not in ("status", "list", "known"):
    os.execv(sys.executable, [sys.executable, REAL] + args)

try:
    ok = {s for s in open("/run/omk-site-wifi-ok").read().splitlines() if s.strip()}
except OSError:
    ok = set()
r = subprocess.run([sys.executable, REAL] + args, capture_output=True, text=True, timeout=60)
try:
    data = json.loads(r.stdout)
except ValueError:
    sys.stderr.write(r.stderr)
    sys.exit(r.returncode or 1)


def shown(ssid):
    return ssid if ssid in ok else "Cloud Propeller"


if args[1] == "status":
    if data.get("ssid"):
        data["ssid"] = shown(data["ssid"])
    if data.get("ip"):
        data["ip"] = "192.0.2.50"
    if data.get("gateway"):
        data["gateway"] = "192.0.2.1"
elif args[1] == "list":
    mine = [dict(n, ssid=shown(n.get("ssid", ""))) for n in data if n.get("active")]
    data = mine + [
        {"ssid": "Library", "strength": 58, "secured": True, "security": "psk", "active": False, "saved": True},
        {"ssid": "Garden Cafe", "strength": 41, "secured": False, "security": "open", "active": False, "saved": False},
    ]
else:  # known: the network in use (when it is a picture network) and the demo's saved one
    data = [n for n in data if n.get("ssid") in ok] + [{"ssid": "Library", "security": "psk", "in_range": True}]
print(json.dumps(data))
sys.exit(r.returncode)
