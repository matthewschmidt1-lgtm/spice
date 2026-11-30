#!/bin/sh
# Rebuild the site and refresh the local preview copy (the preview runner cannot read the Desktop).
cd "$(dirname "$0")" && python3 build.py >/dev/null && [ -n "$1" ] && rsync -a --delete --exclude content --exclude build.py --exclude sync.sh ./ "$1/"
