# Game of the Night thread test

Eric said yes on Dec 24 2026. Plan and measures: https://claude.ai/artifact/NMpLRUZUvwCXftucbGVMQd. Look approved Dec 24 (mockup in project files, gotn-thread-test/).

- Thread days: NHL Dec 30, Jan 1, Jan 3 ... every second day, last one Jan 25 (the test ends Jan 26). NBA starts Jan 6. The other days post the old way, so the two can be compared. All dates and switches are constants at the top of `social/gotn_thread.py`.
- On a thread day the Game of the Night recap replies under that game's preview on X and Bluesky. If the preview never went out on a platform, the recap posts on its own there, so a recap is never lost.
- The preview carries one question line above the hashtags. For the first two weeks Eric approves each day's question: the desk writes `graphics/gotn/<date>.json` as `{"game": "AWY@HOM", "question": "...?"}`, Eric okays it, and `"approved": "Eric, <date>"` is added. No approved question, or one that is unreadable, has a link or @-tag, names a pick or the model, names a different game, or would not fit, means the preview posts without one. If the reply under the preview fails, the recap posts on its own.
- No links in thread posts (X charges $0.20 for a post with a URL).
- Measure from the Tuesday audience scoreboard (`social/audience.py`): views, replies, likes, reposts on the Game of the Night posts, plus weekly views and followers. Reviews Jan 5, 12, 19, 26. Recaps posted as a reply have their own row, "NHL recap in a thread" (Eric, Jan 1 2027); our own reply is not counted among the replies on the preview.
