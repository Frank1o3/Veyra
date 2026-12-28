# Veyra OS ISO

Veyra is a small UEFI network installer built with Archiso. It boots a minimal
Arch live environment and starts a guided installer on the first console. The
live image contains the boot system, installer, desktop configuration, and
ranked Arch/CachyOS mirrorlists. It does not contain target package archives.

## Build

On an Arch Linux or CachyOS build host, install `archiso`, `git`, `rsync`,
`rate-mirrors`, and configure the CachyOS repositories and signing key needed
by the ISO profile:

```sh
./build.sh
```

The build stages the adjacent dotfiles checkout (override with
`DOTFILES_SOURCE`), ranks Arch and CachyOS mirrors, then runs Archiso. It does
not download or embed target system or kernel package caches. The ISO is written
to `out/`; Archiso's temporary `work/` directory is removed after a successful
build.

Before distributing Veyra, review the
[CachyOS repository usage policy](https://wiki.cachyos.org/policy/repository_policy/).
This profile installs packages from the CachyOS binary repository, whose policy
restricts use by other Arch-based distributions without authorization.

## Install

Boot the ISO in UEFI mode with an internet connection. The installer can open
`nmtui` to configure Wi-Fi and will not continue to disk setup until network
access works. All target packages, including the selected kernel and hardware
drivers, are installed from the configured Arch/CachyOS repositories. There is
no offline or cached package-install mode.

The installer detects the CPU and PCI display devices, lists available disks,
and asks for an account, locale, time zone, keyboard layout, and password. It
shows the selected disk and package set before requiring the exact word
`ERASE`.

The installer also asks whether to include the optional developer toolchain.
Declining it keeps the runtime packages needed by Veyra, while leaving out the
extra compilers, debuggers, language tooling, and editor packages. The compiler
group and Rust toolchain are temporarily installed for first-login AUR builds,
then removed when no installed software depends on them; downloaded crate
caches are removed too.

The installer creates a GPT disk with a 1 GiB EFI System Partition and a Btrfs
root partition. It creates `@`, `@home`, `@cache`, `@var_log`, and `@tmp`
subvolumes, with Snapper snapshots nested under `@`. It offers the generic,
x86-64-v3, x86-64-v4, and Zen 4/5 (`znver4`) CachyOS repository profiles based
on detected CPU support. The installer offers v4 only when glibc reports it
supported and asks Intel users to confirm AVX-512 works on all active cores.
The Zen 4/5 profile is offered only on AMD systems and requires confirmation.

It configures systemd as the init and service manager, uses Limine for UEFI
boot, enables NetworkManager and greetd, installs the Hyprland/Quickshell
desktop packages, and creates the user in the `wheel` group with Fish as the
login shell. greetd uses agreety during first-login package setup, then switches
to the Quickshell graphical greeter once its theme is prepared.
Limine waits five seconds and remembers the previously selected kernel or
snapshot for the next boot.

`sbctl` is installed for users who want to set up Secure Boot themselves. Veyra
does not change firmware keys or enable Secure Boot during installation. Limine
needs its own config-hash enrollment as well as a trusted signature, so follow
the current [CachyOS Limine Secure Boot guide](https://wiki.cachyos.org/configuration/secure_boot_setup/)
and your motherboard's instructions. Keep Microsoft's keys enrolled if the
machine also needs to boot Windows.

CPU microcode is selected from the detected vendor. Intel and AMD graphics
receive Mesa/Vulkan userspace packages. NVIDIA models identified as RTX 3050 or
newer use the open NVIDIA kernel module. Older RTX models and supported GTX
900/750/16-series models use CachyOS's proprietary 580 driver package.
Unidentified or unsupported older NVIDIA models remain on Nouveau.

The selected disk is erased; back up any data you need. Installer output is
shown live and appended to `/tmp/veyra-install.log`.

The disk swap partition is sized to installed RAM rounded up to a whole GiB so
hibernation has room for the memory image. zram adds a separate compressed swap
tier sized to half of RAM, capped at 8 GiB; its full configured capacity is not
reserved from RAM while idle. Automatic maintenance caps the journal, disables
core dumps, trims SSDs, keeps two archives for installed packages, removes
archives for uninstalled packages, and cleans old Snapper snapshots.
The installer removes the package archives downloaded for the initial install;
the weekly policy then retains two versions for installed packages.
First-login AUR builds remove their source trees after successful installation.
Per-user cleanup also removes stale AUR checkouts and generated thumbnails
after 30 days; browser caches remain browser-managed.

The installed system identifies itself as Veyra while retaining Arch Linux
compatibility metadata. Fastfetch's Veyra logo and system-information layout
come from the bundled dotfiles. The installed user is added to the `i2c` group,
and udev rules grant the desktop user monitor DDC/CI and backlight access.

## Desktop configuration

The build bundles the adjacent dotfiles checkout, excluding Neovim. The
installer applies it with `setup.sh --config-only`, so desktop configuration
does not need a separate download. The first agreety login launches Hyprland,
then a Kitty window opens and shows the AUR installs for Wallust, the Catppuccin
cursor package, Temurin JDK, and `quickshell-greetd`. After those installs
succeed, Veyra prepares the existing Quickshell lock surface for greetd and
syncs its wallpaper and palette from the desktop. agreety remains configured if
package installation or theme preparation fails; successful setup selects the
Quickshell graphical greeter at the next boot.
Failed installs stay pending and retry at the next login. These package names
were checked against the AUR RPC and are currently available.

The Veyra Dashboard, Displays, Wi-Fi, Bluetooth, System Monitor, and Settings
panels are shipped by the dotfiles config and attach to the bar surface.
Appearance and Wallpaper remain separate shell surfaces. All are available from
the desktop application menu. The AUR-ready
`veyra-quickshell-apps-git` recipe is in `aur/`; add it to first-boot installs
after the package is published to the AUR.

Hyprland's monitor module reads the connected outputs and their advertised
modes at startup, selects the highest pixel resolution and refresh rate for
each display, and places the display with the largest reported physical size at
the origin (using pixel area when a display reports no physical dimensions). It
rechecks when displays are connected or removed. The module is synced by
default instead of being treated as a protected hand-edited file.

## Layout

- `build.sh` builds the ISO with Archiso and stages mirrorlists.
- `veyra-iso/` contains the Archiso profile and live-root shell scripts.
- `veyra-iso/airootfs/usr/local/bin/veyra-installer.sh` launches the guided
  installer.
- `veyra-iso/airootfs/usr/local/lib/veyra/veyra-installer/src/veyra_installer/`
  contains the installer implementation.
