[![competition](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/goodghost1/news-image-20261127-entry/rank.svg)](https://make.fun/bounty/news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/goodghost1/news-image-20261127-entry/reward.svg)](https://make.fun/bounty/news-image-20261127)

# The World Today — 39 Dated Stories, 7 Regions, 15 Vector Scenes, UTC Timeline & Date-Check Audit

One image summing up the world's news of Friday 27 November 2026:
39 dated stories, every one verified to that day, drawn as a newspaper
front page — 3 heroes, 12 illustrated stories each with a stat chip and
a numbered pin on the world map, a region bar, a UTC timeline, the day
in numbers, and a date-check audit of what was excluded.

`main.py` only validates the pre-rendered `entry.png` (1024×1024, ≤1 MiB,
every PNG chunk CRC-checked) and copies it to the output directory. It
never draws, downloads, or regenerates anything, so a run on the
grader's read-only copy produces exactly the shipped bytes.
