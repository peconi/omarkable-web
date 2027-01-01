#!/usr/bin/env bash
# tools/capture/scene.sh: runs ON THE TABLET (full mode), as the session user omk, pushed and started by
# tools/capture-site-shots.sh. It never touches ~/reMarkable or the sync app's real config: the sync scenes run
# the sync app against the demo library in /tmp/omk-site/demo with XDG_* and OMK_RMSYNC_DIR pointing there.
#
#   scene.sh save            record the session (display settings, theme, workspace, open windows, app state)
#   scene.sh prep            Interface size Medium, Menu text Medium, the omarkable theme, color Everything
#   scene.sh shot NAME       open scene NAME, grab it with grim to /tmp/omk-site/out/NAME.png, close it again
#   scene.sh restore         put back what save recorded, close every window a scene opened, remove the demo
#   scene.sh list            the scene names, in capture order
set -u
B=/tmp/omk-site
OUT=$B/out
SAVE=$B/saved
DEMO=$B/demo
export XDG_RUNTIME_DIR=/run/user/$(id -u)
# The session's own OMARCHY_PATH and WAYLAND_DISPLAY (Omarchy Shell's environment, else sway's): an ssh
# login has neither, and upstream's omarchy-shell finds the running shell by them, so without them the
# Omarchy menu never opened ("OMARCHY_PATH is not set"). The session sets /usr/share/omarchy.
sp=$(pgrep -u "$(id -u)" -x quickshell | head -1); [ -n "$sp" ] || sp=$(pgrep -u "$(id -u)" -x sway | head -1)
for v in OMARCHY_PATH WAYLAND_DISPLAY; do
  [ -n "${!v:-}" ] || [ -z "$sp" ] || [ ! -r "/proc/$sp/environ" ] && continue
  val=$(tr '\0' '\n' <"/proc/$sp/environ" | sed -n "s/^$v=//p" | head -1)
  [ -n "$val" ] && export "$v=$val"
done
export OMARCHY_PATH=${OMARCHY_PATH:-/usr/share/omarchy}
export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-1}
export PATH=$PATH:$OMARCHY_PATH/bin
SWAYSOCK=$(ls "$XDG_RUNTIME_DIR"/sway-ipc.*.sock 2>/dev/null | head -1)
export SWAYSOCK
mkdir -p "$OUT" "$SAVE"

# The owner's list (2026-12-28) first, in his order: the status bar left to right with each item open, every Settings
# tab (and its lower part), About on Kanagawa, the eight themes in Color and Paper, Keep your reMarkable OS, the
# mouse, DOOM in play, printing, the books and their catalog. Then the rest of the site's scenes. settings-usb-drive
# is not in this list: it drops the USB network, so tools/capture-site-shots.sh runs it on its own (--only, last).
THEMES="omarkable catppuccin-latte kanagawa gruvbox nord rose-pine-dawn everforest tokyo-night"
SCENES="omarchy-menu app-grid bar-weather bar-localsend bar-color bar-bluetooth bar-audio bar-wifi bar-frontlight bar-battery
bar-refresh bar-gear settings-general settings settings-display-2 settings-network
settings-bluetooth settings-usb settings-update about-kanagawa $(for t in $THEMES; do printf 'theme-%s-color theme-%s-paper ' "$t" "$t"; done)
keep-remarkable mouse doom printers print-dialog books books-catalog
fastfetch desktop bar-calendar radio update keys about start-welcome start-pin start-style start-hand tiling terminals tmux
koreader xournalpp keyboard sync-library sync-files sync-pair omawrite neovim yazi omaview cliamp wiremix bluetui impala
btop signal system-menu secure speedtest hero-kanagawa-desktop"

# Settings' tabs, tapped with sway's own seat cursor (a click, as a mouse or the pen gives it) at their centres in
# layout coordinates at Interface size Medium (output 2160 x 1620 at scale 2: 1080 x 810). Measured on the
# tablet from a capture of the Display & power tab.
TAB_Y=${OMK_SITE_TAB_Y:-40}
TAB_USB_X=${OMK_SITE_TAB_USB_X:-470}
TAB_GENERAL_X=${OMK_SITE_TAB_GENERAL_X:-560}

say() { printf 'scene: %s\n' "$*" >&2; }
sm() { swaymsg "$@" >/dev/null 2>&1; }
# The capture-only hour (the owner's rule: hour 14 in every picture, as the bar's capture-only clock format shows it):
# every app a scene starts gets a TZ whose local hour is 14 now, so a clock or a file time drawn inside a window
# (Neovim's status line, ls, btop, KOReader's footer) agrees with the bar. The system clock is never changed.
TZ14="OMK$(( (10#$(date -u +%H) - 14 + 24) % 24 ))"
run() { swaymsg exec -- "env TZ=$TZ14 $*" >/dev/null; }      # start in the session's own environment
settle() { sleep "${1:-3}"; }

# Windows (con ids) open right now, one per line.
cons() {
  swaymsg -t get_tree | python3 -c '
import json, sys
def walk(n):
    if n.get("type") in ("con", "floating_con") and (n.get("app_id") or n.get("window_properties")) and not n.get("nodes"):
        print(n["id"])
    for c in n.get("nodes", []) + n.get("floating_nodes", []):
        walk(c)
walk(json.load(sys.stdin))'
}

# Wait until a window that was not there before appears (up to $1 s), then $2 more seconds for it to draw.
wait_new() {
  local t=0 lim=${1:-20}
  while [ "$t" -lt "$lim" ]; do
    if [ -n "$(comm -13 <(sort "$SAVE/cons.scene") <(cons | sort))" ]; then settle "${2:-3}"; return 0; fi
    sleep 1; t=$((t + 1))
  done
  say "no new window after ${lim}s"; return 1
}

# Close every window that was not open when the scene began.
close_new() {
  local id
  for id in $(comm -13 <(sort "$SAVE/cons.scene") <(cons | sort)); do sm "[con_id=$id] kill"; done
  sleep 1
  for id in $(comm -13 <(sort "$SAVE/cons.scene") <(cons | sort)); do sm "[con_id=$id] kill"; done
}

grab() { grim "$OUT/$1.png" && say "grabbed $1 ($(stat -c %s "$OUT/$1.png") bytes)"; }

# A workspace with no window of the owner's on it, 1 first (the bar then shows workspace 1).
free_ws() {
  swaymsg -t get_tree | python3 -c '
import json, sys
t = json.load(sys.stdin)
used = set()
def walk(n, ws=None):
    if n.get("type") == "workspace": ws = n.get("name")
    if n.get("type") in ("con", "floating_con") and not n.get("nodes") and ws: used.add(ws)
    for c in n.get("nodes", []) + n.get("floating_nodes", []): walk(c, ws)
walk(t)
print(next((w for w in "12345" if w not in used), "5"))'
}

term() { # term APP_ID COMMAND...: a foot window running COMMAND, then a shell
  local id=$1; shift
  run "foot -a $id -- bash -c '$*; exec bash -l'"
}

yazi_demo() { # yazi_demo APP_ID DIR: yazi in DIR of a demo home (Documents, Downloads, Pictures, reMarkable), so its
  # header reads ~/DIR like on a user's tablet. HOME goes to yazi only; its config stays the session's own.
  local h=$DEMO/home cfg=${XDG_CONFIG_HOME:-$HOME/.config}
  if [ ! -d "$h" ]; then
    mkdir -p "$h/Downloads" "$h/Pictures"
    cp -a "$DEMO/Documents" "$h/Documents"
    cp -a "$DEMO/reMarkable" "$h/reMarkable"
  fi
  term "$1" "cd $h/$2 && HOME=$h XDG_CONFIG_HOME=$cfg yazi"
}

firstrun() { # firstrun KEYS...: the first-run wizard on a scratch state dir (never the real answers), keys typed in
  rm -rf "$B/fr"; mkdir -p "$B/fr"
  printf 'OMK_TIMEZONE=America/New_York\n' >"$B/fr/session.conf"
  [ -r /var/lib/omarkable/state/remarkable.env ] && cp /var/lib/omarkable/state/remarkable.env "$B/fr/"
  # OMK_FIRSTRUN_SYSTEM=0 with the scratch OMK_STATE_DIR: docs/firstrun.md's test way, so no answer reaches sudo,
  # the PIN or the system even if a scene went past the screens it shows
  run "env OMK_STATE_DIR=$B/fr OMK_FIRSTRUN_SYSTEM=0 foot -c /usr/local/share/omarkable/config/firstrun/foot.ini -a omarkable-firstrun -T omarkable -- /usr/local/bin/omarkable-firstrun-ui wizard"
  wait_new 20 4
  local k
  for k in "$@"; do
    case "$k" in
      RET) wtype -k Return ;;
      DOWN) wtype -k Down ;;
      *) wtype "$k" ;;
    esac
    sleep 1.5
  done
  settle 2
}

rmsync_demo() { # rmsync_demo CONFIG_DIR: the sync app's window over the demo library
  # Only the sync app gets the demo's XDG paths: foot itself keeps the user's foot.ini (the light terminal).
  run "foot -a omk-site-rmsync -T reMarkable -- env XDG_CONFIG_HOME=$DEMO/rmsync/$1 XDG_STATE_HOME=$DEMO/rmsync/state XDG_CACHE_HOME=$B/cache XDG_DATA_HOME=$B/data OMK_RMSYNC_DIR=$DEMO/reMarkable omarkable-rmsync tui"
}

settings_demo() { # settings_demo PAGE: a Settings window of its own (never the resident grid) whose Wi-Fi rows show
  # demo networks: a stand-in sudo answers omarkable-settings-root's "wifi status" and "wifi list" with neutral names
  # and a documentation address, so no real network name or address reaches a picture. Everything else (Wake on
  # LAN, the printer count, the display state) is the tablet's own. The private runtime dir holds links to the
  # session's sockets except the resident grid's, so omarkable-grid starts a window of its own.
  local rt=$B/rt fb=$B/fakebin f
  rm -rf "$rt" "$fb"; mkdir -p "$rt" "$fb"; chmod 700 "$rt"
  for f in "$XDG_RUNTIME_DIR"/* "$XDG_RUNTIME_DIR"/.[!.]*; do
    [ -e "$f" ] || continue
    case ${f##*/} in omarkable-grid.* | omarkable-display.json) ;; *) ln -s "$f" "$rt/" ;; esac
  done
  # The display state without the development stay-awake note ("On for now: an agent holds the tablet awake"),
  # which a user's tablet never shows: the Wake on LAN row then shows the user's own choice.
  python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); d.pop("wake_net_now", None); json.dump(d, open(sys.argv[2], "w"))' \
    "$XDG_RUNTIME_DIR/omarkable-display.json" "$rt/omarkable-display.json" 2>/dev/null || say "display state not copied"
  cat >"$fb/sudo" <<'FAKE'
#!/bin/bash
if [ "$1" = -n ] && [ "$2" = /usr/local/bin/omarkable-settings-root ] && [ "$3" = wifi ]; then
  case "$4" in
    status) echo '{"enabled": true, "ssid": "Cloud Propeller", "strength": 82, "ip": "192.0.2.50"}'; exit 0 ;;
    list) echo '[{"ssid": "Cloud Propeller", "strength": 82, "secured": true, "active": true, "saved": true},
 {"ssid": "Library", "strength": 58, "secured": true, "active": false, "saved": true},
 {"ssid": "Garden Cafe", "strength": 41, "secured": false, "active": false, "saved": false}]'; exit 0 ;;
  esac
fi
exec /usr/bin/sudo "$@"
FAKE
  chmod 755 "$fb/sudo"
  run "env XDG_RUNTIME_DIR=$rt PATH=$fb:/usr/local/bin:/usr/bin omarkable-grid $1"
}

menu_shot() { # menu_shot NAME ROUTE: the Omarchy menu at ROUTE, opened the way the bar's button opens it
  omarkable-bar menu "$2" >/dev/null 2>&1 || say "menu $2 did not open (omarkable-bar menu: status $?)"
  settle 5
  grab "$1"
  if [ "$(omarkable-bar kind)" = omarchy ]; then omarchy-menu close >/dev/null 2>&1; else wtype -k Escape; fi
  settle 1
}

panel_shot() { # panel_shot NAME TARGET [SECONDS]: a bar dropdown, opened through the shell's IPC as a tap opens it
  omarchy-shell "$2" open >/dev/null 2>&1 || say "the $2 panel did not open (omarchy-shell: $?)"
  settle "${3:-5}"; grab "$1"; omarchy-shell "$2" close >/dev/null 2>&1; settle 1
}

WEATHER=$HOME/.local/state/omarchy/settings/weather.json
weather_back() { # the owner's weather location again: his file put back, or none (the shell then finds the place itself)
  [ -e "$SAVE/weather.moved" ] || return 0
  if [ -e "$SAVE/weather.json" ]; then cp -p "$SAVE/weather.json" "$WEATHER"; else rm -f "$WEATHER"; fi
  rm -f "$SAVE/weather.moved" "$SAVE/weather.json"
}

first_background() { # the current theme's own first background (never one of the owner's own pictures, the
  # "yours" lines of the list, which come first)
  local stem
  stem=$(omarkable-theme background list 2>/dev/null | awk -F'\t' '$NF != "yours" { print substr($1, 3); exit }')
  if [ -n "$stem" ]; then omarkable-theme background set "$stem" >/dev/null 2>&1 || say "background $stem not set"
  else say "no background of the theme's own in the list"; fi
}

theme_shot() { # theme_shot NAME THEME COLOR: the theme with its first background, a small palette terminal below
  # the color level first, then the theme in that level's variant (paper: grayscale-safe palette and art; the
  # level alone left the color variant's palette in the terminal)
  omarkable-display color "$3" >/dev/null 2>&1
  omarkable-theme set "$2" --variant "$([ "$3" = off ] && echo paper || echo color)" >/dev/null 2>&1
  first_background
  # the first switch to a theme shows the mark while its background is made: give it time to finish
  settle "${OMK_SITE_THEME_SETTLE:-15}"
  run "foot -a omk-site-palette -- bash -c '$DEMO/palette.sh; exec bash -l'"
  wait_new 15 1
  # low on the screen: the omarkable theme's wallpaper (the mark over the lettering) sits in the upper half
  sm '[app_id="omk-site-palette"] floating enable, resize set 1150 230, move position 42 600'
  settle 3
  grab "$1"
  # back to prep's look, or every later scene of the run shows this theme's bar and accents
  omarkable-theme set omarkable >/dev/null 2>&1
  omarkable-display color all >/dev/null 2>&1
  settle 4
}

click() { # click X Y: one click with sway's own seat cursor at layout X,Y (what a mouse or the pen gives a window)
  sm "seat - cursor set $1 $2"; sleep 0.4
  sm "seat - cursor press button1"; sleep 0.15; sm "seat - cursor release button1"
}

scroll_down() { # scroll_down N: N pages down in Settings, by its own Page Down key (omarkable-grid's on_key scrolls
  # the page shown by most of its height; sway's seat cursor button5 never reached the GTK page)
  local i
  for i in $(seq "${1:-1}"); do wtype -k Next; sleep 0.8; done
  settle 3
}

settings_page() { # settings_page NAME PAGE [SCROLL]: Settings in a window of its own on PAGE (omarkable-grid's own
  # page names: general, power, wifi, bluetooth, usb, update), scrolled SCROLL pages down, grabbed, closed
  settings_demo "$2"; settle 8
  [ -n "${3:-}" ] && scroll_down "$3"
  grab "$1"
  pkill -u "$(id -u)" -f "omarkable-grid $2"; settle 1
}

menu_focus() { # menu_focus NAME ROUTE DOWNS: the Omarchy menu at ROUTE with the focus DOWNS rows down
  omarkable-bar menu "$2" >/dev/null 2>&1 || say "menu $2 did not open"
  settle 5
  local i; for i in $(seq "$3"); do wtype -k Down; sleep 0.6; done
  settle 2; grab "$1"
  if [ "$(omarkable-bar kind)" = omarchy ]; then omarchy-menu close >/dev/null 2>&1; else wtype -k Escape; fi
  settle 1
}

cups_standin() { # cups_standin on|off: a private CUPS server of the run's own (a socket in $B/cups) holding one demo
  # printer, "Laser Printer" in "Office", so Print Settings and print dialogs started with CUPS_SERVER pointing at it
  # never list a real printer's name, model or address. PROBE: cupsd as the session user with this config.
  local c=$B/cups
  case "$1" in
    on)
      rm -rf "$c"; mkdir -p "$c/spool" "$c/cache" "$c/log" "$c/ppd"
      printf 'Listen %s/sock\nBrowsing No\nDefaultAuthType None\nWebInterface No\n<Location />\n  Order allow,deny\n  Allow all\n</Location>\n' "$c" >"$c/cupsd.conf"
      printf 'ServerRoot %s\nRequestRoot %s/spool\nCacheDir %s/cache\nStateDir %s\nErrorLog %s/log/error_log\nAccessLog %s/log/access_log\nPageLog %s/log/page_log\nFileDevice Yes\n' \
        "$c" "$c" "$c" "$c" "$c" "$c" "$c" >"$c/cups-files.conf"
      cupsd -f -c "$c/cupsd.conf" -s "$c/cups-files.conf" >"$c/log/cupsd.out" 2>&1 &
      echo $! >"$c/cupsd.pid"; sleep 2
      CUPS_SERVER=$c/sock lpadmin -p Laser_Printer -D "Laser Printer" -L Office -v file:///dev/null -m raw -E 2>>"$c/log/cupsd.out" ||
        say "printers: the demo printer was not added"
      ;;
    off) [ -s "$c/cupsd.pid" ] && kill "$(cat "$c/cupsd.pid")" 2>/dev/null; rm -rf "$c" ;;
  esac
}

KO_PATCH=${XDG_CONFIG_HOME:-$HOME/.config}/koreader/patches/2-zz-omk-site-catalog.lua   # books-catalog's, one start

vclick() { # vclick X Y: one real left click at X,Y in the grab's own pixels (2160 x 1620), by the run's virtual mouse
  # (tools/capture/vmouse.py: tools/capture-site-shots.sh plugs it in for the scenes that press a button, and the
  # file $B/click asks it for a click). sway's seat cursor press alone never reached the apps' windows, and the
  # seat cursor takes layout px: the grab's px over the output scale (1.75 at Interface size Medium).
  local sc; sc=$(swaymsg -t get_outputs | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["scale"])')
  sm "seat - cursor set $(python3 -c "print(round($1 / $sc), round($2 / $sc))")"; sleep 0.4
  touch "$B/click"; local i; for i in $(seq 20); do [ -e "$B/click" ] || break; sleep 0.3; done
  [ -e "$B/click" ] && { rm -f "$B/click"; say "vclick: no virtual mouse took the click"; }
  return 0
}

settings_tab() { # settings_tab NAME: Settings on its Display & power tab in a window of its own, then the tab NAME
  settings_demo settings; settle 7
  case "$1" in
    usb) click "$TAB_USB_X" "$TAB_Y" ;;
    general) click "$TAB_GENERAL_X" "$TAB_Y" ;;
  esac
  settle 5
}

tone() { # tone on|off: the demo's quiet tone playing (a stream for the sound scenes to show), and stopped again
  case "$1" in
    on) pw-play --volume 0.1 "$DEMO/music/Sine at 440 Hz.wav" >/dev/null 2>&1 &
        echo $! >"$SAVE/tone.pid"; settle 2 ;;
    off) [ -s "$SAVE/tone.pid" ] && kill "$(cat "$SAVE/tone.pid")" 2>/dev/null; rm -f "$SAVE/tone.pid" ;;
  esac
}

books_dir() { # the folder the Books scene opens: ~/Documents/Books when it holds only the starter classics (the
  # pinned list apps/pen/books.txt, by SHA-256; KOReader's .sdr folders beside them are its own), else a copy of
  # just those classics in the demo home, so no book of the owner's own can show
  local real=$HOME/Documents/Books d=$DEMO/home/Documents/Books f sum other=0
  if [ -d "$real" ] && [ -r "$B/books.txt" ]; then
    for f in "$real"/*; do
      [ -e "$f" ] || continue
      case "$f" in *.sdr) continue ;; esac
      sum=$(sha256sum "$f" | cut -d' ' -f1)
      grep -q "^$sum " "$B/books.txt" || other=$((other + 1))
    done
    if [ "$other" = 0 ]; then echo "$real"; return; fi
    mkdir -p "$d"
    for f in "$real"/*.epub; do
      [ -e "$f" ] || continue
      sum=$(sha256sum "$f" | cut -d' ' -f1)
      grep -q "^$sum " "$B/books.txt" && cp "$f" "$d/"
    done
  fi
  mkdir -p "$d"; echo "$d"
}

impala_demo() { # impala over the demo Wi-Fi: a private D-Bus bus where tools/capture/iwd-standin.py answers as iwd
  rm -rf "$B/iwd"; mkdir -p "$B/iwd"
  dbus-daemon --session --address="unix:path=$B/iwd/bus" --fork --print-pid >"$B/iwd/bus.pid" 2>/dev/null ||
    { say "impala: no private bus"; return 1; }
  DBUS_SYSTEM_BUS_ADDRESS="unix:path=$B/iwd/bus" python3 "$B/iwd-standin.py" "$B/iwd/store" >"$B/iwd/standin.log" 2>&1 &
  echo $! >"$B/iwd/standin.pid"
  sleep 3
  run "foot -a omk-site-impala -- env DBUS_SYSTEM_BUS_ADDRESS=unix:path=$B/iwd/bus impala"
}
impala_stop() {
  local p
  for p in "$B/iwd/standin.pid" "$B/iwd/bus.pid"; do [ -s "$p" ] && kill "$(cat "$p")" 2>/dev/null; done
  rm -rf "$B/iwd"
}

titled() { # titled TITLE: a window with that title is open now
  swaymsg -t get_tree | python3 -c '
import json, sys
want = sys.argv[1]
def walk(n):
    if n.get("name") == want and not n.get("nodes"): sys.exit(0)
    for c in n.get("nodes", []) + n.get("floating_nodes", []): walk(c)
walk(json.load(sys.stdin)); sys.exit(1)' "$1"
}

shot() {
  local name=$1
  cons >"$SAVE/cons.scene"
  # no dropdown of the bar left open from before (a stray tap on the gear showed its panel over three scenes)
  omarchy-shell omarkable.settings close >/dev/null 2>&1
  sm "workspace number $(free_ws)"
  settle 1
  case "$name" in
    speedtest) # Omarchy's disk and network speed tests as the Omarchy menu's Trigger > Speed Test rows start them
      # (omarkable-speedtest: upstream's helpers in light floating windows, numbers only, no server name), side by side
      # over Rose Pine Dawn's first background in color (the owner, 2026-12-28), then the omarkable theme again
      omarkable-display color all >/dev/null 2>&1
      omarkable-theme set rose-pine-dawn --variant color >/dev/null 2>&1; first_background
      settle "${OMK_SITE_THEME_SETTLE:-15}"
      # omarkable-speedtest's own window (app_id, title, size, font as it opens itself), kept open after the test:
      # a stray tap ends its read loop and would close it before the picture (the disk window vanished once)
      local st="foot -a org.omarchy.speedtest -W 46x15 -o 'font=JetBrainsMono Nerd Font:size=16' -o pad=24x16"
      run "$st -T 'Disk Speed Test' -- bash -c 'omarkable-speedtest disk; sleep 900'"; wait_new 15 2
      # side by side: each a little narrower than foot -W makes it (two of 643 px do not fit 1234), the text still fits
      sm "[app_id=\"org.omarchy.speedtest\" title=\"Disk Speed Test\"] resize set 608 444, move position ${OMK_SITE_SPEED_L:-6 250}"
      run "$st -T 'Network Speed Test' -- bash -c 'omarkable-speedtest network; sleep 900'"; sleep 4
      sm "[app_id=\"org.omarchy.speedtest\" title=\"Network Speed Test\"] resize set 608 444, move position ${OMK_SITE_SPEED_R:-620 250}"
      settle "${OMK_SITE_SPEED_SETTLE:-50}"; grab "$name"
      close_new; omarkable-theme set omarkable >/dev/null 2>&1; omarkable-display color all >/dev/null 2>&1; settle 4 ;;
    # fastfetch waits 2 s: run as a new foot's first command it can ask the cell size before foot has its
    # fractional scale, and the mark then comes out larger than the columns it reserves (clipped by the text)
    fastfetch) term omk-site-ff "clear; sleep 2; clear; fastfetch"; wait_new 15 8; grab "$name" ;;
    desktop) settle 2; grab "$name" ;;
    app-grid) omarkable-grid apps; settle 3; grab "$name"; omarkable-grid apps; settle 1 ;;
    omarchy-menu) menu_shot "$name" root ;;
    system-menu) menu_shot "$name" system ;;
    settings) # the default auto-sleep shows (prep turns it off for the run), then off again
      # `power` opens Settings on its Display & power tab whatever the tab order; `settings` closes it again
      omarkable-display autosleep 30 >/dev/null 2>&1; omarkable-grid power; settle 4; grab "$name"; omarkable-grid settings
      omarkable-display autosleep off >/dev/null 2>&1; settle 1 ;;
    settings-network) settings_demo wifi; settle 8; grab "$name"; pkill -u "$(id -u)" -f "omarkable-grid wifi" ; settle 1 ;;
    settings-bluetooth) settings_demo bluetooth; settle 10; grab "$name"; pkill -u "$(id -u)" -f "omarkable-grid bluetooth"; settle 1 ;;
    # every tab by its own page name (omarkable-grid general|power|wifi|bluetooth|usb|update), so no tab is tapped;
    # the -2 scenes are the lower part of the same tab
    settings-general) settings_page "$name" general ;;
    settings-general-2) settings_page "$name" general 2 ;;
    settings-display-2) settings_page "$name" power 2 ;;
    settings-network-2) settings_page "$name" wifi 2 ;;   # Wake on LAN and Printers (a count only, no names)
    settings-usb) settings_page "$name" usb ;;
    settings-update) settings_page "$name" update ;;
    settings-usb-drive) # Drive mode with the 8 GB exFAT drive: this drops the USB network (SSH over the cable), so
      # tools/capture-site-shots.sh starts it detached and waits; the mode goes back to Network here (and by itself
      # after 120 s); the drive's files are never shown
      omarkable-usbmode drive >/dev/null 2>&1 || say "usb: Drive did not start"
      settle 6; settings_page "$name" usb
      omarkable-usbmode network >/dev/null 2>&1 || say "usb: back to Network failed (it returns by itself in 120 s)" ;;
    hero-kanagawa-desktop) # the empty desktop over Kanagawa's first background (the Great Wave) in color, the bar and
      # nothing else, as about-kanagawa sets it up (the hero intro, 2026-12-28), then the omarkable theme again
      omarkable-theme set kanagawa >/dev/null 2>&1; omarkable-display color all >/dev/null 2>&1; first_background
      settle "${OMK_SITE_THEME_SETTLE:-15}"; grab "$name"
      omarkable-theme set omarkable >/dev/null 2>&1; settle 4 ;;
    about-kanagawa) # About (fastfetch) over Kanagawa's colored background (the Great Wave), then the omarkable theme
      omarkable-theme set kanagawa >/dev/null 2>&1; omarkable-display color all >/dev/null 2>&1; first_background
      settle "${OMK_SITE_THEME_SETTLE:-15}"
      run omarkable-about; wait_new 15 5; grab "$name"
      close_new; omarkable-theme set omarkable >/dev/null 2>&1; settle 4 ;;
    theme-*-color | theme-*-paper) # the eight themes, each in Color and in Paper
      local tid=${name#theme-}; tid=${tid%-*}
      theme_shot "$name" "$tid" "$([ "${name##*-}" = color ] && echo all || echo off)" ;;
    keep-remarkable) # Keep your reMarkable OS: the power menu with Go to reMarkable focused (About, Lock, Reboot, Go to
      # reMarkable, Power off: three rows down), never About; PROBE: the focus starts on the first row
      menu_focus "$name" system 3 ;;
    mouse) # a mouse's cursor over an app grid tile: tools/capture-site-shots.sh plugs in the virtual mouse
      # (tools/capture/vmouse.py, as root) for this scene; grim -c draws the cursor into the picture
      omarkable-grid apps; settle 3
      sm "seat - cursor set ${OMK_SITE_MOUSE_AT:-652 318}"; settle 2
      grim -c "$OUT/$name.png" && say "grabbed $name ($(stat -c %s "$OUT/$name.png") bytes)"
      omarkable-grid apps; settle 1 ;;
    printers) # Print Settings on the tablet's own CUPS (the private stand-in's cupsd does not start as the session
      # user): Add opens Select Device, whose Network Printer lists the printers Avahi finds on the network. The
      # printer names are blurred in the picture before it goes on the site (the owner, 2026-12-28).
      run system-config-printer; wait_new 25 8
      vclick 1080 322; settle 8      # Add, under "There are no printers configured yet"
      vclick 522 588; settle 12      # Network Printer's expander in Select Device
      touch "$B/mouse-off"; settle 4 # the virtual mouse goes, and its pointer with it
      grab "$name" ;;
    print-dialog) # an app's print dialog over the demo printer only: Papers with the public-domain page, Ctrl+P
      cups_standin on; run "env CUPS_SERVER=$B/cups/sock papers $DEMO/markup/walden.pdf"; wait_new 30 6
      wtype -M ctrl p -m ctrl; settle 6; grab "$name"; wtype -k Escape; close_new; cups_standin off ;;
    books-catalog) # KOReader's catalog on Standard Ebooks over Wi-Fi, in the demo home (no catalog of the owner's):
      # tools/capture/ko-catalog.lua, a user patch for this one start, opens the OPDS catalog and Standard Ebooks in it
      local cd; cd=$(books_dir)
      mkdir -p "${KO_PATCH%/*}"; cp "$B/ko-catalog.lua" "$KO_PATCH"
      run "env HOME=$DEMO/home XDG_CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config} koreader '$cd'"; wait_new 40 10
      settle "${OMK_SITE_KO_CATALOG_SETTLE:-25}"; rm -f "$KO_PATCH"; grab "$name" ;;
    update) run "omarkable-update tui"; wait_new 20 6; grab "$name" ;;
    bar-battery) # one battery item: the Marker shows as the PEN section under the power profile
      omarchy-shell omarchy.power open >/dev/null 2>&1 || say "the battery panel did not open (omarchy-shell: $?)"
      settle 6; grab "$name"; omarchy-shell omarchy.power close >/dev/null 2>&1; settle 1 ;;
    bar-gear) panel_shot "$name" omarkable.settings 6 ;;
    # Bluetooth names: tools/capture-site-shots.sh gives the paired devices demo aliases for the run
    bar-bluetooth) panel_shot "$name" omarchy.bluetooth 8 ;;
    bar-audio) panel_shot "$name" omarchy.audio 6 ;;
    radio) # Radio Atlas, the globe, as the bar's globe opens it; left alone when the owner has it open
      if titled "Radio Atlas"; then say "radio: Radio Atlas is open already (the owner's), skipped"; return 0; fi
      # omarkable-radio open is the grid tile's and the Omarchy menu's way in (the bar's globe shows only while
      # Radio Atlas is open or playing); upstream's shell toggle where that command is not there yet
      if command -v omarkable-radio >/dev/null; then omarkable-radio open >/dev/null 2>&1 || say "radio: did not open"
      else omarchy-shell shell toggle akshar.radio-atlas >/dev/null 2>&1 || say "radio: did not open (omarchy-shell: $?)"; fi
      wait_new 25 20; grab "$name"
      titled "Radio Atlas" && omarchy-shell shell toggle akshar.radio-atlas >/dev/null 2>&1; settle 2 ;;
    # bar-wifi lists network names: tools/capture-site-shots.sh puts a stand-in helper in place for it (demo names)
    bar-wifi) panel_shot "$name" omarkable.wifi 10 ;;
    bar-frontlight) panel_shot "$name" omarkable.frontlight ;;
    bar-localsend) panel_shot "$name" omarkable.localsend 8 ;;
    bar-refresh) panel_shot "$name" omarkable.refresh ;;
    bar-color) panel_shot "$name" omarkable.color ;;
    bar-calendar) panel_shot "$name" omarchy.clock ;;
    bar-weather) # Powell, Ohio, where omarkable is made (the owner's choice); his location file is kept and put back
      [ -e "$WEATHER" ] && cp -p "$WEATHER" "$SAVE/weather.json"
      touch "$SAVE/weather.moved"
      omarchy-weather-location --set "Powell, Ohio" 40.1578,-83.0752 --country US >/dev/null 2>&1 || say "weather: place not set"
      settle 25   # the shell reads the file and fetches the forecast
      panel_shot "$name" omarchy.weather 8
      weather_back ;;
    keys) run omarkable-keybindings; wait_new 15 3; grab "$name" ;;
    about) run omarkable-about; wait_new 15 5; grab "$name" ;;
    start-welcome) firstrun; grab "$name" ;;
    start-pin) firstrun RET; grab "$name" ;;
    start-style) firstrun RET 135790 135790; grab "$name" ;;
    start-hand) firstrun RET 135790 135790 RET RET; grab "$name" ;;
    tiling)
      run "omawrite $DEMO/write/notes-from-the-train.md"; wait_new 25 3
      cons >"$SAVE/cons.scene2"
      term omk-site-nv "nvim $DEMO/write/ideas.md"; settle 6
      sm '[app_id="omk-site-nv"] split v'
      term omk-site-sh "cd $DEMO/Documents && eza -l --color=always && git --no-pager log --oneline -3 2>/dev/null; true"; settle 5
      cat "$SAVE/cons.scene" >/dev/null; grab "$name" ;;
    terminals)
      term omk-site-t1 "cd $DEMO/Documents && eza --tree --level=2 --color=always"; wait_new 15 2
      term omk-site-t2 "cd $DEMO/write && bat --color=always --style=plain notes-from-the-train.md"; settle 3
      term omk-site-t3 "fastfetch --logo none"; settle 5
      grab "$name" ;;
    theme-everforest) theme_shot "$name" everforest all ;;   # the older names, still in DECKS until the new captures
    theme-tokyo-night) theme_shot "$name" tokyo-night all ;;
    koreader) run "koreader $DEMO/books/pride-and-prejudice.epub"; wait_new 40 12; grab "$name" ;;
    xournalpp) run "xournalpp $DEMO/markup/walden.xopp"; wait_new 40 10; grab "$name" ;;
    keyboard)
      run "omawrite $DEMO/write/ideas.md"; wait_new 25 3
      # show and hide, never toggle: the new keyboard may already be up for the text window, and a toggle then hides it
      omarkable-osk show >/dev/null 2>&1; settle 6; grab "$name"; omarkable-osk hide >/dev/null 2>&1 ;;
    sync-library) rmsync_demo config; wait_new 15 6; wtype -k Down; sleep 1; wtype -k Down; settle 2; grab "$name" ;;
    sync-files) yazi_demo omk-site-yazi reMarkable; wait_new 15 6; wtype -k Down; sleep 1; wtype -k Down; settle 3; grab "$name" ;;
    sync-pair) rmsync_demo unpaired; wait_new 15 4; grab "$name" ;;
    omawrite) run "omawrite $DEMO/write/notes-from-the-train.md"; wait_new 25 4; grab "$name" ;;
    neovim) term omk-site-nvim "nvim $DEMO/write/ideas.md"; wait_new 15 8; grab "$name" ;;
    yazi) yazi_demo omk-site-yazi2 Documents; wait_new 15 6; wtype -k Down; settle 3; grab "$name" ;;
    btop) term omk-site-btop "btop"; wait_new 15 8; grab "$name" ;;
    tmux) # tmux on a server of its own (-L), with the session's light tmux.conf: a draft beside the demo folders
      cat >"$B/tmux-demo.sh" <<EOF
cd "$DEMO/write"
tmux -L omk-site new-session -d -s notes -n write -x 200 -y 50 "nvim ideas.md"
tmux -L omk-site split-window -h -t notes:write "cd '$DEMO/Documents' && eza --tree --level=2 --color=always && exec bash -l"
tmux -L omk-site new-window -d -t notes -n shell "exec bash -l"
tmux -L omk-site select-pane -t notes:write.0
exec tmux -L omk-site attach -t notes
EOF
      run "foot -a omk-site-tmux -- bash $B/tmux-demo.sh"; wait_new 15 8; grab "$name"
      tmux -L omk-site kill-server 2>/dev/null ;;
    books) # KOReader's Books folder: the starter classics from Standard Ebooks
      local bd; bd=$(books_dir)
      case "$bd" in
        "$HOME"/*) run "koreader '$bd'" ;;
        *) run "env HOME=$DEMO/home XDG_CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config} koreader '$bd'" ;;
      esac
      wait_new 40 14; grab "$name" ;;
    omaview) run "omaview open '$DEMO/photos/grand-prismatic-spring.heic'"; wait_new 25 10; grab "$name" ;;
    cliamp) # cliamp over the demo tones, playing; its own config without the welcome track, its own state
      mkdir -p "$B/cliamp/cfg/cliamp" "$B/cliamp/state" "$B/cliamp/data"
      sed '/^welcome_track/d' "${XDG_CONFIG_HOME:-$HOME/.config}/cliamp/config.toml" >"$B/cliamp/cfg/cliamp/config.toml" 2>/dev/null ||
        printf 'visualizer = "None"\nlow_power = true\n' >"$B/cliamp/cfg/cliamp/config.toml"
      run "foot -a omk-site-cliamp -- env XDG_CONFIG_HOME=$B/cliamp/cfg XDG_STATE_HOME=$B/cliamp/state XDG_DATA_HOME=$B/cliamp/data XDG_CACHE_HOME=$B/cache cliamp --auto-play $DEMO/music"
      wait_new 15 10; grab "$name" ;;
    wiremix) tone on; term omk-site-wiremix "wiremix"; wait_new 15 6; grab "$name"; tone off ;;
    bluetui) term omk-site-bluetui "bluetui"; wait_new 15 6; grab "$name" ;;
    impala) impala_demo && { wait_new 15 6; grab "$name"; }; close_new; impala_stop ;;
    doom) # E1M1 on Hurt me plenty, straight from the start (no title screen); its own data folder, never the owner's
      # saved games or settings; the wrapper puts the refresh policy back when the game ends
      mkdir -p "$B/doom"
      run "env XDG_DATA_HOME=$B/doom omarkable-doom -warp 1 1 -skill 3"; wait_new 30 12
      # in play: a few steps forward and a shot, then the picture while the pistol still flashes
      wtype -P Up; sleep 1.4; wtype -p Up; wtype -P Control_L; sleep 0.25; wtype -p Control_L; sleep 0.4; grab "$name"
      pkill -u "$(id -u)" -x chocolate-doom 2>/dev/null; settle 4 ;;
    secure) # FSTYPE, not MOUNTPOINTS: the data partition also carries the bind mounts of the large apps, a long list
      # that says nothing about the encryption
      term omk-site-sec "clear; findmnt -o TARGET,SOURCE,FSTYPE /home/omk; echo; lsblk -o NAME,SIZE,TYPE,FSTYPE /dev/mmcblk0"; wait_new 15 4; grab "$name" ;;
    signal)
      if omarkable-signal --linked >/dev/null 2>&1; then say "signal: linked, skipped (it would show chats)"; return 0; fi
      run omarkable-signal; wait_new 20 6; grab "$name" ;;
    *) say "unknown scene $name"; return 1 ;;
  esac
  close_new
  settle 1
}

locked() { [ "$(swaymsg -t get_binding_state 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("name",""))' 2>/dev/null)" = omarkable-locked ]; }

save() {
  # The lock screen (a PIN is set): unlocked with the PIN tools/capture-site-shots.sh leaves in $B/pin (from
  # OMK_SITE_PIN, never kept in this repository), and locked again by restore.
  if locked; then
    if [ -s "$B/pin" ]; then
      wtype "$(cat "$B/pin")"; sleep 0.5; wtype -k Return
      for _ in 1 2 3 4 5 6 7 8 9 10; do locked || break; sleep 1; done
      touch "$SAVE/was_locked"
    fi
    locked && { say "the tablet is locked and could not be unlocked (set OMK_SITE_PIN)"; rm -f "$B/pin"; exit 5; }
  fi
  rm -f "$B/pin"
  # Bluetooth on for the run (the bar's Bluetooth item hides while it is off), back off afterwards if it was off
  omarkable-bt status --json 2>/dev/null | python3 -c 'import json,sys; d=json.load(sys.stdin); print("on" if d.get("powered") else "off")' >"$SAVE/bt" 2>/dev/null || echo unknown >"$SAVE/bt"
  omarkable-display status >"$SAVE/display.json" 2>/dev/null
  cp /var/lib/omarkable/state/session.conf "$SAVE/session.conf" 2>/dev/null
  python3 -c 'import json; print(json.load(open("'"$HOME"'/.local/state/omarkable/theme/current.json"))["id"])' >"$SAVE/theme" 2>/dev/null
  swaymsg -t get_workspaces | python3 -c 'import json,sys; print(next(w["name"] for w in json.load(sys.stdin) if w["focused"]))' >"$SAVE/ws"
  cons | sort >"$SAVE/cons.start"
  # App state a scene can change (recent files, reading history, shell history): kept, put back by restore.
  ( cd "$HOME" && tar cf "$SAVE/apps.tar" --ignore-failed-read .config/koreader/history.lua .config/koreader/settings.reader.lua .config/koreader/settings/opds.lua \
      .config/xournalpp .local/share/recently-used.xbel .local/state/yazi .bash_history .local/state/nvim/shada 2>/dev/null )
  for d in .config/gurk .local/share/gurk .local/share/omawrite .config/omawrite; do
    [ -e "$HOME/$d" ] || echo "$d" >>"$SAVE/absent"
  done
  say "saved: theme $(cat "$SAVE/theme"), workspace $(cat "$SAVE/ws"), $(wc -l <"$SAVE/cons.start") windows, display $(tr -d '\n' <"$SAVE/display.json" | cut -c1-300)"
}

val() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get(sys.argv[2], ""))' "$SAVE/display.json" "$1" 2>/dev/null; }

prep() {
  omarkable-display autosleep off >/dev/null 2>&1   # no real input arrives during the captures: never let it sleep
  omarkable-display size medium >/dev/null 2>&1
  omarkable-display menu-text medium >/dev/null 2>&1
  omarkable-theme set omarkable >/dev/null 2>&1
  omarkable-display color all >/dev/null 2>&1
  [ "$(cat "$SAVE/bt" 2>/dev/null)" = off ] && { omarkable-bt on >/dev/null 2>&1 || say "Bluetooth did not come on"; }
  settle 5
}

restore() {
  local id
  for id in $(comm -13 "$SAVE/cons.start" <(cons | sort)); do sm "[con_id=$id] kill"; done
  [ -s "$SAVE/theme" ] && omarkable-theme set "$(cat "$SAVE/theme")" >/dev/null 2>&1
  for k in size menu_text color color_apps level autosleep; do   # color_apps too: prep's "color all" sets it to all
    v=$(val "$k")
    [ -n "$v" ] && omarkable-display "${k/_/-}" "$v" >/dev/null 2>&1
  done
  [ -s "$SAVE/apps.tar" ] && ( cd "$HOME" && tar xf "$SAVE/apps.tar" 2>/dev/null )
  [ -s "$SAVE/absent" ] && while read -r d; do rm -rf "${HOME:?}/$d"; done <"$SAVE/absent"
  [ -s "$SAVE/ws" ] && sm "workspace number $(cat "$SAVE/ws")"
  weather_back
  tone off; impala_stop; tmux -L omk-site kill-server 2>/dev/null; pkill -u "$(id -u)" -x chocolate-doom 2>/dev/null
  cups_standin off; rm -f "$KO_PATCH"
  [ "$(cat "$SAVE/bt" 2>/dev/null)" = off ] && omarkable-bt off >/dev/null 2>&1
  rm -rf "$DEMO" "$B/fr" "$B/cache" "$B/data" "$B/rt" "$B/fakebin" "$B/cliamp" "$B/doom" "$B/tmux-demo.sh"
  if [ -e "$SAVE/was_locked" ]; then run omarkable-lock; rm -f "$SAVE/was_locked"; fi
  say "restored: theme $(cat "$SAVE/theme" 2>/dev/null), workspace $(cat "$SAVE/ws" 2>/dev/null)"
}

case "${1:-}" in
  save) save ;;
  prep) prep ;;
  shot) shift; for n in "$@"; do shot "$n" || say "scene $n failed"; done ;;
  restore) restore ;;
  list) echo $SCENES ;;
  *) echo "usage: scene.sh save|prep|shot NAME...|restore|list" >&2; exit 2 ;;
esac
