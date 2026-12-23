#!/usr/bin/env bash
set -Eeuo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROFILE_DIR="${REPO_DIR}/veyra-iso"
OUT_DIR="${REPO_DIR}/out"
DOTFILES_SOURCE="${DOTFILES_SOURCE:-${REPO_DIR%/*}/dotfiles}"
DOTFILES_STAGE="${PROFILE_DIR}/airootfs/usr/share/veyra/dotfiles"
MIRRORLIST_STAGE="${PROFILE_DIR}/airootfs/etc/pacman.d"
RANKED_MIRRORS="$(mktemp -d)"

for tool in mkarchiso rsync rate-mirrors; do
    command -v "$tool" >/dev/null || {
        echo "$tool is missing. Install it before building the ISO." >&2
        exit 1
    }
done

if [[ ! -f "$DOTFILES_SOURCE/setup.sh" ]]; then
    echo "Dotfiles checkout not found at ${DOTFILES_SOURCE}. Set DOTFILES_SOURCE to its path." >&2
    exit 1
fi

mkdir -p "$OUT_DIR" "$(dirname -- "$DOTFILES_STAGE")" "$MIRRORLIST_STAGE"
trap 'rm -rf -- "$DOTFILES_STAGE" "$RANKED_MIRRORS"' EXIT

echo "Staging desktop configuration..."
rsync -a --delete --exclude=.git --exclude=nvim "$DOTFILES_SOURCE/" "$DOTFILES_STAGE/"

# Mirror lists are the only package-related data embedded by the build.
echo "Ranking Arch and CachyOS mirrors for the live ISO..."
rate-mirrors --allow-root --save "${RANKED_MIRRORS}/mirrorlist" arch
rate-mirrors --allow-root --save "${RANKED_MIRRORS}/cachyos-mirrorlist" cachyos
install -m 0644 "${RANKED_MIRRORS}/mirrorlist" "${MIRRORLIST_STAGE}/mirrorlist"
install -m 0644 "${RANKED_MIRRORS}/cachyos-mirrorlist" "${MIRRORLIST_STAGE}/cachyos-mirrorlist"
install -m 0644 "${RANKED_MIRRORS}/cachyos-mirrorlist" "${MIRRORLIST_STAGE}/cachyos-v3-mirrorlist"
install -m 0644 "${RANKED_MIRRORS}/cachyos-mirrorlist" "${MIRRORLIST_STAGE}/cachyos-v4-mirrorlist"
sed -i 's|/$arch/|/$arch_v3/|g' "${MIRRORLIST_STAGE}/cachyos-v3-mirrorlist"
sed -i 's|/$arch/|/$arch_v4/|g' "${MIRRORLIST_STAGE}/cachyos-v4-mirrorlist"

cd "$REPO_DIR"
sudo mkarchiso -r -v -o "$OUT_DIR" "$PROFILE_DIR"
echo "ISO build complete: ${OUT_DIR}"
