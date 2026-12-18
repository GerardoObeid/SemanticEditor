# TGF-C and TGF-R on the latest data, by source (01af, 2026-12-17)

Rules 4.1, read only, no LLM calls. 'Before' = the snapshot taken at the start of today's review (archive `2026-12-17_review_lite/before_pilot`), same code, same grouping; it is not the earlier brief run (those groups were by dataset, not by source type). Intervals: document bootstrap (2,000 draws, seed 0). TGF-R = link F1 (through the alignments stored in the files), role plausibility, cue recall (profile umr-release); no combined score. Single seed; TGF-R is not validated by hand.

Script `latest_by_source.py`; numbers `latest_by_source.json`; per-sentence counts `latest_by_source_counts.npz`.

## v3 reviewed

| source | sent. | docs | TGF-C now [95%] | TGF-C before | NAME | NUM | NEG | EVT | link F1 now (before) | role now (before) | cue now (before) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 4,362 | 200 | 0.932 [0.924, 0.939] | 0.932 | 0.924 | 0.970 | 0.935 | 0.901 | 0.783 [0.773, 0.792] (0.782) | 0.971 (0.972) | 0.856 (0.856) |
| Cosmopedia how-to | 1,009 | 28 | 0.925 [0.888, 0.947] | 0.925 | 0.920 | 0.947 | 0.918 | 0.916 | 0.822 [0.809, 0.834] (0.822) | 0.978 (0.979) | 0.878 (0.878) |
| Cosmopedia stories | 655 | 28 | 0.906 [0.867, 0.931] | 0.906 | 0.931 | 0.895 | 0.879 | 0.920 | 0.805 [0.792, 0.818] (0.805) | 0.971 (0.972) | 0.788 (0.788) |
| TinyStories | 381 | 23 | 0.948 [0.923, 0.965] | 0.948 | 0.918 | 1.000 | 0.951 | 0.925 | 0.799 [0.777, 0.820] (0.799) | 0.976 (0.976) | 0.909 (0.909) |
| Wikipedia | 1,158 | 40 | 0.927 [0.904, 0.941] | 0.927 | 0.928 | 0.976 | 0.930 | 0.875 | 0.748 [0.727, 0.768] (0.748) | 0.966 (0.967) | 0.860 (0.860) |
| arXiv | 44 | 8 | 0.854 [0.426, 0.971] | 0.853 | 0.667 | 0.909 | 1.000 | 0.878 | 0.875 [0.849, 0.905] (0.867) | 0.990 (0.990) | 0.909 (0.909) |
| news | 1,115 | 73 | 0.935 [0.925, 0.943] | 0.935 | 0.919 | 0.967 | 0.966 | 0.890 | 0.763 [0.752, 0.775] (0.763) | 0.968 (0.968) | 0.862 (0.862) |

## expansion

| source | sent. | docs | TGF-C now [95%] | TGF-C before | NAME | NUM | NEG | EVT | link F1 now (before) | role now (before) | cue now (before) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 15,872 | 719 | 0.926 [0.922, 0.930] | 0.923 | 0.922 | 0.955 | 0.926 | 0.904 | 0.798 [0.793, 0.803] (0.796) | 0.978 (0.978) | 0.826 (0.823) |
| Cosmopedia how-to | 2,382 | 72 | 0.915 [0.880, 0.934] | 0.915 | 0.891 | 0.916 | 0.923 | 0.929 | 0.821 [0.815, 0.827] (0.820) | 0.980 (0.980) | 0.859 (0.856) |
| Cosmopedia stories | 2,708 | 111 | 0.912 [0.898, 0.923] | 0.906 | 0.952 | 0.892 | 0.887 | 0.917 | 0.801 [0.794, 0.807] (0.801) | 0.979 (0.980) | 0.791 (0.789) |
| TinyStories | 3,018 | 176 | 0.922 [0.885, 0.941] | 0.922 | 0.912 | 0.883 | 0.965 | 0.929 | 0.803 [0.794, 0.813] (0.803) | 0.977 (0.978) | 0.883 (0.883) |
| Wikipedia | 2,201 | 99 | 0.925 [0.915, 0.934] | 0.921 | 0.919 | 0.968 | 0.934 | 0.882 | 0.741 [0.729, 0.753] (0.740) | 0.963 (0.965) | 0.851 (0.851) |
| arXiv | 3,312 | 176 | 0.898 [0.880, 0.912] | 0.893 | 0.855 | 0.928 | 0.935 | 0.877 | 0.833 [0.827, 0.839] (0.831) | 0.986 (0.986) | 0.776 (0.776) |
| news | 2,251 | 85 | 0.930 [0.922, 0.937] | 0.928 | 0.931 | 0.969 | 0.926 | 0.896 | 0.749 [0.738, 0.760] (0.746) | 0.968 (0.969) | 0.839 (0.830) |

## Reading

- Today's corrections barely move the metrics: expansion TGF-C 0.923 to 0.926, v3 0.932 to 0.932; link F1 +0.002 and +0.001. They fix roles, particles, duplicates and order, which TGF-C does not see by design and TGF-R sees only coarsely.
- Lowest sources, expansion: arXiv TGF-C 0.898 (names 0.855: 140 text names not found in 3,312 sentences, 21 of them in one citation list d1023-s012; cue recall 0.776); Cosmopedia stories NUM 0.892 and NEG 0.887, cue recall 0.791; Wikipedia and news have the lowest link F1 (0.741, 0.749) and events 0.88-0.90.
- v3 arXiv (8 documents, 44 sentences) has an interval of [0.43, 0.97]: no conclusion.
- Examples. arXiv names: d1023-s012 (citation list, 21 author names missed), d1002-s035 (Africa, Asia, Latin America missed), d0657-s003 (NP-hard / Steiner). Stories numbers unsupported by the text: d0766-s004 ("multiplying twenty hundred one, two, three, four, and five": spelled-out numbers written as graph numbers), d0739-s005 (fractions "minus five sixths ... thirty-two forty-fifths"), d0760-s007 (a number node for a sentence without numerals). Stories negations missed: d0255-s020 ("isn't that wonderful", negation in a tag question), d0803-s005 ("none other than").
- Several of these are metric limits (citation lists, spelled-out numbers), not graph errors; I did not read the graphs in detail. TGF-C had no signal for noisy documents (REPORT_review_doc.md), so these per-source differences say where the metric disagrees, not where the graphs are wrong.

Regeneration: the per-sentence counts (`latest_by_source_counts.npz`) and `review_meta.json` are not kept in the repository; run `latest_by_source.py` and `review_counts.py` (they read the review archive from `$SEMPROJ_ARCHIVE`, default `~/Desktop/SEMPROJ_archive`).
