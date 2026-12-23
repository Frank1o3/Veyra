"""Package selection and network-only pacstrap installation."""
from __future__ import annotations

from pathlib import Path

from .config import BASE_PACKAGES, KERNEL_PROFILES, MOUNT
from .hardware import Hardware
from .shell import InstallerError, run
from .ui import console, step


def build_package_list(hw: Hardware, profile: str) -> list[str]:
    """Build one complete package transaction for the selected hardware."""
    if profile not in KERNEL_PROFILES:
        raise InstallerError(f"Unknown CachyOS package profile: {profile}")
    packages = list(BASE_PACKAGES) + list(hw.extra_packages)
    if profile in {"v3", "v4", "znver4"}:
        packages.append(
            "cachyos-v3-mirrorlist" if profile == "v3"
            else "cachyos-v4-mirrorlist"
        )
    return list(dict.fromkeys(packages))


def prepare_keys_and_mirrors(profile: str) -> None:
    """Initialize package signing and prepare the selected online repos."""
    step("Package keys and mirrors")
    run("systemctl start pacman-init.service", check=False, log=False)
    if not (
        Path("/etc/pacman.d/gnupg/pubring.kbx").exists()
        or Path("/etc/pacman.d/gnupg/pubring.gpg").exists()
    ):
        run("pacman-key --init")
    run("pacman-key --populate archlinux cachyos")

    if profile not in KERNEL_PROFILES:
        raise InstallerError(f"Unknown CachyOS package profile: {profile}")
    _, _, repo_suffix = KERNEL_PROFILES[profile]
    if repo_suffix:
        mirrorlist_file = (
            "cachyos-v3-mirrorlist" if repo_suffix == "-v3"
            else "cachyos-v4-mirrorlist"
        )
        optimized = "".join(
            f"[{repo}]\nInclude = /etc/pacman.d/{mirrorlist_file}\n\n"
            for repo in (
                "cachyos" + repo_suffix,
                "cachyos-core" + repo_suffix,
                "cachyos-extra" + repo_suffix,
            )
        )
        conf = Path("/etc/pacman.conf")
        text = conf.read_text()
        if "[cachyos" + repo_suffix + "]" not in text:
            if "[cachyos]\n" not in text:
                raise InstallerError("The live ISO pacman.conf has no [cachyos] repository.")
            conf.write_text(text.replace("[cachyos]\n", optimized + "[cachyos]\n", 1))

    console.print(f"Using {KERNEL_PROFILES[profile][0]} package repositories.")
    run("pacman -Syy --noconfirm")


def install_system(packages: list[str], profile: str) -> None:
    """Install all target packages directly from configured network repos."""
    if profile not in KERNEL_PROFILES:
        raise InstallerError(f"Unknown CachyOS package profile: {profile}")
    step("Installing the system from network repositories")
    run([
        "pacstrap", "-C", "/etc/pacman.conf", "-P", MOUNT,
        *packages,
    ])
