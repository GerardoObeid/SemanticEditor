# Quality sample of the v2 sentence graphs (39)

For each sentence: is the FINAL graph right (it says what the sentence says, under the rules)? Tick one box. The old graph is there to see what changed. Part A went in on its own; part B was decided by the judge. Half of each part is from the old documents, half from the new.

## A. Changes that went in on their own

### A-1: d0286-s027 (old document)
> Throughout this enlightening experience, I realized how deeply interconnected our world is, despite regional differences.

<details><summary>graph before the revision</summary>

```
(s27r / realize-01
    :ARG0 (s27p / person
        :refer-person 1st
        :refer-number singular)
    :ARG1 (s27h / have-degree-91
        :ARG1 (s27w / world
            :possessor (s27p2 / person
                :refer-person 3rd
                :refer-number plural))
        :ARG2 (s27i / interconnected)
        :ARG3 (s27d / deep)
        :other-role (s27d2 / differ-01
            :place (s27r2 / region
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :temporal (s27t / throughout
        :op1 (s27e / experience-01
            :ARG1-of (s27e2 / enlighten-01
                :aspect process
                :modal-strength full-affirmative)
            :mod (s27t2 / this)
            :aspect process
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s27r / realize-01
    :ARG0 (s27p / person
        :refer-person 1st
        :refer-number singular)
    :ARG1 (s27h / have-degree-91
        :ARG1 (s27w / world
            :possessor (s27p2 / person
                :refer-person 1st
                :refer-number plural))
        :ARG2 (s27i / interconnected)
        :ARG3 (s27d / deep)
        :concession (s27d2 / differ-02
            :ARG3 (s27r2 / region
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :temporal (s27t / throughout
        :op1 (s27e / experience-01
            :ARG1-of (s27e2 / enlighten-01
                :aspect process
                :modal-strength full-affirmative)
            :mod (s27t2 / this)
            :aspect process
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-2: d0294-s034 (old document)
> Keep your abs braced and pelvis tucked under to prevent hyperextension of the lower back.

<details><summary>graph before the revision</summary>

```
(s32k / keep-01
    :ARG0 (s32p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s32a / and
        :op1 (s32b / brace-01
            :ARG1 (s32a2 / abs
                :part-of s32p)
            :place (s32u / under)
            :aspect state
            :modal-strength full-affirmative)
        :op2 (s32t / tuck-01
            :ARG1 (s32p2 / pelvis
                :part-of s32p)
            :place (s32u2 / under)
            :aspect state
            :modal-strength full-affirmative))
    :purpose (s32p3 / prevent-01
        :ARG0 s32p
        :ARG1 (s32e / extend-01
            :ARG1 (s32b2 / back
                :mod (s32l / lower))
            :manner (s32h / hyper)
            :direction (s32a3 / away)
            :aspect process
            :modal-strength full-negative)
        :aspect performance
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```
</details>

**Final graph:**
```
(s34k / keep-01
    :ARG0 (s34p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s34a / and
        :op1 (s34b / brace-02
            :ARG1 (s34a2 / abs
                :part-of s34p)
            :place (s34u / under)
            :aspect state
            :modal-strength full-affirmative)
        :op2 (s34t / tuck-01
            :ARG1 (s34p2 / pelvis
                :part-of s34p)
            :place (s34u2 / under)
            :aspect state
            :modal-strength full-affirmative))
    :purpose (s34p3 / prevent-01
        :ARG0 s34p
        :ARG1 (s34e / extend-01
            :ARG1 (s34b2 / back
                :mod (s34l / lower))
            :manner (s34h / hyper)
            :direction (s34a3 / away)
            :aspect process
            :modal-strength full-negative)
        :aspect performance
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-3: d0053-s028 (old document)
> "You've encountered a nation facing many challenges, but with more blessings than anyone could count," Cheney said in his five-minute speech.

<details><summary>graph before the revision</summary>

```
(s28s / say-01
    :ARG0 (s28p / person
        :name (s28n / name
            :op1 "Cheney"))
    :ARG1 (s28b / but-91
        :ARG1 (s28e / encounter-01
            :ARG0 s28p
            :ARG1 (s28n2 / nation
                :ARG0-of (s28f / face-01
                    :ARG1 (s28c / challenge
                        :refer-number plural
                        :quant (s28m / many))
                    :aspect state
                    :modal-strength full-affirmative))
            :aspect performance
            :modal-strength full-affirmative)
        :ARG2 (s28h / have-degree-91
            :ARG1 (s28b2 / blessing
                :refer-number plural)
            :ARG2 (s28m2 / more)
            :ARG3 (s28c2 / count-01
                :ARG0 (s28p2 / person
                    :quant (s28a / any))
                :polarity -
                :aspect performance
                :modal-strength full-negative)
            :aspect state
            :modal-strength full-affirmative))
    :temporal (s28s2 / speech
        :mod (s28h2 / have-mod-91
            :ARG2 (s28m3 / minute
                :quant 5)
            :aspect state
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s28s / say-01
    :ARG0 (s28p / person
        :name (s28n / name
            :op1 "Cheney"))
    :ARG1 (s28b / but-91
        :ARG1 (s28e / encounter-01
            :ARG0 (s28p2 / person
                :refer-person 2nd
                :refer-number singular)
            :ARG1 (s28n2 / nation
                :ARG0-of (s28f / face-01
                    :ARG1 (s28c / challenge
                        :refer-number plural
                        :quant (s28m / many))
                    :aspect state
                    :modal-strength full-affirmative))
            :aspect performance
            :modal-strength full-affirmative)
        :ARG2 (s28h / have-quant-91
            :ARG1 (s28b2 / blessing
                :refer-number plural)
            :ARG2 (s28m2 / many)
            :ARG3 (s28m3 / more)
            :ARG4 (s28c2 / count-01
                :ARG0 (s28p3 / person
                    :quant (s28a / any))
                :ARG1 s28b2
                :aspect performance
                :modal-strength neutral-affirmative)
            :aspect state
            :modal-strength full-affirmative))
    :temporal (s28s2 / speech
        :duration (s28t / temporal-quantity
            :quant 5
            :unit (s28m4 / minute))
        :possessor s28p)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-4: d0201-s026 (old document)
> By assessing your needs and risks accurately, understanding policy types, comparing quotes, knowing inclusions and exclusions, and exploring bundling possibilities, you'll secure reliable coverage tailored to your requirements at a reasonable price.

<details><summary>graph before the revision</summary>

```
(s26s / secure-01
    :ARG0 (s26p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s26c / coverage
        :mod (s26r / reliable)
        :ARG1-of (s26t / tailor-01
            :ARG2 (s26r4 / requirement
                :possessor s26p
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative))
    :manner (s26a / and
        :op1 (s26a2 / assess-01
            :ARG0 s26p
            :ARG1 (s26a3 / and
                :op1 (s26n2 / need
                    :possessor s26p
                    :refer-number plural)
                :op2 (s26r2 / risk
                    :possessor s26p
                    :refer-number plural))
            :manner (s26a4 / accurately)
            :aspect performance
            :modal-strength full-affirmative)
        :op2 (s26u / understand-01
            :ARG0 s26p
            :ARG1 (s26t2 / type
                :mod (s26p2 / policy)
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :op3 (s26c2 / compare-01
            :ARG0 s26p
            :ARG1 (s26q / quote
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :op4 (s26k / know-01
            :ARG0 s26p
            :ARG1 (s26a5 / and
                :op1 (s26i / inclusion
                    :refer-number plural)
                :op2 (s26e / exclusion
                    :refer-number plural))
            :aspect state
            :modal-strength full-affirmative)
        :op5 (s26e2 / explore-01
            :ARG0 s26p
            :ARG1 (s26p3 / possibility
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative))
    :manner (s26p4 / price
        :mod (s26r3 / reasonable))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s26s / secure-01
    :ARG0 (s26p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s26c / coverage
        :mod (s26r / reliable)
        :ARG1-of (s26t / tailor-01
            :ARG2 (s26r2 / requirement
                :possessor s26p
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative))
    :manner (s26a / and
        :op1 (s26a2 / and
            :op1 (s26a3 / assess-01
                :ARG0 s26p
                :ARG1 (s26a4 / and
                    :op1 (s26n / need
                        :possessor s26p
                        :refer-number plural)
                    :op2 (s26r3 / risk
                        :possessor s26p
                        :refer-number plural))
                :manner (s26a5 / accurately)
                :aspect performance
                :modal-strength full-affirmative)
            :op2 (s26u / understand-01
                :ARG0 s26p
                :ARG1 (s26t2 / type
                    :mod (s26p2 / policy)
                    :refer-number plural)
                :aspect performance
                :modal-strength full-affirmative)
            :op3 (s26c2 / compare-01
                :ARG0 s26p
                :ARG1 (s26q / quote
                    :refer-number plural)
                :aspect performance
                :modal-strength full-affirmative)
            :op4 (s26k / know-01
                :ARG0 s26p
                :ARG1 (s26a6 / and
                    :op1 (s26i / inclusion
                        :refer-number plural)
                    :op2 (s26e / exclusion
                        :refer-number plural))
                :aspect state
                :modal-strength full-affirmative)
            :op5 (s26e2 / explore-01
                :ARG0 s26p
                :ARG1 (s26p3 / possibility
                    :topic (s26b / bundle-01
                        :aspect process
                        :modal-strength full-affirmative)
                    :refer-number plural)
                :aspect performance
                :modal-strength full-affirmative))
        :op2 (s26p4 / price
            :mod (s26r4 / reasonable)))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-5: d0358-s020 (old document)
> Meanwhile, across the meadow, Freddie remained blissfully ignorant of any potential threats posed by his favorite food source - Senecio leaves.

<details><summary>graph before the revision</summary>

```
(s20r / remain-01
    :ARG1 (s20p / person
        :name (s20n / name
            :op1 "Freddie"))
    :ARG2 (s20i / ignorant-00
        :ARG0 s20p
        :ARG1 (s20t / threat
            :ARG1-of (s20p2 / pose-01
                :ARG0 (s20s / source
                    :ARG1-of (s20f / favor-01
                        :ARG0 s20p
                        :aspect state
                        :modal-strength full-affirmative)
                    :mod (s20l / leaf
                        :mod (s20s2 / senecio)
                        :refer-number plural))
                :aspect performance
                :modal-strength full-affirmative)
            :mod (s20a / any)
            :refer-number plural)
        :degree intensifier
        :aspect state
        :modal-strength full-affirmative)
    :place (s20m / meadow
        :mod (s20a2 / across))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s20r / remain-01
    :ARG1 (s20p / person
        :name (s20n / name
            :op1 "Freddie"))
    :ARG2 (s20i / ignorant-02
        :ARG1 s20p
        :ARG2 (s20t / threat
            :ARG1-of (s20p2 / pose-02
                :ARG0 (s20s / source
                    :ARG1-of (s20f / favor-01
                        :ARG0 s20p
                        :aspect state
                        :modal-strength full-affirmative)
                    :mod (s20l / leaf
                        :mod (s20p3 / plant
                            :name (s20n2 / name
                                :op1 "Senecio"))
                        :refer-number plural))
                :aspect performance
                :modal-strength full-affirmative)
            :mod (s20a / any)
            :mod (s20p4 / potential)
            :refer-number plural)
        :degree intensifier
        :aspect state
        :modal-strength full-affirmative)
    :place (s20m / meadow
        :mod (s20a2 / across))
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-6: d0346-s007 (old document)
> NES affects both men and women, between 1 and 2% of the general population, and approximately 10% of obese individuals.

<details><summary>graph before the revision</summary>

```
(s7a / and
    :op1 (s7a2 / affect-01
        :ARG0 (s7d / disorder
            :name (s7n / name
                :op1 "NES"))
        :ARG1 (s7p / person
            :mod (s7a3 / and
                :op1 (s7m / man
                    :refer-number plural)
                :op2 (s7w / woman
                    :refer-number plural))
            :refer-number plural
            :quant (s7b / between
                :op1 (s7a4 / and
                    :op1 1
                    :op2 2)
                :op2 100))
        :aspect habitual
        :modal-strength full-affirmative)
    :op2 (s7a5 / affect-01
        :ARG0 s7d
        :ARG1 (s7p2 / person
            :mod (s7o / obese)
            :refer-number plural
            :quant (s7a6 / approximately
                :op1 10))
        :aspect habitual
        :modal-strength full-affirmative)
    :op3 (s7a7 / affect-01
        :ARG0 s7d
        :ARG1 (s7p3 / population
            :mod (s7g / general)
            :quant (s7b2 / between
                :op1 1
                :op2 2))
        :aspect habitual
        :modal-strength full-affirmative))
```
</details>

**Final graph:**
```
(s7a / and
    :op1 (s7a2 / affect-01
        :ARG0 (s7d / disorder
            :name (s7n / name
                :op1 "NES"))
        :ARG1 (s7p / person
            :mod (s7a3 / and
                :op1 (s7m / man
                    :refer-number plural)
                :op2 (s7w / woman
                    :refer-number plural))
            :refer-number plural)
        :aspect habitual
        :modal-strength full-affirmative)
    :op2 (s7a4 / affect-01
        :ARG0 s7d
        :ARG1 (s7p2 / person
            :mod (s7o / obese)
            :refer-number plural
            :quant (s7a5 / approximately
                :op1 (s7p3 / percentage-entity
                    :value 10)))
        :aspect habitual
        :modal-strength full-affirmative)
    :op3 (s7a6 / affect-01
        :ARG0 s7d
        :ARG1 (s7p4 / population
            :mod (s7g / general)
            :quant (s7r / range
                :op1 (s7p5 / percentage-entity
                    :value 1)
                :op2 (s7p6 / percentage-entity
                    :value 2)))
        :aspect habitual
        :modal-strength full-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### A-7: d0291-s035 (old document)
> Sharing experiences and memories strengthens bonds between friends.

<details><summary>graph before the revision</summary>

```
(s35a / and
    :op1 (s35s / spend-01
        :ARG0 (s35p / person
            :refer-person 2nd
            :refer-number plural)
        :ARG1 (s35t / time
            :mod (s35q / quality))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s35s2 / strengthen-01
        :ARG0 (s35s3 / share-01
            :ARG0 s35p
            :ARG1 (s35a2 / and
                :op1 (s35e / experience
                    :refer-number plural)
                :op2 (s35m / memory
                    :refer-number plural))
            :aspect habitual
            :modal-strength full-affirmative)
        :ARG1 (s35b / bond
            :ARG1-of (s35c / connect-01
                :ARG2 (s35f / friend
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :refer-number plural)
        :aspect habitual
        :modal-strength full-affirmative))
```
</details>

**Final graph:**
```
(s35s / strengthen-01
    :ARG0 (s35s2 / share-01
        :ARG1 (s35a / and
            :op1 (s35e / experience
                :refer-number plural)
            :op2 (s35m / memory
                :refer-number plural))
        :aspect habitual
        :modal-strength full-affirmative)
    :ARG1 (s35b / bond
        :ARG1-of (s35c / connect-01
            :ARG2 (s35f / friend
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative)
        :refer-number plural)
    :aspect habitual
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-8: d0226-s009 (old document)
> Make sure you know whether your school has a uniform or a general dress code.

<details><summary>graph before the revision</summary>

```
(s9e / ensure-01
    :ARG0 (s9p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s9k / know-01
        :ARG0 s9p
        :ARG1 (s9o / or
            :op1 (s9h / have-91
                :ARG1 (s9s / school
                    :possessor s9p)
                :ARG2 (s9u / uniform)
                :aspect state
                :modal-strength full-affirmative)
            :op2 (s9h2 / have-91
                :ARG1 s9s
                :ARG2 (s9c / code
                    :mod (s9d / dress)
                    :mod (s9g / general))
                :aspect state
                :modal-strength full-affirmative))
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative
    :mode imperative)
```
</details>

**Final graph:**
```
(s9e / ensure-01
    :ARG0 (s9p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s9k / know-01
        :ARG0 s9p
        :ARG1 (s9o / or
            :op1 (s9h / have-91
                :ARG1 (s9s / school
                    :possessor s9p)
                :ARG2 (s9u / uniform)
                :aspect state
                :modal-strength full-affirmative)
            :op2 (s9h2 / have-91
                :ARG1 s9s
                :ARG2 (s9c / code
                    :mod (s9d / dress)
                    :mod (s9g / general))
                :aspect state
                :modal-strength full-affirmative))
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-9: d0345-s024 (old document)
> Flirting: Playful banter, teasing, and compliments could signal romantic interest.

<details><summary>graph before the revision</summary>

```
(s24s / signal-00
    :ARG0 (s24a / and
        :op1 (s24b / banter-01
            :mod (s24p / playful)
            :aspect process
            :modal-strength full-affirmative)
        :op2 (s24t / tease-01
            :aspect process
            :modal-strength full-affirmative)
        :op3 (s24c / compliment-01
            :aspect process
            :modal-strength full-affirmative))
    :ARG1 (s24i / interest
        :mod (s24r / romantic))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s24s / signal-07
    :ARG0 (s24a / and
        :op1 (s24b / banter-01
            :mod (s24p / playful)
            :aspect process
            :modal-strength full-affirmative)
        :op2 (s24t / tease-02
            :aspect process
            :modal-strength full-affirmative)
        :op3 (s24c / compliment-01
            :aspect process
            :modal-strength full-affirmative))
    :ARG1 (s24i / interest
        :mod (s24r / romantic))
    :aspect state
    :modal-strength neutral-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-10: d0285-s003 (old document)
> Before diving into video game scriptwriting, it's crucial to hone your writing abilities.

<details><summary>graph before the revision</summary>

```
(s3c / crucial-01
    :ARG1 (s3h / hone-01
        :ARG1 (s3a / ability
            :possessor (s3p / person
                :refer-person 2nd
                :refer-number singular)
            :mod (s3w / writing)
            :refer-number plural)
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s3b / before
        :op1 (s3d / dive-01
            :ARG0 s3p
            :ARG1 (s3s / scriptwriting
                :mod (s3v / video
                    :mod (s3g / game)))
            :aspect performance
            :modal-strength full-affirmative))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s3c / crucial-01
    :ARG1 (s3h / hone-01
        :ARG1 (s3a / ability
            :possessor (s3p / person
                :refer-person 2nd
                :refer-number singular)
            :mod (s3w / writing)
            :refer-number plural)
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s3b / before
        :op1 (s3d / dive-01
            :ARG0 s3p
            :ARG1 (s3s / scriptwrite-01
                :topic (s3g / game
                    :mod (s3v / video))
                :aspect process
                :modal-strength full-affirmative)
            :aspect performance
            :modal-strength full-affirmative))
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-11: d0371-s004 (new document)
> Some of the most recent arrests include auxiliary bishop Yao Liang on 31 March and Father Wang Jinling on 1 April, both from Hebei province dioceses.

<details><summary>graph before the revision</summary>

```
(s4i / include-91
    :ARG1 (s4a / arrest-01
        :temporal (s4a2 / and
            :op1 (s4d / date-entity
                :day 31
                :month 3)
            :op2 (s4d2 / date-entity
                :day 1
                :month 4))
        :aspect process
        :modal-strength full-affirmative)
    :ARG2 (s4a3 / and
        :op1 (s4p / person
            :ARG1-of (s4h / have-org-role-92
                :ARG2 (s4p2 / province
                    :name (s4n / name
                        :op1 "Hebei")
                    :mod (s4d3 / diocese
                        :refer-number plural))
                :ARG3 (s4b / bishop
                    :mod (s4a4 / auxiliary))
                :aspect state
                :modal-strength full-affirmative)
            :name (s4n2 / name
                :op1 "Yao"
                :op2 "Liang"))
        :op2 (s4p3 / person
            :ARG1-of (s4h2 / have-org-role-92
                :ARG2 s4p2
                :ARG3 (s4f / father)
                :aspect state
                :modal-strength full-affirmative)
            :name (s4n3 / name
                :op1 "Wang"
                :op2 "Jinling")))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s4i / include-91
    :ARG1 (s4a / and
        :op1 (s4a2 / arrest-01
            :ARG1 (s4p / person
                :ARG1-of (s4h / have-org-role-92
                    :ARG2 (s4d / diocese
                        :place (s4p2 / province
                            :name (s4n / name
                                :op1 "Hebei"))
                        :refer-number plural)
                    :ARG3 (s4b / bishop
                        :mod (s4a3 / auxiliary))
                    :aspect state
                    :modal-strength full-affirmative)
                :name (s4n2 / name
                    :op1 "Yao"
                    :op2 "Liang"))
            :temporal (s4d2 / date-entity
                :day 31
                :month 3)
            :aspect process
            :modal-strength full-affirmative)
        :op2 (s4a4 / arrest-01
            :ARG1 (s4p3 / person
                :ARG1-of (s4h2 / have-org-role-92
                    :ARG2 s4d
                    :ARG3 (s4f / father)
                    :aspect state
                    :modal-strength full-affirmative)
                :name (s4n3 / name
                    :op1 "Wang"
                    :op2 "Jinling"))
            :temporal (s4d3 / date-entity
                :day 1
                :month 4)
            :aspect process
            :modal-strength full-affirmative))
    :ARG2 (s4a5 / arrest-01
        :quant (s4s / some)
        :ARG1-of (s4h3 / have-degree-91
            :ARG2 (s4r / recent)
            :ARG3 (s4m / most)
            :aspect state
            :modal-strength full-affirmative)
        :refer-number plural
        :aspect process
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-12: d0455-s014 (new document)
> On November 17, 2019, in response to fuel protests, the country shut down nearly all internet access.

<details><summary>graph before the revision</summary>

```
(s14s / shut_down-00
    :ARG0 (s14c / country)
    :ARG1 (s14a / access-01
        :ARG1 (s14i / internet)
        :quant (s14n / nearly
            :op1 (s14a2 / all))
        :aspect process
        :modal-strength full-affirmative)
    :temporal (s14d / date-entity
        :day 17
        :month 11
        :year 2019)
    :manner (s14r / respond-01
        :ARG0 s14c
        :ARG1 (s14p / protest-01
            :ARG1 (s14f / fuel)
            :aspect process
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s14s / shut_down-05
    :ARG0 (s14c / country)
    :ARG1 (s14a / access-01
        :ARG1 (s14i / internet)
        :quant (s14n / nearly
            :op1 (s14a2 / all))
        :aspect process
        :modal-strength full-affirmative)
    :temporal (s14d / date-entity
        :day 17
        :month 11
        :year 2019)
    :manner (s14r / respond-01
        :ARG0 s14c
        :ARG1 (s14p / protest-01
            :ARG1 (s14f / fuel)
            :aspect process
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-13: d0158-s007 (new document)
> Hans Mobius, a former mayorial candidate, is still believed to be the current owner the properties.

<details><summary>graph before the revision</summary>

```
(s7b / believe-01
    :ARG1 (s7h / have-role-91
        :ARG1 (s7p / person
            :name (s7n / name
                :op1 "Hans"
                :op2 "Mobius")
            :mod (s7f / former)
            :mod (s7c / candidate)
            :mod (s7m / mayor))
        :ARG3 (s7o / owner
            :ARG1-of (s7o2 / own-01
                :ARG1 (s7p2 / property
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s7c2 / current))
        :aspect state
        :modal-strength full-affirmative)
    :ARG2 (s7p3 / person
        :refer-person 3rd
        :refer-number singular)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s7b / believe-01
    :ARG1 (s7i / identity-91
        :ARG1 (s7p / person
            :name (s7n / name
                :op1 "Hans"
                :op2 "Mobius")
            :mod (s7f / former)
            :mod (s7c / candidate)
            :mod (s7m / mayor))
        :ARG2 (s7p2 / person
            :ARG0-of (s7o / own-01
                :ARG1 (s7p3 / property
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s7c2 / current))
        :aspect state
        :modal-strength full-affirmative)
    :mod (s7s / still)
    :aspect state
    :modal-strength partial-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-14: d0247-s003 (new document)
> Yushchenko will receive an official welcome ceremony at Cotroceni Palace, the residence of President Băsescu.

<details><summary>graph before the revision</summary>

```
(s3r / receive-01
    :ARG0 (s3p / person
        :name (s3n / name
            :op1 "Yushchenko"))
    :ARG1 (s3c / ceremony
        :mod (s3w / welcome)
        :mod (s3o / official))
    :place (s3p2 / palace
        :ARG1-of (s3h / have-org-role-92
            :ARG2 (s3p3 / person
                :name (s3n2 / name
                    :op1 "Băsescu")
                :mod (s3p4 / president))
            :ARG3 (s3r2 / residence)
            :aspect state
            :modal-strength full-affirmative)
        :name (s3n3 / name
            :op1 "Cotroceni"
            :op2 "Palace"))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s3r / receive-01
    :ARG0 (s3p / person
        :name (s3n / name
            :op1 "Yushchenko"))
    :ARG1 (s3c / ceremony
        :mod (s3w / welcome)
        :mod (s3o / official))
    :place (s3p2 / palace
        :ARG1-of (s3i / identity-91
            :ARG2 (s3r2 / residence
                :possessor (s3p3 / person
                    :name (s3n2 / name
                        :op1 "Băsescu")
                    :ARG1-of (s3h / have-org-role-92
                        :ARG3 (s3p4 / president)
                        :aspect state
                        :modal-strength full-affirmative)))
            :aspect state
            :modal-strength full-affirmative)
        :name (s3n3 / name
            :op1 "Cotroceni"
            :op2 "Palace"))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-15: d0113-s005 (new document)
> He said this was authorized by the chancellor's office.

<details><summary>graph before the revision</summary>

```
(s5s / say-01
    :ARG0 (s5p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s5a / authorize-01
        :ARG0 (s5o / office
            :possessor (s5p2 / person
                :ARG1-of (s5h / have-org-role-92
                    :ARG3 (s5c / chancellor)
                    :aspect state
                    :modal-strength full-affirmative))
            :mod (s5t / this))
        :ARG1 (s5t2 / thing
            :refer-person 3rd
            :refer-number singular)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s5s / say-01
    :ARG0 (s5p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s5a / authorize-01
        :ARG0 (s5o / office
            :possessor (s5p2 / person
                :ARG1-of (s5h / have-org-role-92
                    :ARG3 (s5c / chancellor)
                    :aspect state
                    :modal-strength full-affirmative)))
        :ARG1 (s5t / thing
            :refer-person 3rd
            :refer-number singular)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-16: d0467-s083 (new document)
> Although she had become pregnant with Nick's child, he abandoned her in prison after realizing her true nature and knowing she is guilty of shooting Ian.

<details><summary>graph before the revision</summary>

```
(s84a / abandon-01
    :ARG0 (s84p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s84p2 / person
        :ARG1-of (s84h / have-rel-role-92
            :ARG2 s84p
            :ARG3 (s84m / mother)
            :aspect state
            :modal-strength full-affirmative)
        :name (s84n / name
            :op1 "Nick")
        :refer-person 3rd
        :refer-number singular)
    :temporal (s84a2 / after
        :op1 (s84a3 / and
            :op1 (s84r / realize-01
                :ARG0 s84p
                :ARG1 (s84n2 / nature
                    :possessor s84p2
                    :mod (s84t / true))
                :aspect performance
                :modal-strength full-affirmative)
            :op2 (s84k / know-01
                :ARG0 s84p
                :ARG1 (s84g / guilt-01
                    :ARG0 s84p2
                    :ARG1 (s84s / shoot-01
                        :ARG0 s84p2
                        :ARG1 (s84p3 / person
                            :name (s84n3 / name
                                :op1 "Ian"))
                        :aspect performance
                        :modal-strength full-affirmative)
                    :aspect state
                    :modal-strength full-affirmative)
                :aspect performance
                :modal-strength full-affirmative)))
    :place (s84p4 / prison)
    :concession (s84b / become-01
        :ARG1 s84p2
        :ARG2 (s84p5 / pregnant-00
            :ARG1 s84p2
            :ARG2 (s84c / child
                :possessor (s84p6 / person
                    :name (s84n4 / name
                        :op1 "Nick")))
            :aspect state
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s83a / abandon-01
    :ARG0 (s83p / person
        :name (s83n / name
            :op1 "Nick"))
    :ARG1 (s83p2 / person
        :refer-person 3rd
        :refer-number singular)
    :temporal (s83a2 / after
        :op1 (s83a3 / and
            :op1 (s83r / realize-01
                :ARG0 s83p
                :ARG1 (s83n2 / nature
                    :possessor s83p2
                    :mod (s83t / true))
                :aspect performance
                :modal-strength full-affirmative)
            :op2 (s83k / know-01
                :ARG0 s83p
                :ARG1 (s83g / guilty-01
                    :ARG1 s83p2
                    :ARG2 (s83s / shoot-01
                        :ARG0 s83p2
                        :ARG1 (s83p3 / person
                            :name (s83n3 / name
                                :op1 "Ian"))
                        :aspect performance
                        :modal-strength full-affirmative)
                    :aspect state
                    :modal-strength full-affirmative)
                :aspect performance
                :modal-strength full-affirmative)))
    :place (s83p4 / prison)
    :concession (s83b / become-01
        :ARG1 s83p2
        :ARG2 (s83p5 / pregnant-00
            :ARG1 s83p2
            :ARG2 (s83c / child
                :possessor s83p)
            :aspect state
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-17: d0262-s018 (new document)
> Key Tip: Use cover wisely.

<details><summary>graph before the revision</summary>

```
(s18u / use-01
    :ARG0 (s18p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s18c / cover)
    :manner (s18w / wise)
    :aspect performance
    :modal-strength full-affirmative
    :mode imperative)
```
</details>

**Final graph:**
```
(s18u / use-01
    :ARG0 (s18p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s18c / cover)
    :manner (s18w / wise)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-18: d0350-s014 (new document)
> Start by practicing slow rides holding onto just one bar, gradually progressing to higher speeds.

<details><summary>graph before the revision</summary>

```
(s14s / start-01
    :ARG0 (s14p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s14p2 / practice-01
        :ARG0 s14p
        :ARG1 (s14r / ride-01
            :mod (s14s2 / slow)
            :aspect process
            :modal-strength full-affirmative)
        :manner (s14h / hold-01
            :ARG0 s14p
            :ARG1 (s14b / bar
                :quant 1)
            :aspect activity
            :modal-strength full-affirmative)
        :aspect activity
        :modal-strength full-affirmative)
    :manner (s14p3 / progress-01
        :ARG0 s14p
        :ARG1 (s14s3 / speed
            :mod (s14h2 / higher)
            :refer-number plural)
        :manner (s14g / gradual)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```
</details>

**Final graph:**
```
(s14s / start-01
    :ARG0 (s14p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s14p2 / practice-01
        :ARG0 s14p
        :ARG1 (s14r / ride-01
            :mod (s14s2 / slow)
            :aspect process
            :modal-strength full-affirmative)
        :manner (s14h / hold-01
            :ARG0 s14p
            :ARG1 (s14b / bar
                :quant 1)
            :aspect activity
            :modal-strength full-affirmative)
        :aspect activity
        :modal-strength full-affirmative)
    :manner (s14p3 / progress-01
        :ARG1 s14p
        :ARG4 (s14s3 / speed
            :mod (s14h2 / higher)
            :refer-number plural)
        :manner (s14g / gradual)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```

[ ] right  [ ] wrong  [ ] note: 

### A-19: d0390-s060 (new document)
> Permian Basin Television sold the station to MSP Television in a transaction that took effect in January 1986.

<details><summary>graph before the revision</summary>

```
(s60s / sell-01
    :ARG0 (s60c / company
        :name (s60n / name
            :op1 "Permian"
            :op2 "Basin"
            :op3 "Television"))
    :ARG1 (s60s2 / station)
    :ARG3 (s60c2 / company
        :name (s60n2 / name
            :op1 "MSP"
            :op2 "Television"))
    :manner (s60t / transaction
        :ARG1-of (s60t2 / take-effect-00
            :temporal (s60d / date-entity
                :month 1
                :year 1986)
            :aspect performance
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s60s / sell-01
    :ARG0 (s60c / company
        :name (s60n / name
            :op1 "Permian"
            :op2 "Basin"
            :op3 "Television"))
    :ARG1 (s60s2 / station)
    :ARG2 (s60c2 / company
        :name (s60n2 / name
            :op1 "MSP"
            :op2 "Television"))
    :manner (s60t / transaction
        :ARG1-of (s60t2 / take_effect-05
            :temporal (s60d / date-entity
                :month 1
                :year 1986)
            :aspect performance
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

## B. Judge decisions

### B-1: d0334-s004 (old document) - judge: accept
> The license application will be identical to one for a regular marriage, except "bride" and "groom" are replaced with "party 1" and "party 2."

**Held because:** unsure, verifier objected, large change (Smatch 0.49). **Judge:** Except-clause restored; mod moved to second application.

<details><summary>graph before the revision</summary>

```
(s4i / identity-91
    :ARG1 (s4a / application
        :mod (s4l / license)
        :mod (s4o / one)
        :mod (s4m / marry-01
            :mod (s4r / regular)
            :aspect process
            :modal-strength partial-affirmative))
    :ARG2 (s4a2 / application)
    :aspect state)
```
</details>

**Final graph:**
```
(s4b / but-91
    :ARG1 (s4i / identity-91
        :ARG1 (s4a / application
            :mod (s4l / license))
        :ARG2 (s4a2 / application
            :mod (s4m / marry-01
                :mod (s4r / regular)
                :aspect process
                :modal-strength partial-affirmative))
        :aspect state
        :modal-strength full-affirmative)
    :ARG2 (s4r2 / replace-01
        :ARG1 (s4a3 / and
            :op1 (s4b2 / bride)
            :op2 (s4g / groom))
        :ARG2 (s4a4 / and
            :op1 (s4p / party
                :value 1)
            :op2 (s4p2 / party
                :value 2))
        :aspect performance
        :modal-strength full-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### B-2: d0150-s023 (old document) - judge: accept
> Additionally, taking small bites allows you to savor each morsel, which can make the entire dining experience more enjoyable.

**Held because:** verifier objected, large change (Smatch 0.58). **Judge:** enable-01 and make-02 reflect text; coordination acceptable

<details><summary>graph before the revision</summary>

```
(s23c / cause-01
    :ARG0 (s23b / bite-01
        :ARG0 (s23p / person
            :refer-person 2nd
            :refer-number singular)
        :ARG1 (s23m / morsel
            :quant each)
        :mod (s23s / small)
        :aspect process
        :modal-strength full-affirmative)
    :ARG1 (s23s2 / savor-01
        :ARG0 s23p
        :ARG1 s23m
        :aspect performance
        :modal-strength full-affirmative)
    :mod (s23a / also)
    :aspect performance
    :modal-strength neutral-affirmative)
```
</details>

**Final graph:**
```
(s23a / and
    :op1 (s23e / enable-01
        :ARG0 (s23b / bite-01
            :ARG0 (s23p / person
                :refer-person 2nd
                :refer-number singular)
            :mod (s23s / small)
            :aspect process
            :modal-strength full-affirmative)
        :ARG1 (s23s2 / savor-01
            :ARG0 s23p
            :ARG1 (s23m / morsel
                :quant each)
            :aspect performance
            :modal-strength full-affirmative)
        :ARG2 s23p
        :mod (s23a2 / also)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s23m2 / make-02
        :ARG0 s23s2
        :ARG1 (s23h / have-degree-91
            :ARG1 (s23e2 / experience
                :mod (s23d / dine-01
                    :aspect process
                    :modal-strength full-affirmative)
                :mod (s23e3 / entire))
            :ARG2 (s23e4 / enjoyable)
            :ARG3 (s23m3 / more)
            :aspect state
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength neutral-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### B-3: d0286-s022 (old document) - judge: accept
> Vatni (Icelandic): A fusion of 'vatn', the Icelandic term for water, and 'heima', signifying home.

**Held because:** large change (Smatch 0.52). **Judge:** Adds missing name and separate fuse arguments

<details><summary>graph before the revision</summary>

```
(s22f / fuse-01
    :ARG1 (s22a / and
        :op1 (s22t / term
            :name (s22n / name
                :op1 "vatn")
            :mod (s22n2 / country
                :name (s22n3 / name
                    :op1 "Icelandic"))
            :topic (s22w / water))
        :op2 (s22s / sign
            :ARG1 (s22h / home)))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s22i / identity-91
    :ARG1 (s22t / thing
        :name (s22n / name
            :op1 "Vatni"))
    :ARG2 (s22f / fuse-01
        :ARG1 (s22t2 / term
            :name (s22n2 / name
                :op1 "vatn")
            :mod (s22c / country
                :name (s22n3 / name
                    :op1 "Iceland"))
            :topic (s22w / water))
        :ARG2 (s22t3 / term
            :name (s22n4 / name
                :op1 "heima")
            :ARG1-of (s22m / mean-01
                :ARG2 (s22h / home)
                :aspect state
                :modal-strength full-affirmative))
        :aspect process
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-4: d0097-s028 (old document) - judge: accept
> Make sure your value proposition resonates with your target audience.

**Held because:** unsure. **Judge:** resonate-01 exists; imperative complement partial-affirmative

<details><summary>graph before the revision</summary>

```
(s28e / ensure-01
    :ARG0 (s28p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s28r / resonate-00
        :ARG1 (s28p2 / proposition
            :possessor s28p
            :mod (s28v / value))
        :ARG2 (s28a / audience
            :possessor s28p
            :mod (s28t / target))
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative
    :mode imperative)
```
</details>

**Final graph:**
```
(s28e / ensure-01
    :ARG0 (s28p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s28r / resonate-01
        :ARG1 (s28p2 / proposition
            :possessor s28p
            :mod (s28v / value))
        :ARG2 (s28a / audience
            :possessor s28p
            :mod (s28t / target))
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-5: d0170-s006 (old document) - judge: accept
> Detroit ABC affiliate WXYZ confirmed that all employees made it out of the plant before the explosion occurred, and that HAZMAT teams were on the scene of the fire.

**Held because:** verifier objected. **Judge:** Names, quantifier and have-place-91 correct; single confirm.

<details><summary>graph before the revision</summary>

```
(s6a / and
    :op1 (s6c / confirm-01
        :ARG0 (s6o / organization
            :name (s6n / name
                :op1 "W"
                :op2 "XYZ")
            :mod (s6a2 / affiliate)
            :mod (s6c2 / human-settlement
                :name (s6n2 / name
                    :op1 "Detroit")))
        :ARG1 (s6a3 / and
            :op1 (s6g / go-01
                :ARG1 (s6p / person
                    :ARG1-of (s6e / employ-01
                        :aspect state
                        :modal-strength full-affirmative)
                    :refer-number plural)
                :ARG3 (s6p2 / plant)
                :temporal (s6b / before
                    :op1 (s6o2 / occur-01
                        :ARG1 (s6e2 / explode-01
                            :aspect process
                            :modal-strength full-affirmative)
                        :aspect performance
                        :modal-strength full-affirmative))
                :aspect performance
                :modal-strength full-affirmative)
            :op2 (s6t / team
                :mod (s6h / hazmat)
                :place (s6s / scene
                    :part-of (s6f / fire))
                :refer-number plural))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s6a4 / and
        :op1 (s6c3 / confirm-01
            :ARG0 s6o
            :ARG1 s6g
            :aspect performance
            :modal-strength full-affirmative)
        :op2 (s6c4 / confirm-01
            :ARG0 s6o
            :ARG1 s6a3
            :aspect performance
            :modal-strength full-affirmative)))
```
</details>

**Final graph:**
```
(s6c / confirm-01
    :ARG0 (s6o / organization
        :name (s6n / name
            :op1 "WXYZ")
        :mod (s6a / affiliate)
        :mod (s6h / human-settlement
            :name (s6n2 / name
                :op1 "Detroit"))
        :mod (s6o2 / organization
            :name (s6n3 / name
                :op1 "ABC")))
    :ARG1 (s6a2 / and
        :op1 (s6g / go-01
            :ARG1 (s6p / person
                :ARG1-of (s6e / employ-01
                    :aspect state
                    :modal-strength full-affirmative)
                :refer-number plural
                :quant (s6a3 / all))
            :ARG3 (s6p2 / plant)
            :temporal (s6b / before
                :op1 (s6o3 / occur-01
                    :ARG1 (s6e2 / explode-01
                        :aspect process
                        :modal-strength full-affirmative)
                    :aspect performance
                    :modal-strength full-affirmative))
            :aspect performance
            :modal-strength full-affirmative)
        :op2 (s6h2 / have-place-91
            :ARG1 (s6t / team
                :mod (s6h3 / hazmat)
                :refer-number plural)
            :ARG2 (s6s / scene
                :part-of (s6f / fire))
            :aspect state
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-6: d0364-s009 (old document) - judge: fix
> He was then asked if he should have brought it up to NASCAR, but he answered, "Does it fucking matter?

**Held because:** verifier objected. **Judge:** Mode interrogative only on direct question; should is partial

<details><summary>graph before the revision</summary>

```
(s10b / but-91
    :ARG1 (s10a / ask-01
        :ARG1 (s10p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s10h / have-mod-91
            :ARG1 (s10b2 / bring-01
                :ARG0 s10p
                :ARG1 (s10t / thing
                    :refer-person 3rd
                    :refer-number singular)
                :ARG2 (s10u / up)
                :ARG3 (s10o / organization
                    :name (s10n / name
                        :op1 "NASCAR"))
                :aspect performance
                :modal-strength neutral-affirmative)
            :ARG2 (s10p2 / person
                :refer-person 1st
                :refer-number singular)
            :aspect state
            :modal-strength neutral-affirmative
            :mode interrogative)
        :temporal (s10t2 / then)
        :aspect performance
        :modal-strength full-affirmative)
    :ARG2 (s10a2 / answer-01
        :ARG0 s10p
        :ARG1 (s10m / matter-01
            :ARG1 (s10t3 / thing
                :refer-person 3rd
                :refer-number singular)
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```
</details>

**Final graph:**
```
(s9b / but-91
    :ARG1 (s9a / ask-01
        :ARG2 (s9p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG1 (s9b2 / bring-01
            :ARG0 s9p
            :ARG1 (s9t / thing
                :refer-person 3rd
                :refer-number singular)
            :ARG2 (s9o / organization
                :name (s9n / name
                    :op1 "NASCAR"))
            :aspect performance
            :modal-strength partial-affirmative)
        :temporal (s9t2 / then)
        :aspect performance
        :modal-strength full-affirmative)
    :ARG2 (s9a2 / answer-01
        :ARG0 s9p
        :ARG2 (s9m / matter-01
            :ARG1 (s9t3 / thing
                :refer-person 3rd
                :refer-number singular)
            :aspect state
            :modal-strength neutral-affirmative
            :mode interrogative)
        :aspect performance
        :modal-strength full-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### B-7: d0073-s028 (old document) - judge: accept
> There are also areas and buildings named after famous Germans, such as Holbein Place in Central London, named after the Renaissance painter Hans Holbein the Younger, as well as the Herschel Museum of Astronomy, an independent museum in Bath dedicated to the life and works of the famous astronomer William Herschel, who discovered the planet Uranus in 1781.

**Held because:** large change (Smatch 0.39). **Judge:** Removes duplicates; name-02 and names fixed

<details><summary>graph before the revision</summary>

```
(s29a / and
    :op1 (s29a2 / area
        :ARG1-of (s29n / name-01
            :ARG2 (s29p / person
                :ARG1-of (s29h / have-degree-91
                    :ARG2 (s29f / famous)
                    :ARG3 (s29m / more)
                    :aspect state
                    :modal-strength full-affirmative)
                :name (s29n2 / name
                    :op1 "Hans"
                    :op2 "Holbein"
                    :op3 "Younger"))
            :ARG2 (s29c / human-settlement
                :name (s29n3 / name
                    :op1 "Central"
                    :op2 "London"))
            :example (s29p2 / place
                :ARG1-of (s29n4 / name-01
                    :aspect state
                    :modal-strength full-affirmative)
                :name (s29n5 / name
                    :op1 "Holbein"
                    :op2 "Place")
                :mod (s29c2 / human-settlement)
                :mod (s29i / independent)
                :mod (s29m2 / museum)
                :mod (s29a3 / astronomer
                    :ARG0-of (s29d / discover-01
                        :ARG1 (s29p3 / planet
                            :name (s29n6 / name
                                :op1 "Uranus"))
                        :temporal (s29d2 / date-entity
                            :year 1781)
                        :aspect performance
                        :modal-strength full-affirmative)
                    :ARG1-of (s29h2 / have-degree-91
                        :ARG2 (s29f2 / famous)
                        :ARG3 (s29m3 / more)
                        :aspect state
                        :modal-strength full-affirmative))
                :mod (s29m4 / museum)
                :mod (s29a4 / astronomer
                    :ARG0-of (s29d3 / discover-01
                        :ARG1 (s29p4 / planet
                            :name (s29n7 / name
                                :op1 "Uranus"))
                        :temporal (s29d4 / date-entity
                            :year 1781)
                        :aspect performance
                        :modal-strength full-affirmative)
                    :ARG1-of (s29h3 / have-degree-91
                        :ARG2 (s29f3 / famous)
                        :ARG3 (s29m5 / more)
                        :aspect state
                        :modal-strength full-affirmative))
                :mod (s29c3 / human-settlement)
                :mod (s29n8 / name
                    :op1 "Herschel"
                    :op2 "Museum")
                :mod (s29i2 / independent)
                :mod (s29a5 / astronomer
                    :ARG0-of (s29d5 / discover-01
                        :ARG1 (s29p5 / planet
                            :name (s29n9 / name
                                :op1 "Uranus"))
                        :temporal (s29d6 / date-entity
                            :year 1781)
                        :aspect performance
                        :modal-strength full-affirmative)
                    :ARG1-of (s29h4 / have-degree-91
                        :ARG2 (s29f4 / famous)
                        :ARG3 (s29m6 / more)
                        :aspect state
                        :modal-strength full-affirmative)))
            :example (s29p6 / place
                :ARG1-of (s29n10 / name-01
                    :aspect state
                    :modal-strength full-affirmative)
                :name (s29n11 / name
                    :op1 "Holbein"
                    :op2 "Place")
                :mod (s29c4 / human-settlement)
                :mod (s29i3 / independent)
                :mod (s29m7 / museum)
                :mod (s29a6 / astronomer
                    :ARG0-of (s29d7 / discover-01
                        :ARG1 (s29p7 / planet
                            :name (s29n12 / name
                                :op1 "Uranus"))
                        :temporal (s29d8 / date-entity
                            :year 1781)
                        :aspect performance
                        :modal-strength full-affirmative)
                    :ARG1-of (s29h5 / have-degree-91
                        :ARG2 (s29f5 / famous)
                        :ARG3 (s29m8 / more)
                        :aspect state
                        :modal-strength full-affirmative))
                :mod (s29m9 / museum)
                :mod (s29c5 / human-settlement)
                :mod (s29n13 / name
                    :op1 "Herschel"))
            :op2 (s29b / building
                :ARG1-of (s29n14 / name-01
                    :ARG2 (s29m10 / more)
                    :aspect state
                    :modal-strength full-affirmative)
                :mod (s29c6 / human-settlement)
                :mod (s29i4 / independent)
                :example (s29m11 / museum
                    :mod (s29i5 / independent)
                    :mod (s29a7 / astronomer
                        :ARG0-of (s29d9 / discover-01
                            :ARG1 (s29p8 / planet
                                :name (s29n15 / name
                                    :op1 "Uranus"))
                            :temporal (s29d10 / date-entity
                                :year 1781)
                            :aspect performance
                            :modal-strength full-affirmative)
                        :ARG1-of (s29h6 / have-degree-91
                            :ARG2 (s29f6 / famous)
                            :ARG3 (s29m12 / more)
                            :aspect state
                            :modal-strength full-affirmative))
                    :mod (s29c7 / human-settlement)
                    :mod (s29a8 / astronomer
                        :ARG0-of (s29d11 / discover-01
                            :ARG1 (s29p9 / planet
                                :name (s29n16 / name
                                    :op1 "Uranus"))
                            :temporal (s29d12 / date-entity
                                :year 1781)
                            :aspect performance
                            :modal-strength full-affirmative)
                        :ARG1-of (s29h7 / have-degree-91
                            :ARG2 (s29f7 / famous)
                            :ARG3 s29m10
                            :aspect state
                            :modal-strength full-affirmative))
                    :mod (s29n17 / name
                        :op1 "Herschel"))
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative)
        :refer-number plural))
```
</details>

**Final graph:**
```
(s28e / exist-91
    :ARG2 (s28a / and
        :op1 (s28a2 / area
            :ARG1-of (s28n / name-02
                :ARG2 (s28p / person
                    :mod (s28c / country
                        :name (s28n2 / name
                            :op1 "Germany"))
                    :mod (s28f / famous)
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :example (s28s / street
                :name (s28n3 / name
                    :op1 "Holbein"
                    :op2 "Place")
                :place (s28h / human-settlement
                    :name (s28n4 / name
                        :op1 "Central"
                        :op2 "London"))
                :ARG1-of (s28n5 / name-02
                    :ARG2 (s28p2 / person
                        :name (s28n6 / name
                            :op1 "Hans"
                            :op2 "Holbein"
                            :op3 "Younger")
                        :ARG1-of (s28h2 / have-role-91
                            :ARG3 (s28p3 / painter
                                :mod (s28r / renaissance))
                            :aspect state
                            :modal-strength full-affirmative))
                    :aspect state
                    :modal-strength full-affirmative))
            :refer-number plural)
        :op2 (s28b / building
            :ARG1-of (s28n7 / name-02
                :ARG2 s28p
                :aspect state
                :modal-strength full-affirmative)
            :example (s28m / museum
                :name (s28n8 / name
                    :op1 "Herschel"
                    :op2 "Museum"
                    :op3 "of"
                    :op4 "Astronomy")
                :mod (s28i / independent)
                :place (s28h3 / human-settlement
                    :name (s28n9 / name
                        :op1 "Bath"))
                :ARG1-of (s28d / dedicate-01
                    :ARG2 (s28a3 / and
                        :op1 (s28l / life
                            :possessor (s28p4 / person
                                :name (s28n10 / name
                                    :op1 "William"
                                    :op2 "Herschel")
                                :mod (s28f2 / famous)
                                :ARG1-of (s28h4 / have-role-91
                                    :ARG3 (s28a4 / astronomer)
                                    :aspect state
                                    :modal-strength full-affirmative)
                                :ARG0-of (s28d2 / discover-01
                                    :ARG1 (s28p5 / planet
                                        :name (s28n11 / name
                                            :op1 "Uranus"))
                                    :temporal (s28d3 / date-entity
                                        :year 1781)
                                    :aspect performance
                                    :modal-strength full-affirmative)))
                        :op2 (s28w / work
                            :possessor s28p4
                            :refer-number plural))
                    :aspect state
                    :modal-strength full-affirmative))
            :refer-number plural))
    :mod (s28a5 / also)
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-8: d0345-s018 (old document) - judge: accept
> Listening Skills: Active listening, such as nodding, asking questions, and making affirmative noises, shows attentiveness and appreciation.

**Held because:** verifier objected. **Judge:** Listen-01 with active; question and noise fixed.

<details><summary>graph before the revision</summary>

```
(s18s / show-01
    :ARG0 (s18t / thing
        :name (s18n / name
            :op1 "Active"
            :op2 "listen-01")
        :mod (s18s2 / skill
            :name (s18n2 / name
                :op1 "Listen"
                :op2 "Skills")))
    :ARG1 (s18a / and
        :op1 (s18a2 / attentiveness)
        :op2 (s18a3 / appreciation))
    :example (s18a4 / and
        :op1 (s18n3 / nod-01
            :aspect activity
            :modal-strength full-affirmative)
        :op2 (s18a5 / ask-01
            :ARG0 s18t
            :aspect activity
            :modal-strength full-affirmative)
        :op3 (s18m / make-01
            :ARG0 s18t
            :ARG1 (s18n4 / noise
                :mod (s18a6 / affirmative)
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative))
    :aspect habitual
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s18s / show-01
    :ARG0 (s18l / listen-01
        :mod (s18a / active)
        :aspect process
        :modal-strength full-affirmative)
    :ARG1 (s18a2 / and
        :op1 (s18a3 / attentiveness)
        :op2 (s18a4 / appreciation))
    :example (s18a5 / and
        :op1 (s18n / nod-01
            :aspect activity
            :modal-strength full-affirmative)
        :op2 (s18a6 / ask-01
            :ARG1 (s18q / question
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative)
        :op3 (s18m / make-01
            :ARG1 (s18n2 / noise
                :mod (s18a7 / affirmative)
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative))
    :aspect habitual
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-9: d0380-s003 (old document) - judge: fix
> As an avid follower of all things tech, I eagerly dove into the comments section to see what others had to say.

**Held because:** verifier objected. **Judge:** use follow-02 (pursue); keep other fixes

<details><summary>graph before the revision</summary>

```
(s3d / dive-01
    :ARG0 (s3p / person
        :ARG0-of (s3f / follow-01
            :ARG1 (s3t / thing
                :mod (s3t2 / tech)
                :refer-number plural)
            :manner (s3a / avid)
            :aspect habitual
            :modal-strength full-affirmative)
        :refer-person 1st
        :refer-number singular)
    :ARG2 (s3s / section
        :mod (s3c / comment
            :refer-number plural))
    :manner (s3e / eager)
    :purpose (s3s2 / see-01
        :ARG0 s3p
        :ARG1 (s3s3 / say-01
            :ARG0 (s3p2 / person
                :mod (s3o / other
                    :refer-number plural)
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s3d / dive-01
    :ARG0 (s3p / person
        :ARG0-of (s3f / follow-02
            :ARG1 (s3t / thing
                :mod (s3t2 / tech)
                :quant all
                :refer-number plural)
            :aspect habitual
            :modal-strength full-affirmative)
        :mod (s3a / avid)
        :refer-person 1st
        :refer-number singular)
    :ARG1 (s3s / section
        :mod (s3c / comment
            :refer-number plural))
    :manner (s3e / eager)
    :purpose (s3s2 / see-01
        :ARG0 s3p
        :ARG1 (s3s3 / say-01
            :ARG0 (s3p2 / person
                :mod (s3o / other
                    :refer-number plural)
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-10: d0167-s007 (old document) - judge: reject
> It is an honor to meet you.

**Held because:** verifier objected. **Judge:** ARG3 is the honor itself; old was correct

<details><summary>graph before the revision</summary>

```
(s8h / honor-01
    :ARG3 (s8m / meet-02
        :ARG1 (s8p / person
            :refer-person 2nd
            :refer-number singular)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s7h / honor-01
    :ARG3 (s7m / meet-02
        :ARG1 (s7p / person
            :refer-person 2nd
            :refer-number singular)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-11: d0435-s066 (new document) - judge: accept
> A common example of this reflex is the cat righting reflex, which allows them to orient themselves in order to land on their feet.

**Held because:** large change (Smatch 0.00). **Judge:** Replaces malformed graph with sound identity-91.

<details><summary>graph before the revision</summary>

```
(s66e / example
    :mod
    :common
    :mod
    :reflex
    :mod
    :cat)
```
</details>

**Final graph:**
```
(s66i / identity-91
    :ARG1 (s66e / example
        :mod (s66c / common)
        :topic (s66r / reflex
            :mod (s66t / this)))
    :ARG2 (s66r2 / reflex
        :mod (s66r3 / righting)
        :mod (s66c2 / cat
            :refer-number plural)
        :ARG0-of (s66a / allow-01
            :ARG1 (s66o / orient-01
                :ARG0 s66c2
                :ARG1 s66c2
                :purpose (s66l / land-01
                    :ARG1 s66c2
                    :place (s66f / foot
                        :part-of s66c2
                        :refer-number plural)
                    :aspect performance
                    :modal-strength partial-affirmative)
                :aspect performance
                :modal-strength neutral-affirmative)
            :aspect habitual
            :modal-strength full-affirmative))
    :aspect state
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-12: d0266-s013 (new document) - judge: accept
> Before long, I discovered another subreddit, r/backyardbirds, where enthusiasts share photos, stories, and advice regarding avian visitors.

**Held because:** verifier objected. **Judge:** passes check; inverse place-of locates sharing; topic for visitors

<details><summary>graph before the revision</summary>

```
(s13d / discover-01
    :ARG0 (s13p / person
        :refer-person 1st
        :refer-number singular)
    :ARG1 (s13s / subreddit
        :mod (s13a / another)
        :name (s13n / name
            :op1 "r"
            :op2 "backyardbirds"))
    :temporal (s13b / before
        :op1 (s13l / long))
    :place (s13s2 / share-01
        :ARG0 (s13e / enthusiast
            :refer-number plural)
        :ARG1 (s13a2 / and
            :op1 (s13p2 / photo
                :refer-number plural)
            :op2 (s13s3 / story
                :refer-number plural)
            :op3 (s13a3 / advise-01
                :ARG0 s13e
                :ARG1 (s13v / visitor
                    :mod (s13a4 / avian)
                    :refer-number plural)
                :aspect process
                :modal-strength full-affirmative))
        :place s13s
        :aspect habitual
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s13d / discover-01
    :ARG0 (s13p / person
        :refer-person 1st
        :refer-number singular)
    :ARG1 (s13s / subreddit
        :mod (s13a / another)
        :name (s13n / name
            :op1 "r"
            :op2 "backyardbirds")
        :place-of (s13s2 / share-01
            :ARG0 (s13e / enthusiast
                :refer-number plural)
            :ARG1 (s13a2 / and
                :op1 (s13p2 / photo
                    :refer-number plural)
                :op2 (s13s3 / story
                    :refer-number plural)
                :op3 (s13a3 / advise-01
                    :ARG0 s13e
                    :topic (s13v / visitor
                        :mod (s13a4 / avian)
                        :refer-number plural)
                    :aspect process
                    :modal-strength full-affirmative))
            :aspect habitual
            :modal-strength full-affirmative))
    :temporal (s13b / before
        :op1 (s13l / long))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-13: d0191-s007 (new document) - judge: accept
> Curious, Emily raised her hand, asking, "So does that mean using 'arse' instead of 'butt' would make us sound unprofessional even if we were discussing something serious?"

**Held because:** verifier objected, large change (Smatch 0.32). **Judge:** Adds raise plus ask-01 speech event with question content.

<details><summary>graph before the revision</summary>

```
(s7r / raise-01
    :ARG0 (s7p / person
        :name (s7n / name
            :op1 "Emily")
        :mod (s7c / curious))
    :ARG1 (s7h / hand
        :possessor s7p)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s7a / and
    :op1 (s7r / raise-01
        :ARG0 (s7p / person
            :name (s7n / name
                :op1 "Emily")
            :mod (s7c / curious))
        :ARG1 (s7h / hand
            :possessor s7p)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s7a2 / ask-01
        :ARG0 s7p
        :ARG1 (s7m / mean-01
            :ARG1 (s7t / thing
                :refer-person 3rd
                :refer-number singular)
            :ARG2 (s7m2 / make-02
                :ARG0 (s7u / use-01
                    :ARG0 (s7p2 / person
                        :refer-person 1st
                        :refer-number plural)
                    :ARG1 (s7w / word
                        :name (s7n2 / name
                            :op1 "arse"))
                    :other-role (s7w2 / word
                        :name (s7n3 / name
                            :op1 "butt"))
                    :aspect performance
                    :modal-strength neutral-affirmative)
                :ARG1 (s7s / sound-01
                    :ARG1 s7p2
                    :ARG2 (s7u2 / unprofessional)
                    :concession (s7d / discuss-01
                        :ARG0 s7p2
                        :ARG1 (s7t2 / thing
                            :mod (s7s2 / serious))
                        :aspect activity
                        :modal-strength neutral-affirmative)
                    :aspect state
                    :modal-strength neutral-affirmative)
                :aspect performance
                :modal-strength neutral-affirmative)
            :aspect state
            :modal-strength neutral-affirmative
            :mode interrogative)
        :aspect performance
        :modal-strength full-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### B-14: d0043-s027 (new document) - judge: accept
> Sometimes, when we face challenges or conflicts, it can be difficult to find a solution right away.

**Held because:** unsure. **Judge:** difficult-01 valid; habitual and neutral modality fit.

<details><summary>graph before the revision</summary>

```
(s27d / difficult-02
    :ARG1 (s27f / find-01
        :ARG1 (s27s / solution)
        :temporal (s27i / immediately)
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s27f2 / face-01
        :ARG0 (s27p / person
            :refer-person 1st
            :refer-number plural)
        :ARG1 (s27o / or
            :op1 (s27c / challenge
                :refer-number plural)
            :op2 (s27c2 / conflict
                :refer-number plural))
        :aspect habitual
        :modal-strength full-affirmative)
    :frequency (s27s2 / sometimes)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s27d / difficult-01
    :ARG1 (s27f / find-01
        :ARG1 (s27s / solution)
        :temporal (s27i / immediately)
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s27f2 / face-01
        :ARG0 (s27p / person
            :refer-person 1st
            :refer-number plural)
        :ARG1 (s27o / or
            :op1 (s27c / challenge
                :refer-number plural)
            :op2 (s27c2 / conflict
                :refer-number plural))
        :aspect habitual
        :modal-strength full-affirmative)
    :frequency (s27s2 / sometimes)
    :aspect habitual
    :modal-strength neutral-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-15: d0059-s006 (new document) - judge: fix
> Recently, Taylor had been using an account on Twitter to keep herself in touch with her fans and friends.

**Held because:** unsure, verifier objected. **Judge:** keep-04 misfits; use contact-01 directly for keep in touch.

<details><summary>graph before the revision</summary>

```
(s6u / use-01
    :ARG0 (s6p / person
        :name (s6n / name
            :op1 "Taylor"))
    :ARG1 (s6a / account)
    :temporal (s6r / recent)
    :purpose (s6k / keep-01
        :ARG0 s6p
        :ARG1 (s6c / contact-01
            :ARG0 s6p
            :ARG1 (s6a2 / and
                :op1 (s6f / fan
                    :possessor s6p
                    :refer-number plural)
                :op2 (s6f2 / friend
                    :possessor s6p
                    :refer-number plural))
            :aspect state
            :modal-strength full-affirmative)
        :aspect activity
        :modal-strength partial-affirmative)
    :medium (s6c2 / company
        :name (s6n2 / name
            :op1 "Twitter"))
    :aspect activity
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s6u / use-01
    :ARG0 (s6p / person
        :name (s6n / name
            :op1 "Taylor"))
    :ARG1 (s6a / account)
    :temporal (s6r / recent)
    :purpose (s6c / contact-01
        :ARG0 s6p
        :ARG1 (s6a2 / and
            :op1 (s6f / fan
                :possessor s6p
                :refer-number plural)
            :op2 (s6f2 / friend
                :possessor s6p
                :refer-number plural))
        :aspect activity
        :modal-strength partial-affirmative)
    :medium (s6c2 / company
        :name (s6n2 / name
            :op1 "Twitter"))
    :aspect activity
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-16: d0107-s006 (new document) - judge: fix
> U.S. military forced rushed to the scene, and managed to kill at least one of the attackers.

**Held because:** verifier objected. **Judge:** rush-01 mover is ARG1, not ARG0

<details><summary>graph before the revision</summary>

```
(s6a / and
    :op1 (s6r / rush-01
        :ARG0 (s6m / military-organization
            :ARG1-of (s6f / force-01
                :aspect performance
                :modal-strength full-affirmative)
            :mod (s6c / country
                :name (s6n / name
                    :op1 "U.S.")))
        :ARG4 (s6s / scene)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s6m2 / manage-01
        :ARG0 s6m
        :ARG1 (s6k / kill-01
            :ARG0 s6m
            :ARG1 (s6a2 / attacker
                :refer-number plural
                :quant (s6a3 / at-least
                    :op1 1))
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```
</details>

**Final graph:**
```
(s6a / and
    :op1 (s6r / rush-01
        :ARG1 (s6m / military-organization
            :mod (s6c / country
                :name (s6n / name
                    :op1 "U.S.")))
        :goal (s6s / scene)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s6m2 / manage-02
        :ARG0 s6m
        :ARG1 (s6k / kill-01
            :ARG0 s6m
            :ARG1 (s6a2 / attacker
                :refer-number plural
                :quant (s6a3 / at-least
                    :op1 1))
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```

[ ] right  [ ] wrong  [ ] note: 

### B-17: d0262-s008 (new document) - judge: accept
> Cheap or worn-out darts may negatively impact your performance due to reduced accuracy and flight distance.

**Held because:** large change (Smatch 0.00). **Judge:** fixes stray reduce-01 and role; correct

<details><summary>graph before the revision</summary>

```
(s8i / impact-01
    :ARG0 (s8o / or
        :op1 (s8d / dart
            :mod (s8c / cheap)
            :refer-number plural)
        :op2 (s8d2 / dart
            :mod (s8w / worn-out)
            :refer-number plural))
    :ARG1 (s8p / performance
        :possessor (s8p2 / person
            :refer-person 2nd
            :refer-number singular))
    :ARG2 (s8n / negative)
    :cause (s8a / and
        :op1 (s8r / reduce-01
            :ARG1 (s8a2 / accuracy)
            :aspect state
            :modal-strength full-affirmative)
        :op2 (s8d3 / distance
            :mod (s8f / flight)
            :reduce-01
            :aspect state
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s8i / impact-01
    :ARG0 (s8o / or
        :op1 (s8d / dart
            :mod (s8c / cheap)
            :refer-number plural)
        :op2 (s8d2 / dart
            :mod (s8w / worn-out)
            :refer-number plural))
    :ARG1 (s8p / performance
        :possessor (s8p2 / person
            :refer-person 2nd
            :refer-number singular))
    :manner (s8n / negative)
    :cause (s8a / and
        :op1 (s8r / reduce-01
            :ARG1 (s8a2 / accuracy)
            :aspect state
            :modal-strength full-affirmative)
        :op2 (s8r2 / reduce-01
            :ARG1 (s8d3 / distance
                :mod (s8f / flight))
            :aspect state
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength neutral-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-18: d0342-s009 (new document) - judge: fix
> The attacks have led to concerns for the Turkish tourism sector, considered important to the country's economy.

**Held because:** verifier objected. **Judge:** consider-02 wrong; consider-01 ARG1 is belief; use important-01 ARG1-of on sector

<details><summary>graph before the revision</summary>

```
(s9l / lead-03
    :ARG0 (s9a / attack-01
        :aspect process
        :modal-strength full-affirmative)
    :ARG2 (s9c / concern-01
        :ARG1 (s9s / sector
            :ARG1-of (s9c2 / consider-01
                :ARG2 (s9i / important-01
                    :ARG1 (s9e / economy
                        :possessor (s9c3 / country))
                    :aspect state
                    :modal-strength full-affirmative)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s9t / tourism)
            :mod (s9c4 / country
                :name (s9n / name
                    :op1 "Turkey")))
        :aspect process
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s9l / lead-03
    :ARG0 (s9a / attack-01
        :aspect process
        :modal-strength full-affirmative)
    :ARG2 (s9c / concern-01
        :ARG1 (s9s / sector
            :ARG1-of (s9i / important-01
                :ARG2 (s9e / economy
                    :possessor s9c2)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s9t / tourism)
            :mod (s9c2 / country
                :name (s9n / name
                    :op1 "Turkey")))
        :aspect process
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-19: d0177-s015 (new document) - judge: fix
> Some parties have suggested that Kanaan's death was arranged to protect others involved in the assassination of Hariri, thus preempting action against others as a result of the pending UN report.

**Held because:** unsure, verifier objected. **Judge:** Move cause onto the act; otherwise preempt clause acceptable

<details><summary>graph before the revision</summary>

```
(s15s / suggest-01
    :ARG0 (s15p / party
        :refer-number plural
        :quant (s15s2 / some))
    :ARG1 (s15a / arrange-01
        :ARG1 (s15d / die-01
            :ARG1 (s15p2 / person
                :name (s15n / name
                    :op1 "Kanaan"))
            :aspect process
            :modal-strength full-affirmative)
        :purpose (s15p3 / protect-01
            :ARG0 s15d
            :ARG1 (s15p4 / person
                :ARG1-of (s15i / involve-01
                    :ARG2 (s15a2 / assassinate-01
                        :ARG0 (s15p5 / person
                            :name (s15n2 / name
                                :op1 "Hariri"))
                        :aspect performance
                        :modal-strength full-affirmative)
                    :aspect state
                    :modal-strength full-affirmative)
                :refer-number plural
                :quant (s15o / other))
            :aspect performance
            :modal-strength partial-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s15s / suggest-01
    :ARG0 (s15p / party
        :refer-number plural
        :quant (s15s2 / some))
    :ARG1 (s15a / arrange-01
        :ARG1 (s15d / die-01
            :ARG1 (s15p2 / person
                :name (s15n / name
                    :op1 "Kanaan"))
            :aspect process
            :modal-strength full-affirmative)
        :purpose (s15a2 / and
            :op1 (s15p3 / protect-01
                :ARG1 (s15p4 / person
                    :ARG1-of (s15i / involve-01
                        :ARG2 (s15a3 / assassinate-01
                            :ARG1 (s15p5 / person
                                :name (s15n2 / name
                                    :op1 "Hariri"))
                            :aspect performance
                            :modal-strength full-affirmative)
                        :aspect state
                        :modal-strength full-affirmative)
                    :refer-number plural
                    :quant (s15o / other))
                :aspect performance
                :modal-strength partial-affirmative)
            :op2 (s15p6 / preempt-01
                :ARG1 (s15a4 / act-02
                    :affectee s15p4
                    :cause (s15r / report
                        :mod (s15p7 / pending)
                        :possessor (s15o2 / organization
                            :name (s15n3 / name
                                :op1 "UN")))
                    :aspect process)
                :aspect performance
                :modal-strength partial-affirmative))
        :aspect performance
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 

### B-20: d0020-s001 (new document) - judge: accept
> Once upon a time in the town of Harmonyville, the school decided to team up with local organizations and businesses to make learning even more fun and exciting for its students.

**Held because:** verifier objected. **Judge:** Fixes unknown frames and roles; intensifier acceptable for 'even more'.

<details><summary>graph before the revision</summary>

```
(s1d / decide-01
    :ARG0 (s1s / school)
    :ARG1 (s1t / team_up-01
        :ARG0 s1s
        :ARG1 (s1a / and
            :op1 (s1o / organization
                :mod (s1l / local)
                :refer-number plural)
            :op2 (s1b / business
                :mod (s1l2 / local)
                :refer-number plural))
        :purpose (s1m / make-01
            :ARG0 s1s
            :ARG1 (s1a2 / and
                :op1 (s1f / fun-01
                    :ARG1 (s1l3 / learn-01
                        :aspect process
                        :modal-strength full-affirmative)
                    :ARG2 (s1m2 / more)
                    :aspect state
                    :modal-strength full-affirmative)
                :op2 (s1e / exciting-01
                    :ARG1 s1l3
                    :ARG2 (s1m3 / more)
                    :aspect state
                    :modal-strength full-affirmative))
            :ARG2 (s1s2 / student
                :possessor s1s
                :refer-number plural)
            :aspect performance
            :modal-strength partial-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s1o2 / once-upon-a-time)
    :place (s1h / human-settlement
        :name (s1n / name
            :op1 "Harmonyville"))
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Final graph:**
```
(s1d / decide-01
    :ARG0 (s1s / school)
    :ARG1 (s1t / team_up-02
        :ARG0 s1s
        :ARG1 (s1a / and
            :op1 (s1o / organization
                :mod (s1l / local)
                :refer-number plural)
            :op2 (s1b / business
                :mod (s1l2 / local)
                :refer-number plural))
        :purpose (s1m / make-02
            :ARG0 s1s
            :ARG1 (s1a2 / and
                :op1 (s1f / fun-01
                    :ARG0 (s1s2 / student
                        :possessor s1s
                        :refer-number plural)
                    :ARG1 (s1l3 / learn-01
                        :aspect process
                        :modal-strength full-affirmative)
                    :degree intensifier
                    :aspect state
                    :modal-strength full-affirmative)
                :op2 (s1e / excite-01
                    :ARG0 s1l3
                    :ARG1 s1s2
                    :degree intensifier
                    :aspect state
                    :modal-strength full-affirmative))
            :aspect performance
            :modal-strength partial-affirmative)
        :aspect performance
        :modal-strength partial-affirmative)
    :temporal (s1o2 / once-upon-a-time)
    :place (s1h / human-settlement
        :name (s1n / name
            :op1 "Harmonyville"))
    :aspect performance
    :modal-strength full-affirmative)
```

[ ] right  [ ] wrong  [ ] note: 
