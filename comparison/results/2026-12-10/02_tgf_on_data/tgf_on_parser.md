# 02: TGF-core (rules 1.1) of the v2 adapter's parse of T-ours (311 sentences, 18 documents)

- parser TGF-core **0.842** [0.791, 0.878] (document bootstrap); gold of the same sentences 0.888 [0.842, 0.917]; unreadable predictions 3

| category | text anchors | parser F (R / S) | gold F |
|---|---|---|---|
| NAME | 274 | 0.844 (0.814 / 0.876) | 0.901 |
| NUM | 119 | 0.846 (0.832 / 0.861) | 0.87 |
| NEG | 29 | 0.787 (0.828 / 0.75) | 0.877 |
| EVT | 798 | 0.893 (0.841 / 0.952) | 0.903 |

validity parser {'senses': 0.968, 'roles': 0.985}, completeness {'aspect': 0.983, 'modal': 0.983}

sentence level: {'defined': 311, 'perfect': 143, 'below_0.5': 63}

| document | sentences | parser | gold |
|---|---|---|---|
| d0020 | 16 | 0.027 | 0.031 |
| d0036 | 30 | 0.917 | 0.926 |
| d0059 | 10 | 0.738 | 0.895 |
| d0105 | 10 | 0.0 | 0.001 |
| d0130 | 43 | 0.728 | 0.831 |
| d0163 | 26 | 0.029 | 0.929 |
| d0171 | 5 | 0.746 | 0.746 |
| d0177 | 15 | 0.932 | 0.935 |
| d0209 | 19 | 0.878 | 0.865 |
| d0213 | 10 | 0.86 | 0.9 |
| d0215 | 12 | 0.028 | 0.028 |
| d0217 | 22 | 0.029 | 0.028 |
| d0265 | 12 | 0.758 | 0.885 |
| d0271 | 16 | 0.794 | 0.863 |
| d0295 | 36 | 0.915 | 0.941 |
| d0306 | 11 | 0.932 | 0.946 |
| d0320 | 9 | 0.937 | 0.917 |
| d0361 | 9 | 0.024 | 0.024 |

**Read the per-document column with care.** Documents of 5 to 40 sentences often have 1 or 2 anchors in a category (one number, one name). One mismatch there makes that category's F zero and the geometric mean drops the whole document to about 0.03, even for the GOLD graph (d0020: the graph has a number the text lacks; d0105: 2 text names, none in the graph; d0217: 1 text number not matched). Those rows show small-count instability, not low quality. Corpus-level and per-category numbers are the ones to use.
