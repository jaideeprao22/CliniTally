#!/usr/bin/env bash
# Newly collected registry history waits on the "collected" branch, which never deploys the website.
# The weekly refresh copies it into main, so any amount of collecting costs one deployment a week.
#   collected.sh restore         copy waiting history into this checkout
#   collected.sh save "message"  add this checkout's changed data/history files to the branch
set -euo pipefail
B=collected
get() { git fetch -q --depth=1 origin "+refs/heads/$B:refs/remotes/origin/$B"; }
if [ "$1" = restore ]; then
  get
  if [ -n "$(git ls-tree -r --name-only "origin/$B" -- data/history)" ]; then git archive "origin/$B" data/history | tar x; fi
  exit 0
fi
git add data/history
mapfile -t FILES < <(git -c core.quotepath=off diff --cached --name-only --diff-filter=AM -- data/history)
[ "${#FILES[@]}" -gt 0 ] || { echo "Nothing new"; exit 0; }
D=$(mktemp -d)
for try in 1 2 3 4 5 6 7 8; do
  get; git worktree add -q -f --detach "$D/w" "origin/$B"
  cp --parents "${FILES[@]}" "$D/w/"
  git -C "$D/w" add -A
  if git -C "$D/w" diff --cached --quiet; then echo "Already saved"; git worktree remove --force "$D/w"; exit 0; fi
  git -C "$D/w" commit -q -m "$2"
  if git -C "$D/w" push -q origin "HEAD:refs/heads/$B"; then echo "Saved to $B"; git worktree remove --force "$D/w"; exit 0; fi
  git worktree remove --force "$D/w"; sleep $((try * 5 + RANDOM % 10))
done
echo "Could not save to $B"; exit 1
