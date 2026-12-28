SUPPLEMENTARY_GROUPS = [
    "sys",
    "network",
    "docker",
    "rfkill",
    "users",
    "i2c",
    "video",
    "storage",
    "lp",
    "input",
    "audio",
    "wheel",
]

LOG_FILE = "/tmp/veyra-install.log"
MOUNT = "/mnt"
DOTFILES_URL = "https://github.com/Frank1o3/dotfiles.git"
BTRFS_OPTS = "noatime,compress=zstd:3,space_cache=v2"

# Ordered from "system can't boot without it" down to "nice to have".
# pacman still resolves dependency order inside one transaction, so this
# order is mainly for readability and for how unrelated packages are queued.
BASE_PACKAGES = [
    # 1. Base system, kernels, firmware, package tooling
    "base", "linux-cachyos", "linux-cachyos-lts", "linux-firmware",
    "cachyos-keyring", "cachyos-mirrorlist", "pacman-contrib",

    # 2. Filesystems, bootloader, snapshots, swap
    "btrfs-progs", "dosfstools", "ntfs-3g", "exfatprogs", "efibootmgr",
    "limine", "limine-mkinitcpio-hook", "sbctl",
    "snapper", "snap-pac", "limine-snapper-sync",
    "zram-generator",

    # 3. Core services and system access
    "sudo", "networkmanager", "openssh", "udisks2", "upower",
    "bluez", "bluez-utils", "iptables", "nftables", "ufw", "ufw-extras",
    "i2c-tools", "glibc-locales", "glib2", "libusb", "libcap-ng",
    "libcaca", "libcdio", "libcdio-paranoia", "giflib",

    # 4. Shell and command-line essentials
    "fish", "git", "nano", "curl", "wget", "rsync", "libarchive",
    "zip", "unzip", "zstd", "7zip", "unrar",
    "jq", "ripgrep", "fd", "fzf", "eza", "bat", "btop", "fastfetch",
    "man-db", "man-pages", "xdg-utils", "xdg-user-dirs",

    # 5. Audio, portals, secrets and polkit
    "pipewire", "pipewire-pulse", "pipewire-alsa", "pipewire-jack", "wireplumber",
    "xdg-desktop-portal-hyprland", "xdg-desktop-portal-gtk",
    "gnome-keyring", "polkit",
    "lib32-glibc", "lib32-gcc-libs",

    # 6. Login manager, compositor and desktop shell
    "greetd", "greetd-agreety", "cage", "hyprland", "hyprlock", "hypridle", "hyprshutdown", "quickshell",
    "qt6-wayland", "qt5-wayland", "qt6ct", "qt6-5compat",
    "qt5-graphicaleffects", "qt5-quickcontrols2",
    "awww", "kitty", "wl-clipboard", "grim", "slurp",
    "brightnessctl", "playerctl", "cava",
    "nm-connection-editor",

    # 7. Fonts, icons and themes
    "noto-fonts", "noto-fonts-emoji",
    "ttf-jetbrains-mono-nerd",
    "ttf-nerd-fonts-symbols", "ttf-nerd-fonts-symbols-common",
    "inter-font",
    "ttf-liberation", "otf-latinmodern-math",
    "ttf-dejavu", "ttf-carlito", "ttf-caladea",
    "adw-gtk-theme", "papirus-icon-theme", "adwaita-cursors",

    # 8. Desktop applications
    "thunar", "thunar-archive-plugin", "thunar-media-tags-plugin", "thunar-volman",
    "gvfs", "gvfs-mtp", "tumbler", "file-roller", "thunar-vcs-plugin",
    "pavucontrol", "firefox", "mpv", "loupe", "tk",

    # 9. AUR build bootstrap. The Rust toolchain is removed after firstboot
    # when the user declines the optional development packages.
    "base-devel", "paru", "python", "rustup",

    # 10. Optional extras
    "gamemode",
]

# Optional tools that substantially increase the installed footprint. Keep
# build essentials and Python in BASE_PACKAGES for firstboot AUR setup.
DEV_PACKAGES = [
    "uv", "ty", "ruff",
    "clang", "llvm", "llvm-libs", "lld", "libc++", "libc++abi",
    "cmake", "ninja", "ccache", "gdb", "lldb", "valgrind", "strace",
    "nodejs", "npm", "direnv", "neovim", "tree-sitter-cli",
    "glib2-devel", "python-gobject", "python-numpy", "python-pillow",
    "shellcheck", "shfmt", "sqlite",
]

# XKB layout name (what Hyprland/SDDM use) -> console keymap name (what vconsole uses).
# They are NOT the same namespace: e.g. XKB "latam" is console "la-latin1".
XKB_TO_CONSOLE = {
    "us": "us", "latam": "la-latin1", "es": "es", "gb": "uk", "de": "de-latin1",
    "fr": "fr", "it": "it", "pt": "pt-latin1", "br": "br-abnt2", "ru": "ru",
    "se": "sv-latin1", "no": "no-latin1", "dk": "dk-latin1", "fi": "fi",
    "pl": "pl2", "cz": "cz-lat2", "tr": "trq", "jp": "jp106", "ca": "cf",
}

V3_FLAGS = (
    "avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "abm", "movbe", "xsave",
    "cx16", "lahf_lm", "popcnt", "pni", "ssse3", "sse4_1", "sse4_2",
)


# --- Defaults offered by the prompts ---
DEFAULT_HOSTNAME = "veyra"
DEFAULT_LOCALE = "en_US.UTF-8"
DEFAULT_TIMEZONE = "America/Santo_Domingo"

# --- Disk layout ---
ESP_SIZE_MIB = 1024
MIN_ROOT_GIB = 20
SWAP_ROUND_GIB = 1  # swap = installed RAM rounded UP to this many GiB (hibernation)
SWAP_PRIORITY = 10  # disk swap; zram uses 100 so it is preferred

# (subvolume, mountpoint). "@" MUST be first. No @snapshots: snapper nests
# .snapshots inside @, which limine-snapper-sync expects.
SUBVOLUMES = [
    ("@", "/"),
    ("@home", "/home"),
    ("@cache", "/var/cache"),  # keeps pacman cache out of snapshots
    ("@var_log", "/var/log"),
    ("@tmp", "/var/tmp"),
]

# --- zram ---
ZRAM_CONF = """[zram0]
zram-size = min(ram / 2, 8192)
compression-algorithm = zstd
swap-priority = 100
fs-type = swap
"""

ZRAM_SYSCTL = """vm.swappiness = 150
vm.page-cluster = 0
"""

# --- Snapper: your current "tune", unchanged ---
SNAPPER_CONF = """SUBVOLUME="/"
FSTYPE="btrfs"
QGROUP=""
SPACE_LIMIT="0.5"
FREE_LIMIT="0.25"
ALLOW_USERS=""
ALLOW_GROUPS=""
SYNC_ACL="no"
BACKGROUND_COMPARISON="yes"
NUMBER_CLEANUP="yes"
NUMBER_MIN_AGE="1800"
NUMBER_LIMIT="4"
NUMBER_LIMIT_IMPORTANT="2"
TIMELINE_CREATE="yes"
TIMELINE_CLEANUP="yes"
TIMELINE_MIN_AGE="1800"
TIMELINE_LIMIT_HOURLY="12"
TIMELINE_LIMIT_DAILY="1"
TIMELINE_LIMIT_WEEKLY="0"
TIMELINE_LIMIT_MONTHLY="0"
TIMELINE_LIMIT_YEARLY="0"
EMPTY_PRE_POST_CLEANUP="yes"
EMPTY_PRE_POST_MIN_AGE="1800"
"""

# --- Bootloader ---
# No `quiet splash`: kernel messages stay visible. resume= enables hibernation.
KERNEL_CMDLINE = (
    "rw rootflags=subvol=/@ root=UUID={root_uuid} resume=UUID={swap_uuid} "
    "nowatchdog loglevel=6"
)

LIMINE_BASE_CONF = """timeout: 5
remember_last_entry: yes
graphics: yes
interface_branding: Veyra OS

/+Veyra OS
"""

LIMINE_DEFAULT = """ESP_PATH="/boot"
TARGET_OS_NAME="Veyra OS"
KERNEL_CMDLINE[default]+="{cmdline}"
BOOT_ORDER="*, *lts, *fallback, Snapshots"
LIMIT_USAGE_PERCENT=85
SNAPPER_CONFIG_NAME="root"
ROOT_SUBVOLUME_PATH="/@"
ROOT_SNAPSHOTS_PATH="/@/.snapshots"
RESTORE_METHOD=replace
SNAPSHOT_FORMAT_CHOICE=2
MAX_SNAPSHOT_ENTRIES=6
"""

# --- Services (enabled inside the chroot) ---
SERVICES_ENABLE = [
    "NetworkManager",
    "greetd",
    "bluetooth",
    "systemd-timesyncd",
    "snapper-timeline.timer",
    "snapper-cleanup.timer",
    "limine-snapper-sync.service",
    "fstrim.timer",
    "paccache.timer",
    "btrfs-scrub@-.timer",  # monthly integrity scrub of "/"
]
SERVICES_GLOBAL = ["systemd-tmpfiles-clean.timer"]  # per-user cache aging

# --- Automatic cleanup / sanitization (path -> content) ---
CLEANUP_FILES = {
    "/etc/systemd/journald.conf.d/size.conf": "[Journal]\nSystemMaxUse=200M\n",
    "/etc/systemd/coredump.conf.d/none.conf": "[Coredump]\nStorage=none\n",
    # Keep two installed-package versions and remove caches for uninstalled packages.
    "/etc/systemd/system/paccache.service.d/keep.conf": (
        "[Service]\nExecStart=\n"
        "ExecStart=/usr/bin/paccache -rk2\n"
        "ExecStart=/usr/bin/paccache -ruk0\n"
    ),
    # wait for deleted snapshots to actually free their space
    "/etc/systemd/system/snapper-cleanup.service.d/sync.conf": (
        "[Service]\nExecStartPost=-/usr/bin/btrfs subvolume sync /\n"
    ),
    # Only age rebuildable caches. Keep browser caches under browser control.
    "/etc/user-tmpfiles.d/veyra-cache.conf": (
        "# Remove old AUR build checkouts and generated file thumbnails.\n"
        "e %C/paru/clone - - - 30d\n"
        "e %C/thumbnails - - - 30d\n"
    ),
}

# CachyOS optimized package repository profiles. Zen4 packages are for AMD
# Zen 4/5 CPUs only; x86-64-v3 is a separate, broader CPU feature profile.
KERNEL_PROFILES = {
    "generic": ("CachyOS generic", "linux-cachyos", ""),
    "v3": ("CachyOS x86-64-v3", "linux-cachyos", "-v3"),
    "v4": ("CachyOS x86-64-v4", "linux-cachyos", "-v4"),
    "znver4": ("CachyOS Zen 4/5 (znver4)", "linux-cachyos", "-znver4"),
}

# Repository priority follows the most optimized profile the selected CPU can
# run, then falls back through compatible CachyOS builds to the generic repo.
# Arch repositories remain after these in pacman.conf.
CACHYOS_REPO_FALLBACKS = {
    "generic": ("",),
    "v3": ("-v3", ""),
    "v4": ("-v4", "-v3", ""),
    "znver4": ("-znver4", "-v4", "-v3", ""),
}

CACHYOS_REPO_MIRRORLISTS = {
    "": "cachyos-mirrorlist",
    "-v3": "cachyos-v3-mirrorlist",
    "-v4": "cachyos-v4-mirrorlist",
    # CachyOS publishes the Zen4 repository through its v4 mirrorlist.
    "-znver4": "cachyos-v4-mirrorlist",
}

# AUR packages used on first login. Keep unpublished Veyra-owned packages out
# of this list until their PKGBUILD has been pushed to the AUR.
AUR_PACKAGES = [
    "wallust-git",
    "catppuccin-cursors-mocha",
    "jdk-temurin",
    "quickshell-greetd",
]
