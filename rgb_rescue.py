"""RGB Rescue 0.2 | Linux keyboard backlight setup"""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import sys

SYS = Path("/sys")
RULES = Path("/etc/udev/rules.d")
MARK = "# RGB Rescue v0.2 managed rule\n"


def read(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def usb(path):
    for p in path.parents:
        v, d = read(p/"idVendor"), read(p/"idProduct")
        if re.fullmatch("[a-f0-9]{4}", v) and re.fullmatch("[a-f0-9]{4}", d):
            return p, v, d
    return None


def keyboard(bits):
    # Input bitmap, least significant machine word last. Require Q, Enter, A, S.
    try:
        low = int(bits.split()[-1], 16)
    except (IndexError, ValueError):
        return False
    return all(low & (1 << code) for code in (16, 28, 30, 31))


@dataclass
class Light:
    path: Path
    kind: str
    label: str
    ids: tuple
    bits: str = ""

    def value(self):
        return read(self.path/"brightness")

    def set(self, value):
        maximum = read(self.path/"max_brightness")
        if not maximum.isdecimal() or not str(value).isdecimal() or int(value) > int(maximum):
            raise ValueError("Invalid brightness range")
        with (self.path/"brightness").open("w") as f:
            f.write(str(value)+"\n")


def scan(root=SYS):
    leds = sorted((root/"class/leds").glob("*"))
    choices, native = [], set()
    for link in leds:
        if not re.fullmatch(r"[\w.:-]*:kbd_backlight(?:_\d+)?", link.name, re.ASCII):
            continue
        path = link.resolve()
        dev = usb(path)
        if dev:
            native.add(dev[0])
        choices.append(Light(path, "native", link.name, dev[1:] if dev else ()))
    for link in leds:
        if not re.fullmatch("input[0-9]+::scrolllock", link.name):
            continue
        path = link.resolve()
        dev = usb(path)
        bits = read(path.parent/"capabilities/key")
        if not dev or dev[0] in native or not keyboard(bits):
            continue
        name = read(path.parent/"name")
        if re.search(r"mouse|touchpad|joystick|gamepad", name, re.I):
            continue
        choices.append(Light(path, "scroll", ascii(name), dev[1:], bits))
    return choices


def rule(light, level):
    if not light.ids:
        raise ValueError("No USB identity. Only a one-time change is supported.")
    if not str(level).isdecimal() or int(level) < 1:
        raise ValueError("Bad brightness")
    v, d = light.ids
    match = f'ATTRS{{idVendor}}=="{v}", ATTRS{{idProduct}}=="{d}"'
    start = 'ACTION=="add", SUBSYSTEM=="leds", '
    if light.kind == "native":
        name = re.sub(r"^input[0-9]+:", "input*:", light.path.name)
        return MARK + start + f'KERNEL=="{name}", {match}, ATTR{{brightness}}="{level}"\n'
    if not re.fullmatch("[0-9a-f ]{1,512}", light.bits):
        raise ValueError("Cannot save this keyboard signature")
    key = f".rgb_rescue_{v}_{d}"
    start += 'KERNEL=="input*::scrolllock", '
    return (MARK + start + f'ATTRS{{capabilities/key}}=="{light.bits}", ENV{{{key}}}="1"\n'
            + start + f'ENV{{{key}}}=="1", {match}, ATTR{{brightness}}="1"\n')


def change(dest, content, reload_rules):
    if dest.is_symlink() or (dest.exists() and not dest.read_text().startswith(MARK)):
        raise ValueError("Unmanaged file, refusing to change it.")
    previous = dest.read_text() if dest.exists() else None
    try:
        if content is None:
            dest.unlink(missing_ok=True)
        else:
            dest.write_text(content)
        reload_rules()
    except (OSError, subprocess.CalledProcessError):
        if previous is None:
            dest.unlink(missing_ok=True)
        else:
            dest.write_text(previous)
        raise


def reload_rules():
    subprocess.run(["/usr/bin/udevadm", "control", "--reload-rules"], check=True)


def yes(prompt):
    return input(prompt+" [y/N] ").strip().lower() in ("yes", "y")


def setup(light):
    old = light.value()
    if not old.isdecimal():
        raise ValueError("Cannot read brightness")
    if light.kind == "scroll":
        print("Scroll Lock is a possible workaround. This can change the indicator.")
        if not yes("Try Scroll Lock on this device?"):
            return
    if int(old) and yes("The LED reports on. Is the physical backlight already lit?"):
        level = old
    else:
        level = "1"
        keep = False
        try:
            light.set(level)
            keep = yes("Is this keyboard's backlight visibly on now?")
        finally:
            if not keep:
                light.set(old)
        if not keep:
            print("Previous value restored. Try the keyboard's own lighting shortcut.")
            return
    if light.ids and yes("Enable this on connection for matching USB devices?"):
        dest = RULES / ("90-rgb-rescue-" + "-".join(light.ids) + ".rules")
        change(dest, rule(light, level), reload_rules)
        print("Saved", dest, " Test by reconnecting the keyboard.")
    else:
        print("No persistent rule added.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="check",
                        choices=["check", "learn", "setup", "remove"])
    action = parser.parse_args().action
    if action in ("setup", "remove") and os.geteuid():
        parser.error("Use sudo for setup or remove.")
    if action == "remove":
        for dest in RULES.glob("90-rgb-rescue-????-????.rules"):
            if read(dest).startswith(MARK.strip()) and yes(f"Remove {dest.name}?"):
                change(dest, None, reload_rules)
        return
    lights = scan()
    for i, led in enumerate(lights, 1):
        print(i, led.label, ":".join(led.ids), led.kind, "brightness", led.value())
    if not lights:
        print("No compatible control found. Try the keyboard's lighting key or Fn shortcut.")
    if action == "learn":
        paths = [x/"brightness" for x in (SYS/"class/leds").glob("*")
                 if re.search(r":(kbd_backlight|scrolllock|numlock|capslock)(_[0-9]+)?$", x.name)]
        before = {p:read(p) for p in paths}
        input("Press your usual lighting shortcut ONCE, then Enter. No keystrokes are recorded. ")
        changed = False
        for p, value in before.items():
            after = read(p)
            if after and after != value:
                changed = True
                print(ascii(p.parent.name), value, "->", after)
        if not changed:
            print("No tracked LED changed. Lighting may be handled inside the keyboard.")
        return
    if action != "setup" or not lights:
        return
    if Path("/etc/systemd/system/rgb-watcher.service").exists():
        print("Legacy watcher detected. It may interfere with testing.")
    index = 1 if len(lights)==1 else int(input("Choose your keyboard number: "))
    if not 1 <= index <= len(lights):
        parser.error("Invalid selection")
    setup(lights[index-1])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, EOFError, KeyboardInterrupt, subprocess.CalledProcessError) as exc:
        sys.exit(f"Stopped. {exc}")
