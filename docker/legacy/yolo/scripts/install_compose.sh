#!/usr/bin/env bash
# Ubuntu only: download from configured APT repositories; no system install.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .docker-tools/cli-plugins
cd .docker-tools
apt download docker-compose-v2=2.40.3+ds1-0ubuntu1~24.04.1
dpkg-deb -x docker-compose-v2_2.40.3+ds1-0ubuntu1~24.04.1_amd64.deb extracted
cp extracted/usr/libexec/docker/cli-plugins/docker-compose cli-plugins/docker-compose
chmod +x cli-plugins/docker-compose
./cli-plugins/docker-compose version
