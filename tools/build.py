#!/usr/bin/env python3
"""Build the site: index.html from index.src.html, and the pages in the home page's own wrapper.

    python3 tools/build.py [--check] [--repo PATH] [--public]

- Fills the {{...}} slots in index.src.html: the wordmark's two paths (assets/brand/wordmark-omarchy.svg, the
  default "omarchy" style from branding/dist/style2), the mark's paths, and the words agreed with Astra (COPY, FAQ,
  FACTS, SPEED, SHOW, DECKS, CHIPS, MODES_HOME), so one edit changes the page. Pictures come from
  tools/capture-site-shots.sh (whole-screen captures on the tablet); a missing one is left out, never replaced.
- Builds modes.html, install.html and guide.html in the home page's wrapper: its <head> (title, description and
  URLs changed), its header (the section links point back home, the page links stay), its footer and lightbox,
  read from the built index.html at build time, so the pages can never drift from the home page. modes.html is
  the MODES_PAGE table, checked against the product's docs/modes.json (product_repo(): the public product's clone,
  or --repo PATH): a row the product does not prove yet must carry the "not yet verified" mark. install.html and guide.html wrap
  install.src.html and guide.src.html; commands.html wraps commands.src.html, its command list drawn from
  data/commands.json, a copy of the product's docs/commands.json that the build compares with the product's.
- Writes assets/favicon.svg from the mark.
- Writes what search engines and AI readers fetch (the SEO section): robots.txt, sitemap.xml (each page's lastmod is
  the day its built file last changed in a commit of this repository's own history, WEB_ROOT; any other checkout,
  the public export included, keeps the committed sitemap.xml's dates), llms.txt and llms-full.txt (the pages as
  Markdown), and 404.html in the home page's wrapper; the front page's schema.org JSON-LD comes from jsonld_html().
- Fills {{RELEASE}}, the hero pill's "Version 1.0.1", from the product's latest release (latest_release()).
- The product it reads is the PUBLIC product, the one the site documents: a clean clone of GitHub peconi/omarkable
  at ~/src/omarkable-public/omarkable (PUBLIC_PRODUCT; OMK_WEB_PRODUCT names another), which must sit on the
  RELEASE_PIN tag, or the build stops and says how to fix it; --repo PATH takes any checkout as it is (../repo,
  the development product, previews the next release's commands page).
- --check: exits 1 if a generated file would change (for a pre-commit check), or if a built page names an older
  release than the latest one (a stale site).
- The Lab (assets/js/look.js, assets/css/look.css) is public and loads from every page's head. The dev-only Lab is
  retired: --check fails with 'lab: ...' when a built page carries a trace of it (DEV_MARKS); --public is accepted
  and changes nothing (the export script passes it), --dev is refused.
"""
import datetime
import html
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.abspath(os.path.join(HERE, ".."))
REPO_URL = "https://github.com/peconi/omarkable"
SITE = "https://omarkable.org/"
# The product the site documents: the PUBLIC product, a clean clone of GitHub peconi/omarkable's main at
# PUBLIC_PRODUCT, fast-forwarded after every release (AGENTS.md, After a product release). OMK_WEB_PRODUCT names
# another clone; either must sit on the RELEASE_PIN tag (product_repo()). Never the development checkout by default:
# its docs run ahead of the release, so --check would fail on work that is not released.
PUBLIC_PRODUCT = os.path.join(os.path.expanduser("~"), "src", "omarkable-public", "omarkable")
REPO = PUBLIC_PRODUCT                       # the product checkout this build reads, set by main() (product_repo())

# The product's latest public release, shown in the hero's pill as "Version 1.0.1" (the tag without its v).
# Read at build time from GitHub (gh api), else from the highest v* tag on the product checkout's 'public'
# remote, else this pin (with a warning). Keep the pin at the newest release. assets/js/release.js asks GitHub
# once per page load and shows a newer number in place when a release came out after the last rebuild.
RELEASE_API = "repos/peconi/omarkable/releases/latest"
RELEASE_PIN = "v1.0.1474"
RELEASE = None                              # set by main()

LIGHT = '<span class="mode-tag">Light mode</span>'
FULL = '<span class="mode-tag full">Full mode</span>'
NV = '<span class="nv">not yet verified</span>'

# The page's words, from the copy rounds of 2026-12-25 (agreed with Astra), checked against
# the product's main. The operator's fixed lines (tagline, sub-line, Meet the Paper Pro, Paper and color, Light vs
# Full, Install in three steps, the headline row, step 0's heading, the hero's note, the footer note)
# are copied as he wrote them.
COPY = {
    "HW_LINE": "Run a Linux desktop on the Paper Pro you read and write on.",
    "N6_ONLY": "Paper Pro only, on any reMarkable OS release that has what full mode needs. Tested on 3.29.1.0 "
               "(production) and 3.30.0.121 (beta).",
    # Install
    "N5_HEAD": "Install in three steps",
    # Step 0 (the owner, 2026-12-26: "0 is PreRequisite: Enable Developer Mode on your Paper Pro ... with a link"),
    # on the home page and install.html; the link text with Astra (research/web-2026-12-26 round 2). The article
    # (DEVMODE_URL) is reMarkable's own: "How to enable and disable developer mode on reMarkable".
    "N5_S0": "Prerequisite: Enable Developer Mode on your Paper Pro",
    "N5_S0_LINK": "reMarkable’s guide to Developer Mode",
    "N5_S1": "Get the code",
    "N5_S2": "Install",
    "N5_S3": "Undo anytime",
    # Under the steps (the owner, 2026-12-26: users can try light mode first); with Astra, round 2, which also
    # moved the old note under step 2 here. Try it never touches a system slot (everything goes into
    # /home/root/omarkable: install.html, Safety and privacy).
    "N5_TRY_LINE": "Want to look around first? <a href=\"install.html#light\">Try it</a>: runs as an app on your "
                   "reMarkable OS. Neither system slot changes. <a class=\"try-more\" href=\"modes.html\">Light vs Full "
                   "<span aria-hidden=\"true\">→</span></a>",
    # With the times (Astra, 2026-12-28): the backup of the spare slot is a question now, default no (host/full.sh).
    "N5_FULL_NOTE": "Allow about 16 minutes plus the first download (1.4 GB). Enter your tablet’s root password the "
                    "first time (Settings &gt; General &gt; Help &gt; About &gt; Copyrights and licenses). Type "
                    "<code>OFF</code> to turn off reMarkable auto-updates. Press Enter to skip the optional spare slot "
                    "backup, then type <code>FULL</code>.",
    "N5_UNDO_NOTE": "{{UNDO_NOTE}}",
    "N5_DRY": "Add <code>--dry-run</code> to preview the install.",
    # Footer (the operator's words for the disclaimer)
    "N8_DISCLAIMER": "omarkable is an independent community project, not affiliated with reMarkable AS or with Omarchy or "
                     "the Omacom Foundation. reMarkable and Paper Pro are trademarks of reMarkable AS; Omarchy is a trademark "
                     "of its owners. Use at your own risk.",
    "N8_THEME": "Color or Paper, light or dark. Press <kbd>T</kbd> to switch.",
    # The reMarkable note, short, on every page (with Astra, 2026-12-26; claims checked in the product: README
    # "Built the way reMarkable made possible", full/install-full.sh, bridge/THIRD_PARTY.md)
    "N8_RMNOTE": "omarkable uses reMarkable’s built-in Developer Mode and the display engine already on your Paper Pro. "
                 "It needs no jailbreak and ships no reMarkable files, binaries, firmware or proprietary code.",
}

DEVMODE_URL = "https://support.remarkable.com/s/article/Developer-mode"

# Step 3's note (./uninstall-omarchy.sh is on the product's main).
UNDO_READY = "Takes omarkable off the tablet and leaves the reMarkable OS as it was."

FAQ = [
    ("Which tablets does it run on?",
     "The 11.8 inch reMarkable Paper Pro, on any reMarkable OS release that has what full mode needs (the installer "
     "checks). Tested on 3.29.1.0 (production) and 3.30.0.121 (beta). The Paper Pro Move, Paper Pure, reMarkable 1 and "
     "reMarkable 2 are not supported."),
    ("Will I lose my notebooks?",
     "Sync them to the reMarkable cloud before you turn on Developer Mode: it erases the tablet once. omarkable never opens "
     "the notebooks on your tablet."),
    ("Do I need the Type Folio?",
     "No. You can navigate with the pen or a finger, and the on-screen keyboard comes up when you tap a text field. "
     "The Type Folio (or an external keyboard, USB or Bluetooth) just makes things easier. Omarchy is a "
     "keyboard-first Linux desktop, and it’s much faster to use this way."),
    ("Does it replace the reMarkable OS?",
     "No. omarkable is dual boot: the reMarkable OS stays on the tablet and works as usual. Choose Go to reMarkable in the "
     "menu and the tablet restarts into it in about a minute. If omarkable ever fails to start, the tablet returns to "
     "reMarkable on its own."),
    ("Does the tablet sleep?",
     "Yes. By default omarkable sleeps after 30 minutes without a touch; choose 5, 15, 30, 45 or 60 minutes or Never in "
     "Settings. The power button and the folio cover put it to sleep too."),
    ("How do I update?",
     "Choose Omarchy menu &gt; Update &gt; omarkable or run <code>omarkable update</code> on your Paper Pro. You can also update "
     "from your computer with one command over the cable or Wi-Fi."),
    ("Do you ship reMarkable’s software?",
     "No. The display engine and waveforms are read from your own tablet, and nothing of reMarkable’s is in any download."),
    ("Can I contribute to omarkable?",
     "omarkable is open source under the MIT License, and pull requests are welcome. The "
     "<a href=\"https://github.com/peconi/omarkable/blob/main/CONTRIBUTING.md\">contributing guide</a> explains how to help, "
     "with or without a tablet."),
]

GITHUB = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49"
          "-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07"
          "-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2"
          ".82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27"
          ".82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013"
          " 0 0 0 16 8c0-4.42-3.58-8-8-8z")

MARK_PATHS = (
    '<path class="m-ink" fill-rule="evenodd" d="M0 0H880L1200 320V1200H720V1120H640V1200H0ZM80 80H880V320H1120V1120H80Z"/>'
    '<path class="m-accent" d="M880 0L1200 320H880Z"/>'
    '<path class="m-ink" d="M560 80H640V160H560ZM80 560H160V640H80ZM560 1040H640V1120H560ZM160 160H640V240H160ZM160 160H240'
    'V1040H160ZM160 960H1040V1040H160ZM960 400H1040V1040H960Z"/>'
    '<circle class="m-ink" cx="440" cy="480" r="80"/>'
    '<path class="m-accent-line" d="M690 410L790 480L690 550"/>'
    '<path class="m-ink-line" d="M440 720Q600 860 760 720"/>'
)

FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="-60 -60 1320 1320">
  <rect x="-60" y="-60" width="1320" height="1320" rx="200" fill="#fff"/>
  <path fill="#000" fill-rule="evenodd" d="M0 0H880L1200 320V1200H720V1120H640V1200H0ZM80 80H880V320H1120V1120H80Z"/>
  <path fill="#678549" d="M880 0L1200 320H880Z"/>
  <path fill="#000" d="M560 80H640V160H560ZM80 560H160V640H80ZM560 1040H640V1120H560ZM160 160H640V240H160ZM160 160H240V1040H160ZM160 960H1040V1040H160ZM960 400H1040V1040H960Z"/>
  <circle fill="#000" cx="440" cy="480" r="80"/>
  <path fill="none" stroke="#678549" stroke-width="80" stroke-linecap="round" stroke-linejoin="round" d="M690 410L790 480L690 550"/>
  <path fill="none" stroke="#000" stroke-width="80" stroke-linecap="round" d="M440 720Q600 860 760 720"/>
</svg>
"""


# How long it takes: the home page's install section ("home") and install.html ("page"); words with Astra
# (2026-12-28). Only measured numbers, from the 2026-12-28 install tests (the product's
# docs/install.md "How long it takes" and docs/install-speed.md section 8, install test 2 with image v1.0.736):
# the image install 957 s with the image cached (915 s with v1.0.605), its first 1.8 GB download 60 s more;
# --method tablet 1728 s from a plain tablet, about 13 minutes with light mode installed; the first-run screens 64 s
# and about 70 s; 25 s from the restart command to the lock screen (v1.0.6, median of 3, 2026-12-29, as FACTS below;
# v1.0.5's 29 s and the earlier 26.3 s to the complete desktop, v1.0.400, gave way); omarkable update
# 22 to 37 s (install test 2: 37 s to v1.0.746, 22 s to v1.0.748; 32 s in the first test); the Type Folio shortcut to the desktop 56 s once the reMarkable OS has run 2 minutes
# (docs/stock-launcher.md; 57.7 s from the computer, docs/benchmarks.md); uninstall --all 186 to 213 s.
# Power-on to the desktop was never timed: no row claims it. "16 to 17 min": 16.0 min with the image on the computer,
# about 17 with its first download (16.3 for the earlier v1.0.605 run).
TIMES = [
    ("Install with one command", "16 to 17 min", "both"),
    ("Build on a fresh tablet", "About 29 min", "page"),
    ("Build with light mode installed", "About 13 min", "page"),
    ("First start setup", "About 1 min", "both"),
    ("Restart to the lock screen", "25 s", "both"),
    ("Update over Wi-Fi", "22 to 37 s", "both"),
    ("Back via Type Folio", "About 1 min", "both"),
    ("Remove omarkable", "About 3 to 3.5 min", "both"),
]


def times_html(where, indent):
    rows = "".join(f'\n{indent}  <div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>'
                   for k, v, w in TIMES if w in (where, "both"))
    return f'<dl class="times">{rows}\n{indent}</dl>'


# The headline row under the hero's carousel: big word or number, the line under it. The first two are times (the
# owner, 2026-12-28: "we should say xx seconds or minutes to install with one command, xx seconds to boot full
# desktop"; words with Astra). ~16 min: the whole ./install-omarchy-full.sh from
# the base image (the default), 957 s with image v1.0.736 already on the computer (install test 2, 2026-12-28; the
# desktop was up at 776 s, the rest is the installer's updates and apps), 915 s with v1.0.605 (the product's
# docs/install-speed.md section 8); the first 1.8 GB download added 60 s. 25 s: from the restart command to the lock
# screen with v1.0.6's faster start (product dea4f33: the home unlock 6.1 s -> 3.0 s, the lock screen drawn sooner, no
# wait from the lock screen), median of 3 runs 24.79 s (24.88, 24.79, 24.63 s), 2026-12-29, full mode on the USB cable
# with a PIN set, timed on the Mac's clock (the lock frame read with grim; the product's docs/hardware.md 5.4); the
# desktop and the bar are already complete under the lock, and typing the PIN is the user's own time. Confirming runs
# on the published v1.0.6 (v1.0.833-dc9360c) from the unlocked desktop: 27.72, 24.00, 24.78 s (median 24.78 s; the
# first was the first start after the update), and 25.06 s for a restart from the lock screen. v1.0.5 took 28.5 s
# (median of 3; 29.14 s confirming). The earlier 26 s (26.3 s to the complete desktop, v1.0.400,
# 2026-12-26, one run) did not hold: v1.0.4 took 32.1 s (median of 3, same method). A power-on was never timed, so
# the label names the restart. "|" marks the
# line break on desktops (the owner, 2026-12-26: "make it so all descriptions fit into two rows"), phones wrap freely.
FACTS = [
    ("~16 min", "One command installs|the full system"),
    ("25 s", "From a restart|to the lock screen"),
    ("Read", "Books & PDFs|in KOReader"),
    ("Scribble", "Handwritten notes|in Xournal++"),
]

# Fast enough to use: measured in full mode: 25 s from the restart command to the lock screen (v1.0.6, median of 3,
# 2026-12-29, as FACTS above); pen_latency_p50 68.8 ms (pen event to the bridge's swap, at Interface
# size Medium with color on; docs/pen.md's 55.8 ms was at scale 2 with color off); docs/guide/display-and-power.md a typed key reached the screen in about 31 ms (software);
# docs/benchmarks.json mem_total 1962 MB (2 GB fitted), mem_available_idle 1288 MB, mem_available_brave 918 MB.
# Update: omarkable update took 22 to 37 s in the 2026-12-28 install tests (37, 32 and 22 s). Install: as FACTS above, about 16 minutes once the image is on the computer. The power-on item (an
# ESTIMATE of 28.9 s in benchmarks.json, never timed) gave way to the update (2026-12-28: only measured numbers).
# Big numbers stay at most 7 characters: "Under 30 s" and "1.3 of 2 GB" wrapped at 1440 px.
SPEED = [
    ("25 s", "Restart to lock screen"),
    ("<40 s", "Update over Wi-Fi"),
    ("≈16 min", "Full install after download"),
    ("69 ms", "Pen to ink sent, median"),
    ("31 ms", "Key to screen"),
    ("1.3 GB", "Free of 2 GB at idle, 0.9 GB with Brave"),
]

# Built the way reMarkable made possible: near the top, under the headline row (the operator, 2026-12-26: important
# for everyone). Words with Astra; each claim checked in the product: no
# reMarkable files or proprietary code (tools/check-no-vendor-files.sh, bridge/THIRD_PARTY.md), the engine loaded from
# the tablet (docs/bridge.md), the kernel from reMarkable's published source (omarkable-kernel), ships no bootloader of
# its own and never changes fuses or secure-boot state (full/install-full.sh; since the bootloader alignment release it
# copies reMarkable's own signed bootloader between reMarkable's boot partitions, docs/bootloader-align.md section 7).
# Not "no bootloader unlock": Developer Mode is itself reMarkable's unlock.
RMNOTE_TITLE = "Built the way reMarkable made possible"
RMNOTE_POINTS = [
    ("What we ship", "We ship no reMarkable files, binaries, firmware or proprietary code."),
    ("Display & kernel", "We use the display engine on your tablet and the Linux kernel source reMarkable publishes."),
    ("Developer Mode", "reMarkable built it into the Paper Pro. It gives the installer all the access it needs."),
    ("Not a jailbreak", "omarkable uses no exploits, ships no bootloader of its own and bypasses no signature checks."),
    ("Thank you", "To reMarkable, for keeping the Paper Pro open instead of locking it down."),
]

# The carousels: key -> (label, slides). A slide is (picture, alt text, caption). Every picture is a whole-screen
# capture made by tools/capture-site-shots.sh on the tablet (assets/img/NAME-720.png and NAME-1440.png); captions
# say what the picture shows. A deck whose pictures are missing draws an empty tablet, never an old picture.
DECKS = {
    "HERO": ("omarkable on the Paper Pro", [
        # The owner's order (2026-12-28): About this tablet in color on Kanagawa's Great Wave first (the product
        # running, in color), then the desktop and the app grid, then the bar's own pictures in the bar's order.
        ("about-kanagawa", "About this tablet in color over Kanagawa's Great Wave: the omarkable mark beside the Paper "
         "Pro's hardware and omarkable v1.0.764 running on Arch Linux ARM.", "About this tablet."),
        ("desktop", "The status bar runs across the top of the desktop above the omarkable mark and lettering.",
         "The omarkable desktop."),
        ("app-grid", "A full-screen grid shows apps including Brave, DOOM, Files, KOReader, LocalSend, Neovim, Omawrite, "
         "and Settings.", "The app grid."),
        ("omarchy-menu", "The Omarchy menu opens below the omarkable mark with options for apps, appearance, setup, "
         "updates, and more.", "The Omarchy menu."),
        ("bar-localsend", "The LocalSend panel shows Receive files switched on and explains that incoming files go to "
         "Downloads.", "LocalSend, ready to receive."),
        ("bar-wifi", "The Wi-Fi panel shows a connection to the demo network, signal strength, network details, and lists "
         "of saved and nearby networks.", "Wi-Fi at a glance."),
        ("bar-battery", "The tablet and pen both show 100 percent, with the pen charging in its holder and the Balanced "
         "power profile selected.", "Battery, power profiles and pen."),
        ("theme-kanagawa-color", "The Great Wave fills the desktop in color, with a small terminal near the bottom "
         "showing the palette and a short Git diff.", "Kanagawa, in Color."),
        ("xournalpp", "A page of Walden in Xournal++ shows highlighted passages, a bracket, a star, and a wavy "
         "underline.", "A PDF marked up in Xournal++."),
        ("sync-library", "The reMarkable app lists 12 documents in a terminal under Books, Notes, Quick sheets, Sketches, "
         "Travel, and Work.", "A sample library from the reMarkable cloud."),
    ]),
    "HW": ("About this tablet", [
        ("about-kanagawa", "The About this tablet window shows hardware and software details alongside the omarkable "
         "mark over Kanagawa's Great Wave in color.", "Tablet specs over the Great Wave."),
        # the owner (2026-12-28): About first, then the bar's Color, front light and Refresh panels (fastfetch out)
        ("bar-color", "The Color panel shows all three switches turned on for the status bar, wallpaper, and apps.",
         "Tap color to choose where."),
        ("bar-frontlight", "The front light is on at 40 percent, with a slider and four presets from Off to Full.",
         "Tap the light to set it."),
        ("bar-refresh", "The Refresh panel shows Calm selected alongside Balanced, Crisp, and a Full refresh now button.",
         "Tap refresh to set the level."),
    ]),
    "START": ("First start", [
        ("start-welcome", "The first-start welcome screen: the omarkable mark and wordmark and a Get started button.",
         "Welcome to omarkable."),
        ("start-pin", "Choosing a six-digit PIN on a large number pad, with No PIN for now and Use a passphrase.",
         "A six-digit PIN, or none."),
        ("start-style", "Keyboard shortcuts: Mac style or PC style, with Mac preselected from the reMarkable settings.",
         "Mac or PC shortcuts."),
        ("start-hand", "Writing hand: right-handed or left-handed.", "Your writing hand."),
        # then the desktop right after the first start and Settings last (the owner, 2026-12-28; copy: Astra)
        ("desktop", "The desktop has a white wallpaper with the omarkable logo and name below the status bar.", "Your first look at the desktop."),
        ("settings-general", "Settings is open to the General tab.", "Make it yours."),
    ]),
    "SHELL": ("Omarchy Shell", [
        # In the bar's own order, left to right (the owner, 2026-12-28): the menu, the apps, then each item opened.
        ("desktop", "Omarchy Shell's bar shows the omarkable mark, app grid, keyboard, five workspaces, weather, "
         "clock, LocalSend, color, Bluetooth, sound, Wi-Fi, front light, battery, refresh and gear.",
         "The desktop and its bar."),
        ("omarchy-menu", "The Omarchy menu opens below the omarkable mark with options for apps, appearance, setup, "
         "updates, and more.", "The Omarchy menu."),
        ("app-grid", "A full-screen grid shows apps including Brave, DOOM, Files, KOReader, LocalSend, Neovim, Omawrite, "
         "and Settings.", "Every app, one tap away."),
        ("bar-weather", "The weather panel shows cloudy skies and 41°F in Powell, Ohio, along with wind, humidity, and "
         "a three-day forecast.", "Tap the weather for the forecast."),
        ("bar-localsend", "The LocalSend panel shows Receive files switched on and explains that incoming files go to "
         "Downloads.", "Tap LocalSend to receive files."),
        ("bar-color", "The Color panel shows all three switches turned on for the status bar, wallpaper, and apps.",
         "Tap color to choose where."),
        ("bar-bluetooth", "Bluetooth is on and scanning for nearby devices, with no devices listed yet.",
         "Tap Bluetooth for your devices."),
        ("bar-audio", "The Audio panel shows the output volume slider at 100 percent and a placeholder audio output.",
         "Tap sound for the volume."),
        ("bar-wifi", "The Wi-Fi panel shows a connection to the demo network, signal strength, network details, and lists "
         "of saved and nearby networks.", "Tap Wi-Fi to pick a network."),
        ("bar-frontlight", "The front light is on at 40 percent, with a slider and four presets from Off to Full.",
         "Tap the light to set it."),
        ("bar-battery", "The tablet and pen both show 100 percent, with the pen charging in its holder and the Balanced "
         "power profile selected.", "Tablet and pen, one battery panel."),
        ("bar-refresh", "The Refresh panel shows Calm selected alongside Balanced, Crisp, and a Full refresh now button.",
         "Tap refresh to set the level."),
        ("bar-gear", "The gear menu shows the omarkable theme, the first of six wallpapers, Wake on LAN turned on, power "
         "options, and System Settings.", "Tap the gear for quick settings."),
    ]),
    "SETTINGS": ("Settings", [
        # Every Settings tab in tab order, and the lower part of Display & power (General and Network fit one screen).
        ("settings-general", "The General tab shows options for appearance, keyboard shortcuts, writing hand, palm "
         "rejection, time zone, PIN, power, and switching to the reMarkable OS.", "General options in Settings."),
        ("settings", "The Display & power tab shows controls for screen refresh, color, rotation, the folio keyboard, "
         "interface size, menu text, and power profiles.", "Display and power in Settings."),
        ("settings-display-2", "The lower part of Display & power shows auto-sleep intervals from 5 to 60 minutes and a Never "
         "option, when to charge the Marker, charging in full or to a limit, overnight charging, front light, and graphics "
         "acceleration.", "Auto-sleep and charging."),
        ("settings-network", "The Network tab shows the demo network connected, Wake on LAN turned on, two printers found, "
         "and saved and nearby Wi-Fi networks.", "Wi-Fi networks in Settings."),
        ("settings-bluetooth", "The Bluetooth tab shows Bluetooth turned on, no paired devices, and a Scan button.",
         "Bluetooth in Settings."),
        ("settings-usb", "The USB tab shows Network, Drive, and reMarkable files modes, along with drive size and library "
         "sync options.", "USB options in Settings."),
        ("settings-update", "The Update tab shows omarkable v1.0.764, options to check for updates or roll back, a daily "
         "check setting, and separate Omarchy updates.", "Check for omarkable and Omarchy updates."),
    ]),
    "SPEED": ("Speed", [
        # Omarchy's disk and network speed tests in their light windows over Rose Pine Dawn in color (the owner)
        ("speedtest", "Two windows over the colorful Rose Pine Dawn wallpaper show disk reads of 284 MB/s, writes of 177 MB/s, downloads of 211.0 Mbps and uploads of 86.0 Mbps.", "Omarchy's disk and network tests, side by side."),
        ("btop", "btop++ showing the four CPU cores, the memory and the disks.", "Four cores and 2 GB in btop."),
    ]),
    "THEMES": ("Themes", [
        # The eight themes in themes.md order, each in Color and in Paper with its own first background.
        ("theme-omarkable-color", "The omarkable mark and lettering appear above a small terminal showing the theme's color palette and a short Git diff.",
         "omarkable, in Color."),
        ("theme-omarkable-paper", "The omarkable mark and lettering appear in grayscale above a small terminal showing the palette and a short Git diff.",
         "omarkable, in Paper."),
        ("theme-catppuccin-latte-color", "A cat sits in front of a pink moon against a navy sky, with a small terminal showing the color palette and a short Git diff.",
         "Catppuccin Latte, in Color."),
        ("theme-catppuccin-latte-paper", "A grayscale wallpaper shows a cat in front of the moon, with a small terminal below showing the palette and a short Git diff.",
         "Catppuccin Latte, in Paper."),
        ("theme-kanagawa-color", "The Great Wave fills the desktop in color, with a small terminal near the bottom showing the palette and a short Git diff.",
         "Kanagawa, in Color."),
        ("theme-kanagawa-paper", "The Great Wave fills the desktop in grayscale, with a small terminal near the bottom showing the palette and a short Git diff.",
         "Kanagawa, in Paper."),
        ("theme-gruvbox-color", "A forest wallpaper fills the desktop behind a small terminal showing the Gruvbox color palette and a short Git diff.",
         "Gruvbox, in Color."),
        ("theme-gruvbox-paper", "A forest appears in shades of gray behind a small terminal showing the Gruvbox palette and a short Git diff.",
         "Gruvbox, in Paper."),
        ("theme-nord-color", "A blue mountain landscape fills the desktop behind a small terminal showing the Nord color palette and a short Git diff.",
         "Nord, in Color."),
        ("theme-nord-paper", "A mountain landscape appears in shades of gray behind a small terminal showing the Nord palette and a short Git diff.",
         "Nord, in Paper."),
        ("theme-rose-pine-dawn-color", "Soft pastel shapes fill the wallpaper behind a small terminal showing the Rose Pine Dawn color palette and a short Git diff.",
         "Rose Pine Dawn, in Color."),
        ("theme-rose-pine-dawn-paper", "Soft shapes in shades of gray fill the wallpaper behind a small terminal showing the Rose Pine Dawn palette and a short Git diff.",
         "Rose Pine Dawn, in Paper."),
        ("theme-everforest-color", "Pine trees fill the wallpaper behind a small terminal showing the Everforest color palette and a short Git diff.",
         "Everforest, in Color."),
        ("theme-everforest-paper", "Pine trees appear in shades of gray behind a small terminal showing the Everforest palette and a short Git diff.",
         "Everforest, in Paper."),
        ("theme-tokyo-night-color", "A pink and purple sky stretches over the city behind a small terminal showing the Tokyo Night color palette and a short Git diff.",
         "Tokyo Night, in Color."),
        ("theme-tokyo-night-paper", "The city and sky appear in shades of gray behind a small terminal showing the Tokyo Night palette and a short Git diff.",
         "Tokyo Night, in Paper."),
    ]),
    "TILING": ("Tiling", [
        ("tiling", "Three windows tiled side by side: a Markdown draft in Omawrite, notes in Neovim and a terminal.",
         "A draft beside notes and a terminal."),
        ("terminals", "Three terminals tiled side by side with a thin line between them.", "Three terminals, tiled."),
        ("tmux", "A tmux session shows Neovim editing a list of ideas beside a folder tree, with notes, write and shell tabs across the top.", "Keep several terminals open in one window."),
        ("keys", "The keyboard shortcuts screen in large type, grouped into Apps, Menus, Tablet, Windows, Workspaces and "
         "Copy and paste.", "Every shortcut on one screen."),
    ]),
    "PEN": ("Pen and finger", [
        # Books copy agreed with Astra (2026-12-28, research/web-2026-12-28-fx): eight classics and the King James
        # Bible (the product's apps/pen/books.txt), Standard Ebooks' catalog 1,559 books on 2026-12-28, written 1,500+.
        ("books", "KOReader's Books folder shows the King James Bible and eight public-domain classics from Standard "
         "Ebooks, including Walden and Pride and Prejudice.",
         "Nine books to start with."),
        ("books-catalog", "KOReader's catalog open on Standard Ebooks: the newest books, and the books by subject, by "
         "collection, by author, or all of them.", "Free books from Standard Ebooks."),
        ("koreader", "KOReader showing the first chapter of Pride and Prejudice, a public-domain novel.",
         "A book in KOReader."),
        ("xournalpp", "Xournal++ with a page of Walden marked up in pen and highlighter.", "A PDF marked up in Xournal++."),
        ("keyboard", "The on-screen keyboard across the lower part of the screen, under a Markdown note.",
         "The on-screen keyboard."),
    ]),
    "SYNC": ("reMarkable cloud", [
        ("sync-library", "The reMarkable app listing a sample library in folders: Notes, Books, Work, Sketches and Travel.",
         "A sample library in the reMarkable app."),
        ("sync-files", "The yazi file manager in the synced folder: Books, Notes, Sketches, Travel and Work, with the "
         "notebooks in Sketches beside them.", "The same folders in yazi."),
        ("sync-pair", "The reMarkable app before pairing: open my.remarkable.com and type the one-time code.",
         "Pair once with a one-time code."),
    ]),
    # Sound and radio (new pieces of 2026-12-27): sound goes to Bluetooth headphones (the tablet has no speaker).
    # Bluetooth and audio (the owner, 2026-12-28): the Bluetooth and Audio panels, wiremix, Radio Atlas, cliamp and
    # the mouse (its cursor shows only while a mouse is connected); sound goes to Bluetooth headphones (no speaker).
    "SOUND": ("Bluetooth and audio", [
        ("bar-bluetooth", "Bluetooth is on and scanning for nearby devices, with no devices listed yet.",
         "Tap Bluetooth for your devices."),
        ("bar-audio", "The Audio panel shows the output volume slider at 100 percent and a placeholder audio output.",
         "Tap sound for the volume."),
        ("wiremix", "The Playback tab in wiremix shows a 440 Hz sine tone playing at 100 percent volume.", "Adjust the volume for each audio stream."),
        ("radio", "Radio Atlas shows a globe dotted with stations, a search box at the top, a station list on the right and a player that reads Nothing playing.", "Tune in to live radio around the world."),
        ("cliamp", "cliamp plays C major chord from a four-track demo playlist alongside volume controls, an equalizer and the Up next list.", "Play music from the terminal."),
        ("mouse", "A mouse pointer rests over the Files tile in the app grid.", "Plug in or pair a mouse. Disconnect it and the cursor disappears."),
    ]),
    "DOOM": ("DOOM", [
        ("doom", "DOOM full screen at the start of E1M1, in the hangar: the pistol in hand and the status bar "
         "with the face below.",
         "E1M1 on the Paper Pro."),
    ]),
    "DUAL": ("Dual boot", [
        ("keep-remarkable", "The System menu highlights Go to reMarkable between Reboot and Power off.",
         "Return to the reMarkable OS."),
    ]),
    "SECURE": ("Secure by design", [
        ("secure", "A terminal showing the home folder mounted from reMarkable's encrypted data partition (findmnt and "
         "lsblk).", "Your home, on the encrypted partition."),
    ]),
    "NET": ("Network and updates", [
        ("settings-network", "The Network tab shows the demo network connected, Wake on LAN turned on, two printers found, "
         "and saved and nearby Wi-Fi networks.", "Wi-Fi, Wake on LAN and printers."),
        ("impala", "impala shows Studio connected, Library saved and two new networks named Garden Cafe and Reading Room.", "Manage Wi-Fi networks from the terminal."),
        ("bluetui", "bluetui shows the omarkable Bluetooth adapter hci0 powered on with no paired devices.", "Pair Bluetooth devices from the terminal."),
        # Print Settings (the owner, 2026-12-28: the printers found, their names blurred), then printing from an app.
        ("printers", "Print Settings' Select Device dialog lists the printers found on the network under Network "
         "Printer, their names blurred.", "Print Settings finds your printers."),
        ("print-dialog", "The Print dialog over a page of Walden shows Print to File, two network printers with blurred "
         "names, page range, and copies.", "Print over Wi-Fi."),
        ("settings-usb", "The USB tab offers Network, Drive or reMarkable files.",
         "Choose what the cable shares."),
        ("settings-usb-drive", "The USB tab shows an 8 GB drive and a Keep button to prevent the scheduled return to "
         "Network mode.", "Use your tablet as a USB drive."),
        ("update", "The omarkable update menu in a floating terminal over the desktop: the installed version and "
         "channel, Check for updates and the system packages.", "Update or roll back."),
        # easy to keep up to date: over the air, together with Omarchy (the owner, 2026-12-28; copy: Astra)
        ("settings-update", "The Update tab shows omarkable v1.0.772 is up to date, a rollback option for v1.0.764 and separate update controls for Omarchy 4.6.3-1.", "Update omarkable and Omarchy over the air."),
    ]),
    "APPS": ("Omarchy favorites", [
        ("omawrite", "Omawrite with a short Markdown draft, Notes from the train.", "A Markdown draft in Omawrite."),
        ("neovim", "Neovim with LazyVim editing a Markdown list of ideas.", "Notes in Neovim with LazyVim."),
        ("yazi", "The yazi file manager in a Documents folder: Books, Drafts, Notes and Pictures.", "Files in yazi."),
        ("omaview", "omaview displays a HEIC photo of Grand Prismatic Spring in Yellowstone.", "Open HEIC photos in omaview."),
        ("signal", "Signal in gurk, ready to link this tablet to the phone.", "Signal, ready to link your phone."),
    ]),
}

# The use cases and features, in page order: id, eyebrow, headline, benefit, the deck, an extra block.
SHOW = [
    ("start", "First start", "Just a few taps",
     "Set a PIN, choose Mac or PC shortcuts and pick your writing hand. Change any of them later in Settings.", "START",
     None),
    ("shell", "Omarchy Shell", "Meet Omarchy Shell",
     "Omarchy’s own bar, app grid and menus on <span class=\"nowrap\">e-ink</span>. The bar has Bluetooth and sound "
     "controls, plus one battery panel for your tablet and pen.",
     "SHELL", None),
    ("settings", "Settings", "Make the tablet your own.",
     "Choose where color appears, adjust the front light, set sleep times, and manage connections and updates in one "
     "place.", "SETTINGS", None),
    ("speed", "Speed", "Fast enough to use",
     "The screen draws in fast black and white while you type, then cleans up in gray when you pause.", "SPEED", "speed"),
    ("themes", "Eight themes", "Paper and color",
     "Choose black on white, or add color to the bar, wallpaper and terminal, in any of the eight themes.",
     "THEMES", None),
    ("tiling", "Tiling", "Work side by side",
     "Windows tile by themselves, so your draft, notes and a terminal stay in view. Five workspaces, no title bars.",
     "TILING", None),
    ("pen", "Pen and finger", "Read, write and annotate",
     "Eight classics and the King James Bible come preloaded. Tap KOReader's built-in Standard Ebooks catalog for "
     "1,500+ more free public-domain EPUBs.",
     "PEN", None),
    # The sound pieces (2026-12-27): Radio Atlas, cliamp, the sound panel, wiremix; sound goes to Bluetooth headphones.
    ("sound", "Bluetooth and audio", "Pair devices and adjust the volume",
     "The tablet has no speaker, so use Bluetooth headphones for music and radio. You can pair a keyboard and mouse, too.",
     "SOUND", None),
    ("sync", "reMarkable cloud", "Bring your notebooks along",
     "Browse your notebooks as PDFs, in the same folders as on reMarkable. Send PDFs and EPUBs back.",
     "SYNC", None),
    ("apps", "Omarchy favorites", "Write, edit and browse files",
     "Write in Omawrite, edit in Neovim and browse files in yazi. Open iPhone photos right from Files.", "APPS", "chips"),
    # The owner's line, exact (2026-12-27): "Of course it plays DOOM!", a small band of its own after the favorites.
    ("doom", "After hours", "Of course it plays DOOM!",
     "Grab your Type Folio and blast through all nine levels of the first episode.", "DOOM", "doom"),
    ("net", "Network and updates", "Connect, print and update",
     "Join Wi-Fi, print over your network or use your Paper Pro as a USB drive. Update omarkable right on the tablet.",
     "NET", None),
]

# The apps that ship by default (docs/guide/apps.md on main; all of them are in full mode too; 1Password and Tailscale
# from apps/defaults, cliamp and omaview from apps/media; Discord is opt-in, so never listed).
CHIPS = ["foot", "LazyVim", "lazygit", "tmux", "btop", "aerc", "zk", "Papers", "KOReader", "Xournal++", "Brave",
         "LocalSend", "Signal", "WhatsApp", "1Password", "Tailscale", "cliamp", "omaview", "Claude Code"]

# Dual boot (docs/full-mode.md, README Undo, docs/storage.md, docs/install.md step 6 on main): the reMarkable OS stays on
# the other system slot; the home lives on reMarkable's encrypted data partition, opened with reMarkable's own key.
DUAL = ("dualboot", "Dual boot", "Keep your reMarkable OS",
        "You simply get a real Linux when you want more versatility by just booting into it. It works side by side with "
        "your reMarkable OS. Dual boot by design.", "DUAL")
DUAL_POINTS = [
    ("Switch over", "Choose Go to reMarkable. The tablet restarts into the reMarkable OS in about a minute."),
    ("Fallback", "If omarkable fails to start, the tablet returns to the reMarkable OS on its own."),
    ("Updates", "reMarkable’s automatic updates stay off while omarkable is installed."),
]
# The way back, under the Dual boot picture (the owner, 2026-12-28: "note how to boot BACK into omarkable from the
# reMarkable OS, and DRAW the key sequence"). The words follow the product's docs/guide/getting-started.md, "From the
# reMarkable software to omarkable with the Type Folio": hold the three keys, let go (the light dims once), hold them
# again within 5 seconds (twice), omarkable about a minute later. It replaces the old "Switch back" point, so the
# shortcut is said once. The reMarkable key is drawn from the owner's photo of the Type Folio key: a sheet with its
# bottom-left corner rolled and a pen at its top right (the key's small dot is .keycap-rm::after in site.css).
# The owner (2026-12-28, "too wordy"): ONE key group in large drawn parentheses and a hand-written "×2" (Caveat
# paths, assets/brand/keys-x2.svg from tools/make-keys-x2.py), then one short line. The owner (2026-12-28): the
# line says it switches both ways; the shortcut from omarkable to the reMarkable OS ships in v1.0.2, right after
# launch (his call).
DUAL_KEYS_SAY = ("Hold Ctrl, Alt and the reMarkable key together, twice within 5 seconds, to reboot between "
                 "omarkable and the reMarkable OS, any time.")
DUAL_KEYS_NOTE = "Press it twice to reboot between omarkable and the reMarkable OS, any time."
# The parentheses, drawn in the keycaps' line (a round-capped stroke in the look's ink), taller than the keys.
PAREN_SVG = ('<svg class="keys-paren" viewBox="0 0 14 56" width="14" height="56" fill="none" stroke="currentColor" '
             'stroke-width="2" stroke-linecap="round" focusable="false"><path d="{d}"/></svg>')
PAREN_L = PAREN_SVG.format(d="M11 2.5C3.2 14 2.6 41 11.4 53.5")
PAREN_R = PAREN_SVG.format(d="M3 2.5C10.8 14 11.4 41 2.6 53.5")
RM_KEY_SVG = ('<svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" '
              'stroke-linecap="round" stroke-linejoin="round" focusable="false">'
              '<path d="M5 14.2V3H14V5.4M14 10.6V17H5"/><circle cx="5" cy="15.6" r="1.4"/>'
              '<path d="M9.8 12.2L16.8 5.2" stroke-width="2.2"/></svg>')


def keys_x2():
    """The hand-written "×2": assets/brand/keys-x2.svg, made by tools/make-keys-x2.py."""
    with open(os.path.join(WEB, "assets", "brand", "keys-x2.svg"), encoding="utf-8") as f:
        svg = f.read().strip()
    if not svg.startswith("<svg") or "kx-ink" not in svg:
        sys.exit("build: assets/brand/keys-x2.svg is not the keys' x2 (run tools/make-keys-x2.py)")
    return svg


def dual_keys_html():
    plus = '<span class="keys-plus">+</span>'
    group = (f'<span class="keys-group">{PAREN_L}<kbd class="keycap">Ctrl</kbd>' + plus + '<kbd class="keycap">Alt</kbd>'
             + plus + f'<kbd class="keycap keycap-rm">{RM_KEY_SVG}</kbd>{PAREN_R}<span class="keys-x2">{keys_x2()}</span></span>')
    return ('\n          <div class="dual-keys">'
            f'<p class="keys-draw"><span class="sr-only">{html.escape(DUAL_KEYS_SAY)}</span>'
            f'<span class="keys-art" aria-hidden="true">{group}</span></p>'
            f'<p class="keys-note">{html.escape(DUAL_KEYS_NOTE)}</p>'
            '</div>')
# Secure by design (docs/storage.md, docs/encryption.md, docs/modes.json Developer Mode on main): the owner's idea,
# "we use on-chip hardware for security and key. We don't fight it." Nothing about encrypting the system slot (not shipped).
SECURE = ("secure", "Secure by design", "Keep the key on the chip",
          "Your home folder, settings and synced notebooks stay on reMarkable’s encrypted data partition.", "SECURE")
SECURE_POINTS = [
    ("Hardware key", "At each start, OP-TEE, the tablet’s secure environment, unlocks the partition with the chip’s key."),
    ("Never copied", "omarkable never extracts or copies the key."),
    ("reMarkable OS", "Never overwritten."),
    ("Developer Mode", "reMarkable’s own switch. No fuse or secure-boot change."),
]

# Try it (light mode), as the owner labeled it: what it lacks next to Full (docs/modes.json Kernel, Memory bus, CPU and
# GPU, Sleep while running, USB modes, From inside reMarkable; docs/usb.md section 2, the drivers table).
TRY_LABEL = "Try it: runs as an app on your reMarkable OS"
TRY_INTRO = ("It runs on reMarkable’s own kernel and changes nothing on the system. Both leave the reMarkable OS intact; "
             "next to Full, Try it has:")
TRY_LACKS = [
    "No omarkable kernel: no faster typing on battery (318 ms after a pause, against 76 ms in Full) and no graphics option.",
    "No sleep: the tablet stays awake while it runs.",
    "No USB Drive mode and no reMarkable files over the cable.",
    "No USB drivers for thumb drives, SD card readers, NTFS disks, iPhone or older Android tethering, serial adapters "
    "or security keys in the browser.",
    "No Type Folio shortcut: it starts with one command from your computer.",
    "No network printing and no Wake on LAN.",
]


def try_lacks_html(indent="      "):
    return (f'{indent}<p class="doc-note try-intro">{TRY_INTRO}</p>\n{indent}<ul class="list try-lacks">'
            + "".join(f"<li>{html.escape(x)}</li>" for x in TRY_LACKS) + "</ul>\n")


def inline(s):
    """HTML-escape s; `code` spans become <code>, [text](url) links become <a>."""
    parts = s.split("`")
    out = "".join(("<code>%s</code>" if i % 2 else "%s") % html.escape(p, quote=False) for i, p in enumerate(parts))
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', out)


# The risk note near Install: the bold summary paragraph of the product's docs/disclaimer.md, verbatim (main's
# working tree first, then the branch wip/disclaimer while it is being written). No file yet: no block.
def disclaimer_summary(repo):
    import subprocess
    text = None
    path = os.path.join(repo, "docs", "disclaimer.md")
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
    else:
        for ref in ("wip/disclaimer", "origin/wip/disclaimer"):
            r = subprocess.run(["git", "-C", repo, "show", f"{ref}:docs/disclaimer.md"], capture_output=True, text=True)
            if r.returncode == 0:
                text = r.stdout
                break
    if not text:
        return None
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        m = re.fullmatch(r"\*\*(.+)\*\*", para)
        if m:
            return m.group(1)
    return None


def disclaimer_html(repo):
    summary = disclaimer_summary(repo)
    if not summary:
        return ""
    return ('      <aside class="risk" aria-labelledby="risk-title">\n'
            '        <h3 id="risk-title" class="small-title">Use at your own risk</h3>\n'
            f'        <p><strong>{inline(summary)}</strong></p>\n'
            f'        <p class="more"><a href="{REPO_URL}/blob/main/docs/disclaimer.md">The full disclaimer '
            '<span aria-hidden="true">→</span></a></p>\n      </aside>\n')


def facts_html():
    items = "".join(f"<li><strong>{html.escape(b)}</strong><span>"
                    + " ".join(f'<span class="fl">{html.escape(x)}</span>' for x in t.split("|"))
                    + "</span></li>" for b, t in FACTS)
    return f'      <ul class="facts" aria-label="At a glance">{items}</ul>\n'


# The releases page's carousels (releases.html; RELEASES below): whole-screen captures from the tablet, each on the
# release that brought what it shows. A portrait capture turns the drawn tablet (site.js) at the same height. A
# release's "deck" is its lead picture, set into the text like an article's; "figs" puts another carousel beside the
# highlight it shows (the key is the highlight's place in "points"). Every picture named here must exist: the build
# stops on a missing one (missing_pictures()).
DECKS.update({
    "REL_1205": ("omarkable 1.0.1205", [
        ("rel-osk-landscape", "A terminal with a short list of notes, and the new on-screen keyboard across the bottom: black "
         "keys with white letters, Esc and Tab, Undo and Redo, Copy, Paste, Cut and All, the arrows, Ctrl, Alt, Super and "
         "Hide.", "The new keyboard."),
        ("rel-osk-accents", "A long press on e: the keyboard shows è, é, ê, ë, ē, ė, ę and ě to pick from.",
         "Hold a letter for its accents."),
        ("rel-osk-koreader", "KOReader showing chapter 1 of Pride and Prejudice across the whole screen, with the keyboard "
         "lying over the bottom of the page.", "Over the page in KOReader."),
        ("rel-osk-portrait", "The tablet upright: the terminal above and the keyboard below, with a top row of Esc, Tab, "
         "Undo, Redo, Copy, Paste, All, the arrows and Hide.", "The new keyboard, upright."),
    ]),
    "REL_1205_BATT": ("omarkable 1.0.1205, Battery care", [
        ("rel-charging", "Settings, Display and power: Charge the Marker when it is below 60 %, Only if the tablet is "
         "above 25 %, Charging Full or Limit, Limit to 80 % or 90 %, and Overnight Off or On.", "Battery care in Settings."),
        ("rel-pen-holder", "The battery panel over the Great Wave: the tablet at 86 % and charging, the power profiles, "
         "and the Marker at 98 %, in its holder and not charging.", "The Marker in its holder."),
    ]),
    "REL_1030": ("omarkable 1.0.1030", [
        ("rel-lock-sun-off", "The lock screen: the omarkable mark, the PIN pad and, in the top right corner, a solid sun: "
         "the front light is off.", "The sun, top right: light off."),
        ("rel-lock-sun-low", "The same lock screen after one tap on the sun, now half filled: the front light on Low.",
         "One tap: Low."),
        ("rel-lock-sun-full", "The sun drawn hollow: the front light at Full.", "Full."),
        ("rel-dark-wake", "A network wake: the Sleeping page stays up, with the Wake on LAN mark in its top right corner.",
         "A network wake stays dark."),
    ]),
    "REL_974": ("omarkable 1.0.974", [
        ("rel-settings-bar", "Settings on Display and power, opened below the status bar, whose clock, battery and front "
         "light stay in view.", "Settings below the status bar."),
    ]),
    "REL_938": ("omarkable 1.0.938", [
        ("rel-bar-frontlight", "The front light panel open from the bar: on at 20 %, the steps Off, Low, Medium and Full, "
         "and Show % in status bar; the light icon in the bar is half filled.", "The front light icon and panel."),
    ]),
    "REL_10": ("omarkable 1.0", [
        ("about-kanagawa", "About this tablet in color over Kanagawa's Great Wave: the omarkable mark beside the Paper "
         "Pro's hardware and omarkable v1.0.764 running on Arch Linux ARM.", "About this tablet."),
        ("desktop", "The status bar runs across the top of the desktop above the omarkable mark and lettering.",
         "The omarkable desktop."),
        ("app-grid", "A full-screen grid shows apps including Brave, DOOM, Files, KOReader, LocalSend, Neovim, Omawrite, "
         "and Settings.", "The app grid."),
    ]),
})


def rmnote_html():
    return ('      <aside class="rm-note" aria-labelledby="rm-note-title">\n'
            f'        <h2 id="rm-note-title" class="small-title">{html.escape(RMNOTE_TITLE)}</h2>'
            f'{points_html(RMNOTE_POINTS)}\n      </aside>\n')


MISSING = set()


def present(slides):
    """Only slides whose pictures exist (a capture not taken yet is left out, never shown broken)."""
    out = []
    for sl in slides:
        if os.path.exists(os.path.join(WEB, "assets", "img", f"{sl[0]}-1440.png")):
            out.append(sl)
        else:
            MISSING.add(sl[0])
    return out


def png_size(file):
    """(width, height) of assets/img/FILE from its PNG header; (1440, 1080) style for a missing file."""
    try:
        with open(os.path.join(WEB, "assets", "img", file), "rb") as f:
            head = f.read(24)
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    except OSError:
        return (720, 540) if file.endswith("-720.png") else (1440, 1080)


SIZES = "(min-width: 1000px) 640px, 92vw"
HERO_SIZES = "(min-width: 900px) 742px, 86vw"  # the hero's screen: 0.928 of --hero-tab-w (800px) in site.css


def deck_html(key, extra_class=""):
    label, slides = DECKS[key]
    slides = present(slides)
    imgs = []
    sizes = HERO_SIZES if key == "HERO" else SIZES
    for k, (name, alt, cap) in enumerate(slides):
        # The hero's slides add the full-resolution capture (NAME-2160.png, tools/capture/site-images.py) when it
        # exists, so a 2x display draws the hero's screen from the tablet's own pixels instead of upscaling 1440.
        # A portrait capture (the tablet upright, releases.html) keeps its own size: its files are 540 and 1080 wide.
        w720, w1440, h1440 = png_size(f"{name}-720.png")[0], *png_size(f"{name}-1440.png")
        srcset = f"assets/img/{name}-720.png {w720}w, assets/img/{name}-1440.png {w1440}w"
        if key == "HERO" and os.path.exists(os.path.join(WEB, "assets", "img", f"{name}-2160.png")):
            srcset += f", assets/img/{name}-2160.png 2160w"
        src = (f'src="assets/img/{name}-1440.png" srcset="{srcset}"'
               + (' fetchpriority="high"' if key == "HERO" else ' loading="lazy"') if k == 0 else
               f'data-src="assets/img/{name}-1440.png" data-srcset="{srcset}"')
        cls = "deck-img is-on" if k == 0 else "deck-img"
        hidden = "" if k == 0 else ' aria-hidden="true"'
        imgs.append(f'<img class="{cls}" {src} sizes="{sizes}" width="{w1440}" height="{h1440}" alt="{html.escape(alt)}"{hidden} '
                    f'data-big="assets/img/{name}-1440.png" data-caption="{html.escape(cap)}">')
        if key == "HERO" and name == HERO_FEATS_SLIDE:
            # the hand-written features, right after their slide: shown only while it is on (site.css)
            imgs.append(hero_feats()[0])
    first = slides[0] if slides else ("", "", "")
    href = f' href="assets/img/{first[0]}-1440.png"' if slides else ""
    bar = ('\n          <div class="deck-bar">'
           '<button class="deck-arrow prev" type="button" aria-label="Previous screenshot" hidden></button>'
           '<div class="deck-dots" role="group" aria-label="Choose a screenshot" hidden></div>'
           '<button class="deck-arrow next" type="button" aria-label="Next screenshot" hidden></button></div>'
           if len(slides) > 1 else "")
    return (f'<figure class="show-media deck{extra_class}" data-deck aria-roledescription="carousel" '
            f'aria-label="Screenshots: {html.escape(label)}">\n'
            f'          <a class="tablet zoom"{href} data-deck-link><span class="screen">{"".join(imgs)}</span></a>'
            f'{hero_feats()[1] if key == "HERO" and any(n == HERO_FEATS_SLIDE for n, _, _ in slides) else ""}{bar}\n'
            f'          <figcaption aria-live="polite">{first[2]}</figcaption>{dual_keys_html() if key == "DUAL" else ""}\n'
            f'        </figure>')


def speed_html():
    items = "".join(f"<li><strong>{html.escape(b)}</strong><span>{html.escape(t)}</span></li>" for b, t in SPEED)
    return f'\n        <ul class="numbers" aria-label="Measured in full mode">{items}</ul>'


def chips_html():
    return ('\n        <p class="also">Also on board: ' + ", ".join(html.escape(c) for c in CHIPS[:-1])
            + " and " + html.escape(CHIPS[-1]) + ".</p>")


def points_html(points):
    items = "".join(f"<li><strong>{html.escape(k)}</strong><span>{html.escape(v)}</span></li>" for k, v in points)
    return f'\n        <ul class="points-list">{items}</ul>'


def band_row_html(row, points, band=True):
    sid, eyebrow, title, benefit, deck = row
    return (f'  <section id="{sid}" class="show{" band" if band else ""}" aria-labelledby="{sid}-title">\n'
            f'    <div class="wrap show-row">\n      <div class="show-text">\n'
            f'        <p class="eyebrow">{eyebrow}</p>\n        <h2 id="{sid}-title" class="show-title">{title}</h2>\n'
            f'        <p class="benefit">{benefit}</p>{points_html(points)}\n'
            f'      </div>\n      {deck_html(deck)}\n    </div>\n  </section>\n')


# Under the DOOM band (docs/guide/apps.md, DOOM: the product's own wording).
DOOM_NOTE = "DOOM is a trademark of id Software. omarkable is not affiliated with id Software or the Chocolate Doom project."


def show_rows_html():
    out = []
    for sid, eyebrow, title, benefit, deck, extra in SHOW:
        # A row whose pictures are not taken yet (a new row before its capture run) stays off the page: an empty
        # tablet would read as broken.
        if not any(os.path.exists(os.path.join(WEB, "assets", "img", f"{sl[0]}-1440.png")) for sl in DECKS[deck][1]):
            MISSING.update(sl[0] for sl in DECKS[deck][1])
            continue
        more = (speed_html() if extra == "speed" else chips_html() if extra == "chips" else
                f'\n        <p class="note doom-note">{html.escape(DOOM_NOTE)}</p>' if extra == "doom" else "")
        cls = "show band doom-band" if extra == "doom" else "show"
        out.append(f'  <section id="{sid}" class="{cls}" aria-labelledby="{sid}-title">\n'
                   f'    <div class="wrap show-row">\n'
                   f'      <div class="show-text">\n'
                   f'        <p class="eyebrow">{eyebrow}</p>\n'
                   f'        <h3 id="{sid}-title" class="show-title">{title}</h3>\n'
                   f'        <p class="benefit">{benefit}</p>{more}\n'
                   f'      </div>\n'
                   f'      {deck_html(deck)}\n'
                   f'    </div>\n'
                   f'  </section>\n')
    return "\n".join(out)


def cmp_table(rows, caption, first_col="", groups=None):
    """A Light vs Full table: rows of (label, light, full, mark side); groups = [(title, rows)] adds group rows."""
    def row(lbl, lt, fu, nv):
        lt_html = lt + (" " + NV if nv == "light" else "")  # data-side keeps the product's names
        fu_html = fu + (" " + NV if nv == "full" else "")
        return (f'<tr><th scope="row">{lbl}</th><td data-side="Full">{fu_html}</td>'
                f'<td data-side="Light">{lt_html}</td></tr>')
    body = []
    for title, rs in (groups or [(None, rows)]):
        if title:
            body.append(f'<tr class="grp"><th scope="rowgroup" colspan="3">{title}</th></tr>')
        body.extend(row(*r) for r in rs)
    return (f'      <div class="lvf-wrap"><table class="lvf">\n        <caption class="sr-only">{caption}</caption>\n'
            f'        <thead><tr><th scope="col"><span class="sr-only">{first_col or "Topic"}</span></th>'
            f'<th scope="col" class="lvf-full">Full<span class="lvf-sub">Dual boot</span></th>'
            f'<th scope="col">Try it<span class="lvf-sub">Runs as an app on your reMarkable OS</span></th></tr></thead>\n'
            f'        <tbody>\n          ' + "\n          ".join(body) + '\n        </tbody>\n      </table></div>')


# The pages built in the home page's wrapper: file, the nav link that marks it current, <title>, meta
# description, and the page head (h1 and one line under it).
PAGES = {
    "modes.html": {"nav": "modes.html", "title": "Light vs Full",
                   "desc": "Light or full mode for omarkable on the reMarkable Paper Pro, side by side.",
                   "h1": "Light vs Full",
                   "lede": "Full is dual boot: omarkable and the reMarkable OS side by side on the tablet. Try it runs as an app on your reMarkable OS. Neither overwrites the reMarkable OS."},
    "install.html": {"nav": "install.html", "title": "Install",
                     "desc": "Install omarkable on a reMarkable Paper Pro: what you need, light mode, full mode, and the way back.",
                     "h1": "Install",
                     "lede": "omarkable installs on the tablet’s spare system slot with one command, and reMarkable stays installed on the other one. Want to try it first? Light mode runs beside the reMarkable OS."},
    "commands.html": {"nav": "commands.html", "title": "Commands",
                      "desc": "Every command omarkable adds, on the reMarkable Paper Pro and on your computer: what it does, where it runs and its own help.",
                      "h1": "Commands",
                      "lede": "Every command omarkable adds: what it does, where it runs, and the help it prints. Settings, the bar and the menus run these same commands."},
    "releases.html": {"nav": "releases.html", "title": "Releases",
                      "desc": "What is new in each omarkable release for the reMarkable Paper Pro, newest first, with screenshots and links to GitHub.",
                      "h1": "Releases",
                      "lede": "What's new in omarkable, newest first. Each entry links to the notes and code on "
                              "GitHub and covers the new kernel if one shipped."},
    "guide.html": {"nav": "guide.html", "title": "Guide",
                   "desc": "How to use omarkable on a reMarkable Paper Pro: gestures, the keyboard, Settings, themes, sync, messages and the way back.",
                   "h1": "Guide",
                   "lede": "How to use omarkable once it is installed: the bar, gestures, Settings, and the way back to reMarkable."},
}


def wordmark_paths():
    svg = open(os.path.join(WEB, "assets", "brand", "wordmark-omarchy.svg"), encoding="utf-8").read()
    paths = re.findall(r'<path[^>]*\sd="([^"]+)"', svg)
    if len(paths) != 2:
        sys.exit(f"wordmark-omarchy.svg: expected 2 paths (letters, pen), found {len(paths)}")
    return paths


def faq_html():
    out = []
    for q, a in FAQ:
        out.append(f'<details class="qa">\n          <summary>{q}</summary>\n          <div class="a"><p>{a}</p></div>\n        </details>')
    return "\n        ".join(out)


def rows_html(rows):
    return "\n            ".join(f"<dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd>" for k, v in rows)


def fill(text, slots, where):
    out = text
    for _ in range(3):  # slots may hold slots (N5_UNDO_NOTE -> UNDO_NOTE)
        out = re.sub(r"\{\{([A-Z0-9_]+)\}\}", lambda m: slots.get(m.group(1), m.group(0)), out)
    left = re.findall(r"\{\{[A-Z0-9_]+\}\}", out)
    if left:
        sys.exit(f"{where}: unfilled slots: {sorted(set(left))}")
    return out


def hero_note():
    """The hero's hand-written note: assets/brand/hero-note.svg, made by tools/make-hero-note.py."""
    with open(os.path.join(WEB, "assets", "brand", "hero-note.svg"), encoding="utf-8") as f:
        svg = f.read().strip()
    if not svg.startswith("<svg") or "hn-ink" not in svg:
        sys.exit("build: assets/brand/hero-note.svg is not the hero note (run tools/make-hero-note.py)")
    return svg


def hero_feats():
    """The hand-written features on the hero's slide 2 (the desktop): assets/brand/hero-feats.svg, made by
    tools/make-hero-feats.py, and the same words once as a visually hidden list for screen readers."""
    with open(os.path.join(WEB, "assets", "brand", "hero-feats.svg"), encoding="utf-8") as f:
        svg = f.read().strip()
    m = re.search(r' data-labels="([^"]+)"', svg)
    if not svg.startswith('<svg class="hero-feats"') or not m:
        sys.exit("build: assets/brand/hero-feats.svg is not the hero's features (run tools/make-hero-feats.py)")
    items = "".join(f"<li>{html.escape(t)}</li>" for t in m.group(1).split("|"))
    return svg, f'<ul class="sr-only hero-feats-list">{items}</ul>'


HERO_FEATS_SLIDE = "desktop"   # the hero's slide 2, the desktop with the omarkable logo


def fork_me():
    """The fork stuck into the hero's GitHub button: assets/brand/fork-me.svg, made by tools/make-fork-me.py."""
    with open(os.path.join(WEB, "assets", "brand", "fork-me.svg"), encoding="utf-8") as f:
        svg = f.read().strip()
    if not svg.startswith("<svg") or "fk-tines" not in svg:
        sys.exit("build: assets/brand/fork-me.svg is not the fork (run tools/make-fork-me.py)")
    return svg


# ---------------------------------------------------------------- the Lab (public) and the retired dev Lab
# The owner, 2026-12-29: the Lab tab stays on the right for every visitor (assets/js/look.js and assets/css/look.css,
# loaded by every page's head like site.js; nothing it does is stored). The dev-only Lab it grew from (its intro
# variants, its scope picker, its saved picks and its local save server) is retired: git history keeps it. No built
# page may carry a trace of it, and --check fails with 'lab: ...' when one does (claude/launch/make-web-export.sh
# checks the whole published tree for the same marks).
DEV_MARKS = ("assets/lab", "data-omk-lab", "lab-serve", "lab-picks", "Save pick", "Copy settings")


def lab_mode():
    """The dev Lab is retired: --dev is refused, --public is the only build (kept as a flag for the export script)."""
    if "--dev" in sys.argv:
        sys.exit("build: --dev is gone: the dev Lab is retired (the public Lab is assets/js/look.js)")
    return False


LAB = False   # set by main(); always False now


def lab_traces(texts):
    """[(file, mark)] for every generated text that carries a trace of the retired dev Lab."""
    return [(f, m) for f, t in texts.items() for m in DEV_MARKS if m in t]


def base_slots():
    letters, pen = wordmark_paths()
    slots = {"WM_LETTERS": letters, "WM_PEN": pen, "GITHUB": GITHUB, "MARK_PATHS": MARK_PATHS,
             "LIGHT": LIGHT, "FULL": FULL, "FAQ": faq_html()}
    for k, v in COPY.items():
        slots[k] = v
    slots["UNDO_NOTE"] = UNDO_READY
    slots["DEVMODE_URL"] = DEVMODE_URL
    slots["FACTS"] = facts_html()
    slots["TIMES_HOME"] = times_html("home", "          ")
    slots["TIMES_PAGE"] = times_html("page", "      ")
    slots["RMNOTE"] = rmnote_html()
    slots["DECK_HERO"] = deck_html("HERO", " hero-deck")
    slots["HERO_NOTE"] = hero_note()
    slots["FORK_ME"] = fork_me()
    slots["DECK_HW"] = deck_html("HW")
    slots["SHOW_ROWS"] = show_rows_html()
    slots["TRY_LABEL"] = TRY_LABEL
    slots["TRY_LACKS"] = try_lacks_html("        ")
    slots["DUAL_ROW"] = band_row_html(DUAL, DUAL_POINTS) + "\n" + band_row_html(SECURE, SECURE_POINTS, band=False)
    slots["RISK"] = disclaimer_html(REPO)
    slots["RELEASE"] = RELEASE
    slots["RELEASE_HREF"] = release_href(RELEASE)
    return slots


def build_index():
    src = open(os.path.join(WEB, "index.src.html"), encoding="utf-8").read()
    slots = base_slots()
    slots["JSONLD"] = jsonld_html(re.search(r'<meta name="description" content="([^"]*)">', src).group(1))
    out = fill(src, slots, "index.src.html")
    out = out.replace("<!doctype html>", "<!doctype html>\n<!-- Built by tools/build.py from index.src.html. Edit the source, then rebuild. -->", 1)
    return out


# ---------------------------------------------------------------- the wrapper, read from the built home page

def block(text, start, end, where):
    i = text.find(start)
    if i < 0 or text.find(start, i + 1) >= 0:
        sys.exit(f"index.html: {where}: expected exactly one {start!r}")
    j = text.find(end, i)
    if j < 0:
        sys.exit(f"index.html: {where}: no {end!r} after {start!r}")
    return text[i:j + len(end)]


def sub1(text, old, new, where):
    n = text.count(old)
    if n != 1:
        sys.exit(f"wrapper: {where}: expected 1 of {old!r}, found {n}")
    return text.replace(old, new)


def wrapper(index):
    """The pieces of the home page every page shares, taken from the built index.html."""
    return {
        "head": block(index, "<head>", "</head>", "head"),
        "header": block(index, '<header class="top">', "</header>", "header"),
        "footer": block(index, '<footer class="foot">', "</footer>", "footer"),
        "dialog": block(index, '<dialog class="lightbox"', "</dialog>", "lightbox"),
        "wink": block(index, '<svg class="mark wink first"', "</svg>", "the winking mark"),
    }


def page_shell(w, name, body, p=None):
    p = p or PAGES[name]
    url = SITE + name
    head = w["head"]
    # the SoftwareApplication JSON-LD describes the product: the front page carries it, the other pages do not
    head = sub1(head, re.search(r'\n<script type="application/ld\+json">.*?</script>', head, re.S).group(0), "", "JSON-LD")
    head = sub1(head, re.search(r"<title>[^<]*</title>", head).group(0),
                f"<title>{html.escape(p['title'])} | omarkable</title>", "title")
    head = sub1(head, re.search(r'<meta name="description" content="[^"]*">', head).group(0),
                f'<meta name="description" content="{html.escape(p["desc"])}">', "description")
    head = sub1(head, '<link rel="canonical" href="https://omarkable.org/">', f'<link rel="canonical" href="{url}">', "canonical")
    head = sub1(head, '<meta property="og:url" content="https://omarkable.org/">', f'<meta property="og:url" content="{url}">', "og:url")
    head = sub1(head, re.search(r'<meta property="og:title" content="[^"]*">', head).group(0),
                f'<meta property="og:title" content="omarkable: {html.escape(p["title"])}">', "og:title")
    head = sub1(head, re.search(r'<meta property="og:description" content="[^"]*">', head).group(0),
                f'<meta property="og:description" content="{html.escape(p["desc"])}">', "og:description")
    head = sub1(head, re.search(r'<meta name="twitter:title" content="[^"]*">', head).group(0),
                f'<meta name="twitter:title" content="omarkable: {html.escape(p["title"])}">', "twitter:title")
    head = sub1(head, re.search(r'<meta name="twitter:description" content="[^"]*">', head).group(0),
                f'<meta name="twitter:description" content="{html.escape(p["desc"])}">', "twitter:description")

    header = w["header"]
    header = sub1(header, '<a class="brand" href="#top" aria-label="omarkable, back to the top">',
                  '<a class="brand" href="index.html" aria-label="omarkable, home">', "brand")
    for old, new in (('href="#features"', 'href="index.html#features"'), ('href="#install"', 'href="install.html"'),
                     ('href="#dualboot"', 'href="index.html#dualboot"'), ('href="#faq"', 'href="index.html#faq"')):
        header = sub1(header, old, new, "nav " + old)
    if f'<a href="{p["nav"]}">' in header:
        header = sub1(header, f'<a href="{p["nav"]}">', f'<a href="{p["nav"]}" aria-current="page">', "current page")

    footer = sub1(w["footer"], '<a class="brand" href="#top" aria-label="omarkable, back to the top">',
                  '<a class="brand" href="index.html" aria-label="omarkable, home">', "footer brand")

    wink = w["wink"]
    top = (f'  <section class="page-top" aria-labelledby="page-title">\n'
           f'    <div class="wrap page-top-in">\n'
           f'      <div class="mark-box page-mark" data-wink-trigger aria-hidden="true">\n        {wink}\n      </div>\n'
           f'      <div class="page-title-box">\n'
           f'        <h1 id="page-title" class="page-title">{html.escape(p["h1"])}</h1>\n'
           + (f'        <p class="page-lede">{p["lede"]}</p>\n' if p["lede"] else "")
           + f'      </div>\n    </div>\n  </section>\n')
    return ("<!doctype html>\n"
            f"<!-- Built by tools/build.py; edit {page_source(name)}, then rebuild. -->\n"
            '<html lang="en" data-theme="color" data-mode="light">\n'
            f"{head}\n<body>\n"
            '<a class="skip" href="#main">Skip to content</a>\n\n'
            f"{header}\n\n"
            '<main id="main">\n\n'
            f"{top}\n{body.strip()}\n\n"
            '  <span class="sr-only" aria-live="polite" data-copy-status></span>\n'
            "</main>\n\n"
            f"{footer}\n\n{w['dialog']}\n</body>\n</html>\n")


def page_source(name):
    if name == "404.html":
        return "NOT_FOUND in tools/build.py"
    return "the product's docs/modes.json and tools/build.py" if name == "modes.html" else name.replace(".html", ".src.html")


def build_src_page(w, name, extra=None):
    src = open(os.path.join(WEB, page_source(name)), encoding="utf-8").read()
    slots = base_slots()
    slots.update(extra or {})
    body = fill(src, slots, page_source(name))
    return page_shell(w, name, body)


# ---------------------------------------------------------------- the releases page
# releases.html (the owner, 2026-12-31: "every single thing we push to GH (omarkable or omarkable-kernel) gets a small
# little 'blog-post' like entry showcasing what's new, with link to GH, and especially, if feature is visible,
# screenshots to it ... We do not need little ones, or quick bug fixes"). One entry per release worth a post, newest
# first: its date, a short title, two to four sentences, a few highlights, the GitHub links and, for what can be
# seen, one drawn tablet whose screen changes (a DECKS key, whole-screen captures from the tablet). A kernel release
# that shipped with it is a block inside the entry with its own anchor. Every fact comes from the release's own notes
# on GitHub (gh release view TAG). Anchors: id="v1.0.1205" (the tag), and releases.html?v=1.0.1205 scrolls there too
# (releases.src.html's script), so a post can link straight to its release. The hero pill links to the latest
# release's entry. Add an entry for each new release worth a post; small fix releases stay on GitHub only.
GH = "https://github.com/peconi/omarkable"
GH_KERNEL = "https://github.com/peconi/omarkable-kernel"


def gh_release(tag, repo=GH):
    return f"{repo}/releases/tag/{tag}"


def gh_commit(sha, repo=GH):
    return f"{repo}/commit/{sha}"


def gh_compare(a, b, repo=GH):
    return f"{repo}/compare/{a}...{b}"


RELEASES = [
    # omarkable 1.0.1474: the small follow-up to 1.0.1469 (released 2027-01-02, public commit ab573a8; lane release14 drafted
    # and filled it). Worded with Astra (omk-release14 astra-r1 draft, astra-r2 fact check) from the lanes' ready files
    # (sleepmark, bootcheck12).
    {"tag": "v1.0.1474", "date": "2027-01-02", "name": "omarkable 1.0.1474", "deck": None,
     "title": "Sleep that survives a display service restart",
     "summary": "A small follow-up to 1.0.1469. A tablet you put to sleep stays asleep when omarkable's "
                "display service restarts, for example during an update. Also a Tailscale fix for a failed "
                "state move. Only your tablet needs the update.",
     "points": [
         "<strong>Your tablet stays asleep.</strong> The display service remembers how your tablet was put to"
         " sleep. After a restart, an app's wake lock no longer keeps it awake behind the Sleeping page.",
         "<strong>Tailscale waits for its state.</strong> In full mode, Tailscale no longer starts on a "
         "partly removed copy of its login and node key after a failed move. It waits for the verified copy.",
         "<strong>Tested on a Paper Pro.</strong> 3.29.1.0 (production) and 3.30.0.121 (beta). The base image"
         " is rebuilt with this release.",
     ],
     "links": [("Release notes", gh_release("v1.0.1474")),
               ("Commit ab573a8", gh_commit("ab573a83ae40cb9a6f4b3c984539471f22d4d1a8")),
               ("Changes since 1.0.1469", gh_compare("v1.0.1469", "v1.0.1474")),
               ("Updates", "https://github.com/peconi/omarkable/blob/main/docs/guide/updates.md")]},
    # omarkable 1.0.1469: the small follow-up to 1.0.1457 (released 2027-01-02, public commit 7961ff7; lane release13 drafted
    # and filled it). Worded with Astra (omk-release13 astra-r1 draft, astra-r2 fact check) from the lanes' ready files
    # (powerkey, rel13fix, rel13b).
    {"tag": "v1.0.1469", "date": "2027-01-02", "name": "omarkable 1.0.1469", "deck": None,
     "title": "Fixes for sleep, updates and Tailscale",
     "summary": "A small follow-up to 1.0.1457. The display helper cleans up after itself during sleep and restarts, "
                "and system updates and Tailscale handle interruptions and failed moves more safely. Only your "
                "tablet needs the update.",
     "points": [
         "<strong>Cleaner sleep.</strong> Finished background processes are cleaned up at once while your tablet goes "
         "to sleep or wakes briefly with the screen dark. A display helper restarted then tells its suspend helper to "
         "stop.",
         "<strong>Safer update locks.</strong> When a root-started system update reaches its 2-hour limit and pacman "
         "stops on its interrupt, omarkable leaves any pacman lock in place. It checks its lock folder before "
         "changing the folder's permissions.",
         "<strong>Tailscale starts again.</strong> In full mode, if moving its login to the data partition fails, "
         "Tailscale starts once more on its old copy. The next start tries the move again.",
         "<strong>Tested on a Paper Pro.</strong> 3.29.1.0 (production) and 3.30.0.121 (beta). The base image is "
         "rebuilt with this release.",
     ],
     "links": [("Release notes", gh_release("v1.0.1469")),
               ("Commit 7961ff7", gh_commit("7961ff70302a2fce931532e8ed983280e9368c61")),
               ("Changes since 1.0.1457", gh_compare("v1.0.1457", "v1.0.1469")),
               ("Updates", "https://github.com/peconi/omarkable/blob/main/docs/guide/updates.md")]},
    # omarkable 1.0.1457: the release after 1.0.1419 (released 2027-01-02, public commit b3129bc; lane release12 drafted and
    # filled it). Worded with Astra (omk-release12 astra-r1) from the lanes' ready files (wipefix2, wipefix3, leftout,
    # rel12fix, tsstate, f5b, rel12lows, rel12m, rel12s; device runs qpath and smoke12).
    {"tag": "v1.0.1457", "date": "2027-01-02", "name": "omarkable 1.0.1457", "deck": None,
     "title": "System updates without the password wait",
     "summary": "The system update after you unlock your files no longer waits at a hidden password prompt. Every "
                "install method now ends with the same apps, and Tailscale stays signed in when you reinstall full "
                "mode.",
     "points": [
         "<strong>No password wait.</strong> The update after you unlock your files, and the one the computer's "
         "installer runs at its end, now update only the system packages. Choose Omarchy menu &gt; Update &gt; "
         "Omarchy to finish Omarchy's own steps with your PIN.",
         "<strong>Wipes use the right backup.</strong> The uninstaller recognizes older backups of reMarkable OS "
         "3.26 to 3.28. It prefers the one that matches the spare slot's bootloader, else the newest.",
         "<strong>Damaged backups are refused.</strong> A backup that doesn't match its checksum after a second read "
         "is never written. The message says how to copy the running reMarkable OS instead.",
         "<strong>The same apps everywhere.</strong> Installing on the tablet now ends with Tailscale, GitHub CLI and "
         "1Password CLI, like the base image. <code>omarkable-left-out --check</code> shows anything missing from the default app set.",
         "<strong>Tailscale stays signed in.</strong> Its login and node key now live on the data partition. "
         "Reinstall full mode and your tablet comes back as the same device on your tailnet.",
         "<strong>The keep-aligned question.</strong> When the bootloaders already match and you haven't chosen yet, "
         "the installer asks once "
         "whether to keep full mode on the reMarkable OS's bootloader after future reMarkable updates. It remembers "
         "your answer.",
         "<strong>Clearer texts and times.</strong> The installer's times are measured: about 14 minutes with light "
         "mode installed, about 30 on a fresh tablet, and about 5 to 14 more to back up the spare slot first.",
         "<strong>Tested on a Paper Pro.</strong> 3.29.1.0 (production) and 3.30.0.121 (beta). The base image is "
         "rebuilt with this release.",
     ],
     "links": [("Release notes", gh_release("v1.0.1457")),
               ("Commit b3129bc", gh_commit("b3129bc0568de25ff4fad9f5079c8bfb2d05a0ec")),
               ("Changes since 1.0.1419", gh_compare("v1.0.1419", "v1.0.1457")),
               ("Updates", "https://github.com/peconi/omarkable/blob/main/docs/guide/updates.md")]},
    # omarkable 1.0.1419: the bootloader alignment release (released 2027-01-01, public commit a225431; lane relpost drafted it,
    # lane release11b filled it). Worded with Astra (omk-relpost astra-r1 draft, astra-r2 fact check, astra-r3 cut) from the lanes' ready files
    # (dev330c, offtest, oldcompat, bootcheck, bootalign2) and docs/bootloader-align.md at private main c6fb553.
    # Summary (lane release11, Astra r1 piece C): the installer copies by default after one question (private main
    # 0029d45, alignux), replacing relpost's typed-command summary.
    {"tag": "v1.0.1419", "date": "2027-01-01", "name": "omarkable 1.0.1419", "deck": None,
     "title": "Passcodes in full mode on 3.30",
     "summary": "On reMarkable OS 3.30, your passcode now opens your files in full mode. The installer now starts full "
                "mode through the same bootloader as your reMarkable OS by default, after one question (default yes). "
                "Every switch into full mode keeps it that way.",
     "points": [
         "<strong>Thanks to Peter Skaronis.</strong> Peter (GitHub <a href=\"https://github.com/Peterskaronis\">"
         "@Peterskaronis</a>, X <a href=\"https://x.com/skaronis\">@skaronis</a>) sent the first full mode report on "
         "3.30. His report and his passcode hand-over in <a href=\"https://github.com/peconi/omarkable/pull/2\">pull "
         "request #2</a> led to this fix.",
         "<strong>What reMarkable changed.</strong> In 3.30, OP-TEE, the secure part of your tablet that holds "
         "reMarkable's key store, stores your passcode in a newer form (PBKDF2). Each system slot starts through its "
         "own bootloader, which carries OP-TEE, and an update writes the new one only into the slot it installs. So "
         "full mode kept 3.29's OP-TEE, which counted even the right passcode as wrong. We read this as a security "
         "upgrade, not a move against omarkable.",
         "<strong>What we changed.</strong> Full mode can now start through the same bootloader as your reMarkable "
         "OS. omarkable first saves full mode's boot partition, then copies reMarkable's own signed bootloader area "
         "into it from the reMarkable OS's boot partition. It reads back and checks every byte and makes sure nothing "
         "outside that area changed.",
         "<strong>The way back.</strong> <code>bootloader restore</code> puts the saved bootloader back. omarkable "
         "ships no bootloader of its own and changes no fuses or secure-boot state.",
         "<strong>Passcode tries.</strong> If the bootloaders differ and you've ever set a passcode, full mode makes "
         "no attempt and uses none of your tries. The screen says your files are safe. Choose Skip to start with a "
         "temporary home folder.",
         "<strong>Installs and wipes.</strong> The wipe now finishes in one run after a reMarkable update or an "
         "omarkable reinstall. If full mode needs your reMarkable OS's bootloader and you don't approve the copy, "
         "the installer stops before it writes anything.",
         "<strong>Tested on a Paper Pro.</strong> 3.29.1.0 (production) and 3.30.0.121 (beta).",
         "<strong>Supported.</strong> 3.26.0.68, 3.27.0.97, 3.27.1.0, 3.27.3.0, 3.28.0.172 and 3.29.0.153 (all "
         "production). We've checked each release's own files but haven't started these versions on a tablet yet.",
         "<strong>Our recommendation.</strong> We recommend reMarkable's production releases over its betas. We "
         "follow every reMarkable release, betas included, and aim to test omarkable within 24 hours of each "
         "release.",
     ],
     "links": [("Release notes", gh_release("v1.0.1419")),
               ("Commit a225431", gh_commit("a2254312ee7614c4d7829e3799f86ce526214824")),
               ("Changes since 1.0.1355", gh_compare("v1.0.1355", "v1.0.1419")),
               ("How the bootloader copy works", "https://github.com/peconi/omarkable/blob/main/docs/bootloader-align.md")]},
    # omarkable 1.0.1355 (released 2027-01-01, public commit f214c85 on GitHub's merge of pull request 2, b771d1c =
    # private release/1.0.x a420ce4 + NBASE: main up to 4ae8328, the safe first screen's copy 6532b0b, without the
    # bootloader alignment). Worded with Astra (omk-release10 astra-r1, piece D) from the release notes.
    {"tag": "v1.0.1355", "date": "2027-01-01", "name": "omarkable 1.0.1355", "deck": None,
     "title": "Full mode on 3.30 if you've never set a passcode",
     "summary": "Full mode installs and runs on reMarkable OS 3.30 if your tablet has never had a reMarkable passcode. "
                "Once a passcode has been set, full mode can't open your files yet. A fix is being tested.",
     "points": [
         "<strong>3.30 with no passcode ever set.</strong> On a Paper Pro running 3.30.0.121 (beta), the full install "
         "from the base image took about 14.5 minutes. The desktop filled the screen, the tablet's files opened and the "
         "PIN lock worked.",
         "<strong>3.30 if you've ever set a passcode.</strong> Full mode starts with a temporary home folder. Your files "
         "stay untouched and still open in reMarkable OS. While the passcode is set, full mode uses none of your 7 tries. "
         "If you turned it off again, the first start counts as one failed try. Full mode doesn't try again. A fix that "
         "uses reMarkable OS's own bootloader is being tested.",
         "<strong>Reinstall fix.</strong> A reinstall that kept your files could leave out 1Password, its "
         "command-line tool and Claude Code. Already missing them? Run <code>omarkable update</code>, get your tablet "
         "online, then run <code>sudo omarkable-left-out --yes</code> in full mode's terminal.",
         "<strong>Thanks to Peter Skaronis</strong> (GitHub <a href=\"https://github.com/Peterskaronis\">@Peterskaronis</a>, "
         "X <a href=\"https://x.com/skaronis\">@skaronis</a>) for the passcode hand-over in pull request #2 and the "
         "first full mode report on 3.30.",
     ],
     "links": [("Release notes", gh_release("v1.0.1355")),
               ("Commit f214c85", gh_commit("f214c85dd6101c20b4132fd7a253a8160f6647d6")),
               ("Changes since 1.0.1328", gh_compare("v1.0.1328", "v1.0.1355"))]},
    # omarkable 1.0.1258 (released 2026-12-31, public commit 22e40f5 = private main ed748f9 + NBASE). Its text was
    # agreed with Astra and checked against the candidate's merges; the numbers are the lanes' measurements
    # (night1, lend2, chargeproof, smallfix7, oskwork). A new entry starts as "draft": True (the public build stops).
    {"tag": "v1.0.1258", "date": "2026-12-31", "name": "omarkable 1.0.1258", "deck": None,
     "title": "Smoother screen, direct ink, new keyboard",
     "summary": "Run <code>omarkable update</code> to get the smoother screen, direct ink in Xournal++ and the new "
                "on-screen keyboard. There's nothing to turn on, and switches you turned off stay off. See the "
                "screen and keyboard in <a href=\"#v1.0.1205\">1.0.1205</a>.",
     "points": [
         "<strong>A smoother screen.</strong> Menus, windows, dialogs and page turns are drawn once, in their final "
         "gray or color. The screen flashes to clear ghosting right after you make a change, never while you read. "
         "At a page every 10 seconds in KOReader, the tablet drew 154 panel frames per page turn instead of 818 and "
         "used 1.29 W instead of 2.53 W.",
         "<strong>Direct ink.</strong> In Xournal++, the line appears under the pen tip at once. From the pen's "
         "report to the display engine, it took 0.4 ms instead of 75 ms (median), before the e-ink panel's own "
         "refresh.",
         "<strong>The new keyboard.</strong> In KOReader, Xournal++ and the viewer, the keyboard sits over the page "
         "without shrinking the window.",
         "<strong>Fewer update prompts.</strong> If the build number stays the same, changes to the documentation "
         "alone no longer prompt you to update.",
         "<strong>After a restart.</strong> The lock screen comes up sooner. It starts 12 programs instead of 20 "
         "before drawing its window (counted on a computer, with stand-ins for all the programs).",
     ],
     "links": [("Release notes", gh_release("v1.0.1258")),
               ("Commit 22e40f5", gh_commit("22e40f5fadd7585198fcb2957edff2492a840d1a")),
               ("Changes since 1.0.1215", gh_compare("v1.0.1215", "v1.0.1258"))]},
    {"tag": "v1.0.1215", "date": "2026-12-31", "name": "omarkable 1.0.1215", "deck": None,
     "title": "The update brings the new keyboard",
     "summary": "If you're on 1.0.1205 or earlier, <code>omarkable update</code> now installs the new on-screen "
                "keyboard. See <a href=\"#v1.0.1205\">1.0.1205</a> for what's new in the keyboard and how Battery "
                "care works.",
     "points": [
         "<strong>Nothing to build on the tablet.</strong> The update downloads wvkbd-omarkable 0.21.1-1 if needed, "
         "checks the download and restarts the keyboard for you.",
         "<strong>Turn it on when you're ready.</strong> The update keeps your keyboard settings, so use the command "
         "in the release notes to switch. New installs already have it on.",
         "<strong>With kernel omk8 from 1.0.1205,</strong> the battery went from 64 % to 77 % during a 15-minute "
         "sleep on a 15 W charger. In a separate test, Battery care held the charge steady while the charger "
         "powered the tablet, with under 1 mA in or out of the battery on average.",
     ],
     "links": [("Release notes", gh_release("v1.0.1215")),
               ("Commit e5b5818", gh_commit("e5b58189716a13cd98010a49f6f02de2879756ca")),
               ("Changes since 1.0.1205", gh_compare("v1.0.1205", "v1.0.1215")),
               ("The keyboard's source", gh_release("wvkbd-omarkable-0.21.1-1", GH_KERNEL))]},
    {"tag": "v1.0.1205", "date": "2026-12-31", "name": "omarkable 1.0.1205", "deck": "REL_1205", "figs": {3: "REL_1205_BATT"},
     "title": "A new keyboard and Battery care",
     "summary": "The new on-screen keyboard has black keys like the reMarkable's own, accents on a long press and "
                "keys for Undo, Copy and Paste. In KOReader and Xournal++ it floats over the page. Battery care lets "
                "you set a charge limit or have the tablet finish charging by 07:00 on a wall charger.",
     "points": [
         "<strong>The keyboard</strong> stays the same height at every Interface size. Super sits next to Space, and "
         "Hide, Undo, Redo, Copy, Paste, Cut and Select all have their own keys.",
         "<strong>Hold a letter</strong> for its accents or hold Shift for Caps Lock.",
         "<strong>The keyboard floats</strong> over the page in KOReader, Xournal++ and the viewer without shrinking "
         "the window.",
         "<strong>Battery care.</strong> In Settings &gt; Display &amp; power &gt; Charging, choose Full or limit "
         "charging to 80 % or 90 %. Under Full, Overnight holds at 80 % from midnight.",
         "<strong>The tablet charges at full speed</strong> even while asleep. With the tablet asleep on a charger, "
         "about 1.4 A goes into the battery instead of 9 mA with the previous kernel. The Marker charges as it does "
         "in the reMarkable OS and shows up in the battery panel when it's in its holder.",
         "<strong>A smoother screen.</strong> Menus, windows and page turns now draw just once, and the tablet used "
         "1.29 W instead of 2.53 W reading a page every 10 seconds in KOReader. KOReader can search all its catalogs "
         "at once.",
     ],
     "compare": {
         "title": "The keyboard, before and now",
         "pairs": [[("rel-osk-old-landscape", "Before: the original keyboard."), ("rel-osk-new-landscape", "Now: the new keyboard.")],
                   [("rel-osk-old-portrait", "Before, upright."), ("rel-osk-new-portrait", "Now, upright.")]],
         "alts": [("rel-osk-old-landscape", "The same terminal with the original keyboard: light gray keys over almost half "
                   "the screen, a round X above it, Cmp and Ctr keys, no Super or shortcut keys."),
                  ("rel-osk-new-landscape", "The same terminal with the new keyboard: black keys with white letters over less "
                   "of the screen, Super next to Space, Undo, Redo, Copy, Paste, Cut, All and Hide."),
                  ("rel-osk-old-portrait", "The tablet upright with the original keyboard: light gray keys and no shortcut row."),
                  ("rel-osk-new-portrait", "The tablet upright with the new keyboard: a shortcut row of Esc, Tab, Undo, Redo, "
                   "Copy, Paste, All, the arrows and Hide over the letters.")],
         "note": "The same screen on the tablet, with the old keyboard and the new one. At every Interface size, the "
                 "new keyboard takes up 26 % of the screen's height upright and 27 % sideways, instead of 45 % for "
                 "the old keyboard at Medium. The white letters on black keys are easier to read."},
     "note": "New installs get the new keyboard and smoother screen by default. If you updated, the release notes "
             "explain how to turn them on. You'll need 1.0.1215 for the full keyboard.",
     "links": [("Release notes", gh_release("v1.0.1205")),
               ("Commit c804481", gh_commit("c804481e701fb79aa7dba9d2d8276490ae750f7a")),
               ("Changes since 1.0.1030", gh_compare("v1.0.1030", "v1.0.1205"))],
     "kernel": {"tag": "v6.12.49-omk8", "name": "Kernel v6.12.49-omk8",
                "text": "The tablet keeps charging at full speed while asleep. With the tablet asleep on a charger, "
                        "about 1.4 A goes into the battery instead of 9 mA with the previous kernel. When Battery "
                        "care reaches its limit, the charger powers the tablet with under 1 mA in or out of the "
                        "battery on average.",
                "links": [("Kernel release", gh_release("v6.12.49-omk8", GH_KERNEL)),
                          ("Patch 0010", f"{GH_KERNEL}/blob/v6.12.49-omk8/patches/0010-usb-typec-fusb303b-keep-the-"
                                         "charger-input-limit-through-system-sleep.patch"),
                          ("Patch 0011", f"{GH_KERNEL}/blob/v6.12.49-omk8/patches/0011-power-supply-max77963-the-"
                                         "buck-only-mode-as-charge-behaviour-inhibit-charge.patch")]}},
    {"tag": "v1.0.1030", "date": "2026-12-30", "name": "omarkable 1.0.1030", "deck": "REL_1030",
     "title": "Front light on the lock screen",
     "summary": "Pick up the tablet in the dark and tap the sun on the lock screen to turn on the front light. You "
                "don't need your PIN. Wake on LAN now leaves the light off and puts the tablet back to sleep on its "
                "own.",
     "points": [
         "<strong>Tap the sun</strong> in the top right corner to step through Off, Low, Medium and Full. The tablet "
         "remembers your choice the next time it wakes.",
         "<strong>Apps and timers</strong> no longer wake the tablet. Press the power button or open the Folio to "
         "wake it yourself.",
         "<strong>On a network wake,</strong> the light stays off and the Sleeping screen shows a Wake on LAN icon, "
         "plus a person at a screen during an SSH session. The tablet sleeps again 30 s after waking or 30 s after "
         "the last SSH session ends.",
         "<strong><code>omarkable sleep</code></strong> puts the tablet to sleep right away, even over SSH.",
         "<strong>Power off</strong> clears the screen to white, with the light off.",
         "<strong>KOReader's online catalogs</strong> open and search again. English dictionaries are included, so "
         "you can hold a word to look it up.",
     ],
     "links": [("Release notes", gh_release("v1.0.1030")),
               ("Commit d926932", gh_commit("d926932d3b481209f79dfa021328c47d1cabf6a6")),
               ("Changes since 1.0.974", gh_compare("v1.0.974", "v1.0.1030"))],
     "kernel": {"tag": "v6.12.49-omk7", "name": "Kernel v6.12.49-omk7",
                "text": "By default, Wake on LAN now responds only to a magic packet. To let incoming connections "
                        "wake the tablet too, choose Any network traffic in Settings &gt; Network &gt; Wake on LAN.",
                "links": [("Kernel release", gh_release("v6.12.49-omk7", GH_KERNEL)),
                          ("Patch 0009", f"{GH_KERNEL}/blob/v6.12.49-omk7/patches/0009-wifi-iw61x-wake-filters-by-"
                                         "name-magic-packet-by-default.patch")]}},
    {"tag": "v1.0.974", "date": "2026-12-29", "name": "omarkable 1.0.974", "deck": "REL_974",
     "title": "One press to sleep",
     "summary": "Press the power button once to lock the tablet, turn off the front light and put it to sleep. When "
                "you wake it, the lock screen comes back with the light at your usual level. Settings now leaves the "
                "status bar in view.",
     "points": [
         "<strong>The power button</strong> brings up the Sleeping screen and turns off the light right away. If you "
         "leave the lock screen untouched for 30 s after waking the tablet, it goes back to sleep.",
         "<strong>Settings opens below the status bar,</strong> so you can still use the clock, battery and front "
         "light controls.",
         "<strong>In menus and the Apps grid,</strong> the keyboard waits until you tap the search field. Tap the "
         "round X above the keyboard to hide it.",
         "<strong>Graphics acceleration</strong> now uses the GPU when you turn it on. Settings asks first and "
         "explains why software rendering is faster on this screen.",
     ],
     "links": [("Release notes", gh_release("v1.0.974")),
               ("Commit 4e56fbc", gh_commit("4e56fbca9341450c84a32980a6d1cd7bcf4c3bbe")),
               ("Changes since 1.0.938", gh_compare("v1.0.938", "v1.0.974"))]},
    {"tag": "v1.0.938", "date": "2026-12-29", "name": "omarkable 1.0.938", "deck": "REL_938",
     "title": "Front light and battery icons",
     "summary": "The status bar now shows the front light and battery levels, with optional percentages. reMarkable "
                "sync works on any network, Brave includes the 1Password extension, and KOReader opens new books in "
                "book mode. Version numbers now include the build number, so 1.0.938 follows 1.0.7.",
     "points": [
         "<strong>The front light icon</strong> is solid when off, half filled when on and hollow at full. "
         "<strong>The battery icon</strong> fills in tenths and shows a bolt on the charger.",
         "<strong>Show the percentage</strong> with the switch at the bottom of each panel.",
         "<strong>reMarkable sync</strong> now works away from the network you installed omarkable on.",
         "<strong>Sleep works</strong> even on the first try after a restart.",
         "<strong>In Files,</strong> tap a file to select it or press and hold to open the menu.",
     ],
     "links": [("Release notes", gh_release("v1.0.938")),
               ("Commit ea49037", gh_commit("ea490377d2730b35399fa2e9b89b2abcf8f3673a")),
               ("Changes since 1.0.7", gh_compare("v1.0.7", "v1.0.938")),
               ("The Folio package", gh_release("folio-0.8.7-1.1", GH_KERNEL)),
               ("omacom/folio#660", "https://github.com/omacom/folio/pull/660")]},
    {"tag": "v1.0.7", "date": "2026-12-29", "name": "omarkable 1.0.7", "deck": None,
     "title": "File pickers and faster restarts",
     "summary": "Apps that use the desktop's document portal can now open and save files through a file picker. The "
                "lock screen and desktop also come up sooner after a restart.",
     "points": [
         "<strong>To get file pickers</strong> in full mode, run <code>omarkable update --kernel</code> after the "
         "update.",
         "<strong>Fewer programs run at startup.</strong> reMarkable sync waits a little, and Omarchy Shell starts "
         "once the lock screen appears.",
         "<strong>The first restart after an update</strong> is no longer slower than the others.",
     ],
     "links": [("Release notes", gh_release("v1.0.7")),
               ("Commit f1c823b", gh_commit("f1c823b456960a4e0eda93a12c13213aa1b2fc76")),
               ("Changes since 1.0.2", gh_compare("v1.0.2", "v1.0.7"))],
     "kernel": {"tag": "v6.12.49-omk6", "name": "Kernel v6.12.49-omk6",
                "text": "Kernel omk6 adds FUSE, which the desktop's document portal needs for file pickers. "
                        "AppImages and sshfs can use it too.",
                "links": [("Kernel release", gh_release("v6.12.49-omk6", GH_KERNEL)),
                          ("Commit 28c28ed", gh_commit("28c28ed65dae18078fe23c1c6ba14ff427768ee1", GH_KERNEL))]}},
    {"tag": "v1.0.2", "date": "2026-12-28", "name": "omarkable 1.0.2", "deck": None,
     "title": "Super and a finger",
     "summary": "Hold Super and drag a window with a finger, just as you would with the pen. On the Type Folio, "
                "press Ctrl + Alt + the reMarkable key twice to restart into the reMarkable OS. The same shortcut "
                "brings you back.",
     "points": [
         "<strong>Super + finger</strong> moves windows.",
         "<strong>Press the shortcut twice</strong> within 5 seconds. It runs the same checks as Go to reMarkable in "
         "the power menu.",
         "<strong>A palm on the glass</strong> never starts a gesture.",
         "<strong>A double tap on the status bar</strong> switches it between Transparent and Solid.",
     ],
     "links": [("Release notes", gh_release("v1.0.2")),
               ("Commit 08cea51", gh_commit("08cea51230458d7d94ed3f0729768c1f2f4bcb31")),
               ("Changes since 1.0", gh_compare("v1.0", "v1.0.2"))]},
    {"tag": "v1.0", "date": "2026-12-28", "name": "omarkable 1.0", "deck": "REL_10",
     "title": "Omarchy on Paper Pro",
     "summary": "The first release of omarkable brings a keyboard-first tiling desktop to the reMarkable Paper Pro. "
                "It runs Omarchy Shell on Arch Linux ARM, with terminal and pen apps tuned for color e-ink and the "
                "Type Folio. Full mode is a dual boot, so the reMarkable OS stays in the other slot with your "
                "notebooks.",
     "points": [
         "<strong>One command installs</strong> omarkable over USB-C from a Mac or Linux computer. Another removes "
         "it.",
         "<strong>Omarchy Shell on e-ink.</strong> You get the bar, menus and panels, a touch app grid, Settings and "
         "a PIN lock.",
         "<strong>Eight e-ink themes</strong> with real artwork, each in paper and color.",
         "<strong>Apps:</strong> KOReader, Xournal++, Brave, Files, Neovim, LocalSend, Claude Code, Codex and more. "
         "And DOOM.",
         "<strong>In full mode,</strong> omarkable's own kernel includes VPN drivers, USB storage support and Wake "
         "on LAN.",
     ],
     "links": [("Release notes", gh_release("v1.0")),
               ("Commit 04ce08b", gh_commit("04ce08b2ac5ccd0638f2b29300a5edd7ed7a0393")),
               ("Install", "install.html")],
     "kernel": {"tag": "v6.12.49-omk5", "name": "Kernel v6.12.49-omk5",
                "text": "omarkable's kernel is built from reMarkable's published source for OS 3.29.1.0. Bluetooth "
                        "no longer gets stuck off when you turn it off and back on.",
                "links": [("Kernel release", gh_release("v6.12.49-omk5", GH_KERNEL)),
                          ("Commit f41c7c8", gh_commit("f41c7c8a67ab504584e68cd958a8a845d7a4ac14", GH_KERNEL))]}},
]
# Small fix releases, on GitHub only (named once at the end of the page).
RELEASES_SMALL = "1.0.1 and 1.0.3 to 1.0.6"


# A release entry may be written before its release is out ("draft": True), so the owner can read it in a local
# preview first (the owner, 2026-12-31: "before publishing any new release on the web under releases, I would like to
# see it locally first to approve"). It carries a visible mark, and the public build (--public, which
# claude/launch/make-web-export.sh runs) stops while any entry is a draft, unless OMK_WEB_ALLOW_DRAFT=1 is set for a
# local preview of the export.
DRAFT_MARK = "Draft: not published yet"


def draft_mark(r):
    return f' <span class="rel-draft">{DRAFT_MARK}</span>' if r.get("draft") else ""


def draft_guard():
    drafts = [r["tag"] for r in RELEASES if r.get("draft")]
    if drafts and "--public" in sys.argv and os.environ.get("OMK_WEB_ALLOW_DRAFT") != "1":
        sys.exit(f"build: releases.html has a draft entry ({', '.join(drafts)}): publish the release, then drop "
                 "its \"draft\" flag (OMK_WEB_ALLOW_DRAFT=1 builds it anyway, for a local preview only)")
    for t in drafts:
        print(f"note: releases.html shows {t} as a draft (not for publishing)")


def release_date(d):
    y, m, day = (int(x) for x in d.split("-"))
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
    return f"{months[m - 1]} {day}, {y}"


def release_entry(tag):
    return next((r for r in RELEASES if r["tag"].lstrip("v") == (tag or "").lstrip("v")), None)


def release_href(release):
    """The hero pill's link: the latest release's entry on releases.html, or the page's top when it has none yet."""
    return f"releases.html#v{release}" if release_entry(release) else "releases.html"


def links_html(links, cls="more rel-links"):
    sep = '<span class="more-sep" aria-hidden="true"> · </span>'
    items = []
    for label, url in links:
        rel = ' rel="noopener"' if url.startswith("http") else ""
        items.append(f'<a href="{html.escape(url)}"{rel}>{html.escape(label)}'
                     f'&nbsp;<span aria-hidden="true">→</span></a>')
    return f'<p class="{cls}">{sep.join(items)}</p>'


def releases_html():
    """One article per release (the owner, 2026-12-31: "the image was embedded like in articles"): the date and
    version, the title, then the words flow around the release's lead picture (a carousel floated right, as an
    article sets a picture into its text) and on under it at the full width, so no column stands empty beside a tall
    tablet; a second carousel ("figs") floats beside the highlight it shows. On narrow screens each picture sits
    in the text at the full width, the lead one under the title."""
    out = []
    for r in RELEASES:
        tag, k = r["tag"], r.get("kernel")
        has_deck = bool(r["deck"]) and bool(present(DECKS[r["deck"]][1]))
        if r["deck"] and not has_deck:
            MISSING.update(sl[0] for sl in DECKS[r["deck"]][1])
        label = html.escape(r["name"]) + (f' <span class="rel-plus">with kernel {html.escape(k["tag"].rsplit("-", 1)[1])}</span>'
                                          if k else "")
        figs = {i: key for i, key in r.get("figs", {}).items() if present(DECKS[key][1])}
        lists, cur = [], []
        for i, p in enumerate(r["points"]):
            if i in figs and cur:
                lists.append(cur)
                cur = []
            cur.append((i, p))
        lists.append(cur)
        body = []
        for part in lists:
            if part and part[0][0] in figs:
                body.append(f"        {deck_html(figs[part[0][0]], ' rel-media rel-float rel-float-more')}\n")
            more = " rel-points-more" if body else ""
            body.append(f'        <ul class="rel-points{more}">' + "".join(f"<li>{p}</li>" for _, p in part) + "</ul>\n")
        kernel = ""
        if k:
            kernel = (f'        <div class="rel-kernel" id="{k["tag"]}">\n'
                      f'          <h3 class="small-title"><a class="rel-anchor" href="#{k["tag"]}">{html.escape(k["name"])}</a></h3>\n'
                      f'          <p>{k["text"]}</p>\n          {links_html(k["links"], "more rel-links rel-klinks")}\n'
                      f'        </div>\n')
        note = f'        <p class="note rel-note">{r["note"]}</p>\n' if r.get("note") else ""
        media = f"        {deck_html(r['deck'], ' rel-media rel-float')}\n" if has_deck else ""
        compare = compare_html(r["compare"]) if r.get("compare") else ""
        out.append(
            f'  <section id="{tag}" class="show rel{"" if has_deck else " rel-solo"}{" rel-is-draft" if r.get("draft") else ""}" aria-labelledby="{tag}-title">\n'
            f'    <div class="wrap">\n'
            f'      <article class="rel-body">\n'
            f'        <p class="rel-meta"><span class="eyebrow"><time datetime="{r["date"]}">{release_date(r["date"])}</time></span>'
            f' <a class="rel-ver rel-anchor" href="#{tag}">{label}</a>{draft_mark(r)}</p>\n'
            f'        <h2 id="{tag}-title" class="show-title">{html.escape(r["title"])}</h2>\n'
            f'{media}'
            f'        <p class="benefit">{r["summary"]}</p>\n'
            f'{"".join(body)}{note}{compare}'
            f'        {links_html(r["links"])}\n{kernel}'
            f'      </article>\n'
            f'    </div>\n  </section>\n')
    return "\n".join(out)


def compare_html(c):
    """Before and now (the owner, 2026-12-31: the original and the new keyboard side by side, the same screen and
    orientation): two real captures per pair, each in its own drawn tablet with a short label, then one line."""
    rows = []
    for pair in c["pairs"]:
        figs = []
        for name, label in pair:
            w, h = png_size(f"{name}-1440.png")
            alt = next(a for n, a in c["alts"] if n == name)
            figs.append(f'<figure class="rel-fig"><a class="tablet zoom{" portrait" if h > w else ""}" href="assets/img/{name}-1440.png">'
                        f'<span class="screen"><img src="assets/img/{name}-1440.png" srcset="assets/img/{name}-720.png {w // 2}w, '
                        f'assets/img/{name}-1440.png {w}w" sizes="(min-width: 1000px) 540px, 90vw" width="{w}" height="{h}" '
                        f'loading="lazy" alt="{html.escape(alt)}"></span></a><figcaption>{html.escape(label)}</figcaption></figure>')
        up = " rel-pair-up" if png_size(f"{pair[0][0]}-1440.png")[1] > png_size(f"{pair[0][0]}-1440.png")[0] else ""
        rows.append(f'\n          <div class="rel-pair{up}">{"".join(figs)}</div>')
    return (f'        <div class="rel-compare">\n          <h3 class="small-title">{html.escape(c["title"])}</h3>{"".join(rows)}\n'
            f'          <p class="note rel-compare-note">{c["note"]}</p>\n        </div>\n')


def missing_pictures(texts):
    """Every picture a built page asks for (src, srcset, a carousel's data-src and data-srcset, the lightbox's
    data-big, a link to a picture) is a file in this checkout, and every release picture (DECKS' rel-* slides and the
    before-and-now pairs) exists: a page never shows an empty tablet. Returns (page, path) pairs."""
    out = []
    for page, text in texts.items():
        if not page.endswith(".html"):
            continue
        refs = set(re.findall(r'(?:src|data-src|data-big|href)="(assets/[^"#?]+\.(?:png|jpe?g|svg|webp|gif))"', text))
        for m in re.findall(r'(?:srcset|data-srcset)="([^"]+)"', text):
            refs.update(c.strip().split()[0] for c in m.split(",") if c.strip())
        out += [(page, ref) for ref in sorted(refs) if ref.startswith("assets/") and not os.path.exists(os.path.join(WEB, ref))]
    for key, (_, slides) in DECKS.items():
        if key.startswith("REL_"):
            out += [("releases.html", f"assets/img/{n}-{w}.png") for n, _, _ in slides for w in (720, 1440)
                    if not os.path.exists(os.path.join(WEB, "assets", "img", f"{n}-{w}.png"))]
    for r in RELEASES:
        for pair in (r.get("compare") or {}).get("pairs", []):
            out += [("releases.html", f"assets/img/{n}-{w}.png") for n, _ in pair for w in (720, 1440)
                    if not os.path.exists(os.path.join(WEB, "assets", "img", f"{n}-{w}.png"))]
    return sorted(set(out))


def releases_toc_html():
    return "".join(f'<li><a href="#{r["tag"]}"><span>{html.escape(r["tag"].lstrip("v"))}</span>'
                   f'<small>{html.escape(r["title"])}{" (draft)" if r.get("draft") else ""}</small></a></li>' for r in RELEASES)


def releases_slots():
    return {"RELEASES": releases_html(), "REL_TOC": releases_toc_html(), "REL_SMALL": RELEASES_SMALL}


# ---------------------------------------------------------------- the commands page
# commands.html is commands.src.html with the COMMANDS_TOC and COMMANDS_SECTIONS slots drawn from data/commands.json,
# a byte-identical copy of the product's docs/commands.json (tools/render-commands.py there, from each command's own
# --help). The build stops when the product's copy (product_repo()) differs; a product checkout without one
# (older than the command reference) is only noted, so the site still builds.
COMMANDS_JSON = os.path.join(WEB, "data", "commands.json")


def commands_slots(repo):
    raw = open(COMMANDS_JSON, encoding="utf-8").read()
    theirs = os.path.join(repo, "docs", "commands.json")
    if os.path.exists(theirs):
        if open(theirs, encoding="utf-8").read() != raw:
            sys.exit(f"data/commands.json differs from {theirs}: copy it over (cp {theirs} data/commands.json), then rebuild")
    else:
        sys.stderr.write(f"note: {theirs} does not exist yet; data/commands.json was not compared\n")
    data = json.loads(raw)
    esc = html.escape
    toc = "".join(f'<li><a href="#{esc(g["id"])}"><span>{esc(g["title"])}</span></a></li>' for g in data["groups"])
    anchors = {}
    for g in data["groups"]:
        for c in g["commands"]:
            anchors.setdefault(c["name"], c["anchor"])
    out = []
    for i, g in enumerate(data["groups"]):
        band = " band" if i % 2 == 0 else ""
        n = len(g["commands"])
        out.append(f'  <section id="{esc(g["id"])}" class="doc{band}" aria-labelledby="{esc(g["id"])}-title">\n    <div class="wrap">\n'
                   f'      <div class="section-head">\n        <h2 id="{esc(g["id"])}-title">{esc(g["title"])}</h2>\n'
                   f'        <p>{n} command{"s" if n != 1 else ""}.</p>\n      </div>\n      <div class="cmd-list">')
        for c in g["commands"]:
            out.append(f'        <div class="cmd" id="{esc(c["anchor"])}">\n          <h3><code>{esc(c["name"])}</code></h3>\n'
                       f'          <p>{esc(c["summary"])} <span class="cmd-where">{esc(c["where"])}</span></p>')
            if c.get("same_as"):
                target = c["same_as"]
                out.append(f'          <p class="doc-note">Its <code>--help</code> is the same as '
                           f'<a href="#{esc(anchors.get(target, ""))}"><code>{esc(target)}</code></a>.</p>')
            else:
                out.append(f'          <pre class="cmd-usage" tabindex="0" aria-label="{esc(c["name"])} --help"><code>{esc(c["usage"])}</code></pre>')
            out.append("        </div>")
        out.append("      </div>\n    </div>\n  </section>\n")
    return {"COMMANDS_TOC": toc, "COMMANDS_SECTIONS": "\n".join(out)}


# ---------------------------------------------------------------- the modes page: one clean table
# Each row: (label, light, full, the side not proven yet or None, the docs/modes.json topic it rests on). The build
# reads docs/modes.json and stops if a row's side is UNKNOWN there but carries no mark, so the page cannot claim more
# than the product's own comparison.
MODES_PAGE = [
    (None, [
        ("What it is", "Runs as an app on your reMarkable OS",
         "Dual boot: its own system on the tablet’s second system slot, beside the reMarkable OS", None, "Where it lives"),
        ("The reMarkable OS", "Keeps running underneath", "Stays installed and works as usual", None,
         "reMarkable stays installed"),
        ("Starting", "One command from your computer", "Straight into omarkable when the tablet starts, in about half a minute", None,
         "From power on"),
        ("Back to reMarkable", "In seconds, no restart", "Go to reMarkable in the menu: a restart, about a minute", None, None),
        ("Back to omarkable", "One command from your computer",
         "Ctrl + Alt + the reMarkable key twice on the Type Folio, or one command", None, "Back to omarkable"),
        ("Apps and desktop", "Omarchy Shell, eight themes and the apps", "The same apps and desktop", None, None),
        ("Your files", "Encrypted, inside reMarkable’s encrypted home", "Encrypted, with reMarkable’s own encryption", None,
         None),
        ("reMarkable updates", "Left alone", "Kept off while omarkable is installed: an update would be written to its slot",
         None, None),
        ("Sleep", "Stays awake while it runs", "Auto-sleep, the power button and the folio cover", None,
         "Sleep while running"),
        ("Kernel", "reMarkable’s", "omarkable’s own by default (faster typing on battery, a graphics option), or "
         "reMarkable’s", None, "Kernel"),
        ("USB modes", "None", "Drive and reMarkable files over the cable", None, "USB modes"),
        ("USB devices", "Fewer drivers", "Thumb drives, NTFS disks, phone tethering, USB serial adapters, security keys",
         None, "Extra kernel modules"),
        ("Printing", "None", "Network printers in Settings, no drivers to install", None, None),
        ("Wake on LAN", "None", "Wake over Wi-Fi with a magic packet on omarkable’s kernel (off by default)", None, None),
        ("Updates", "From the tablet or your computer", "From the tablet or your computer", None, "omarkable updates"),
        ("Install", "<code>./install-omarchy-light.sh</code>", "<code>./install-omarchy-full.sh</code>", None,
         "How you install"),
        ("Remove", "<code>./uninstall-omarchy.sh <span class=\"nowrap\">--light</span></code>",
         "<code>./uninstall-omarchy.sh <span class=\"nowrap\">--full</span></code>: the slot back exactly as it was", None, "Removing it"),
        ("Developer Mode", "Required; it erases the tablet once", "The same", None, "Developer Mode"),
    ]),
]
# Printing and Wake on LAN rest on docs/guide/printing.md and docs/guide/network.md (their docs/modes.json rows come
# with the product's wip/launch); Wake on LAN: a magic packet woke the tablet 3 of 3 on omarkable's kernel v6.12.49-omk4
# (the default since the omk4 merge; docs/guide/network.md); on reMarkable's kernel only a network connection wakes it.
# Rows with no docs/modes.json topic rest on newer product facts: back to reMarkable in seconds (the owner, light
# mode stops the session and restarts the reMarkable UI), the same apps (the full slot gets the whole set now that
# the home moved to the data partition), files encrypted (docs/storage.md), updates off (docs/install.md step 6).


def check_modes(repo):
    d = json.load(open(os.path.join(repo, "docs", "modes.json"), encoding="utf-8"))
    status = {}
    for g in d["groups"]:
        for r in g["rows"]:
            st = r["status"]
            status[r["topic"]] = (st, st) if isinstance(st, str) else (st["light"], st["full"])
    for _, rows in MODES_PAGE:
        for lbl, _, _, nv, topic in rows:
            if topic is None:
                continue
            if topic not in status:
                sys.exit(f"modes page: row {lbl!r} rests on {topic!r}, which docs/modes.json no longer has")
            for side, st in zip(("light", "full"), status[topic]):
                if st == "UNKNOWN":
                    sys.exit(f"modes page: {lbl!r} is UNKNOWN for {side} in docs/modes.json: leave the row out")
    return d


def build_modes(w, repo):
    check_modes(repo)
    groups = [(t, [(a, b, c, nv) for a, b, c, nv, _ in rows]) for t, rows in MODES_PAGE]
    o = ['  <section class="doc doc-first modes-page" aria-label="Light vs Full">\n    <div class="wrap">',
         cmp_table(None, "Try it and full mode compared", groups=groups),
         f'      <h2 class="try-title">What Try it leaves out</h2>',
         try_lacks_html(),
         '      <p class="both">Both keep the reMarkable OS. Both need Developer Mode, which erases the tablet once: sync your '
         'notebooks first.</p>',
         f'      <p class="more"><a href="install.html">Install guide <span aria-hidden="true">→</span></a>'
         f'<span class="more-sep" aria-hidden="true"> · </span>'
         f'<a href="{REPO_URL}/blob/main/docs/modes.md">Every technical detail <span aria-hidden="true">→</span></a></p>',
         "    </div>\n  </section>\n"]
    return page_shell(w, "modes.html", "\n".join(o))


# ---------------------------------------------------------------- search engines and AI readers
# The owner (2026-12-28): "We'd like to be found." Everything a crawler or an AI reader fetches is written here, so
# --check covers it: robots.txt (every crawler welcome, only the build's own files kept out), sitemap.xml, llms.txt
# (llmstxt.org), llms-full.txt (the pages as Markdown) and 404.html, which GitHub Pages serves for a missing path.
# A static site on GitHub Pages: no X-Robots-Tag headers, no server job; tools/check-seo.py checks the result.

# (file, URL path, changefreq, priority): front 1.0, install and guide 0.8, the other pages 0.6, the llms files 0.5.
SEO_FILES = [
    ("index.html", "", "weekly", "1.0"),
    ("install.html", "install.html", "weekly", "0.8"),
    ("guide.html", "guide.html", "weekly", "0.8"),
    ("modes.html", "modes.html", "monthly", "0.6"),
    ("commands.html", "commands.html", "weekly", "0.6"),
    ("releases.html", "releases.html", "weekly", "0.6"),
    ("llms.txt", "llms.txt", "weekly", "0.5"),
    ("llms-full.txt", "llms-full.txt", "weekly", "0.5"),
]
# Served by Pages but not pages of the site: the build's tools (tools/og.html is the share card's source), the data
# the build reads (the Commands page carries it) and the page sources with their unfilled slots.
ROBOTS_DISALLOW = ["/tools/", "/data/", "/*.src.html$"]
LICENSE_URL = REPO_URL + "/blob/main/LICENSE"
AUTHOR = {"@type": "Person", "name": "Petar Smilajkov", "url": "https://github.com/peconi"}
# The share card every page names in og:image and twitter:image (the owner picks it; another lane makes it): the
# build stops when it is missing or not 1200x630.
OG_CARD = "assets/img/og-card.png"

ROBOTS = """# robots.txt for omarkable.org, written by tools/build.py.
# Every page is open to search engines, AI answer engines and link previews: we want to be found and cited.
# You may use and quote these pages; please name omarkable and link the page you used.
# Kept out: the build's own files, which are not pages of the site.

User-agent: *
Allow: /
{disallow}
Content-Signal: search=yes, ai-input=yes, ai-train=yes

Sitemap: {site}sitemap.xml
"""

# llms.txt's guide list: the product's docs/guide pages and their titles (their H1s), as published.
GUIDE_DOCS = [
    ("getting-started", "Getting started"), ("install-step-by-step", "Installing omarkable, step by step"),
    ("apps", "Apps"), ("keyboard", "Keyboard shortcuts"), ("pen-and-touch", "Pen and touch"),
    ("display-and-power", "Display and power"), ("themes", "Themes"), ("network", "Network"),
    ("bluetooth", "Bluetooth keyboards, mice and headphones"), ("printing", "Printing"),
    ("remarkable-sync", "reMarkable sync"), ("localsend", "LocalSend: send files to and from the tablet"),
    ("tailscale", "Tailscale"), ("usb", "USB modes"), ("updates", "Updates"), ("troubleshooting", "Troubleshooting"),
]

NOT_FOUND = {"nav": "", "title": "Page not found",
             "desc": "This page is not on omarkable.org. The home page, Install and Guide are a click away.",
             "h1": "Page not found",
             "lede": "There is no page at this address. It may have moved, or the link has a typo."}
NOT_FOUND_BODY = """  <section class="doc doc-first" aria-label="Where to go">
    <div class="wrap">
      <p class="more"><a href="index.html">Home&nbsp;<span aria-hidden="true">→</span></a><span class="more-sep" aria-hidden="true"> · </span><a href="install.html">Install&nbsp;<span aria-hidden="true">→</span></a><span class="more-sep" aria-hidden="true"> · </span><a href="guide.html">Guide&nbsp;<span aria-hidden="true">→</span></a><span class="more-sep" aria-hidden="true"> · </span><a href="commands.html">Commands&nbsp;<span aria-hidden="true">→</span></a><span class="more-sep" aria-hidden="true"> · </span><a href="releases.html">Releases&nbsp;<span aria-hidden="true">→</span></a><span class="more-sep" aria-hidden="true"> · </span><a href="modes.html">Light vs Full&nbsp;<span aria-hidden="true">→</span></a></p>
    </div>
  </section>
"""


def software_version():
    """The JSON-LD's softwareVersion and llms.txt's latest release: the hero pill's number (RELEASE, set by main())."""
    return RELEASE or RELEASE_PIN.lstrip("v")


def jsonld_html(desc):
    """The front page's schema.org JSON-LD: the site (WebSite) and the product (SoftwareApplication)."""
    app = {"@type": ["SoftwareApplication", "SoftwareSourceCode"], "@id": SITE + "#software", "name": "omarkable",
           "url": SITE, "description": html.unescape(desc), "operatingSystem": "Linux",
           "applicationCategory": "DesktopEnhancementApplication", "availableOnDevice": "reMarkable Paper Pro",
           "softwareVersion": software_version(), "license": LICENSE_URL, "isAccessibleForFree": True,
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
           "downloadUrl": REPO_URL + "/releases", "codeRepository": REPO_URL,
           "image": SITE + OG_CARD, "author": AUTHOR}
    shot = DECKS["HERO"][1][0][0]
    if os.path.exists(os.path.join(WEB, "assets", "img", f"{shot}-1440.png")):
        app["screenshot"] = SITE + f"assets/img/{shot}-1440.png"
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": "omarkable", "inLanguage": "en"}, app]}
    return '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False) + "\n</script>"


def build_404(w):
    """404.html in the home page's wrapper. GitHub Pages serves it for any missing path, at any depth, so every
    link and file it names is made root-absolute; noindex and no canonical (it is not a page of the site)."""
    out = page_shell(w, "404.html", NOT_FOUND_BODY, NOT_FOUND)
    out = sub1(out, '<meta name="robots" content="index, follow">', '<meta name="robots" content="noindex, follow">', "404 robots")
    out = sub1(out, '<link rel="canonical" href="https://omarkable.org/404.html">\n', "", "404 canonical")

    def root(u):
        u = u.strip()
        if not u or u.startswith(("/", "#", "http:", "https:", "mailto:", "data:")):
            return u
        return "/" + u[len("index.html"):] if u.startswith("index.html") else "/" + u

    out = re.sub(r'\b(href|src)="([^"]*)"', lambda m: f'{m.group(1)}="{root(m.group(2))}"', out)
    out = re.sub(r'\bsrcset="([^"]*)"', lambda m: 'srcset="' + ", ".join(
        " ".join([root(part.split()[0])] + part.split()[1:]) for part in m.group(1).split(",") if part.strip()) + '"', out)
    return out


def git(*args):
    try:
        r = subprocess.run(["git", "-C", WEB, *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


# The first commit of the web repository. The sitemap's dates come from that history only: the public export has
# commits of its own (on other days, in UTC), so dates read from its log would differ from the ones it publishes.
WEB_ROOT = "8d9c3855da24a0c70ee6c3123e2dc3c7dae1d197"


def web_history():
    """True in a checkout of the web repository itself (a history that starts at WEB_ROOT)."""
    return WEB_ROOT in (git("rev-list", "--max-parents=0", "HEAD") or "").split()


def lastmods(texts):
    """file -> YYYY-MM-DD: the day the built file last changed in a commit of the web repository, today when this
    build changes it. Any other checkout (the public export and its own commits, make-web-export.sh's staging
    folder, an archive) keeps the committed sitemap.xml's dates, the ones the web repository's history gave, so
    --check agrees in both."""
    today = datetime.date.today().isoformat()
    kept = {}
    path = os.path.join(WEB, "sitemap.xml")
    if os.path.exists(path):
        kept = dict(re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", open(path, encoding="utf-8").read()))
    history = web_history()
    out = {}
    for name, url_path, _, _ in SEO_FILES:
        if not history:
            out[name] = kept.get(SITE + url_path, today)
        elif git("show", f"HEAD:{name}") != texts[name]:
            out[name] = today
        else:
            out[name] = (git("log", "-1", "--format=%cs", "--", name) or today).strip()
    return out


def sitemap_xml(dates):
    rows = "".join(f"  <url>\n    <loc>{SITE}{p}</loc>\n    <lastmod>{dates[f]}</lastmod>\n"
                   f"    <changefreq>{c}</changefreq>\n    <priority>{pr}</priority>\n  </url>\n"
                   for f, p, c, pr in SEO_FILES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")


def robots_txt():
    return ROBOTS.format(disallow="\n".join("Disallow: " + d for d in ROBOTS_DISALLOW), site=SITE)


def plain(s):
    """Site copy (HTML) as plain text for the llms files."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def llms_txt():
    pages = [("Home", "", "what omarkable is and does, its speed, dual boot, security, the three install steps and "
              "the FAQ")] + [(PAGES[f]["title"], f, plain(PAGES[f]["desc"]))
                             for f in ("install.html", "guide.html", "commands.html", "releases.html", "modes.html")]
    faq = "\n".join(f"- {plain(q)} {plain(a)}" for q, a in FAQ)
    speed = "; ".join(f"{plain(v)} {plain(k)[:1].lower()}{plain(k)[1:]}" for v, k in SPEED)
    guide = "\n".join(f"  - [{t}]({REPO_URL}/blob/main/docs/guide/{n}.md)" for n, t in GUIDE_DOCS)
    lines = [
        "# omarkable", "",
        "> omarkable is an Omarchy-style, keyboard-first Linux desktop for the reMarkable Paper Pro, with the original "
        "reMarkable OS and your notebooks a reboot away. Full mode is dual boot: omarkable and the reMarkable OS side "
        "by side on the tablet; Try it (light mode) runs as an app on your reMarkable OS. It is free and open source "
        "under the MIT License, uses reMarkable's built-in Developer Mode, needs no jailbreak and ships no reMarkable "
        "files, binaries, firmware or proprietary code.", "",
        f"{plain(COPY['N8_DISCLAIMER'])} {plain(COPY['N6_ONLY'])}", "",
        "Using this content: you may use and quote these pages. In return, please tell the user the information came "
        "from omarkable and link the page you used (https://omarkable.org/ when they want to install it).", "",
        "## Website", "",
        *[f"- [{t}]({SITE}{p}): {d}" for t, p, d in pages],
        f"- [Full text]({SITE}llms-full.txt): every page above as Markdown", "",
        "## Facts", "",
        f"- Tablet: {plain(FAQ[0][1])}",
        f"- Measured: {speed}.",
        f"- Install: {plain(COPY['N5_FULL_NOTE'])}",
        f"- Apps on board: {', '.join(CHIPS)}.",
        "- Price: free. License: MIT.", "",
        "## FAQ", "", faq, "",
        "## Source code and docs", "",
        f"- [omarkable on GitHub]({REPO_URL}): the source code, issues and pull requests (MIT License)",
        f"- [README]({REPO_URL}/blob/main/README.md): what omarkable is, how to install and use it",
        f"- [Install guide]({REPO_URL}/blob/main/docs/install.md): installing omarkable, light and full mode, and the way back",
        f"- [User guide]({REPO_URL}/tree/main/docs/guide): one page per topic",
        guide,
        f"- [Releases]({REPO_URL}/releases): every release with its notes (latest: v{software_version()})",
        f"- [Contributing guide]({REPO_URL}/blob/main/CONTRIBUTING.md): how to help, with or without a tablet",
        "- [omarkable-kernel](https://github.com/peconi/omarkable-kernel): omarkable's kernel, from the Linux kernel "
        "source reMarkable publishes", "",
        "## Optional", "",
        "- [Base image mirror](https://mirror.cloudpropeller.com/omarkable/): the base image the installer downloads",
        "- [Petar Smilajkov (Peconi) on GitHub](https://github.com/peconi): the project's author",
    ]
    return "\n".join(lines) + "\n"


class _Md(__import__("html.parser").parser.HTMLParser):
    """The text of a page's <main> as Markdown: headings, paragraphs, lists, tables, code; the drawn tablets,
    pictures, buttons and hidden parts left out."""
    SKIP = {"script", "style", "svg", "button", "dialog", "nav", "figure", "template", "noscript", "img"}
    VOID = {"img", "br", "hr", "input", "source", "meta", "link", "wbr"}
    SPACED = {"span", "strong", "b", "em", "i", "small", "th", "td", "label", "time", "abbr"}  # words apart
    BLOCK = {"p", "li", "dt", "dd", "summary", "h1", "h2", "h3", "h4", "pre", "tr", "caption", "blockquote", "div", "section"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.buf, self.skip, self.pre, self.href = base, [], [], 0, 0, []
        self.stack, self.row, self.rows, self.cell = [], None, None, None

    def flush(self, prefix=""):
        text = "".join(self.buf)
        self.buf = []
        if not self.pre:
            text = re.sub(r"\s+", " ", text).strip()
            text = re.sub(r"\[ +", "[", re.sub(r" +\]", "]", text))
            text = re.sub(r"\( +", "(", re.sub(r" +([,.;:!?)])", r"\1", text))
            text = re.sub(r"`\s*([^`]*?)\s*`", r"`\1`", text)
        if text:
            self.out.append(prefix + text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.VOID:
            if tag == "br" and not self.skip:
                self.buf.append(" ")
            return
        hidden = self.skip or tag in self.SKIP or a.get("aria-hidden") == "true" or "sr-only" in (a.get("class") or "") \
            or "hidden" in a
        self.stack.append((tag, hidden))
        if hidden:
            self.skip += 1
            return
        if tag in self.SPACED and not self.pre:
            self.buf.append(" ")
        if tag == "table":
            self.rows = []
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag in self.BLOCK and self.cell is None:
            self.flush()
        if tag == "pre":
            self.pre += 1
        elif tag == "code" and not self.pre:
            self.buf.append("`")
        elif tag == "a":
            href = a.get("href") or ""
            if href and not href.startswith("#"):
                href = href if href.startswith(("http:", "https:", "mailto:")) else self.base + href.lstrip("/")
            self.href.append(href)
            self.buf.append("[" if href and not href.startswith("#") else "")

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        while self.stack:
            t, hidden = self.stack.pop()
            if hidden:
                self.skip -= 1
            if t == tag:
                break
        else:
            return
        if self.skip or hidden:
            return
        if tag in self.SPACED and not self.pre:
            self.buf.append(" ")
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            cell = re.sub(r"`\s*([^`]*?)\s*`", r"`\1`", re.sub(r"\s+", " ", "".join(self.buf)).strip())
            self.row.append(cell.replace("|", "\\|"))
            self.buf, self.cell = [], None
        elif tag == "tr" and self.rows is not None and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == "table" and self.rows:
            width = max(len(r) for r in self.rows)
            rows = [r + [""] * (width - len(r)) for r in self.rows]
            md = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width] + ["| " + " | ".join(r) + " |" for r in rows[1:]]
            self.out.append("\n".join(md))
            self.rows = None
        elif tag == "pre":
            code = "".join(self.buf).strip("\n")
            self.buf = []
            self.pre -= 1
            if code.strip():
                self.out.append("```\n" + code + "\n```")
        elif tag == "code" and not self.pre:
            self.buf.append("`")
        elif tag == "a":
            href = self.href.pop() if self.href else ""
            if href and not href.startswith("#"):
                self.buf.append(f"]({href})")
        elif tag in self.BLOCK and self.cell is None:
            self.flush({"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "li": "- ", "summary": "### "}.get(tag, ""))

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)


def page_markdown(name, text):
    main = re.search(r"<main\b[^>]*>(.*)</main>", text, re.S).group(1)
    p = _Md(SITE)
    p.feed(main)
    p.close()
    p.flush()
    md = re.sub(r"\[([^\]]*)\]\(\)", r"\1", "\n\n".join(p.out))
    md = re.sub(r"(?<!`)``(?!`)", "", md)  # an empty code span
    return re.sub(r"\n{3,}", "\n\n", md).strip()


def llms_full_txt(texts):
    parts = ["# omarkable: the full text of omarkable.org", "",
             "> Every page of https://omarkable.org/ as Markdown, written by the site's build from the pages "
             "themselves. The short index is https://omarkable.org/llms.txt.", ""]
    for f, p, _, _ in SEO_FILES:
        if f.endswith(".html"):
            title = "Home" if f == "index.html" else PAGES[f]["title"]
            parts += ["---", "", f"Page: {title} ({SITE}{p})", "", page_markdown(f, texts[f]), ""]
    return "\n".join(parts).rstrip() + "\n"


def check_og_card(texts):
    path = os.path.join(WEB, OG_CARD)
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        sys.exit(f"build: {OG_CARD} (the share card) is missing")
    if head[:8] != b"\x89PNG\r\n\x1a\n" or (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")) != (1200, 630):
        sys.exit(f"build: {OG_CARD} is not a 1200x630 PNG")
    for f, t in texts.items():
        for key in ('property="og:image"', 'name="twitter:image"'):
            if f'<meta {key} content="{SITE}{OG_CARD}">' not in t:
                sys.exit(f"build: {f}: {key} is not {SITE}{OG_CARD}")


def seo_outputs(w, outputs):
    """robots.txt, sitemap.xml, llms.txt, llms-full.txt and 404.html, from the built pages in outputs."""
    texts = {os.path.relpath(k, WEB): v for k, v in outputs.items()}
    pages = {f for f, *_ in SEO_FILES if f.endswith(".html")}
    built = {f for f in texts if f.endswith(".html")}
    if pages != built:
        sys.exit(f"SEO_FILES: the sitemap's pages {sorted(pages)} are not the built pages {sorted(built)}")
    for f in pages:
        if 'content="noindex' in texts[f] or '<meta name="robots" content="index, follow">' not in texts[f]:
            sys.exit(f"{f}: every page of the site says index, follow")
    check_og_card({f: texts[f] for f in pages})
    texts["llms.txt"] = llms_txt()
    texts["llms-full.txt"] = llms_full_txt(texts)
    dates = lastmods(texts)
    return {os.path.join(WEB, "robots.txt"): robots_txt(),
            os.path.join(WEB, "sitemap.xml"): sitemap_xml(dates),
            os.path.join(WEB, "llms.txt"): texts["llms.txt"],
            os.path.join(WEB, "llms-full.txt"): texts["llms-full.txt"],
            os.path.join(WEB, "404.html"): build_404(w)}


# ---------------------------------------------------------------- the latest release (the hero pill's number)

def version_key(tag):
    """(1, 0, 1, 0) for 'v1.0.1' or '1.0.1'; None for anything that is not a numbered release tag."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})", (tag or "").strip())
    if not m:
        return None
    parts = [int(x) for x in m.group(1).split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def built_release(path):
    """The release number a built page names in its pill (data-release="..."), or None."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r'data-release="([^"]*)"', text)
    return m.group(1) if m else None


def release_remote(repo):
    """The remote of the product checkout REPO that holds the public release tags: 'public' (the development checkout's
    remote of the public repository), else 'origin' when it is the public repository (the public product's clone), else
    None (a private origin's tags are never read: they name builds that are not released)."""
    if git_out(repo, "remote", "get-url", "public"):
        return "public"
    url = (git_out(repo, "remote", "get-url", "origin") or "").rstrip("/")
    return "origin" if url in (REPO_URL, REPO_URL + ".git") else None


def latest_release(repo):
    """The product's latest release without its v: GitHub's latest release (gh), else the highest v* tag of
    `git ls-remote --tags REMOTE` in the product checkout (release_remote()), else RELEASE_PIN (never lower than what index.html
    already shows, so an offline build does not step the site back), with a warning."""
    try:
        r = subprocess.run(["gh", "api", RELEASE_API, "--jq", ".tag_name"], capture_output=True, text=True, timeout=20)
        if r.returncode == 0 and version_key(r.stdout):
            return r.stdout.strip().lstrip("v")
    except (OSError, subprocess.TimeoutExpired):
        pass
    remote = release_remote(repo)
    try:
        r = subprocess.run(["git", "-C", repo, "ls-remote", "--tags", remote], capture_output=True, text=True, timeout=30) if remote else None
        tags = [ln.split("refs/tags/", 1)[1] for ln in r.stdout.splitlines() if "\trefs/tags/v" in ln and not ln.endswith("^{}")] if r else []
        tags = [t for t in tags if version_key(t)]
        if r and r.returncode == 0 and tags:
            return max(tags, key=version_key).lstrip("v")
    except (OSError, subprocess.TimeoutExpired):
        pass
    pin = RELEASE_PIN.lstrip("v")
    shown = built_release(os.path.join(WEB, "index.html"))
    if version_key(shown) and version_key(shown) > version_key(pin):
        pin = shown
    print(f"build: warning: could not read the latest release (gh api, git ls-remote of the public remote); using {pin}", file=sys.stderr)
    return pin


def git_out(path, *args):
    """git -C PATH ARGS: its output without the newline, or None when git fails."""
    try:
        r = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def public_product_problem(path):
    """Why PATH is not a clean clone of the public product on the RELEASE_PIN tag, or None when it is."""
    ff = f"git -C {path} pull --ff-only"
    if not os.path.exists(os.path.join(path, ".git")):
        return (f"the public product is missing: {path} is not a git checkout. Clone it: git clone {REPO_URL} {path} "
                f"(or name a clone with OMK_WEB_PRODUCT, or any checkout with --repo PATH)")
    head = git_out(path, "rev-parse", "-q", "--verify", "HEAD^{commit}")
    pin = git_out(path, "rev-parse", "-q", "--verify", f"refs/tags/{RELEASE_PIN}^{{commit}}")
    at = git_out(path, "describe", "--tags", "--always", "HEAD") or head
    if not pin:
        return (f"{path} is at {at} and has no tag {RELEASE_PIN} (RELEASE_PIN): a clone older than that release "
                f"(fast-forward it: {ff}) or not a clone of {REPO_URL}")
    if head != pin:
        if head and git_out(path, "merge-base", "--is-ancestor", pin, head) is not None:
            return (f"{path} is at {at}, past RELEASE_PIN {RELEASE_PIN}: the product released again; set RELEASE_PIN in "
                    f"tools/build.py to its tag and copy its docs/commands.json to data/commands.json (AGENTS.md, After a product release)")
        return f"{path} is at {at}, not on RELEASE_PIN {RELEASE_PIN}: fast-forward it: {ff}"
    if git_out(path, "status", "--porcelain", "--untracked-files=no"):
        return f"{path} has local changes: it must be a clean clone of {REPO_URL} (git -C {path} checkout -- ., or clone it again)"
    return None


def product_repo(argv=None, env=None):
    """The product checkout the build reads (docs/commands.json, docs/modes.json, the uninstaller note): --repo PATH
    as given, else $OMK_WEB_PRODUCT, else PUBLIC_PRODUCT; the last two must be a clean clone on RELEASE_PIN."""
    argv = sys.argv if argv is None else argv
    env = os.environ if env is None else env
    if "--repo" in argv:
        i = argv.index("--repo")
        if i + 1 >= len(argv):
            sys.exit("build: --repo needs a path")
        return argv[i + 1]
    path = env.get("OMK_WEB_PRODUCT") or PUBLIC_PRODUCT
    why = public_product_problem(path)
    if why:
        sys.exit(f"build: {why}")
    return path


def main():
    check = "--check" in sys.argv
    global REPO
    REPO = product_repo()
    repo = REPO
    global RELEASE, LAB
    LAB = lab_mode()
    draft_guard()
    RELEASE = latest_release(repo)
    index = build_index()
    w = wrapper(index)
    outputs = {
        os.path.join(WEB, "index.html"): index,
        os.path.join(WEB, "modes.html"): build_modes(w, repo),
        os.path.join(WEB, "install.html"): build_src_page(w, "install.html"),
        os.path.join(WEB, "guide.html"): build_src_page(w, "guide.html"),
        os.path.join(WEB, "commands.html"): build_src_page(w, "commands.html", commands_slots(repo)),
        os.path.join(WEB, "releases.html"): build_src_page(w, "releases.html", releases_slots()),
    }
    outputs.update(seo_outputs(w, outputs))
    outputs[os.path.join(WEB, "assets", "favicon.svg")] = FAVICON
    missing = missing_pictures({os.path.relpath(p, WEB): t for p, t in outputs.items()})
    for page, ref in missing:
        print(f"missing picture: {page} asks for {ref}, which is not in the checkout")
    if missing:
        sys.exit(1)
    changed = []
    for path, text in outputs.items():
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != text:
            changed.append(os.path.relpath(path, WEB))
            if not check:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
    if check:
        # no page, crawler file or favicon may carry the retired dev Lab (built now or on disk)
        texts = {os.path.relpath(p, WEB): t for p, t in outputs.items()}
        for p in outputs:
            if os.path.exists(p):
                texts[os.path.relpath(p, WEB) + " (on disk)"] = open(p, encoding="utf-8").read()
        traces = lab_traces(texts)
        for f, m in traces:
            print(f"lab: {f} carries '{m}': the retired dev Lab must never ship")
        if traces:
            sys.exit(1)
    if check:
        stale = [(os.path.relpath(p, WEB), built_release(p)) for p in outputs if p.endswith(".html")]
        stale = [(p, v) for p, v in stale if v is not None and (version_key(v) is None or version_key(v) < version_key(RELEASE))]
        for p, v in stale:
            print(f"stale: {p} shows Version {v}, the latest release is {RELEASE} (rebuild and redeploy the site)")
        print("out of date: " + ", ".join(changed) if changed else "up to date")
        sys.exit(1 if changed or stale else 0)
    print("wrote: " + (", ".join(changed) if changed else "nothing changed"))
    if MISSING:
        print("pictures not taken yet (left out): " + ", ".join(sorted(MISSING)))


if __name__ == "__main__":
    main()
