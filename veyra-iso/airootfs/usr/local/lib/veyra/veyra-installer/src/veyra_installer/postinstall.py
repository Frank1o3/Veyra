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
GREETD_THEME_SYNC_PATH = "/usr/local/bin/veyra-greetd-theme-sync"

GREETD_THEME_SYNC_SCRIPT = r"""#!/usr/bin/env python3
import json
import os
import pwd
import sys
from pathlib import Path


def replace_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_bytes(data)
    temporary.chmod(0o644)
    temporary.replace(path)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: veyra-greetd-theme-sync <username>", file=sys.stderr)
        return 2

    try:
        home = Path(pwd.getpwnam(sys.argv[1]).pw_dir)
    except KeyError:
        print(f"Unknown user: {sys.argv[1]}", file=sys.stderr)
        return 1

    source_colors = home / ".config/quickshell/colors.json"
    source_wallpaper = home / "wallpapers/wallpaper.jpg"
    theme_state = Path("/usr/share/quickshell-greetd/themes/veyra/state")
    wallpaper = theme_state / "wallpaper.jpg"
    colors = theme_state / "config/quickshell/colors.json"

    if not source_colors.is_file() or not source_wallpaper.is_file():
        print("The current wallpaper or Quickshell palette is missing.", file=sys.stderr)
        return 1

    try:
        data = json.loads(source_colors.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read the Quickshell palette: {error}", file=sys.stderr)
        return 1
    if not isinstance(data, dict):
        print("The Quickshell palette must contain a JSON object.", file=sys.stderr)
        return 1

    try:
        replace_file(wallpaper, source_wallpaper.read_bytes())
        data["wallpaper"] = str(wallpaper)
        replace_file(colors, (json.dumps(data, indent=2) + "\n").encode("utf-8"))
    except OSError as error:
        print(f"Could not update the greetd theme: {error}", file=sys.stderr)
        return 1

    print("Updated the greetd wallpaper and palette.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""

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
KEEP_DEV_TOOLCHAIN=@KEEP_DEV_TOOLCHAIN@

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
run_user paru -Syu --needed --noconfirm --skipreview --cleanafter "${PACKAGES[@]}" || exit 1

if [ -f "$USER_HOME/wallpapers/wallpaper.jpg" ]; then
    run_user wallust run "$USER_HOME/wallpapers/wallpaper.jpg" || true
fi

# Prepare the shared Quickshell lock surface as the greetd login theme.
# The agreety TUI remains configured until this succeeds, so failed setup keeps
# a working greetd login prompt.
THEME_DIR=/usr/share/quickshell-greetd/themes/veyra
if ! qsgreet-theme-prepare "$USER_HOME/.config/quickshell" \
    --surface modules/lockscreen/LockSurface.qml \
    --context modules/lockscreen/LockContext.qml \
    --force "$THEME_DIR"; then
    echo "Could not prepare Veyra's Quickshell greetd theme; agreety stays configured."
    exit 1
fi
chmod -R a+rX "$THEME_DIR" || exit 1
/usr/local/bin/veyra-greetd-theme-sync "$USER_NAME" || exit 1

for group in video input seat; do
    if getent group "$group" >/dev/null 2>&1; then
        usermod -aG "$group" greeter || exit 1
    fi
done

cat > /etc/greetd/config.toml <<'EOF'
[terminal]
vt = 1

[default_session]
command = "/usr/bin/quickshell-greetd-launcher"
user = "greeter"
EOF

cat > /etc/quickshell-greetd/config.env <<EOF
QSGREET_THEME=veyra
QSGREET_USER=$USER_NAME
QSGREET_LOCK_USER=1
QSGREET_COMPOSITOR=cage
EOF

cat > /etc/systemd/system/veyra-greetd-theme-sync.service <<EOF
[Unit]
Description=Sync Veyra wallpaper and palette to the Quickshell greetd theme

[Service]
Type=oneshot
ExecStart=/usr/local/bin/veyra-greetd-theme-sync $USER_NAME
EOF

cat > /etc/systemd/system/veyra-greetd-theme-sync.path <<EOF
[Unit]
Description=Watch Veyra wallpaper and palette for greetd theme changes

[Path]
PathChanged=$USER_HOME/wallpapers/wallpaper.jpg
PathChanged=$USER_HOME/.config/quickshell/colors.json
Unit=veyra-greetd-theme-sync.service

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload || exit 1
systemctl enable --now veyra-greetd-theme-sync.path || exit 1
systemctl enable greetd.service || exit 1
echo "Veyra's Quickshell greetd theme is ready for the next boot."

if [[ "$KEEP_DEV_TOOLCHAIN" != true ]]; then
    echo "Removing the temporary Rust toolchain and its downloaded crate caches."
    if ! run_user rustup toolchain uninstall stable; then
        echo "Warning: the temporary Rust toolchain could not be removed."
    fi
    rm -rf "$USER_HOME/.cargo/registry" "$USER_HOME/.cargo/git" || \
        echo "Warning: some Rust crate caches could not be removed."

    mapfile -t BUILD_PACKAGES < <(pacman -Qqg base-devel)
    if pacman -Q rustup >/dev/null 2>&1; then
        BUILD_PACKAGES+=(rustup)
    fi
    if ((${#BUILD_PACKAGES[@]})); then
        if pacman -D --asdeps "${BUILD_PACKAGES[@]}" && \
            pacman -Rns --noconfirm --unneeded "${BUILD_PACKAGES[@]}"; then
            echo "Removed build-only packages that are not needed by installed software."
        else
            echo "Warning: some build-only packages remain installed."
        fi
    fi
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
    script = script.replace(
        "@KEEP_DEV_TOOLCHAIN@",
        "true" if cfg["include_dev_tools"] else "false",
    )
    put(FIRSTBOOT_SCRIPT_PATH, script, 0o755)
    put(FIRSTBOOT_LAUNCH_PATH, FIRSTBOOT_LAUNCH_SCRIPT, 0o755)
    put(GREETD_THEME_SYNC_PATH, GREETD_THEME_SYNC_SCRIPT, 0o755)
    put(
        "/etc/greetd/config.toml",
        '[terminal]\nvt = 1\n\n[default_session]\ncommand = "agreety --cmd /usr/bin/Hyprland"\nuser = "greeter"\n',
    )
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
