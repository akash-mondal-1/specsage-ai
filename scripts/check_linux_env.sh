#!/usr/bin/env bash
# Quick diagnostic script to verify Linux hardware utilities and Ollama availability
set -u

echo "=== SpecSage AI Environment Check ==="
echo "OS: $(uname -a)"
for cmd in lscpu free lsblk lspci dmidecode ollama; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "[OK] $cmd -> $(command -v "$cmd")"
  else
    echo "[MISSING] $cmd"
  fi
done

echo ""
echo "=== /proc & /sys Readability ==="
for p in /proc/meminfo /proc/cpuinfo /etc/os-release /sys/class/dmi/id/board_name /sys/block; do
  if [ -r "$p" ]; then
    echo "[READABLE] $p"
  else
    echo "[UNAVAILABLE] $p"
  fi
done
