#!/usr/bin/env bash
# tools/capture-site-shots.sh: every screenshot on omarkable.org, fresh from the tablet, in one command.
#
#   tools/capture-site-shots.sh [--only NAME,NAME] [--host omk-full] [--raw DIR] [--no-images]
#
# Environment: OMK_SSH_CONFIG (an SSH config with the host), OMK_SITE_PIN (the tablet's PIN when one is set: the
# run unlocks the lock screen with it and locks again at the end), OMK_REPO (the product, default ../repo).
#
# 1. Takes the tablet lock (mkdir ~/.hermes/cache/scratch/omk-tablet.lockdir; waits while another job holds it).
# 2. Checks that the tablet runs omarkable full mode and prints the build (omarkable-version).
# 3. Makes the demo content on this computer (tools/capture/make-demo.py: a sample reMarkable library with
#    neutral names, a public-domain book and page, Markdown) and copies it to the tablet's /tmp/omk-site/demo.
# 4. On the tablet (tools/capture/scene.sh, run as the session user): records the owner's session (display
#    settings, theme, workspace, open windows, app history), sets Interface size Medium and the omarkable theme,
#    opens each scene, grabs it with grim, closes it, and finally puts everything back and deletes the demo.
# 5. Copies the captures to RAW (default ~/.hermes/cache/scratch/omk-site-raw/<build>), writes the site's
#    pictures to assets/img/ (tools/capture/site-images.py: resized only, never retouched) with
#    assets/img/CAPTURES.json (name, capture time, build), and rebuilds the pages.
#
# Never touches ~/reMarkable on the tablet or the sync app's real pairing: the sync scenes run against the demo.
# Look at every new picture before committing (Wi-Fi names, addresses, names, document titles).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
WEB=$(cd "$HERE/.." && pwd)
HOST=omk-full
REPO=${OMK_REPO:-$WEB/../repo}
ONLY=""
RAW=""
IMAGES=1
LOCK=${OMK_TABLET_LOCK:-$HOME/.hermes/cache/scratch/omk-tablet.lockdir}
while [ $# -gt 0 ]; do
  case "$1" in
    --only) ONLY=${2//,/ }; shift 2 ;;
    --host) HOST=$2; shift 2 ;;
    --raw) RAW=$2; shift 2 ;;
    --no-images) IMAGES=0; shift ;;
    -h|--help) sed -n '2,26p' "$0"; exit 0 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
# The tablet in full mode is the SSH host omk-full (root, key login) in your SSH config, or in the file named by
# OMK_SSH_CONFIG.
CFG=()
[ -n "${OMK_SSH_CONFIG:-}" ] && CFG=(-F "$OMK_SSH_CONFIG")
SSH=(ssh ${CFG[@]+"${CFG[@]}"} -o BatchMode=yes "$HOST")
SCP=(scp ${CFG[@]+"${CFG[@]}"} -q)

# ---------------------------------------------------------------- the tablet lock
took=0     # 1 once the owner's session is recorded: restore it before leaving
locked=0   # 1 while this run holds the tablet lock
wifi=0     # 1 while the Wi-Fi stand-in is mounted on the tablet
# bar-wifi: the Wi-Fi panel lists the networks in range and the saved ones, which name the owner's and the
# neighbours' networks. For that scene only, tools/capture/wifi-standin.py is bind-mounted over the panel's root
# helper (demo names and documentation addresses; the network in use keeps its name only when OMK_SITE_WIFI names
# it, a network made for pictures), and unmounted right after the picture.
wifi_on() {
  "${SCP[@]}" "$HERE/capture/wifi-standin.py" "$HOST:/run/omk-site-wifi-standin"
  printf '%s\n' "${OMK_SITE_WIFI:-}" | "${SSH[@]}" 'cat >/run/omk-site-wifi-ok'
  "${SSH[@]}" 'set -e; R=$(readlink -f /usr/local/bin/omarkable-settings-root)
    chown root:root /run/omk-site-wifi-standin /run/omk-site-wifi-ok; chmod 755 /run/omk-site-wifi-standin
    cp -p "$R" /run/omk-site-real-sr; mount --bind /run/omk-site-wifi-standin "$R"'
  wifi=1
}
wifi_off() {
  [ "$wifi" = 1 ] || return 0
  wifi=0
  "${SSH[@]}" 'R=$(readlink -f /usr/local/bin/omarkable-settings-root); umount "$R" &&
    rm -f /run/omk-site-real-sr /run/omk-site-wifi-standin /run/omk-site-wifi-ok' ||
    echo "capture: the Wi-Fi stand-in may still be mounted, check the tablet" >&2
}
# Bluetooth names: tools/capture/bt-alias.py gives every device the tablet knows a neutral alias (Headphones,
# Keyboard) for the run and puts the owner's aliases back after it.
bt=0
bt_alias_on() {
  "${SSH[@]}" 'python3 /run/omk-site-bt-alias.py on' && bt=1 || echo "capture: Bluetooth aliases not set" >&2
}
bt_alias_off() {
  [ "$bt" = 1 ] || return 0
  bt=0
  "${SSH[@]}" 'python3 /run/omk-site-bt-alias.py off; rm -f /run/omk-site-bt-alias.py' ||
    echo "capture: the Bluetooth aliases may still be demo names, check /run/omk-site-bt-alias.json" >&2
}
# Bluetooth scans: a Bluetooth panel scans while it is open and lists every device in range by name (the
# neighbours' TVs, lamps and phones). For those scenes a D-Bus policy (root only, removed right after the picture)
# refuses the session user's StartDiscovery, so the panel shows Bluetooth on with its own devices and no scan;
# devices BlueZ still remembers from an earlier scan (not paired) are removed first.
noscan=0
NOSCAN='<busconfig><policy user="omk"><deny send_destination="org.bluez" send_interface="org.bluez.Adapter1" send_member="StartDiscovery"/></policy></busconfig>'
bt_noscan_on() {
  printf '%s\n' "$NOSCAN" | "${SSH[@]}" 'cat >/etc/dbus-1/system.d/omk-site-noscan.conf
    busctl call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
    bluetoothctl scan off >/dev/null 2>&1
    for d in $(bluetoothctl devices | cut -d" " -f2); do
      bluetoothctl info "$d" | grep -q "Paired: yes" || bluetoothctl remove "$d" >/dev/null 2>&1
    done; sleep 1' && noscan=1 || echo "capture: the no-scan policy did not go in" >&2
}
bt_noscan_off() {
  [ "$noscan" = 1 ] || return 0
  noscan=0
  "${SSH[@]}" 'rm -f /etc/dbus-1/system.d/omk-site-noscan.conf; busctl call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig' ||
    echo "capture: /etc/dbus-1/system.d/omk-site-noscan.conf may still be there, check the tablet" >&2
}
release() {
  wifi_off
  bt_alias_off
  # pkill -f matches whole command lines, so a remote shell whose line names the file would match and kill itself
  # before its rm: the pattern's [o] never matches its own text, and the rm runs in an ssh command of its own
  "${SSH[@]}" "pkill -f '[o]mk-site-vmouse[.]py'" 2>/dev/null || true
  "${SSH[@]}" 'rm -f /run/omk-site-vmouse.py /run/omk-site-vmouse.log' 2>/dev/null || true
  bt_noscan_off
  if [ "$took" = 1 ]; then
    took=0
    "${SSH[@]}" "su omk -c 'bash /tmp/omk-site/scene.sh restore'" || echo "capture: RESTORE FAILED, check the tablet" >&2
  fi
  if [ "$locked" = 1 ]; then
    locked=0
    rm -rf "$LOCK"
    echo "capture: lock released"
  fi
}
trap release EXIT
waited=0
until mkdir "$LOCK" 2>/dev/null; do
  [ "$waited" -ge 3600 ] && { echo "capture: the tablet lock is still held after 1 h: $(cat "$LOCK/owner" 2>/dev/null)" >&2; exit 3; }
  echo "capture: waiting for the tablet lock ($(cat "$LOCK/owner" 2>/dev/null))"
  sleep 60; waited=$((waited + 60))
done
locked=1
echo "web site captures (tools/capture-site-shots.sh), $(date)" >"$LOCK/owner"

# ---------------------------------------------------------------- the tablet, the build
"${SSH[@]}" 'grep -q "^ID=omarkable" /etc/os-release' || { echo "capture: $HOST is not omarkable full mode" >&2; exit 4; }
BUILD=$("${SSH[@]}" omarkable-version 2>/dev/null | head -1)
echo "capture: build $BUILD"
RAW=${RAW:-$HOME/.hermes/cache/scratch/omk-site-raw/$BUILD}
mkdir -p "$RAW"

# ---------------------------------------------------------------- demo content and the scene runner
TMP=$(mktemp -d "${TMPDIR:-/tmp}/omk-site.XXXXXX")
python3 "$HERE/capture/make-demo.py" "$TMP" >/dev/null
"${SSH[@]}" 'rm -rf /tmp/omk-site && mkdir -p /tmp/omk-site && chown omk:omk /tmp/omk-site'
tar -C "$TMP" -cf - demo | "${SSH[@]}" 'tar -C /tmp/omk-site -xf - && chown -R omk:omk /tmp/omk-site'
"${SCP[@]}" "$HERE/capture/scene.sh" "$HERE/capture/iwd-standin.py" "$HOST:/tmp/omk-site/"
# From the product (../repo, or OMK_REPO): its stand-in for iwd (the impala scene runs it on a private bus) and
# the pinned list of KOReader's starter classics (the Books scene shows only those).
"${SCP[@]}" "$REPO/apps/barpanels/tests/fake_iwd.py" "$REPO/apps/pen/books.txt" "$HOST:/tmp/omk-site/"
"${SCP[@]}" "$HERE/capture/ko-catalog.lua" "$HOST:/tmp/omk-site/"
"${SCP[@]}" "$HERE/capture/bt-alias.py" "$HOST:/run/omk-site-bt-alias.py"
"${SCP[@]}" "$HERE/capture/vmouse.py" "$HOST:/run/omk-site-vmouse.py"
rm -rf "$TMP"
# A PIN is set: scene.sh save unlocks with OMK_SITE_PIN (a file only omk can read, removed at once) and restore
# locks again. The PIN is never written into this repository.
if [ -n "${OMK_SITE_PIN:-}" ]; then
  printf '%s' "$OMK_SITE_PIN" | "${SSH[@]}" 'umask 077; cat >/tmp/omk-site/pin; chown omk:omk /tmp/omk-site/pin'
fi
"${SSH[@]}" "chown -R omk:omk /tmp/omk-site; su omk -c 'bash /tmp/omk-site/scene.sh save'"
took=1
bt_alias_on
"${SSH[@]}" "su omk -c 'bash /tmp/omk-site/scene.sh prep'"

SCENES=${ONLY:-$("${SSH[@]}" "su omk -c 'bash /tmp/omk-site/scene.sh list'")}
# times.txt keeps the lines of earlier batches into the same folder (an --only run must not drop their capture
# times); only the scenes of this run are replaced.
touch "$RAW/times.txt"
for s in $SCENES; do
  grep -v "^$s"$'\t' "$RAW/times.txt" >"$RAW/times.tmp" || true
  mv "$RAW/times.tmp" "$RAW/times.txt"
done
for s in $SCENES; do
  [ "$s" = bar-wifi ] && wifi_on
  # the mouse scene, and the scenes that press a button: a virtual USB mouse (root, /dev/uinput) while they run
  case "$s" in mouse | printers) "${SSH[@]}" 'nohup python3 /run/omk-site-vmouse.py 120 >/run/omk-site-vmouse.log 2>&1 & sleep 3' ;; esac
  case "$s" in bar-bluetooth | settings-bluetooth | bluetui) bt_noscan_on ;; esac
  if [ "$s" = settings-usb-drive ]; then
    # Drive mode drops the USB network this SSH runs over: start the scene detached, wait for the link to come back
    # (the scene puts Network back; the tablet does by itself after 120 s), then fetch the picture
    "${SSH[@]}" "nohup su omk -c 'bash /tmp/omk-site/scene.sh shot $s' >/tmp/omk-site/usb-drive.log 2>&1 &" || true
    sleep 30
    for _ in $(seq 30); do ssh ${CFG[@]+"${CFG[@]}"} -o BatchMode=yes -o ConnectTimeout=5 "$HOST" true 2>/dev/null && break; sleep 6; done
    "${SSH[@]}" 'for _ in $(seq 30); do pgrep -f "[s]cene.sh shot settings-usb-drive" >/dev/null || break; sleep 2; done' || true
  else
    "${SSH[@]}" "su omk -c 'bash /tmp/omk-site/scene.sh shot $s'" || true
  fi
  case "$s" in mouse | printers) "${SSH[@]}" "pkill -f '[o]mk-site-vmouse[.]py'; rm -f /tmp/omk-site/mouse-off; sleep 1" || true ;; esac
  case "$s" in bar-bluetooth | settings-bluetooth | bluetui) bt_noscan_off ;; esac
  [ "$s" = bar-wifi ] && wifi_off
  if "${SCP[@]}" "$HOST:/tmp/omk-site/out/$s.png" "$RAW/$s.png" 2>/dev/null; then
    printf '%s\t%s\t%s\n' "$s" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$BUILD" >>"$RAW/times.txt"
  else
    echo "capture: no picture for $s" >&2
  fi
done
"${SSH[@]}" 'rm -rf /tmp/omk-site/out'
release

echo "capture: $(wc -l <"$RAW/times.txt" | tr -d ' ') pictures in $RAW"
if [ "$IMAGES" = 1 ]; then
  python3 "$HERE/capture/site-images.py" "$RAW"
  python3 "$HERE/build.py"      # the pages pick up the pictures that now exist
fi
