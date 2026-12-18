# 01d: TGF-core (NAME NUM NEG EVT, equal weights) on the UMR release and on our data

## Datasets (TGF-core [95 % sentence-bootstrap interval] and {95 % DOCUMENT-bootstrap interval}; F per category; V1 beside; speech as a diagnostic)
| graphs | sentences | TGF-core | NAME | NUM | NEG | EVT | V1 TGF | SAY F | SAY support | senses valid | roles valid | aspect | modal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| release gold | 414 | 0.844 [0.82, 0.866] {0.799, 0.869} | 0.88 | 0.853 | 0.813 | 0.834 | 0.824 | 0.791 | 0.66 | 0.934 | 0.996 | 0.574 | 0.283 |
| release gold, without the spoken narrative (file 0004) | 275 | 0.838 [0.811, 0.861] {0.787, 0.867} | 0.88 | 0.84 | 0.8 | 0.835 | 0.814 | 0.78 | 0.646 | 0.939 | 0.997 | 0.548 | 0.311 |
| project v1 | 2,271 | 0.828 [0.814, 0.84] {0.805, 0.847} | 0.885 | 0.71 | 0.84 | 0.889 | 0.839 | 0.906 | 0.875 | 1.0 | 1.0 | 0.987 | 0.933 |
| project v2 | 4,362 | 0.898 [0.892, 0.904] {0.887, 0.908} | 0.929 | 0.827 | 0.934 | 0.908 | 0.908 | 0.93 | 0.889 | 1.0 | 1.0 | 0.984 | 0.984 |
| project v2, documents shared with v1 | 2,303 | 0.904 [0.895, 0.912] {0.89, 0.916} | 0.929 | 0.845 | 0.937 | 0.908 | 0.913 | 0.931 | 0.888 | 1.0 | 1.0 | 0.985 | 0.985 |

## Differences (95 % interval)
- v2 - release gold (independent sentence bootstrap): [0.033, 0.078]
- v2 - v1 on 98 shared documents (same documents drawn): [0.064, 0.097]
- v1 - release gold (reported, not decisive): [-0.043, 0.01]
- v2 - release gold (independent DOCUMENT bootstrap): [0.026, 0.103]
- v1 - release gold (independent DOCUMENT bootstrap): [-0.051, 0.034]

## Injected errors on T-ours (drop of TGF-core at 5/10/25/50 %; interval at 25 %)
| operator | group | eligible | drops | CI at 25 % | Spearman |
|---|---|---|---|---|---|
| NAME-del | TGF-visible | 179 | 0.003 / 0.005 / 0.015 / 0.037 | [0.009, 0.021] | 1.0 |
| NAME-chg | TGF-visible | 179 | 0.005 / 0.011 / 0.030 / 0.061 | [0.021, 0.037] | 1.0 |
| NUM-chg | TGF-visible | 82 | 0.009 / 0.015 / 0.039 / 0.070 | [0.029, 0.058] | 1.0 |
| NUM-del | TGF-visible | 82 | 0.004 / 0.004 / 0.011 / 0.031 | [0.000, 0.019] | 0.949 |
| NEG-drop | TGF-visible | 24 | 0.011 / 0.016 / 0.036 / 0.073 | [0.011, 0.069] | 1.0 |
| NEG-add | TGF-visible | 306 | 0.053 / 0.091 / 0.164 / 0.235 | [0.122, 0.230] | 1.0 |
| EVT-rep | TGF-visible | 307 | 0.003 / 0.007 / 0.018 / 0.037 | [0.012, 0.023] | 1.0 |
| EVT-del | TGF-visible | 307 | 0.002 / 0.004 / 0.010 / 0.021 | [0.008, 0.013] | 1.0 |
| INS-NAME | TGF-visible | 311 | 0.005 / 0.009 / 0.021 / 0.039 | [0.015, 0.029] | 1.0 |
| INS-EVT | TGF-visible | 311 | 0.002 / 0.003 / 0.008 / 0.016 | [0.007, 0.010] | 1.0 |
| INS-NUM | TGF-visible | 311 | 0.014 / 0.028 / 0.061 / 0.105 | [0.038, 0.099] | 1.0 |
| ROLE-swap | TGF-blind | 217 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| ASPECT-chg | TGF-blind | 311 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| MODAL-chg | TGF-blind | 310 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| REWIRE | TGF-blind | 305 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| RENAME-vars | invariance | 311 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| REORDER | invariance | 311 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |

## Injected errors on T-release (drop of TGF-core at 5/10/25/50 %; interval at 25 %)
| operator | group | eligible | drops | CI at 25 % | Spearman |
|---|---|---|---|---|---|
| NAME-del | TGF-visible | 19 | 0.000 / 0.008 / 0.018 / 0.037 | [0.000, 0.064] | 1.0 |
| NAME-chg | TGF-visible | 19 | 0.002 / 0.013 / 0.038 / 0.072 | [0.003, 0.061] | 1.0 |
| NUM-chg | TGF-visible | 12 | 0.000 / 0.018 / 0.018 / 0.038 | [0.000, 0.033] | 0.949 |
| NUM-del | TGF-visible | 12 | 0.000 / 0.000 / 0.000 / 0.011 | [0.000, 0.000] | 0.775 |
| NEG-drop | TGF-visible | 17 | 0.008 / 0.003 / 0.033 / 0.053 | [0.000, 0.109] | 0.8 |
| NEG-add | TGF-visible | 57 | 0.014 / 0.027 / 0.049 / 0.090 | [0.006, 0.077] | 1.0 |
| EVT-rep | TGF-visible | 57 | 0.002 / 0.003 / 0.013 / 0.024 | [0.004, 0.022] | 1.0 |
| EVT-del | TGF-visible | 57 | 0.000 / -0.001 / 0.003 / 0.010 | [-0.001, 0.009] | 0.8 |
| INS-NAME | TGF-visible | 61 | 0.008 / 0.015 / 0.032 / 0.056 | [0.015, 0.052] | 1.0 |
| INS-EVT | TGF-visible | 61 | 0.002 / 0.003 / 0.007 / 0.014 | [0.004, 0.010] | 1.0 |
| INS-NUM | TGF-visible | 61 | 0.026 / 0.042 / 0.083 / 0.132 | [0.031, 0.162] | 1.0 |
| ROLE-swap | TGF-blind | 29 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| ASPECT-chg | TGF-blind | 57 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| MODAL-chg | TGF-blind | 56 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| REWIRE | TGF-blind | 60 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| RENAME-vars | invariance | 61 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |
| REORDER | invariance | 61 | 0.000 / 0.000 / 0.000 / 0.000 | [0.000, 0.000] | None |

## Decision rule (README 01d)
| criterion | holds |
|---|---|
| C1 v2 above release gold | True |
| C1 v2 above v1 on shared documents | True |
| C2 T-ours: operators with CI above 0 at 25 % (10 of 11) >= 9 | True |
| C2 T-release: operators with drop >= 0 at 25 % (11 of 11) >= 9 | True |
| C3 blind and invariance exactly 0 on both sets | True |
| C4 T-ours: Spearman >= 0.9 for 11 of 11 operators (>= 9) | True |

**Adopt TGF-core by the rule: True**
