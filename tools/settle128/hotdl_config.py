"""Load HotDownloader settings without disclosing credentials."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime_log import runtime_log

DEFAULT_CONFIG = Path(__file__).with_name("hotdl_creds.txt")
ENV_FIELDS = {"url": "HOTDL_URL", "user": "HOTDL_USER", "pass": "HOTDL_PASSWORD"}


def credentials(path=None):
    values = {}
    if path is None:
        values = {key: os.environ.get(name, "") for key, name in ENV_FIELDS.items()}
        if all(values.values()):
            return values
    try:
        lines = Path(path or DEFAULT_CONFIG).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        lines = []
    for line in lines:
        key, separator, value = line.partition("=")
        key = key.strip()
        if separator and key in ENV_FIELDS and not values.get(key):
            values[key] = value.strip()
    if not all(values.get(key) for key in ENV_FIELDS) or "REPLACE_ME" in values.values():
        raise ValueError("Configure HOTDL_URL, HOTDL_USER and HOTDL_PASSWORD, or use the private hotdl_creds.txt file.")
    return values


def run_cli(main):
    log = runtime_log("download")
    try:
        main(log)
    except Exception as error:
        log.error("Download task failed (%s)", type(error).__name__)
        if isinstance(error, ValueError) and str(error).startswith("Configure HOTDL_URL"):
            print(str(error), file=sys.stderr)
        else:
            print("Download task failed. See logs/download.log.", file=sys.stderr)
        return 1
    log.info("Download task finished")
    return 0
