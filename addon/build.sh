#!/bin/sh
# Collects the add-on into one folder, ready to copy to /addons/kindle_display on Home Assistant.
out=${1:?usage: build.sh <absolute path of an empty folder>}
cd "$(dirname "$0")" && mkdir -p "$out" &&
cp config.yaml Dockerfile sshd_config run.py ../display/calendars.py ../display/screen.py ../display/update.py ../display/glyphs.json "$out"/
