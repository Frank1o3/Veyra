"""Post-install extras: Rivet package manager and visible first-login AUR setup."""
from __future__ import annotations

import os
from pathlib import Path

from .config import AUR_PACKAGES, MOUNT
from .shell import chroot, put, run, target
from .ui import step

FIRSTBOOT_SCRIPT_PATH = "/usr/local/lib/veyra/firstboot-aur.sh"
FIRSTBOOT_LAUNCH_PATH = "/usr/local/lib/veyra/firstboot-launch.sh"
FIRSTBOOT_MARKER = "/var/lib/veyra/firstboot-pending"

FIRSTBOOT_SCRIPT = r"""#!/usr/bin/env bash
set -uo pipefail

MARKER=/var/lib/veyra/firstboot-pending
[[ $EUID -eq 0 ]] || { echo "Run this installer through sudo."; exit 1; }
[[ -r "$MARKER" ]] || { echo "No first-boot package install is pending."; exit 1; }
USER_NAME="$(cat "$MARKER")"
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"
USER_GROUP="$(id -gn "$USER_NAME" 2>/dev/null)"
SUDOERS=/etc/sudoers.d/99-veyra-firstboot
PACKAGES=(@PACKAGES@)

if [[ -z "$USER_HOME" || -z "$USER_GROUP" || ! -d "$USER_HOME" ]]; then
    echo "Could not resolve the home directory or primary group for $USER_NAME."
    exit 1
fi
chown "$USER_NAME:$USER_GROUP" "$USER_HOME" || {
    echo "Could not set ownership on $USER_HOME."
    exit 1
}
chmod u+rwx "$USER_HOME" || {
    echo "Could not make $USER_HOME writable by $USER_NAME."
    exit 1
}

cleanup_sudo() { rm -f "$SUDOERS"; }
trap cleanup_sudo EXIT

run_user() {
    runuser -u "$USER_NAME" -- env \
        HOME="$USER_HOME" \
        USER="$USER_NAME" \
        LOGNAME="$USER_NAME" \
        XDG_CONFIG_HOME="$USER_HOME/.config" \
        XDG_CACHE_HOME="$USER_HOME/.cache" \
        XDG_STATE_HOME="$USER_HOME/.local/state" \
        "$@"
}

# --- Config that setup.sh skips in --config-only mode (no network needed) ---
echo "Setting up default applications..."
run_user xdg-mime default thunar.desktop inode/directory application/x-directory || true
run_user xdg-mime default code.desktop text/plain text/x-shellscript text/x-python || true

echo "Configuring Git..."
run_user git config --global core.editor "code --wait" || true
run_user git config --global merge.tool vscode || true
run_user git config --global mergetool.vscode.cmd 'code --wait "$MERGED"' || true

# --- Network part ---
echo "Waiting for network access to the AUR..."
for _ in $(seq 1 36); do
    ping -c1 -W2 aur.archlinux.org >/dev/null 2>&1 && break
    sleep 5
done
ping -c1 -W2 aur.archlinux.org >/dev/null 2>&1 || { echo "No network; will retry next boot"; exit 1; }

echo "$USER_NAME ALL=(ALL) NOPASSWD: ALL" > "$SUDOERS"
chmod 440 "$SUDOERS"

if ! command -v paru >/dev/null 2>&1; then
    echo "paru is not installed in the new system; the first-login AUR setup cannot continue."
    exit 1
fi

# paru builds packages as the desktop user. Prepare its state and cache paths
# with the right owner so root-run setup cannot block later writes.
install -d -o "$USER_NAME" -g "$USER_GROUP" -m 0755 \
    "$USER_HOME/.local" "$USER_HOME/.local/state" "$USER_HOME/.local/state/paru" \
    "$USER_HOME/.cache" "$USER_HOME/.cache/paru" "$USER_HOME/.cache/paru/clone" || {
        echo "Could not prepare paru's state or cache directories under $USER_HOME."
        exit 1
    }
chown -R "$USER_NAME:$USER_GROUP" \
    "$USER_HOME/.local/state/paru" "$USER_HOME/.cache/paru" || {
        echo "Could not set ownership on paru's state or cache directories."
        exit 1
    }

run_user rustup default stable || exit 1
run_user paru -Syu --needed --noconfirm --skipreview "${PACKAGES[@]}" || exit 1

if [ -f "$USER_HOME/wallpapers/wallpaper.jpg" ]; then
    run_user wallust run "$USER_HOME/wallpapers/wallpaper.jpg" || true
fi

cleanup_sudo
systemctl disable veyra-firstboot.service >/dev/null 2>&1 || true
rm -f /etc/systemd/system/veyra-firstboot.service "$0" \
    /usr/local/lib/veyra/firstboot-launch.sh "$MARKER" \
    /usr/local/lib/veyra/firstboot-online.sh \
    /etc/NetworkManager/dispatcher.d/90-veyra-firstboot
systemctl daemon-reload
exit 0
"""

FIRSTBOOT_LAUNCH_SCRIPT = r"""#!/usr/bin/env bash
set -u

MARKER=/var/lib/veyra/firstboot-pending
[[ -r "$MARKER" ]] || exit 0
[[ "$(cat "$MARKER")" == "$(id -un)" ]] || exit 0

RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
[[ -d "$RUNTIME_DIR" ]] || exit 0
exec 9>"$RUNTIME_DIR/veyra-firstboot.lock"
flock -n 9 || exit 0

kitty --title "Veyra First-Login Package Setup" sh -lc '
    echo "Veyra is installing the remaining first-login packages."
    echo "The installation output will stay visible in this Kitty window."
    echo
    sudo /usr/local/lib/veyra/firstboot-aur.sh
    status=$?
    echo
    if [ "$status" -eq 0 ]; then
        echo "Veyra first-login setup completed successfully."
    else
        echo "Setup exited with status $status. It will retry after your next login."
    fi
    echo
    read -r -p "Press Enter to close this window..." _
    exit "$status"
'
"""


def install_firstboot(cfg: dict) -> None:
    step("First-login AUR setup")
    script = FIRSTBOOT_SCRIPT.replace("@PACKAGES@", " ".join(AUR_PACKAGES))
    put(FIRSTBOOT_SCRIPT_PATH, script, 0o755)
    put(FIRSTBOOT_LAUNCH_PATH, FIRSTBOOT_LAUNCH_SCRIPT, 0o755)
    put(FIRSTBOOT_MARKER, cfg["username"] + "\n")
    chroot("systemctl", "disable", "veyra-firstboot.service", check=False)
    for stale_path in (
        "/etc/systemd/system/veyra-firstboot.service",
        "/etc/systemd/system/multi-user.target.wants/veyra-firstboot.service",
        "/usr/local/lib/veyra/firstboot-online.sh",
        "/etc/NetworkManager/dispatcher.d/90-veyra-firstboot",
    ):
        target(stale_path).unlink(missing_ok=True)


def install_rivet(cfg: dict) -> None:
    if not os.access("/usr/local/bin/rivet", os.X_OK):
        return
    step("Rivet package manager")
    run(["install", "-Dm755", "/usr/local/bin/rivet", f"{MOUNT}/usr/local/bin/rivet"])
    if Path("/usr/share/rivet").is_dir():
        target("/usr/share/rivet").mkdir(parents=True, exist_ok=True)
        run(["cp", "-a", "/usr/share/rivet/.", f"{MOUNT}/usr/share/rivet/"])
    chroot("rivet", "init", "--system", check=False)
    chroot("sudo", "-u", cfg["username"], "rivet", "init", check=False)
