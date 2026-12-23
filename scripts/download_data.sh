#!/usr/bin/env bash
# Download nflverse play-by-play and participation files for 2016 to 2025 (about 480 MB) into data/.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/pbp data/participation
base="https://github.com/nflverse/nflverse-data/releases/download"
for y in $(seq 2016 2025); do
  curl -fL -o "data/pbp/play_by_play_${y}.csv.gz" "${base}/pbp/play_by_play_${y}.csv.gz"
  curl -fL -o "data/participation/pbp_participation_${y}.csv" "${base}/pbp_participation/pbp_participation_${y}.csv"
done
