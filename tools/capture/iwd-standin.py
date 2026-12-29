#!/usr/bin/python3
"""iwd-standin.py: the demo Wi-Fi impala shows in the site's impala scene (tools/capture/scene.sh).

Runs the product's own stand-in for iwd's D-Bus API (apps/barpanels/tests/fake_iwd.py, copied beside this file
by tools/capture-site-shots.sh) with the demo networks the site's other Wi-Fi pictures show (Studio in use,
Library saved, Garden Cafe and Reading Room in range), plus the parts impala reads that the stand-in leaves out:
the Adapter's vendor and modes, the AgentManager (impala registers an agent) and StationDiagnostic. It owns
net.connman.iwd on the bus DBUS_SYSTEM_BUS_ADDRESS names, a private dbus-daemon the scene starts and stops; the
tablet's system bus, its iwd and its networks are never touched or shown. Every address in it is the
placeholder 00:11:22:33:44:55.

    DBUS_SYSTEM_BUS_ADDRESS=unix:path=... python3 iwd-standin.py STORE_DIR
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_iwd as F  # noqa: E402

F.NETS = [
    {"name": "Studio", "type": "psk", "password": "demo", "signal": -4200},
    {"name": "Library", "type": "psk", "password": "demo", "signal": -6100},
    {"name": "Garden Cafe", "type": "open", "signal": -7000},
    {"name": "Reading Room", "type": "psk", "password": "demo", "signal": -7900},
]
IWD = F.IWD

# Each interface once with every property, and Network a second time without KnownNetwork: iwd leaves that
# property off a network it does not know, and a GetAll over a property with no value would fail.
XML = """<node>
 <interface name="org.freedesktop.DBus.ObjectManager">
  <method name="GetManagedObjects"><arg type="a{oa{sa{sv}}}" direction="out"/></method>
 </interface>
 <interface name="net.connman.iwd.AgentManager">
  <method name="RegisterAgent"><arg type="o" direction="in"/></method>
  <method name="UnregisterAgent"><arg type="o" direction="in"/></method>
 </interface>
 <interface name="net.connman.iwd.Adapter">
  <property name="Powered" type="b" access="readwrite"/><property name="Name" type="s" access="read"/>
  <property name="Model" type="s" access="read"/><property name="Vendor" type="s" access="read"/>
  <property name="SupportedModes" type="as" access="read"/>
 </interface>
 <interface name="net.connman.iwd.Device">
  <property name="Name" type="s" access="read"/><property name="Powered" type="b" access="readwrite"/>
  <property name="Address" type="s" access="read"/><property name="Adapter" type="o" access="read"/>
  <property name="Mode" type="s" access="readwrite"/>
 </interface>
 <interface name="net.connman.iwd.Station">
  <method name="Scan"/><method name="Disconnect"/>
  <method name="GetOrderedNetworks"><arg type="a(on)" direction="out"/></method>
  <method name="GetHiddenAccessPoints"><arg type="a(sns)" direction="out"/></method>
  <property name="State" type="s" access="read"/><property name="Scanning" type="b" access="read"/>
  <property name="ConnectedNetwork" type="o" access="read"/>
 </interface>
 <interface name="net.connman.iwd.StationDiagnostic">
  <method name="GetDiagnostics"><arg type="a{sv}" direction="out"/></method>
 </interface>
 <interface name="net.connman.iwd.Network">
  <method name="Connect"/>
  <property name="Name" type="s" access="read"/><property name="Type" type="s" access="read"/>
  <property name="Connected" type="b" access="read"/><property name="Device" type="o" access="read"/>
  <property name="KnownNetwork" type="o" access="read"/>
 </interface>
 <interface name="net.connman.iwd.KnownNetwork">
  <method name="Forget"/>
  <property name="Name" type="s" access="read"/><property name="Type" type="s" access="read"/>
  <property name="Hidden" type="b" access="read"/><property name="AutoConnect" type="b" access="readwrite"/>
  <property name="LastConnectedTime" type="s" access="read"/>
 </interface>
</node>"""
XML_UNKNOWN_NET = """<node>
 <interface name="net.connman.iwd.Network">
  <method name="Connect"/>
  <property name="Name" type="s" access="read"/><property name="Type" type="s" access="read"/>
  <property name="Connected" type="b" access="read"/><property name="Device" type="o" access="read"/>
 </interface>
</node>"""
TYPES = dict(F.TYPES, Vendor="s", SupportedModes="as", Model="s")
DIAG = {"ConnectedBss": ("s", "00:11:22:33:44:55"), "Frequency": ("u", 5180), "Channel": ("q", 36),
        "Security": ("s", "WPA2-Personal"), "RSSI": ("n", -42), "RxMode": ("s", "802.11ac"), "TxMode": ("s", "802.11ac"),
        "RxBitrate": ("u", 4333), "TxBitrate": ("u", 4333)}


class Demo(F.FakeIwd):
    def objects(self):
        o = F.FakeIwd.objects(self)
        o[F.ADAPTER][IWD + ".Adapter"].update({"Vendor": "NXP", "Model": "IW612", "SupportedModes": ["station", "ap"]})
        if self.powered and self.connected:
            o[F.DEV][IWD + ".StationDiagnostic"] = {}
        return o

    def call(self, path, iface, method, args=()):
        if iface == IWD + ".AgentManager":
            return ()
        if iface == IWD + ".StationDiagnostic":
            return (DIAG,)
        if iface == IWD + ".Station" and method == "GetHiddenAccessPoints":
            return ([],)
        return F.FakeIwd.call(self, path, iface, method, args)


def serve(store):
    from gi.repository import Gio, GLib
    with open(os.path.join(store, "Studio.psk"), "w") as fh:     # Studio is saved, and in use
        fh.write("[Security]\nPassphrase=demo\n")
    with open(os.path.join(store, "Library.psk"), "w") as fh:
        fh.write("[Security]\nPassphrase=demo\n")
    fake = Demo(store, connected="Studio")
    info = {i.name: i for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces}
    net_unknown = Gio.DBusNodeInfo.new_for_xml(XML_UNKNOWN_NET).interfaces[0]
    registered = {}

    def wrap(props):
        return {k: GLib.Variant(TYPES.get(k, "s"), v) for k, v in props.items()}

    def on_call(_c, _s, path, iface, method, params, inv):
        try:
            args = params.unpack() if params is not None else ()
            out = fake.call(path, iface, method, args)
            sync()
            if method == "GetManagedObjects":
                objs = {p: {i: wrap(pr) for i, pr in ifs.items()} for p, ifs in out[0].items()}
                inv.return_value(GLib.Variant("(a{oa{sa{sv}}})", (objs,)))
            elif method == "GetOrderedNetworks":
                inv.return_value(GLib.Variant("(a(on))", (out[0],)))
            elif method == "GetHiddenAccessPoints":
                inv.return_value(GLib.Variant("(a(sns))", (out[0],)))
            elif method == "GetDiagnostics":
                inv.return_value(GLib.Variant("(a{sv})", ({k: GLib.Variant(t, v) for k, (t, v) in out[0].items()},)))
            else:
                inv.return_value(None)
        except F.FakeError as e:
            inv.return_dbus_error(e.name, e.message)

    def on_get(_c, _s, path, iface, name):
        try:
            v = fake.objects()[path][iface][name]
        except KeyError:
            return None
        return GLib.Variant(TYPES.get(name, "s"), v)

    def on_set(_c, _s, path, iface, name, value):
        # impala sets the device's Mode to station when it starts ("Unable to set property ... Device.Mode" and it
        # quit): the stand-in is a station already, so that one write is taken as done
        if iface == IWD + ".Device" and name == "Mode" and value.unpack() == "station":
            return True
        try:
            fake.call(path, "org.freedesktop.DBus.Properties", "Set", (iface, name, value.unpack()))
        except F.FakeError:
            return False
        sync()
        return True

    def iface_info(path, i, props):
        if i == IWD + ".Network" and "KnownNetwork" not in props:
            return net_unknown
        return info[i]

    def sync():
        want = {}
        for p, ifs in fake.objects().items():
            for i, props in ifs.items():
                if i in info:
                    want[(p, i)] = iface_info(p, i, props)
        want[("/", "org.freedesktop.DBus.ObjectManager")] = info["org.freedesktop.DBus.ObjectManager"]
        for key in list(registered):
            if key not in want or registered[key][1] is not want[key]:
                conn.unregister_object(registered.pop(key)[0])
        for (p, i), inf in want.items():
            if (p, i) not in registered:
                registered[(p, i)] = (conn.register_object(p, inf, on_call, on_get, on_set), inf)

    conn = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    sync()
    Gio.bus_own_name_on_connection(conn, IWD, Gio.BusNameOwnerFlags.NONE, None,
                                   lambda *_: sys.exit("iwd-standin: cannot own %s" % IWD))
    GLib.MainLoop().run()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip())
    os.makedirs(sys.argv[1], mode=0o700, exist_ok=True)
    serve(sys.argv[1])
