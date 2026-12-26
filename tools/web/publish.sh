#!/usr/bin/env bash
# Puts the version made by tools/web/build.sh online, by pushing it to the gh-pages branch.
set -euo pipefail
cd "$(dirname "$0")/../.."
site=$PWD/.shots/web/site
[ -f "$site/index.html" ] || { echo "Run tools/web/build.sh first" >&2; exit 1; }
touch "$site/.nojekyll"
git fetch -q origin gh-pages
work=$(mktemp -d); trap 'rm -rf "${work:?}"' EXIT
export GIT_INDEX_FILE=$work/index
(cd "$site" && git --git-dir="$OLDPWD/.git" --work-tree="$site" add -A -f .)
tree=$(git --work-tree="$site" write-tree)
commit=$(git commit-tree "$tree" -p origin/gh-pages -m "Update the browser version, from $(git rev-parse --short HEAD)" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
git push origin "$commit:refs/heads/gh-pages"
