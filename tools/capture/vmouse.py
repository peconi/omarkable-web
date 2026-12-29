#!/usr/bin/env python3
"""tools/capture/vmouse.py: a virtual USB mouse for the site's "mouse" scene, run ON THE TABLET as root.

    python3 vmouse.py [SECONDS]     create the mouse, nudge it once, keep it until SECONDS pass (default 300) or
                                    SIGTERM, then remove it

omarkable shows the pointer while a mouse is connected (docs/guide/pen-and-touch.md); a real mouse would need the
owner's own Bluetooth device. This makes one through /dev/uinput (no python-evdev needed: the kernel's
uinput_user_dev and input_event structs, 64-bit), so the session sees "omk-site mouse" on USB, shows its cursor,
and the scene moves that cursor with sway's seat cursor. Nothing is written anywhere; the device goes away when
this exits. tools/capture-site-shots.sh starts it before the mouse scene and stops it after.
A scene that must press a button (Print Settings' Add) puts the seat cursor on it and creates the file CLICK
(/tmp/omk-site/click): this mouse then sends one real left click and removes the file. sway's own seat cursor
press never reached GTK's or KOReader's windows; a click from an input device does. The file OFF
(/tmp/omk-site/mouse-off) removes the mouse as SIGTERM does, so a scene can grab its picture without the pointer.
"""
import fcntl
import os
import signal
import struct
import sys
import time

UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_RELBIT = 0x40045564, 0x40045565, 0x40045566
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
EV_SYN, EV_KEY, EV_REL = 0, 1, 2
REL_X, REL_Y, REL_WHEEL = 0, 1, 8
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112
BUS_USB = 0x03
CLICK = os.environ.get("OMK_VMOUSE_CLICK", "/tmp/omk-site/click")
OFF = os.environ.get("OMK_VMOUSE_OFF", "/tmp/omk-site/mouse-off")


def emit(fd, etype, code, value):
    os.write(fd, struct.pack("llHHi", 0, 0, etype, code, value))


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 300.0
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    for ev in (EV_KEY, EV_REL):
        fcntl.ioctl(fd, UI_SET_EVBIT, ev)
    for key in (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE):
        fcntl.ioctl(fd, UI_SET_KEYBIT, key)
    for rel in (REL_X, REL_Y, REL_WHEEL):
        fcntl.ioctl(fd, UI_SET_RELBIT, rel)
    name = b"omk-site mouse"
    dev = struct.pack("80sHHHHi", name, BUS_USB, 0x1209, 0x0001, 1, 0) + b"\0" * (4 * 64 * 4)
    os.write(fd, dev)
    fcntl.ioctl(fd, UI_DEV_CREATE)
    done = []
    signal.signal(signal.SIGTERM, lambda *_: done.append(1))
    signal.signal(signal.SIGINT, lambda *_: done.append(1))
    time.sleep(1.5)
    for dx in (1, -1):   # one tiny move, so the session sees motion and shows the cursor
        emit(fd, EV_REL, REL_X, dx)
        emit(fd, EV_SYN, 0, 0)
        time.sleep(0.1)
    print("vmouse: omk-site mouse ready", flush=True)
    end = time.time() + seconds
    while not done and time.time() < end:
        time.sleep(0.2)
        if os.path.exists(OFF):
            break
        if os.path.exists(CLICK):
            os.remove(CLICK)
            for value in (1, 0):
                emit(fd, EV_KEY, BTN_LEFT, value)
                emit(fd, EV_SYN, 0, 0)
                time.sleep(0.12)
            print("vmouse: clicked", flush=True)
    fcntl.ioctl(fd, UI_DEV_DESTROY)
    os.close(fd)
    print("vmouse: removed", flush=True)


if __name__ == "__main__":
    main()
