# 01b: weights

## Weights by pool
| pool | NAME | NUM | NEG | EVT | SAY | max deviation from frozen |
|---|---|---|---|---|---|---|
| frozen | 0.141 | 0.204 | 0.312 | 0.041 | 0.302 | 0 |
| pooled (release+v1+v2) | 0.141 | 0.204 | 0.312 | 0.041 | 0.302 | 0.001 |
| v2 | 0.134 | 0.206 | 0.318 | 0.041 | 0.300 | 0.007 |
| v1 | 0.149 | 0.197 | 0.311 | 0.037 | 0.306 | 0.008 |
| release gold | 0.184 | 0.221 | 0.259 | 0.050 | 0.287 | 0.053 |
| release without file 0004 | 0.171 | 0.218 | 0.274 | 0.056 | 0.281 | 0.038 |
| T-ours | 0.129 | 0.199 | 0.319 | 0.038 | 0.316 | 0.014 |
| T-release | 0.194 | 0.241 | 0.222 | 0.051 | 0.292 | 0.090 |
| pooled, negation sentences x2 | 0.146 | 0.215 | 0.287 | 0.043 | 0.309 | 0.025 |
| pooled, negation sentences x0.5 | 0.137 | 0.197 | 0.330 | 0.039 | 0.296 | 0.018 |
| 200 document halves | 0.141 (sd 0.006) | 0.204 (sd 0.007) | 0.312 (sd 0.006) | 0.040 (sd 0.003) | 0.302 (sd 0.005) | 0.018 |

Pooled weights vs `full.json`: max difference 0.0005.

## TGF of the three datasets under each weight set
| weights | release gold | v1 | v2 | order release<v1<v2 |
|---|---|---|---|---|
| pooled (release+v1+v2) | 0.803 | 0.822 | 0.884 | True |
| v2 | 0.803 | 0.822 | 0.884 | True |
| v1 | 0.804 | 0.825 | 0.886 | True |
| release gold | 0.805 | 0.82 | 0.88 | True |
| release without file 0004 | 0.805 | 0.82 | 0.881 | True |
| T-ours | 0.802 | 0.824 | 0.885 | True |
| T-release | 0.805 | 0.817 | 0.876 | True |
| pooled, negation sentences x2 | 0.803 | 0.821 | 0.882 | True |
| pooled, negation sentences x0.5 | 0.804 | 0.823 | 0.886 | True |
| frozen (full.json) | 0.803 | 0.823 | 0.884 | True |
| equal | 0.813 | 0.827 | 0.881 | True |

## Operator ranking (drop at 25 %, T-ours) vs frozen weights
| weights | Spearman |
|---|---|
| pooled (release+v1+v2) | 1.0 |
| v2 | 1.0 |
| v1 | 0.99 |
| release gold | 0.984 |
| release without file 0004 | 0.984 |
| T-ours | 0.988 |
| T-release | 0.978 |
| pooled, negation sentences x2 | 0.993 |
| pooled, negation sentences x0.5 | 0.99 |
| frozen (full.json) | 1.0 |
| equal | 0.974 |

## Adaptive vs fixed vs equal (injected errors, T-ours, 25 %)
| weights | mean relative drop | operators whose drop CI is above 0 |
|---|---|---|
| adaptive (T-ours text anchors) | 0.0561 | 12 of 13 |
| fixed (frozen) | 0.0556 | 12 of 13 |
| equal | 0.0439 | 12 of 13 |

## A whole category removed (frozen weights)
| operator | category | original geo / arith | removed geo / arith | F of category |
|---|---|---|---|---|
| NEG-drop | NEG | 0.88 / 0.8821 | 0.589 / 0.6841 | 0.2424 |
| NAME-del | NAME | 0.88 / 0.8821 | 0.83 / 0.8393 | 0.5977 |
| SAY-del | SAY | 0.88 / 0.8821 | 0.39 / 0.6137 | 0.0645 |
| NUM-del | NUM | 0.88 / 0.8821 | 0.805 / 0.8269 | 0.5 |

## Spread of TGF over random subsets of v2 (200 subsets each)
| sentences | 95 % half-width | mean NEG anchors |
|---|---|---|
| 25 | 0.2916 | 2.7 |
| 50 | 0.1026 | 5.1 |
| 100 | 0.0576 | 10.8 |
| 200 | 0.038 | 21.6 |
| 500 | 0.0233 | 53.4 |
| 1000 | 0.0141 | 107.9 |

Smallest subset with half-width <= 0.02: 1000 sentences.

## Verdict (rule in README, fixed before the run)
- weights stable: False
- operator ranking stable: True
- **only for comparisons inside one study (weights from the compared sets); report per-category F**
