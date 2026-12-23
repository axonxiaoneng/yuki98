"""Shared credential loading for the legacy VNC clients."""
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime_log import runtime_log


def password():
    configured = os.environ.get("VNC_PASSWORD") or os.environ.get("GUEST_VNC_PASS")
    if not configured:
        path = Path(os.environ.get("VNC_PASS_FILE") or Path(__file__).with_name("vnc_pass.txt"))
        try:
            configured = path.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError):
            configured = ""
        # Older private files describe the numeric password in a sentence.
        if not re.fullmatch(r"[!-~]{1,8}", configured):
            matches = re.findall(r"(?<![0-9])[0-9]{1,8}(?![0-9])", configured)
            configured = matches[0] if len(matches) == 1 else ""
    if not re.fullmatch(r"[!-~]{1,8}", configured) or configured == "REPLACE":
        raise ValueError("Set VNC_PASSWORD or supply the private tools/vnc/vnc_pass.txt (1-8 printable ASCII characters).")
    return configured


def run_cli(main):
    log = runtime_log("vnc")
    try:
        code = main()
    except (Exception, SystemExit) as error:
        log.error("VNC task failed (%s)", type(error).__name__)
        if isinstance(error, ValueError) and str(error).startswith("Set VNC_PASSWORD"):
            print(str(error), file=sys.stderr)
        elif isinstance(error, TimeoutError):
            print("VNC connection or listener timed out.", file=sys.stderr)
        elif isinstance(error, ModuleNotFoundError):
            print("VNC dependencies are missing. See the tool's usage documentation.", file=sys.stderr)
        elif isinstance(error, SystemExit):
            print(str(error), file=sys.stderr)
        else:
            print("VNC task failed (%s)." % type(error).__name__, file=sys.stderr)
        return 1
    log.info("VNC task finished")
    return code
