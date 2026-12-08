#!/bin/sh
set -eu

# Renders all printable parts to stl/
cd "$(dirname "$0")"
mkdir -p stl
for p in chassis adapter nut plunger shell bezel; do
  openscad -D "part=\"$p\"" -o "stl/$p.stl" trv.scad 2>&1
done
echo RENDER_DONE
