"""Post one synthetic brightness key press (key-down + key-up) through the HID event tap.

Usage: uv run python press.py up|down

Refuses to run unless `cluelee run` is running, because without Cluelee's tap swallowing the
key the real screen brightness changes. Needs Accessibility for the app that runs it.
"""

import subprocess
import sys

KEY_TYPES = {"up": 2, "down": 3}  # NX_KEYTYPE_BRIGHTNESS_UP / _DOWN


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in KEY_TYPES:
        print("usage: press.py up|down", file=sys.stderr)
        return 2
    if subprocess.run(["pgrep", "-f", "cluelee run"], capture_output=True).returncode != 0:
        print("cluelee run is not running; refusing (brightness would change)", file=sys.stderr)
        return 1

    import AppKit
    import Quartz

    key_type = KEY_TYPES[sys.argv[1]]
    for state in (0xA, 0xB):  # key-down, key-up
        ev = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
            14, (0, 0), 0, 0, 0, None, 8, (key_type << 16) | (state << 8), -1
        )
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev.CGEvent())
    print(f"posted brightness-{sys.argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
