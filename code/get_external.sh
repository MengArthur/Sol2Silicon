#!/usr/bin/env bash
# Optional external data: InfraredSolarModules (Raptor Maps, MIT licence) - 20,000 IR module crops.
set -euo pipefail
D=${SOLAR_ROOT:-$HOME/solar}/data
cd "$D"
[ -d InfraredSolarModules_repo ] || git clone --depth 1 https://github.com/RaptorMaps/InfraredSolarModules.git InfraredSolarModules_repo
unzip -q -o InfraredSolarModules_repo/*.zip -d .
ls InfraredSolarModules | head; ls InfraredSolarModules/images | wc -l
