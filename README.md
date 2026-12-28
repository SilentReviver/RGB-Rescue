# RGB Rescue 0.2

A Linux keyboard backlight assistant for people who do not know their keyboard's USB ID. Uses Python 3.9+ and Linux sysfs. Optional connection rules require udev.

## Start here

Extract the archive and open a terminal in the RGB-Rescue folder.

    python3 rgb_rescue.py check
    python3 rgb_rescue.py learn

Check lists native keyboard backlights and potential USB Scroll Lock workarounds. Learn compares common LED states before and after you press your usual shortcut. It never reads raw input events. A change in an indicator does not prove it controls the backlight. If the light changes physically but nothing appears, use the keyboard shortcut directly. Firmware and vendor-specific RGB protocols may be invisible to Linux.

## Turn on a light

    sudo python3 -I rgb_rescue.py setup

Select the target if several are shown. Native kbd_backlight controls take priority on the same USB device. Generic USB candidates must expose a Scroll Lock LED and a keyboard-like key bitmap. Detection is heuristic. Decline the Scroll Lock trial if it does not apply. Setup never tries Caps Lock or Num Lock automatically. It tests brightness level 1, asks for visual confirmation and attempts to restore the old value on rejection. An already lit device can keep its current level.

For USB controls you can save a udev rule for future connections. This applies to matching devices of the same model, including identical units. No daemon or global permission changes. A later desktop LED reset can override the rule. Test reconnect and cold boot separately. An existing rgb-watcher.service or older udev rule can interfere and is left untouched. No flicker correction, custom colour effects or simulated Fn presses.

    sudo python3 -I rgb_rescue.py remove

Remove prompts for each managed 0.2 rule. It leaves current brightness unchanged. No other version's rules are automatically removed.

## Testing and contributions

Run python3 -m unittest -v. Tests use synthetic LED directories. Real hardware verification is pending. Report model, session, visible light response and check/learn output. Remove personal identifiers first. MIT licensed.
