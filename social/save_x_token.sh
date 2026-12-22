#!/usr/bin/env bash
# Save X's rotated, single-use refresh token (first non-empty file given), so the next posting job signs in with it.
# Needs GH_TOKEN (the GH_PAT secret) and GITHUB_REPOSITORY.
# Two copies, because GitHub reads repository secrets when a run is QUEUED but environment secrets when the job STARTS:
#   X_REFRESH_TOKEN_FRESH  in the "social-post" environment: always the newest, even for a job that waited in line
#   X_REFRESH_TOKEN        in the repository: the fallback
# post.x_token tries the fresh one first. The environment copy needs "Environments: write" on the GH_PAT token; until it
# has that, only the repository copy is saved and posting works as before (a job that signs in with a used token retries).
#   save_x_token.sh --check   proves the save works, with a harmless value; post.py runs it before it uses the old code
set -uo pipefail
if [ "${1:-}" = --check ]; then
  for n in 1 2 3; do
    date -u | gh secret set X_SAVE_CHECK --repo "$GITHUB_REPOSITORY" && { echo "Saving X's code works."; exit 0; }
    sleep $((n * 3))
  done
  echo "::error::a test save to the repository secrets failed: X was not touched"; exit 1
fi
for F in "$@"; do
  [ -s "$F" ] || continue
  gh secret set X_REFRESH_TOKEN_FRESH --env social-post --repo "$GITHUB_REPOSITORY" < "$F" 2> /dev/null \
    && echo "Fresh X token saved to the social-post environment." \
    || echo "::warning::X token not saved to the social-post environment: give GH_PAT the Environments (read and write) permission"
  for n in 1 2 3; do
    gh secret set X_REFRESH_TOKEN --repo "$GITHUB_REPOSITORY" < "$F" && { echo "X token rotated and saved."; exit 0; }
    sleep $((n * 3))
  done
  echo "::error::could not save X's new refresh token"; exit 1
done
echo "No new X token to save."
