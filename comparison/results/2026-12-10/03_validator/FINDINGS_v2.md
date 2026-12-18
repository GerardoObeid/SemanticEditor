# Technical findings in dataset/data/v2 (read-only analysis; v2 was not edited)

Source: official UFAL validator (experiment 03) on the 4,362 sentences of 200 documents, a meaning-direction cycle analysis, and a reading of candidate number/date misses. Full per-sentence list: `findings_v2.json` (fields: doc_id, sent_id, node, concept, what, rule, fix, confidence).

| type | findings | confident | needs a human decision |
|---|---|---|---|
| cycle-real | 61 | 0 | 61 |
| cycle-validator-artefact | 105 | 105 | 0 |
| date-omitted | 4 | 1 | 3 |
| date-time | 1 | 1 | 0 |
| missing-aspect | 33 | 0 | 33 |
| number-omitted | 2 | 0 | 2 |
| repeated-relation | 28 | 0 | 28 |
| skipped-op | 3 | 3 | 0 |
| unexpected-value:ARGn-literal | 15 | 0 | 15 |
| unexpected-value:li | 4 | 0 | 4 |
| unexpected-value:timezone | 6 | 6 | 0 |
| unexpected-value:weekday | 1 | 1 | 0 |
| unknown-node-id | 49 | 49 | 0 |

## cycle-real (61)
Rule: N1 (one rooted tree) and the validator's cycle check; the guidelines have no explicit rule for a clause that modifies a coordination and also takes it as an argument

Patterns: :ARG0 + :purpose x13; :ARG1 + :condition x9; :ARG1 + :manner x7; :ARG1 + :temporal x7; :ARG0 + :cause x3; :ARG0 + :condition x3; :ARG0 + :topic x2; :ARG0 + :mod + :op1 x1; :ARG1 + :mod + :place x1; :ARG1 + :mod + :op2 x1; :ARG1 + :mod + :possessor x1; :ARG1 + :mod x1; :ARG1 + :manner + :op1 x1; :ARG0 + :ARG1 + :op1 x1; :ARG1 + :place x1; :ARG1 + :mod + :op1 x1; :ARG1 + :manner + :op2 x1; :ARG1 + :purpose x1; :ARG2 + :mod + :op1 x1; :op1 + :temporal x1; :ARG1 + :source x1; :ARG2 + :manner x1; :ARG2 + :concession x1; :ARG0 + :manner x1

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0039-s036 | s36o (or) | the graph loops in its meaning direction: or(s36o) :condition allow-01(s36a) :ARG1 -> or | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0051-s008 | s8a4 (area) | the graph loops in its meaning direction: area(s8a4) :mod and(s8a5) :op1 leak-01(s8l) :ARG0 -> area | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0063-s021 | s21a3 (act-02) | the graph loops in its meaning direction: act-02(s21a3) :manner impulsive-01(s21i) :ARG1 -> act-02 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0064-s002 | s2r (represent-01) | the graph loops in its meaning direction: represent-01(s2r) :purpose facilitate-01(s2f) :ARG0 -> represent-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0090-s009 | s9r (rub-01) | the graph loops in its meaning direction: rub-01(s9r) :cause happy-01(s9h) :ARG0 -> rub-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0091-s004 | s4r (refer-03) | the graph loops in its meaning direction: refer-03(s4r) :temporal necessary-02(s4n) :ARG1 -> refer-03 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0091-s038 | s38r (revisit-01) | the graph loops in its meaning direction: revisit-01(s38r) :temporal need-01(s38n) :ARG1 -> revisit-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0108-s002 | s2g (guide) | the graph loops in its meaning direction: guide(s2g) :purpose help-01(s2h) :ARG0 -> guide | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0110-s012 | s12s (space-01) | the graph loops in its meaning direction: space-01(s12s) :condition depend-01(s12d2) :ARG0 -> space-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0110-s031 | s31s (stitch-01) | the graph loops in its meaning direction: stitch-01(s31s) :manner close-10(s31c) :ARG1 -> stitch-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0113-s008 | s8r (restaurant) | the graph loops in its meaning direction: restaurant(s8r) :mod assume-02(s8a) :ARG1 dine-01(s8d3) :place -> restaurant | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0114-s014 | s14o (observe-01) | the graph loops in its meaning direction: observe-01(s14o) :condition need-01(s14n) :ARG1 -> observe-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0114-s017 | s17c (contrast-91) | the graph loops in its meaning direction: contrast-91(s17c) :condition depend-01(s17d2) :ARG0 -> contrast-91 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0118-s002 | s2s (step) | the graph loops in its meaning direction: step(s2s) :purpose help-01(s2h) :ARG0 -> step | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0127-s015 | s15a (alert-01) | the graph loops in its meaning direction: alert-01(s15a) :temporal follow-01(s15f) :ARG1 -> alert-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0128-s004 | s4n2 (nonlinearity) | the graph loops in its meaning direction: nonlinearity(s4n2) :mod or(s4o2) :op2 resemble-01(s4r) :ARG1 -> nonlinearity | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0140-s024 | s24r (repeat-01) | the graph loops in its meaning direction: repeat-01(s24r) :condition need-01(s24n) :ARG1 -> repeat-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0140-s030 | s30r2 (resort-01) | the graph loops in its meaning direction: resort-01(s30r2) :condition necessary-02(s30n) :ARG1 -> resort-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0140-s037 | s37s (schedule-01) | the graph loops in its meaning direction: schedule-01(s37s) :condition depend-01(s37d) :ARG0 -> schedule-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0148-s005 | s5s (see-01) | the graph loops in its meaning direction: see-01(s5s) :manner have-degree-91(s5h) :ARG1 -> see-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0150-s029 | s29d (discuss-01) | the graph loops in its meaning direction: discuss-01(s29d) :condition possible-01(s29p2) :ARG1 -> discuss-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0167-s016 | s16m (man) | the graph loops in its meaning direction: man(s16m) :mod match-01(s16m2) :ARG1 ambition(s16a) :possessor -> man | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0180-s028 | s28t (truck) | the graph loops in its meaning direction: truck(s28t) :mod drive-01(s28d2) :ARG1 -> truck | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0181-s020 | s20d (drink-01) | the graph loops in its meaning direction: drink-01(s20d) :temporal close-10(s20c) :ARG1 -> drink-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0184-s062 | s62f2 (flower) | the graph loops in its meaning direction: flower(s62f2) :manner irrespective(s62i2) :op1 have-place-91(s62h) :ARG1 -> flower | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0193-s020 | s20p (partnership) | the graph loops in its meaning direction: partnership(s20p) :purpose create-01(s20c) :ARG0 -> partnership | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0210-s009 | s9b (burn-01) | the graph loops in its meaning direction: burn-01(s9b) :ARG1 and(s9a) :op1 reduce-01(s9r) :ARG0 -> burn-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0218-s019 | s19o (opt-01) | the graph loops in its meaning direction: opt-01(s19o) :cause add-02(s19a) :ARG0 -> opt-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0218-s024 | s24c (consult-01) | the graph loops in its meaning direction: consult-01(s24c) :condition need-01(s24n) :ARG1 -> consult-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0225-s002 | s2s (software) | the graph loops in its meaning direction: software(s2s) :purpose manage-01(s2m) :ARG0 -> software | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0225-s014 | s14l (leak-01) | the graph loops in its meaning direction: leak-01(s14l) :temporal follow-01(s14f) :ARG1 -> leak-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0232-s006 | s6c2 (coalition) | the graph loops in its meaning direction: coalition(s6c2) :purpose counter-01(s6c3) :ARG0 -> coalition | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0235-s006 | s6w (whisper-01) | the graph loops in its meaning direction: whisper-01(s6w) :manner like-04(s6l) :ARG1 -> whisper-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0238-s011 | s11s (semi-final) | the graph loops in its meaning direction: semi-final(s11s) :place away-00(s11a) :ARG1 -> semi-final | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0275-s004 | s4s (standard) | the graph loops in its meaning direction: standard(s4s) :purpose compete-01(s4c3) :ARG0 -> standard | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0282-s002 | s2s (split-01) | the graph loops in its meaning direction: split-01(s2s) :manner by-00(s2b) :ARG1 -> split-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0291-s029 | s29a2 (atmosphere) | the graph loops in its meaning direction: atmosphere(s29a2) :mod and(s29a3) :op1 support-01(s29s2) :ARG1 -> atmosphere | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0291-s031 | s31a (approach-02) | the graph loops in its meaning direction: approach-02(s31a) :manner and(s31a3) :op2 direct-02(s31d2) :ARG1 -> approach-02 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0291-s041 | s41b (balance-01) | the graph loops in its meaning direction: balance-01(s41b) :purpose maintain-01(s41m) :ARG1 -> balance-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0294-s035 | s35u (use-01) | the graph loops in its meaning direction: use-01(s35u) :condition need-01(s35n) :ARG1 -> use-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0295-s011 | s11l (log-01) | the graph loops in its meaning direction: log-01(s11l) :condition necessary-02(s11n) :ARG1 -> log-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0305-s004 | s4f (formality) | the graph loops in its meaning direction: formality(s4f) :purpose uphold-01(s4u) :ARG0 -> formality | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0309-s020 | s20s (share-01) | the graph loops in its meaning direction: share-01(s20s) :cause spread-03(s20s2) :ARG0 -> share-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0314-s002 | s2t (truce) | the graph loops in its meaning direction: truce(s2t) :purpose allow-01(s2a2) :ARG0 -> truce | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0314-s013 | s13d (dominate-01) | the graph loops in its meaning direction: dominate-01(s13d) :temporal want-01(s13w) :ARG1 -> dominate-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0325-s002 | s2p2 (plan) | the graph loops in its meaning direction: plan(s2p2) :purpose help-01(s2h) :ARG0 -> plan | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0340-s019 | s19s (shoot-01) | the graph loops in its meaning direction: shoot-01(s19s) :purpose cause-01(s19c2) :ARG0 -> shoot-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0345-s021 | s21c (communicate-01) | the graph loops in its meaning direction: communicate-01(s21c) :manner have-degree-91(s21h) :ARG1 -> communicate-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0349-s002 | s2p3 (person) | the graph loops in its meaning direction: person(s2p3) :mod or(s2o) :op1 unavailable-01(s2u) :ARG2 -> person | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0349-s012 | s12c (consult-01) | the graph loops in its meaning direction: consult-01(s12c) :condition need-01(s12n) :ARG1 -> consult-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0350-s023 | s23h (hop-01) | the graph loops in its meaning direction: hop-01(s23h) :temporal initiate-01(s23i) :temporal simultaneous(s23s3) :op1 -> hop-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0351-s041 | s41i (insistent-00) | the graph loops in its meaning direction: insistent-00(s41i) :source write-01(s41w2) :ARG1 -> insistent-00 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0351-s081 | s81p2 (pass-03) | the graph loops in its meaning direction: pass-03(s81p2) :temporal follow-01(s81f) :ARG1 -> pass-03 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0355-s014 | s14c (create-01) | the graph loops in its meaning direction: create-01(s14c) :manner promise-01(s14p3) :ARG2 -> create-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0358-s029 | s29d (diminish-01) | the graph loops in its meaning direction: diminish-01(s29d) :concession ignorant-02(s29i) :ARG2 -> diminish-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0373-s001 | s1p2 (post) | the graph loops in its meaning direction: post(s1p2) :topic ask-02(s1a) :ARG0 -> post | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0373-s006 | s6d (do-02) | the graph loops in its meaning direction: do-02(s6d) :manner correct-02(s6c2) :ARG1 -> do-02 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0373-s020 | s20s (series) | the graph loops in its meaning direction: series(s20s) :topic recap-01(s20r) :ARG0 -> series | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0435-s073 | s73o2 (overpower-01) | the graph loops in its meaning direction: overpower-01(s73o2) :manner cause-01(s73c) :ARG0 -> overpower-01 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0455-s057 | s57s (shut_down-05) | the graph loops in its meaning direction: shut_down-05(s57s) :purpose prevent-01(s57p) :ARG0 -> shut_down-05 | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |
| d0455-s070 | s70s2 (service) | the graph loops in its meaning direction: service(s70s2) :purpose broadcast-01(s70b) :ARG0 -> service | needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first) | needs human decision |

## cycle-validator-artefact (105)
Rule: none broken (R4 prescribes the inverse role)

No fix needed; listed in the JSON only. Sentences: d0011-s022, d0017-s006, d0020-s016, d0028-s006, d0036-s006, d0043-s009, d0045-s001, d0053-s006, d0053-s007, d0053-s010, d0059-s007, d0061-s010, d0073-s003, d0073-s018, d0073-s021, d0074-s017, d0076-s007, d0081-s001, d0081-s007, d0091-s001, d0097-s003, d0115-s007, d0117-s006, d0117-s008, d0120-s007, d0122-s003, d0130-s015, d0141-s006, d0142-s009, d0146-s004, d0151-s001, d0158-s027, d0158-s050, d0167-s025, d0170-s002, d0170-s011, d0180-s020, d0180-s029, d0184-s044, d0187-s003, d0192-s004, d0198-s002, d0198-s003, d0198-s005, d0199-s007, d0201-s010, d0202-s018, d0213-s002, d0214-s005, d0215-s001, d0217-s001, d0218-s015, d0218-s023, d0225-s003, d0226-s029, d0226-s031, d0226-s034, d0235-s005, d0251-s013, d0257-s012, d0262-s029, d0266-s014, d0270-s001, d0270-s005, d0276-s018, d0277-s001, d0286-s018, d0294-s028, d0296-s008, d0296-s020, d0306-s006, d0310-s005, d0310-s020, d0310-s031, d0314-s010, d0328-s011, d0328-s020, d0329-s005, d0332-s006, d0334-s008, d0345-s017, d0349-s022, d0349-s034, d0351-s033, d0351-s067, d0357-s006, d0357-s008, d0358-s002, d0360-s029, d0369-s002, d0376-s024, d0380-s004, d0380-s020, d0390-s025, d0390-s031, d0390-s046, d0390-s047, d0435-s009, d0455-s034, d0459-s010, d0459-s049, d0467-s014, d0467-s031, d0467-s080, d0467-s090

## date-omitted (4)
Rule: completeness (a stated year is annotated)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0455-s089 |  | the text starts with 'In 2007' and the graph has no date for it | add a :temporal date-entity :year 2007 | confident the year is missing; placement needs the annotator |
| d0036-s024 |  | the text names 2022 (the hearing) and the graph only has 2021 | check and add :year 2022 if the sentence states it | needs human decision |
| d0076-s010 |  | the text mentions 2015 and the graph only has 2014 | check and add 2015 | needs human decision |
| d0082-s001 |  | the text gives a 2010 date that the graph lacks | check and add 2010 | needs human decision |

## date-time (1)
Rule: C27 (:time is a 24-hour value)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0053-s032 |  | the text says 8:40 p.m.; the graph writes :time "08:40" | change :time "08:40" to :time "20:40" | confident |

## missing-aspect (33)
Rule: A3 (every event carries exactly one :aspect)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0011-s022 | s22f (favorite) | event node s22f (favorite) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0064-s006 | s6p2 (position) | event node s6p2 (position) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0082-s007 | s7a2 (artist) | event node s7a2 (artist) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0091-s026 | s26a3 (along) | event node s26a3 (along) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0108-s024 | s24c (contradiction) | event node s24c (contradiction) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0108-s024 | s24d (discordance) | event node s24d (discordance) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0118-s004 | s4q (question) | event node s4q (question) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0148-s004 | s4w (wow) | event node s4w (wow) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0184-s059 | s59a2 (ability) | event node s59a2 (ability) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0243-s029 | s29w (work) | event node s29w (work) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0246-s016 | s16f2 (favorite) | event node s16f2 (favorite) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0246-s018 | s18f2 (favorite) | event node s18f2 (favorite) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0247-s007 | s7r (relationship) | event node s7r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0276-s010 | s10i (initiative) | event node s10i (initiative) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0285-s036 | s36r (relationship) | event node s36r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0286-s021 | s21c2 (commitment) | event node s21c2 (commitment) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0286-s026 | s26b (bond) | event node s26b (bond) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0291-s016 | s16r (reason) | event node s16r (reason) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0294-s006 | s6a2 (available) | event node s6a2 (available) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0309-s018 | s18b (between) | event node s18b (between) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0346-s010 | s10r (relationship) | event node s10r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0350-s004 | s4p (present) | event node s4p (present) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0350-s021 | s21p2 (potential) | event node s21p2 (potential) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0351-s006 | s6r (relationship) | event node s6r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0351-s010 | s10r (relationship) | event node s10r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0358-s032 | s32r (relationship) | event node s32r (relationship) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0360-s032 | s32b (below) | event node s32b (below) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0371-s001 | s1a (action) | event node s1a (action) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0435-s021 | s21e (example) | event node s21e (example) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0435-s059 | s59c (consequence) | event node s59c (consequence) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0455-s012 | s12a (activity) | event node s12a (activity) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0455-s043 | s43a3 (against) | event node s43a3 (against) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |
| d0455-s061 | s61e (economic) | event node s61e (economic) has no :aspect (it has an incoming inverse role, so it is an event) | add :aspect by the A5 procedure (an annotator picks the value) | needs human decision |

## number-omitted (2)
Rule: completeness (a stated number is annotated, C30)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0247-s011 |  | 'the two countries' has no quantity in the graph | check: add :quant 2 on the entity or leave if the coordination carries it | needs human decision |
| d0091-s026 |  | 'two intersections' has no quantity in the graph | check: add :quant 2 | needs human decision |

## repeated-relation (28)
Rule: N3 covers only identical triples; the validator and UMR allow each role once per node

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0039-s012 | s12s (stand_out-06) | node s12s (stand_out-06) has :ARG1 twice, towards s12p2 (pattern) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0053-s004 | s4a2 (accompany-01) | node s4a2 (accompany-01) has :ARG1 twice, towards s4p (person) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0059-s007 | s7s (support-01) | node s7s (support-01) has :ARG1 twice, towards s7p (person) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0091-s026 | s26a3 (along) | node s26a3 (along) has :ARG1 twice, towards s26i2 (intersection) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0118-s012 | s12l (look-01) | node s12l (look-01) has :ARG1 twice, towards s12t2 (thing) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0156-s008 | s8c (consider-01) | node s8c (consider-01) has :ARG1 twice, towards s8c2 (continue-01) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0184-s051 | s51u (use-01) | node s51u (use-01) has :ARG1 twice, towards s51c (criterion) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0193-s004 | s4i (involve-01) | node s4i (involve-01) has :ARG1 twice, towards s4c (child) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0193-s005 | s5c (contain-01) | node s5c (contain-01) has :ARG1 twice, towards s5a (and) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0226-s018 | s18d2 (deem-01) | node s18d2 (deem-01) has :ARG1 twice, towards s18u (unacceptable) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0226-s031 | s31f (feel-01) | node s31f (feel-01) has :ARG1 twice, towards s31a2 (and) and s31c (confident) and s31c2 (comfortable) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0264-s001 | s1p3 (play-02) | node s1p3 (play-02) has :ARG1 twice, towards s1m (midfielder) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0266-s024 | s24d (discover-01) | node s24d (discover-01) has :ARG1 twice, towards s24b (break-02) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0276-s010 | s10c (cause-01) | node s10c (cause-01) has :ARG1 twice, towards s10c2 (campaign-01) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0286-s025 | s25c (cherish-01) | node s25c (cherish-01) has :ARG1 twice, towards s25q (quality) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0286-s029 | s29e3 (encapsulate-01) | node s29e3 (encapsulate-01) has :ARG1 twice, towards s29l (legacy) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0291-s039 | s39e2 (enjoy-01) | node s39e2 (enjoy-01) has :ARG1 twice, towards s39p2 (pastime) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0294-s028 | s28o (orient-01) | node s28o (orient-01) has :ARG1 twice, towards s28f2 (forward) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0296-s020 | s20a3 (absorb-01) | node s20a3 (absorb-01) has :ARG1 twice, towards s20h (heat) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0306-s003 | s3i (intend-01) | node s3i (intend-01) has :ARG1 twice, towards s3t (town) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0345-s036 | s36b (between-00) | node s36b (between-00) has :ARG1 twice, towards s36p (person) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0346-s001 | s1s (syndrome) | node s1s (syndrome) has :name twice, towards s1n (name) and s1n2 (name) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0351-s067 | s67m (meet-01) | node s67m (meet-01) has :ARG1 twice, towards s67f2 (family) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0357-s013 | s13d2 (drive-01) | node s13d2 (drive-01) has :ARG1 twice, towards s13s2 (speed) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0358-s024 | s24t (teem-01) | node s24t (teem-01) has :ARG1 twice, towards s24l (life) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0435-s009 | s9r (reach-01) | node s9r (reach-01) has :ARG1 twice, towards s9t2 (target) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0459-s050 | s50c (carry_out-03) | node s50c (carry_out-03) has :ARG1 twice, towards s50i2 (inject-01) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |
| d0467-s100 | s100s (see-01) | node s100s (see-01) has :ARG1 twice, towards s100s2 (scene) | needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role | needs human decision |

## skipped-op (3)
Rule: C31 (:op1..:opN in text order)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0053-s014 | s14m (more-than) | a node has :op2 but no :op1 | renumber the operands from :op1 | confident |
| d0073-s004 | s4b3 (by) | a node has :op2 but no :op1 | renumber the operands from :op1 | confident |
| d0192-s008 | s8m3 (more-than) | a node has :op2 but no :op1 | renumber the operands from :op1 | confident |

## unexpected-value:ARGn-literal (15)
Rule: R1 (participants of the roleset; a role filler is a node)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0096-s006 |  | :ARG2 has the bare value '44' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0096-s006 |  | :ARG2 has the bare value '26' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0096-s022 |  | :ARG2 has the bare value '7' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0156-s012 |  | :ARG3 has the bare value 'intensifier' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0243-s034 |  | :ARG4 has the bare value '69' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0243-s034 |  | :ARG4 has the bare value '1' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0247-s011 |  | :ARG3 has the bare value 'more' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0307-s003 |  | :ARG2 has the bare value '12' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s008 |  | :ARG2 has the bare value '133' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s016 |  | :ARG2 has the bare value '4' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s018 |  | :ARG2 has the bare value '4' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s026 |  | :ARG2 has the bare value '10' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s029 |  | :ARG2 has the bare value '1' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0360-s032 |  | :ARG2 has the bare value '132' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |
| d0455-s002 |  | :ARG2 has the bare value '177' | needs a human: a numbered role takes a node (e.g. a quantity), not a bare value | needs human decision |

## unexpected-value:li (4)
Rule: N8 and table 4.2 (:li is a quoted string)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0294-s025 |  | :li has the bare value '6' | quote the list marker: :li "6" (our guideline says a quoted string); the validator expects a node, so the guideline and the validator disagree | needs human decision |
| d0294-s025 |  | :li has the bare value '7' | quote the list marker: :li "7" (our guideline says a quoted string); the validator expects a node, so the guideline and the validator disagree | needs human decision |
| d0294-s033 |  | :li has the bare value '9' | quote the list marker: :li "9" (our guideline says a quoted string); the validator expects a node, so the guideline and the validator disagree | needs human decision |
| d0294-s033 |  | :li has the bare value '10' | quote the list marker: :li "10" (our guideline says a quoted string); the validator expects a node, so the guideline and the validator disagree | needs human decision |

## unexpected-value:timezone (6)
Rule: C27 (date relations; the validator requires a node child; the dataset already writes EST this way in other sentences)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0010-s009 |  | :timezone has the bare value 'UTC' | write the timezone as a concept: :timezone (x / utc) | confident |
| d0053-s032 |  | :timezone has the bare value 'EDT' | write the timezone as a concept: :timezone (x / edt) | confident |
| d0199-s002 |  | :timezone has the bare value 'UTC' | write the timezone as a concept: :timezone (x / utc) | confident |
| d0206-s003 |  | :timezone has the bare value 'PST' | write the timezone as a concept: :timezone (x / pst) | confident |
| d0311-s006 |  | :timezone has the bare value 'UTC' | write the timezone as a concept: :timezone (x / utc) | confident |
| d0357-s013 |  | :timezone has the bare value 'NZDT' | write the timezone as a concept: :timezone (x / nzdt) | confident |

## unexpected-value:weekday (1)
Rule: C27 (a weekday is a concept)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0390-s020 |  | :weekday has the bare value 'friday' | write the weekday as a concept: :weekday (x / friday) | confident |

## unknown-node-id (49)
Rule: N1 / N2 (every variable declared exactly once, reachable from the root)

| sent_id | node | what | proposed fix | confidence |
|---|---|---|---|---|
| d0017-s001 | s1p2 (person) | variable s1p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0017-s010 | s10p2 (person) | variable s10p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0039-s005 | s5i2 (impression) | variable s5i2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0059-s004 | s4p (person) | variable s4p is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0073-s013 | s13p2 (prince) | variable s13p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0073-s016 | s16c2 (congregation) | variable s16c2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0073-s029 | s29p2 (person) | variable s29p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s006 | s6t (thing) | variable s6t is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s006 | s6t (thing) | variable s6t is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s006 | s6t (thing) | variable s6t is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s007 | s7c2 (company) | variable s7c2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s007 | s7c2 (company) | variable s7c2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s009 | s9t2 (team) | variable s9t2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0074-s019 | s19c3 (company) | variable s19c3 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0076-s010 | s10k (organization) | variable s10k is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0090-s005 | s5c (cat) | variable s5c is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0090-s005 | s5c (cat) | variable s5c is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0096-s004 | s4a3 (academic-organization) | variable s4a3 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0114-s023 | s23t2 (toilet) | variable s23t2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0130-s006 | s6p2 (person) | variable s6p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0130-s006 | s6p2 (person) | variable s6p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0130-s006 | s6p2 (person) | variable s6p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0151-s002 | s2c2 (country) | variable s2c2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0154-s006 | s6w (water) | variable s6w is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0167-s006 | s6h (hand) | variable s6h is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0181-s004 | s4b2 (body) | variable s4b2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0181-s004 | s4b2 (body) | variable s4b2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0181-s008 | s8n (nap-01) | variable s8n is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0214-s015 | s15f (function) | variable s15f is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0225-s001 | s1p (person) | variable s1p is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0225-s001 | s1p (person) | variable s1p is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0235-s013 | s13a3 (and) | variable s13a3 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0246-s020 | s20p2 (person) | variable s20p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0246-s020 | s20p2 (person) | variable s20p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0262-s011 | s11p (person) | variable s11p is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0276-s012 | s12p2 (person) | variable s12p2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0276-s020 | s20p (person) | variable s20p is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0289-s001 | s1c (country) | variable s1c is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0293-s008 | s8f2 (fascia) | variable s8f2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0293-s008 | s8f2 (fascia) | variable s8f2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0293-s008 | s8f2 (fascia) | variable s8f2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0294-s016 | s16m (muscle) | variable s16m is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0294-s016 | s16b (back) | variable s16b is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0298-s008 | s8s4 (shoe) | variable s8s4 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0342-s009 | s9c2 (country) | variable s9c2 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0358-s011 | s11c3 (child) | variable s11c3 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0360-s005 | s5h (horse) | variable s5h is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0435-s027 | s27m3 (movement) | variable s27m3 is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
| d0435-s027 | s27b (body) | variable s27b is used before its definition (it is defined later in the graph) | move the definition to the first use and write a bare reference later | confident |
