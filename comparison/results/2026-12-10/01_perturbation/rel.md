# 01g REL acceptance tests

## T-ours (311 sentences)
gold: link {'R': np.float64(0.629), 'S': np.float64(0.72), 'F': np.float64(0.672), 'present': True}, role agreement 0.987
word list (cheap): link {'R': np.float64(0.194), 'S': np.float64(0.352), 'F': np.float64(0.25), 'present': True}, role None
v2 adapter parse: link {'R': np.float64(0.624), 'S': np.float64(0.718), 'F': np.float64(0.668), 'present': True}, role 0.99; R5 Spearman link-F vs Smatch per sentence 0.175

| operator | eligible | link drop 25 % [CI] | role drop 25 % [CI] | link drop 50 % | role drop 50 % |
|---|---|---|---|---|---|
| ROLE-swap | 217 | 0.0 [0.0, 0.0] | 0.0848 [0.0563, 0.1293] | 0.0 | 0.1697 |
| REWIRE | 305 | 0.01 [0.005, 0.016] | 0.0005 [-0.0064, 0.0085] | 0.021 | 0.0009 |
| RENAME-vars | 311 | 0.0 [-0.001, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |
| REORDER | 311 | 0.001 [-0.001, 0.004] | 0.0025 [-0.0002, 0.0088] | 0.002 | 0.005 |
| EVT-del | 307 | 0.029 [0.024, 0.035] | 0.004 [0.0, 0.0093] | 0.057 | 0.006 |
| NAME-del | 179 | 0.006 [0.001, 0.01] | 0.0004 [0.0, 0.0007] | 0.012 | 0.0006 |
| NEG-drop | 24 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |
| ASPECT-chg | 311 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |

## T-release (61 sentences)
gold: link {'R': np.float64(0.512), 'S': np.float64(0.699), 'F': np.float64(0.591), 'present': True}, role agreement 0.946
word list (cheap): link {'R': np.float64(0.177), 'S': np.float64(0.434), 'F': np.float64(0.252), 'present': True}, role None

| operator | eligible | link drop 25 % [CI] | role drop 25 % [CI] | link drop 50 % | role drop 50 % |
|---|---|---|---|---|---|
| ROLE-swap | 29 | 0.0 [0.0, 0.0] | 0.0541 [0.0, 0.1515] | 0.0 | 0.0811 |
| REWIRE | 60 | 0.009 [0.002, 0.019] | 0.0015 [0.0, 0.0058] | 0.022 | 0.0015 |
| RENAME-vars | 61 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |
| REORDER | 61 | 0.002 [-0.003, 0.008] | 0.0015 [0.0, 0.0067] | 0.013 | -0.0263 |
| EVT-del | 57 | 0.027 [0.012, 0.049] | 0.0015 [0.0, 0.0069] | 0.047 | 0.0084 |
| NAME-del | 19 | 0.013 [0.0, 0.034] | 0.0 [0.0, 0.0] | 0.02 | 0.0015 |
| NEG-drop | 17 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |
| ASPECT-chg | 57 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 |

