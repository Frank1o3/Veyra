"""Package selection and network-only pacstrap installation."""
from __future__ import annotations

from pathlib import Path

from .config import (
    BASE_PACKAGES,
    CACHYOS_REPO_FALLBACKS,
    CACHYOS_REPO_MIRRORLISTS,
    DEV_PACKAGES,
    KERNEL_PROFILES,
    MOUNT,
)
from .hardware import Hardware
from .shell import InstallerError, chroot, run
from .ui import console, step


def build_package_list(
    hw: Hardware,
    profile: str,
    include_dev_tools: bool = False,
) -> list[str]:
    """Build one complete package transaction for the selected hardware."""
    if profile not in KERNEL_PROFILES:
        raise InstallerError(f"Unknown CachyOS package profile: {profile}")
    packages = list(BASE_PACKAGES) + list(hw.extra_packages)
    if include_dev_tools:
        packages.extend(DEV_PACKAGES)
    for suffix in CACHYOS_REPO_FALLBACKS[profile]:
        mirrorlist = CACHYOS_REPO_MIRRORLISTS[suffix]
        if suffix and mirrorlist not in packages:
            packages.append(mirrorlist)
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
    repo_suffixes = CACHYOS_REPO_FALLBACKS[profile]
    optimized = "".join(
        "".join(
            f"[{repo}{suffix}]\n"
            f"Include = /etc/pacman.d/{CACHYOS_REPO_MIRRORLISTS[suffix]}\n\n"
            for repo in ("cachyos", "cachyos-core", "cachyos-extra")
        )
        for suffix in repo_suffixes
        if suffix
    )
    conf = Path("/etc/pacman.conf")
    text = conf.read_text()
    marker_start = "# Veyra CPU-compatible CachyOS repositories (managed by installer)\n"
    marker_end = "# End Veyra CPU-compatible CachyOS repositories\n\n"
    if marker_start in text and marker_end in text:
        before, marked = text.split(marker_start, 1)
        _, after = marked.split(marker_end, 1)
        text = before + after
    if "[cachyos]\n" not in text:
        raise InstallerError("The live ISO pacman.conf has no [cachyos] repository.")
    if optimized:
        managed = f"{marker_start}{optimized}{marker_end}"
        text = text.replace("[cachyos]\n", managed + "[cachyos]\n", 1)
    conf.write_text(text)

    profiles = [suffix.removeprefix("-") or "generic" for suffix in repo_suffixes]
    console.print(
        f"Using {KERNEL_PROFILES[profile][0]} repositories, with compatible "
        f"fallbacks: {' → '.join(profiles)} → Arch."
    )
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


def clean_initial_cache() -> None:
    """Drop the downloaded archives left by this first install transaction."""
    step("Initial package-cache cleanup")
    if chroot("paccache", "-rk0", check=False) != 0:
        console.print("[yellow]Could not remove all initial package archives.[/yellow]")
