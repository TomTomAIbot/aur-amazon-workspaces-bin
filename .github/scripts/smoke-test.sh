#!/bin/bash
# Install the built package, fail on unresolved bundled libraries, and require the
# registration window to appear. Run as root; the client itself runs as $1.
set -uo pipefail
user=$1
pkg=$(ls ./*.pkg.tar.zst)
pacman -U --noconfirm "$pkg" >/dev/null || exit 1
trap 'pacman -R --noconfirm amazon-workspaces-bin >/dev/null' EXIT

lib=/usr/lib/x86_64-linux-gnu/workspacesclient
missing=$(find /usr/bin/workspacesclient "$lib" -type f | while read -r f; do
  file -b "$f" | grep -q '^ELF' || continue
  LD_LIBRARY_PATH="$lib:/usr/share/workspacesclient/cef" ldd "$f" 2>/dev/null | grep 'not found' | sed "s|^|$f: |"
done)
if [ -n "$missing" ]; then
  printf 'FAIL unresolved libraries:\n%s\n' "$missing"
  exit 1
fi
echo 'PASS every bundled ELF resolves its libraries'

loaders=$lib/gdk-pixbuf-2.0/2.10.0
unregistered=$(for so in "$loaders"/loaders/*.so; do grep -qF "\"$so\"" "$loaders/loaders.cache" || echo "$so"; done)
if [ -n "$unregistered" ]; then
  printf 'FAIL image loaders missing from loaders.cache:\n%s\n' "$unregistered"
  exit 1
fi
echo 'PASS every bundled image loader is registered'

result=$(runuser -u "$user" -- env -i HOME="$(getent passwd "$user" | cut -d: -f6)" PATH=/usr/bin:/bin \
  xvfb-run -a -s '-screen 0 1600x1000x24' bash -c '
    workspacesclient-wrapper >/tmp/ws-smoke.log 2>&1 & pid=$!
    for _ in $(seq 60); do
      xdotool search --onlyvisible --name "^Amazon WorkSpaces$" >/dev/null 2>&1 && { echo WINDOW; break; }
      kill -0 $pid 2>/dev/null || { echo EXITED; break; }
      sleep 1
    done
    kill $pid 2>/dev/null; true')
if [ "$result" != WINDOW ]; then
  echo "FAIL client window did not appear ($result)"; tail -30 /tmp/ws-smoke.log
  exit 1
fi
echo 'PASS client starts and shows the Amazon WorkSpaces window'
