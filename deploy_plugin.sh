#!/usr/bin/env bash
set -euo pipefail
SRC="$HOME/questionbridge-dev/questionbridge-prototype/moodle_plugin/local_questionbridge"
DST="$HOME/questionbridge-dev/moodle/public/local/questionbridge"
rm -rf "$DST"
mkdir -p "$DST"
cp -a "$SRC/." "$DST/"
docker exec -u www-data questionbridge-moodle php /var/www/html/admin/cli/upgrade.php --non-interactive
docker exec -u www-data questionbridge-moodle php /var/www/html/admin/cli/purge_caches.php
