import os
import sys
import time
from typing import List, Optional

from pywinauto import Desktop
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.application import process_module
from pywinauto.keyboard import send_keys

TARGET_TEXT = "Hello, there"


def list_windows() -> List[UIAWrapper]:
    desktop = Desktop(backend="uia")
    wins = []
    for w in desktop.windows():
        try:
            if not w.is_visible():
                continue
            title = w.window_text()
            if not title:
                continue
            wins.append(w)
        except Exception:
            continue
    return wins


def describe_window(w: UIAWrapper) -> str:
    try:
        title = w.window_text()
    except Exception:
        title = "<no title>"

    try:
        pid = w.element_info.process_id
    except Exception:
        pid = "?"

    try:
        exe = os.path.basename(process_module(pid)).lower() if pid != "?" else "?"
    except Exception:
        exe = "?"

    return f'title="{title}" pid={pid} exe="{exe}"'


def get_exe_name(w: UIAWrapper) -> str:
    try:
        pid = w.element_info.process_id
        return os.path.basename(process_module(pid)).lower()
    except Exception:
        return ""


def find_text_field(win: UIAWrapper) -> Optional[UIAWrapper]:
    """Find UIA 'Edit' or 'Document' descendants that look editable."""
    try:
        win.set_focus()
    except Exception:
        pass

    try:
        descendants = win.descendants()
    except Exception:
        descendants = []

    candidates: List[UIAWrapper] = []
    for c in descendants:
        try:
            ct = c.element_info.control_type
            if ct not in ("Edit", "Document"):
                continue
            if hasattr(c, "is_visible") and not c.is_visible():
                continue
            if hasattr(c, "is_enabled") and not c.is_enabled():
                continue
            candidates.append(c)
        except Exception:
            continue

    edits = [c for c in candidates if c.element_info.control_type == "Edit"]
    docs = [c for c in candidates if c.element_info.control_type == "Document"]
    return edits[0] if edits else (docs[0] if docs else None)


def write_via_uia(control: UIAWrapper, text: str) -> bool:
    """Try direct set, then typing on the control."""
    try:
        control.set_focus()
    except Exception:
        pass

    # Strategy 1: set text directly (best when supported)
    try:
        control.set_edit_text(text)
        return True
    except Exception:
        pass

    # Strategy 2: type into the control
    try:
        control.type_keys("^a{BACKSPACE}", set_foreground=True)
        control.type_keys(text, with_spaces=True, set_foreground=True)
        return True
    except Exception:
        return False


def _escape_for_send_keys(ch: str) -> str:
    """
    pywinauto.keyboard.send_keys uses a SendKeys-like syntax.
    Some characters have special meaning and must be wrapped in braces.
    """
    special = set("+^%~()[]{}")
    if ch in special:
        # escape braces specially
        if ch == "{":
            return "{{}"
        if ch == "}":
            return "{}}"
        return "{" + ch + "}"
    return ch


def type_text_active(text: str, per_char_delay: float = 0.02) -> bool:
    """
    Types keystrokes into the currently focused control.
    We send char-by-char to mimic human typing and reduce dropped input.
    """
    try:
        # Optional: clear current selection/content (works in many editors/inputs)
        send_keys("^a{BACKSPACE}")
        time.sleep(0.05)

        for ch in text:
            send_keys(_escape_for_send_keys(ch))
            time.sleep(per_char_delay)
        return True
    except Exception:
        return False


def focus_nudge(exe: str):
    """
    Small optional nudges to focus the right input area.
    This is intentionally minimal/basic.
    """
    try:
        if exe == "code.exe":
            # Often focuses editor group 1
            send_keys("^1")
            time.sleep(0.08)
        # For terminals, usually focusing the window is enough if you clicked inside once.
        # Some terminals might need an extra click—kept out here to stay "basic".
    except Exception:
        pass


def main():
    if not sys.platform.startswith("win"):
        print("This script is Windows-only.")
        sys.exit(1)

    print("Interactive Window Typewriter (UIA + Keystroke fallback)")
    print("Commands: r=refresh, q=quit, or enter an index number\n")

    wins = list_windows()

    while True:
        for i, w in enumerate(wins):
            print(f"[{i}] {describe_window(w)}")

        cmd = input("\nselect> ").strip().lower()

        if cmd in ("q", "quit", "exit"):
            print("Bye.")
            return

        if cmd in ("r", "refresh"):
            wins = list_windows()
            print()
            continue

        if not cmd.isdigit():
            print("Enter a number, or r/q.\n")
            continue

        idx = int(cmd)
        if idx < 0 or idx >= len(wins):
            print("Index out of range.\n")
            continue

        win = wins[idx]
        exe = get_exe_name(win)
        print(f"\nSelected: {describe_window(win)}")

        # Focus window
        try:
            win.set_focus()
            time.sleep(0.15)
        except Exception as e:
            print(f"Could not focus window: {e}\n")
            continue

        # Try UIA first
        tf = find_text_field(win)
        if tf:
            ok = write_via_uia(tf, TARGET_TEXT)
            if ok:
                print(f'UIA write OK: "{TARGET_TEXT}"\n')
                continue
            else:
                print("UIA candidate found but write failed; falling back to keystrokes...\n")
        else:
            print("No UIA text field found; using keystroke typing...\n")

        # Keystroke fallback
        focus_nudge(exe)
        ok = type_text_active(TARGET_TEXT, per_char_delay=0.02)
        if ok:
            print(f'Keystroke typing OK: "{TARGET_TEXT}"\n')
        else:
            print("Keystroke typing failed.\n")
            print("Common reasons:")
            print("- The app window is elevated (admin) but this script is not (run as Admin).")
            print("- Focus/caret isn't in an input area (click once in the editor/terminal, then retry).")
            print("- App blocks synthetic input.\n")


if __name__ == "__main__":
    main()
