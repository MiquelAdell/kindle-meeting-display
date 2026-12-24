#!/usr/bin/env python3
"""Add-on entry point: applies the options, serves the picture and redraws it every 5 minutes."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

DATA, APP, KEYS = Path("/data"), Path("/data/app"), Path("/etc/kindle_keys")
STEP, FIRST_HOUR = 300, 6


def private(path, text, owner):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(path, 0o600)
    shutil.chown(path, owner, owner)


def key_line(key):
    """The Kindle's public key, limited to nothing but the forced command."""
    words = key.split()
    if len(words) < 2 or not re.fullmatch(r"[a-z0-9-]+", words[0]) or not re.fullmatch(r"[A-Za-z0-9+/=]+", words[1]):
        return ""
    return f"restrict {words[0]} {words[1]} kindle\n"


def setup():
    opts = json.loads((DATA / "options.json").read_text())
    APP.mkdir(mode=0o700, exist_ok=True)
    shutil.chown(APP, "display", "display")
    lines = "".join(f"{c['type']} {c['url'].strip()}\n" for c in opts.get("calendars", []))
    private(APP / "calendars.conf", lines, "display")
    KEYS.write_text(key_line(opts.get("kindle_key", "")))
    KEYS.chmod(0o644)
    ssh = DATA / "ssh"
    ssh.mkdir(mode=0o700, exist_ok=True)
    host = ssh / "host_ecdsa"
    if not host.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ecdsa", "-b", "256", "-N", "", "-C", "kindle-display", "-f", host], check=True)
    print("host key:", " ".join((ssh / "host_ecdsa.pub").read_text().split()[:2]))
    if not KEYS.read_text():
        print("kindle_key is empty or invalid: the Kindle cannot log in yet")


def draw():
    try:
        subprocess.run([sys.executable, "/app/update.py"], user="display", group="display", extra_groups=[], timeout=150,
                       env={"DISPLAY_DIR": str(APP), "HOME": "/tmp", "PATH": os.environ["PATH"], "TZ": os.environ["TZ"]})
    except subprocess.TimeoutExpired:
        print("drawing took over 150 s, trying again next time")


if __name__ == "__main__":
    setup()
    Path("/run/sshd").mkdir(exist_ok=True)
    sshd = subprocess.Popen(["/usr/sbin/sshd", "-D", "-e", "-f", "/etc/ssh/kindle_sshd_config"])
    draw()
    while True:
        wake = time.time() + STEP - time.time() % STEP
        while time.time() < wake:
            if sshd.poll() is not None:
                sys.exit("sshd stopped")
            time.sleep(1)
        if time.localtime().tm_hour >= FIRST_HOUR:
            draw()
