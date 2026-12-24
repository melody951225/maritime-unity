#!/bin/bash
set -eu
cd "$(dirname "$0")"
base="${PX4_BUILD:-$PWD/.work/px4/build/px4_sitl_default}"
mkdir -p .work/sitl
cd .work/sitl
export PX4_SYS_AUTOSTART=10040
export PX4_SIM_MODEL=sihsim_quadx
exec "$base/bin/px4" -d "$base/etc"
