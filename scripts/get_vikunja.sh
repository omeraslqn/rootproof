#!/bin/sh
# Download both Vikunja releases from GitHub, check them and unpack them into vendor/.
set -e
cd "$(dirname "$0")/.."
from=${VIKUNJA_FROM:-https://github.com/go-vikunja/vikunja/releases/download}
mkdir -p vendor/downloads
while read -r version sum; do
  file=vikunja-v$version-darwin-10.15-arm64-full.zip
  zip=vendor/downloads/$file
  [ -f "$zip" ] || { curl -fL -o "$zip.part" "$from/v$version/$file" && mv "$zip.part" "$zip"; }
  echo "$sum  $zip" | shasum -a 256 -c - || { echo "$zip is not the expected file; delete it and try again" >&2; exit 1; }
  unzip -qo "$zip" -d "vendor/vikunja-$version"
done <<END
2.3.0 2ef8ae1ba4b29b419a49f37491c2cfc54d774966ceac3f22240fd92289af3f9f
2.4.0 0531cc283dfb4e1424c56d9ab2fab67efb61193b16c6c13bcba8a22d55e430ed
END
echo "Vikunja 2.3.0 and 2.4.0 are in vendor/"
