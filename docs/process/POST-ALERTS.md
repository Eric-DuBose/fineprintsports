# How a held, late or missed post reaches Eric

1. `social/watch.py` (workflow "Post watch") runs every 15 minutes and right after any posting workflow fails.
2. It keeps one GitHub issue open, "Posts at risk or missing", which names Eric. It closes when nothing is wrong.
3. New lines are also posted as a comment on the open pull request titled "Post alerts (keep open, do not merge)".
4. The project thread "Operations: Stop the daily missed posts" follows that pull request, reads each comment and tells Eric.

Closing, merging or renaming that pull request cuts step 4. The issue in step 2 keeps working, and the run prints a warning.
The code is `social/alert.py`. A red "Post watch" run means it found something; that is on purpose.
