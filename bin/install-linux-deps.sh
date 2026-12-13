#!/usr/bin/env bash
# Install only the Qt/X11 runtime packages used by the standalone Linux build.
set -euo pipefail

readonly -a QT_PACKAGES=(
  libgl1 libegl1 libdbus-1-3 libx11-xcb1
  libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0
  libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 libxcb-xkb1
)

usage() {
  printf '%s\n' \
    'Usage: bash install-linux-deps.sh [--check | --help]' \
    'Supported systems: Linux Mint 22.x or Ubuntu 24.04, x86-64.' \
    'With no arguments, install missing Qt runtime packages after confirmation.' \
    'With --check, only list missing packages (exit 1 if any, exit 2 if unsupported).'
}

read_release() {
  [[ -r /etc/os-release ]] || return 1
  # shellcheck source=/etc/os-release
  source /etc/os-release
}

confirm_install() {
  local reply
  if [[ ! -t 0 ]]; then
    printf '%s\n' 'Installation requires an interactive terminal. No packages were changed.' >&2
    return 1
  fi
  if ! read -r -p 'Continue with apt-get update and install? [y/N] ' reply; then
    return 1
  fi
  [[ "$reply" =~ ^([yY]|[yY][eE][sS])$ ]]
}

main() {
  local check=0 ID='' VERSION_ID='' ver package
  local -a missing=() elevate=()

  case "$#:$*" in
    0:) ;;
    1:--check) check=1 ;;
    1:--help|1:-h) usage; return 0 ;;
    *) usage >&2; return 2 ;;
  esac

  if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
    printf '%s\n' 'This installer requires x86-64 Linux.' >&2
    return 2
  fi
  if ! read_release; then
    printf '%s\n' 'Could not read /etc/os-release. Nothing was installed.' >&2
    return 2
  fi
  ver="$VERSION_ID"
  if ! { [[ "$ID" == linuxmint && "$ver" =~ ^22(\.[0-9]+)*$ ]] ||
         [[ "$ID" == ubuntu && "$ver" == 24.04 ]]; }; then
    printf 'Unsupported system: %s %s. See the README for manual setup.\n' \
      "${ID:-unknown}" "${ver:-unknown}" >&2
    return 2
  fi
  if ! command -v apt-get >/dev/null || ! command -v dpkg-query >/dev/null ||
     ! command -v dpkg >/dev/null || [[ "$(dpkg --print-architecture)" != amd64 ]]; then
    printf '%s\n' 'An amd64 APT/dpkg installation is required.' >&2
    return 2
  fi

  for package in "${QT_PACKAGES[@]}"; do
    if [[ "$(dpkg-query --show --showformat='${db:Status-Status}' -- "$package:amd64" 2>/dev/null || true)" != 'installed' ]]; then
      missing+=("$package:amd64")
    fi
  done
  if (( ${#missing[@]} == 0 )); then
    printf '%s\n' 'The listed Qt runtime packages are already installed.'
    return 0
  fi

  printf '%s\n' 'Missing Qt runtime packages:'
  printf '  %s\n' "${missing[@]}"
  if (( check )); then
    return 1
  fi
  if ! confirm_install; then
    printf '%s\n' 'Cancelled. No packages were changed.'
    return 1
  fi
  if (( EUID != 0 )); then
    if ! command -v sudo >/dev/null; then
      printf '%s\n' 'sudo is unavailable. Ask a system administrator to install the packages.' >&2
      return 2
    fi
    elevate=(sudo --)
  fi
  "${elevate[@]}" apt-get update || return $?
  "${elevate[@]}" apt-get --no-remove install --no-install-recommends "${missing[@]}" || return $?
  printf '%s\n' 'Qt runtime setup complete. You can now launch Tm Calculator.'
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
