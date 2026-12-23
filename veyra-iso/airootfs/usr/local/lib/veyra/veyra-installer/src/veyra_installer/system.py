"""Base system configuration inside the chroot: fstab, locale, users, dotfiles, services."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .config import (
    MOUNT,
    SERVICES_ENABLE,
    SERVICES_GLOBAL,
    SWAP_PRIORITY,
    SUPPLEMENTARY_GROUPS
)
from . import branding
from .shell import InstallerError, capture, chroot, put, run, target
from .ui import step


def configure_system(cfg: dict) -> None:
    step("System configuration")
    chroot("pacman-key", "--populate", "archlinux", "cachyos")

    fstab = capture(["genfstab", "-U", MOUNT])
    # Pinned subvolids break snapshot restore (the "replace" method creates a
    # new subvolume with a new id), so keep only subvol=.
    fstab = re.sub(r",subvolid=\d+", "", fstab)
    # Disk swap must rank below zram.
    fstab = re.sub(r"(\sswap\s+)defaults", rf"\1defaults,pri={SWAP_PRIORITY}", fstab)
    put("/etc/fstab", fstab)

    run(["install", "-Dm644", "/etc/pacman.conf", f"{MOUNT}/etc/pacman.conf"])
    arch_mirrorlist = Path("/etc/pacman.d/mirrorlist")
    if arch_mirrorlist.is_file():
        run([
            "install", "-Dm644", str(arch_mirrorlist),
            f"{MOUNT}/etc/pacman.d/mirrorlist",
        ])
    for mirrorlist in Path("/etc/pacman.d").glob("cachyos*-mirrorlist"):
        run([
            "install", "-Dm644", str(mirrorlist),
            f"{MOUNT}/etc/pacman.d/{mirrorlist.name}",
        ])
    put("/etc/hostname", cfg["hostname"] + "\n")

    locale_gen = target("/etc/locale.gen")
    wanted = f"{cfg['locale']} UTF-8"
    locale_gen.write_text(
        "\n".join(
            line[1:] if line == f"#{wanted}" else line
            for line in locale_gen.read_text().splitlines()
        )
        + "\n"
    )
    put("/etc/locale.conf", f"LANG={cfg['locale']}\n")
    branding.set_os_release_identity()
    put(
        "/etc/udev/rules.d/90-veyra-display-permissions.rules",
        '# Veyra: allow the desktop user to control monitor DDC/CI and backlights.\n'
        'SUBSYSTEM=="i2c-dev", KERNEL=="i2c-[0-9]*", GROUP="i2c", MODE="0660"\n'
        'ACTION=="add", SUBSYSTEM=="backlight", '
        'RUN+="/usr/bin/chgrp video $sys$devpath/brightness", '
        'RUN+="/usr/bin/chmod g+w $sys$devpath/brightness"\n',
    )
    put("/etc/vconsole.conf", f"KEYMAP={cfg['console_keymap']}\n")
    put(
        "/etc/X11/xorg.conf.d/00-keyboard.conf",
        'Section "InputClass"\n'
        '    Identifier "system-keyboard"\n'
        '    MatchIsKeyboard "on"\n'
        f'    Option "XkbLayout" "{cfg["xkb_layout"]}"\n'
        "EndSection\n",
    )

    tz = target("/etc/localtime")
    tz.unlink(missing_ok=True)
    tz.symlink_to(f"/usr/share/zoneinfo/{cfg['timezone']}")

    chroot("locale-gen")
    
    for group in SUPPLEMENTARY_GROUPS:
        chroot("groupadd", "--force", "--system", group)

    chroot(
        "useradd",
        "-m",
        "-U",
        "-G", ",".join(SUPPLEMENTARY_GROUPS),
        "-s", "/usr/bin/fish",
        cfg["username"],
    )
    chroot("chpasswd", input_text=f"{cfg['username']}:{cfg['password']}\n")
    put("/etc/sudoers.d/10-wheel", "%wheel ALL=(ALL:ALL) ALL\n", 0o440)


def install_dotfiles(cfg: dict) -> None:
    step("Desktop configuration")
    user = cfg["username"]
    source = Path(os.environ.get("VEYRA_DOTFILES_SOURCE", "/usr/share/veyra/dotfiles"))
    if not (source / "setup.sh").is_file():
        for parent in Path(__file__).resolve().parents:
            candidate = parent / "dotfiles"
            if (candidate / "setup.sh").is_file():
                source = candidate
                break
            candidate_sibling = parent.parent / "dotfiles"
            if (candidate_sibling / "setup.sh").is_file():
                source = candidate_sibling
                break
        else:
            raise InstallerError(
                "The ISO does not contain its dotfiles snapshot. Rebuild it with build.sh."
            )
    staged = f"{MOUNT}/var/tmp/veyra-dotfiles"
    run(["rm", "-rf", staged])
    run(["cp", "-a", str(source), staged])
    run(["chmod", "+x", f"{staged}/setup.sh"])
    try:
        chroot("/var/tmp/veyra-dotfiles/setup.sh", "--config-only", "--user", user)
    finally:
        run(["rm", "-rf", staged], check=False)

    # The dotfiles hardcode kb_layout = "us"; apply the chosen layout.
    # input.lua is seed-only in sync-config.py, so updates won't undo this.
    input_lua = target(f"/home/{cfg['username']}/.config/hypr/modules/input.lua")
    if input_lua.exists():
        text = input_lua.read_text()
        input_lua.write_text(
            re.sub(r'kb_layout\s*=\s*"[^"]*"', f'kb_layout = "{cfg["xkb_layout"]}"', text)
        )


def enable_services() -> None:
    step("Services")
    chroot("systemctl", "enable", *SERVICES_ENABLE, check=False)
    chroot("systemctl", "--global", "enable", *SERVICES_GLOBAL, check=False)
    chroot("systemctl", "set-default", "graphical.target")
