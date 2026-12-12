#!/bin/sh
# Prints the CHANGELOG.md section for one version, for the release page.
# Exits 1 when the section is missing or empty, so a tag without notes stops the release before anything is published.
# A section starts at '## <version>' and runs to the next version heading, so '## Something' inside it is kept.
# Usage: .github/release-notes.sh 1.2.3 [CHANGELOG.md]
set -eu
version=${1:?usage: release-notes.sh VERSION [CHANGELOG.md]}
file=${2:-CHANGELOG.md}
[ -r "$file" ] || { echo "release-notes: $file not found" >&2; exit 1; }

notes=$(awk -v v="$version" '
  /^## [0-9]/ { if (found) exit; found = ($2 == v); next }
  found { lines[++n] = $0 }
  END {
    first = 1; while (first <= n && lines[first] ~ /^[[:space:]]*$/) first++
    last = n;  while (last >= first && lines[last] ~ /^[[:space:]]*$/) last--
    for (i = first; i <= last; i++) print lines[i]
  }' "$file")

if [ -z "$notes" ]; then
  echo "release-notes: no notes for $version in $file; add a '## $version' section before tagging" >&2
  exit 1
fi
printf '%s\n' "$notes"
