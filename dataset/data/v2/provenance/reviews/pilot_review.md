# Pilot review (10 documents)

Two parts. **A** is the acceptance sample: 20 repairs that were applied automatically to the five pilot documents reviewed with Gemini in v1 (d0045, d0146, d0148, d0169, d0343); your accept/reject rate here is the quality estimate of the workflow. **B** is everything the workflow did not apply on its own (repairer unsure, verifier objected, large change). Tick one box per item.

## A. Sample of applied repairs (documents reviewed with Gemini in v1)

### A-1: d0148-s014

> Tom and Jane were glad they got to explore the lightning together.

**Changes:**

- SENSE: `glad-00` → `glad-02`
- ROLE: `ARG0 Tom and Jane, ARG1 explore` → `ARG0 explore (stimulus), ARG1 Tom and Jane`

<details><summary>old graph</summary>

```
(s14g / glad-00
    :ARG0 (s14a / and
        :op1 (s14p / person
            :name (s14n / name
                :op1 "Tom"))
        :op2 (s14p2 / person
            :name (s14n2 / name
                :op1 "Jane")))
    :ARG1 (s14e / explore-01
        :ARG0 s14a
        :ARG1 (s14l / lightning)
        :mod (s14t / together)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s14g / glad-02
    :ARG0 (s14e / explore-01
        :ARG0 (s14a / and
            :op1 (s14p / person
                :name (s14n / name
                    :op1 "Tom"))
            :op2 (s14p2 / person
                :name (s14n2 / name
                    :op1 "Jane")))
        :ARG1 (s14l / lightning)
        :mod (s14t / together)
        :aspect performance
        :modal-strength full-affirmative)
    :ARG1 s14a
    :aspect state
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [x] accept [ ] reject [ ] fix:

### A-2: d0169-s006

> It is the largest interchange in the Southern Hemisphere.

**Changes:**

- ABSTRACT: `have-role-91 ARG3` → `identity-91 ARG2`
- NAME: `hemispheric-part southern` → `world-region named Southern Hemisphere`
- EXTRA: `earth` → `removed`

<details><summary>old graph</summary>

```
(s6h / have-role-91
    :ARG1 (s6t / thing
        :refer-person 3rd
        :refer-number singular)
    :ARG3 (s6i / interchange
        :ARG1-of (s6h2 / have-degree-91
            :ARG2 (s6l / large)
            :ARG3 (s6m / most)
            :aspect state
            :modal-strength full-affirmative)
        :place (s6h3 / hemispheric-part
            :mod (s6s / southern)
            :part-of (s6e / earth)))
    :aspect state
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s6h / identity-91
    :ARG1 (s6t / thing
        :refer-person 3rd
        :refer-number singular)
    :ARG2 (s6i / interchange
        :ARG1-of (s6h2 / have-degree-91
            :ARG2 (s6l / large)
            :ARG3 (s6m / most)
            :aspect state
            :modal-strength full-affirmative)
        :place (s6h3 / world-region
            :name (s6n / name
                :op1 "Southern"
                :op2 "Hemisphere")))
    :aspect state
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [x] accept [ ] reject [ ] fix:

### A-3: d0045-s004

> Two years later, he starred with Dustin Hoffman in the Academy Award for Best Picture-winning drama Rain Man (1988), and also appeared in the Golden Raspberry Award for Worst Picture-winning romantic drama Cocktail (1988).

**Changes:**

- ROLE: `drama ARG1-of win-01 ARG2 award` → `ARG0-of win-01 ARG1 award`
- ROLE: `drama ARG1-of win-01 ARG2 award` → `ARG0-of win-01 ARG1 award`
- EXTRA: `mod man/rain` → `removed`
- SENSE: `appear-00` → `appear-01 ARG1, :place drama`
- OTHER: `date-entity quant 2` → `temporal-quantity`
- MISSING: `also dropped` → `mod also`

<details><summary>old graph</summary>

```
(s4a / and
    :op1 (s4s / star-01
        :ARG1 (s4p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s4d / drama
            :ARG1-of (s4w / win-01
                :ARG2 (s4a2 / award
                    :name (s4n / name
                        :op1 "Academy"
                        :op2 "Award"
                        :op3 "for"
                        :op4 "Best"
                        :op5 "Picture"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s4n2 / name
                :op1 "Rain"
                :op2 "Man")
            :mod (s4m / man
                :mod (s4r / rain))
            :temporal (s4d2 / date-entity
                :year 1988))
        :temporal (s4l / later
            :op1 (s4d3 / date-entity
                :unit (s4y / year)
                :quant 2))
        :companion (s4p2 / person
            :name (s4n3 / name
                :op1 "Dustin"
                :op2 "Hoffman"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s4a3 / appear-00
        :ARG0 s4p
        :ARG1 (s4d4 / drama
            :ARG1-of (s4w2 / win-01
                :ARG2 (s4a4 / award
                    :name (s4n4 / name
                        :op1 "Golden"
                        :op2 "Raspberry"
                        :op3 "Award"
                        :op4 "for"
                        :op5 "Worst"
                        :op6 "Picture"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s4n5 / name
                :op1 "Cocktail")
            :mod (s4r2 / romantic)
            :temporal (s4d5 / date-entity
                :year 1988))
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s4a / and
    :op1 (s4s / star-01
        :ARG1 (s4p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s4d / drama
            :ARG0-of (s4w / win-01
                :ARG1 (s4a2 / award
                    :name (s4n / name
                        :op1 "Academy"
                        :op2 "Award"
                        :op3 "for"
                        :op4 "Best"
                        :op5 "Picture"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s4n2 / name
                :op1 "Rain"
                :op2 "Man")
            :temporal (s4d2 / date-entity
                :year 1988))
        :temporal (s4l / later
            :op1 (s4t / temporal-quantity
                :unit (s4y / year)
                :quant 2))
        :companion (s4p2 / person
            :name (s4n3 / name
                :op1 "Dustin"
                :op2 "Hoffman"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s4a3 / appear-01
        :ARG1 s4p
        :mod (s4a5 / also)
        :place (s4d4 / drama
            :ARG0-of (s4w2 / win-01
                :ARG1 (s4a4 / award
                    :name (s4n4 / name
                        :op1 "Golden"
                        :op2 "Raspberry"
                        :op3 "Award"
                        :op4 "for"
                        :op5 "Worst"
                        :op6 "Picture"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s4n5 / name
                :op1 "Cocktail")
            :mod (s4r2 / romantic)
            :temporal (s4d5 / date-entity
                :year 1988))
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [x] accept [ ] reject [ ] fix:

### A-4: d0146-s013

> Minimal requirements: very few extra packages required.

**Changes:**

- EXTRA: `ARG2 requirement (heading)` → `removed`
- MISSING: `no degree` → `degree intensifier`

<details><summary>old graph</summary>

```
(s13r / require-01
    :ARG1 (s13p / package
        :mod (s13e / extra)
        :refer-number plural
        :quant (s13f / few))
    :ARG2 (s13r2 / requirement
        :mod (s13m / minimal)
        :refer-number plural)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s13r / require-01
    :ARG1 (s13p / package
        :mod (s13e / extra)
        :refer-number plural
        :quant (s13f / few
            :degree intensifier))
    :aspect state
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [x] accept [ ] reject [ ] fix:

### A-5: d0343-s003

> But today, he noticed something different - junk mail!

**Changes:**

- SENSE: `differ-01` → `differ-02`

<details><summary>old graph</summary>

```
(s3n / notice-01
    :ARG0 (s3p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s3t / thing
        :ARG1-of (s3d / differ-01
            :aspect state
            :modal-strength full-affirmative)
        :mod (s3m / mail
            :mod (s3j / junk)))
    :temporal (s3t2 / today)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s3n / notice-01
    :ARG0 (s3p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s3t / thing
        :ARG1-of (s3d / differ-02
            :aspect state
            :modal-strength full-affirmative)
        :mod (s3m / mail
            :mod (s3j / junk)))
    :temporal (s3t2 / today)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [x] accept [ ] reject [ ] fix:

### A-6: d0343-s002

> Tommy, a curious little boy, received lots of letters in his mailbox every day.

**Changes:**

- ASPECT: `performance` → `habitual`
- OTHER: `daily` → `rate-entity-91 once per day`

<details><summary>old graph</summary>

```
(s2r / receive-01
    :ARG0 (s2p / person
        :name (s2n / name
            :op1 "Tommy")
        :mod (s2c / curious)
        :mod (s2l / little)
        :mod (s2b / boy))
    :ARG1 (s2l2 / letter
        :refer-number plural
        :quant (s2m / many))
    :place (s2m2 / mailbox
        :possessor s2p)
    :frequency (s2d / daily)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s2r / receive-01
    :ARG0 (s2p / person
        :name (s2n / name
            :op1 "Tommy")
        :mod (s2c / curious)
        :mod (s2l / little)
        :mod (s2b / boy))
    :ARG1 (s2l2 / letter
        :refer-number plural
        :quant (s2m / many))
    :place (s2m2 / mailbox
        :possessor s2p)
    :frequency (s2d / rate-entity-91
        :ARG1 1
        :ARG2 (s2t / temporal-quantity
            :quant 1
            :unit (s2d2 / day)))
    :aspect habitual
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-7: d0169-s004

> The most complicated interchange along the motorway is the Lighthorse Interchange at Eastern Creek.

**Changes:**

- ENTITY_TYPE: `location` → `human-settlement`
- EXTRA: `duplicate name and 'along' concept` → `removed`

<details><summary>old graph</summary>

```
(s4i / identity-91
    :ARG1 (s4i2 / interchange
        :ARG1-of (s4h / have-degree-91
            :ARG2 (s4c / complicated)
            :ARG3 (s4m / most)
            :aspect state
            :modal-strength full-affirmative)
        :name (s4n / name
            :op1 "Lighthorse"
            :op2 "Interchange")
        :mod (s4a / along)
        :place (s4m2 / motorway))
    :ARG2 (s4i3 / interchange
        :name (s4n2 / name
            :op1 "Lighthorse"
            :op2 "Interchange")
        :place (s4l / location
            :name (s4n3 / name
                :op1 "Eastern"
                :op2 "Creek")))
    :aspect state)
```

</details>

<details><summary>new graph</summary>

```
(s4i / identity-91
    :ARG1 (s4i2 / interchange
        :ARG1-of (s4h / have-degree-91
            :ARG2 (s4c / complicated)
            :ARG3 (s4m / most)
            :aspect state
            :modal-strength full-affirmative)
        :place (s4m2 / motorway))
    :ARG2 (s4i3 / interchange
        :name (s4n2 / name
            :op1 "Lighthorse"
            :op2 "Interchange")
        :place (s4l / human-settlement
            :name (s4n3 / name
                :op1 "Eastern"
                :op2 "Creek")))
    :aspect state)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-8: d0146-s017

> Uses a database for storage with support for MySQL and PostgreSQL.

**Changes:**

- ENTITY_TYPE: `thing` → `computer-program`
- MODAL: `full-affirmative` → `partial-affirmative`

<details><summary>old graph</summary>

```
(s17u / use-01
    :ARG1 (s17d / database
        :mod (s17s / support
            :topic (s17a / and
                :op1 (s17t / thing
                    :name (s17n / name
                        :op1 "MySQL"))
                :op2 (s17t2 / thing
                    :name (s17n2 / name
                        :op1 "PostgreSQL")))))
    :purpose (s17s2 / store-01
        :ARG1 s17d
        :aspect process
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s17u / use-01
    :ARG1 (s17d / database
        :mod (s17s / support
            :topic (s17a / and
                :op1 (s17t / computer-program
                    :name (s17n / name
                        :op1 "MySQL"))
                :op2 (s17t2 / computer-program
                    :name (s17n2 / name
                        :op1 "PostgreSQL")))))
    :purpose (s17s2 / store-01
        :ARG1 s17d
        :aspect process
        :modal-strength partial-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-9: d0169-s014

> The Westlink M7 motorway will be free to travel on until January 15, 2006.

**Changes:**

- SENSE: `free-00` → `free-03`
- NAME: `M7 plus company Westlink` → `name Westlink M7`

<details><summary>old graph</summary>

```
(s14f / free-00
    :ARG1 (s14t / travel-01
        :ARG1 (s14m / motorway
            :name (s14n / name
                :op1 "M7")
            :mod (s14c / company
                :name (s14n2 / name
                    :op1 "Westlink")))
        :temporal (s14u / until
            :op1 (s14d / date-entity
                :day 15
                :month 1
                :year 2006))
        :aspect performance
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s14f / free-03
    :ARG1 (s14t / travel-01
        :ARG1 (s14m / motorway
            :name (s14n / name
                :op1 "Westlink"
                :op2 "M7"))
        :temporal (s14u / until
            :op1 (s14d / date-entity
                :day 15
                :month 1
                :year 2006))
        :aspect performance
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-10: d0148-s006

> Tom was happy to lend her the binoculars and said, "Sure, here you go!"

**Changes:**

- ROLE: `ARG2 lend-01, ARG1 Tom` → `ARG0 lend-01 (stimulus), ARG1 Tom (experiencer)`

<details><summary>old graph</summary>

```
(s6a / and
    :op1 (s6h / happy-01
        :ARG1 (s6p / person
            :name (s6n / name
                :op1 "Tom"))
        :ARG2 (s6l / lend-01
            :ARG0 s6p
            :ARG1 (s6b / binocular
                :refer-number plural)
            :ARG2 (s6p2 / person
                :refer-person 3rd
                :refer-number singular)
            :aspect performance
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s6s / say-01
        :ARG0 s6p
        :ARG1 (s6g / give-01
            :ARG0 s6p
            :ARG1 s6b
            :ARG2 s6p2
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s6a / and
    :op1 (s6h / happy-01
        :ARG0 (s6l / lend-01
            :ARG0 (s6p / person
                :name (s6n / name
                    :op1 "Tom"))
            :ARG1 (s6b / binocular
                :refer-number plural)
            :ARG2 (s6p2 / person
                :refer-person 3rd
                :refer-number singular)
            :aspect performance
            :modal-strength full-affirmative)
        :ARG1 s6p
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s6s / say-01
        :ARG0 s6p
        :ARG1 (s6g / give-01
            :ARG0 s6p
            :ARG1 s6b
            :ARG2 s6p2
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-11: d0146-s008

> Full template support: easily switch between available styles or add custom styles.

**Changes:**

- OTHER: `and` → `or`
- SENSE: `add-01` → `add-02`
- OTHER: `no mode` → `mode imperative both conjuncts, partial`

<details><summary>old graph</summary>

```
(s8a / and
    :op1 (s8s / switch-01
        :ARG0 (s8p / person
            :refer-person 2nd
            :refer-number singular)
        :ARG1 (s8s2 / style
            :mod (s8a2 / available)
            :refer-number plural)
        :manner (s8e / easy)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s8a3 / add-01
        :ARG0 s8p
        :ARG1 (s8s3 / style
            :mod (s8c / custom)
            :refer-number plural)
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s8a / or
    :op1 (s8s / switch-01
        :ARG0 (s8p / person
            :refer-person 2nd
            :refer-number singular)
        :ARG1 (s8s2 / style
            :mod (s8a2 / available)
            :refer-number plural)
        :manner (s8e / easy)
        :aspect performance
        :modal-strength partial-affirmative
        :mode imperative)
    :op2 (s8a3 / add-02
        :ARG0 s8p
        :ARG1 (s8s3 / style
            :mod (s8c / custom)
            :refer-number plural)
        :aspect performance
        :modal-strength partial-affirmative
        :mode imperative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-12: d0343-s022

> While flipping pages, Mrs. Smith suggested visiting the beautiful Sunflower Field nearby.

**Changes:**

- EXTRA: `mod mrs` → `removed`
- MISSING: `no beautiful` → `mod beautiful`
- NAME: `Sunflower` → `Sunflower Field`
- ENTITY_TYPE: `field` → `thing`

<details><summary>old graph</summary>

```
(s22s / suggest-01
    :ARG0 (s22p / person
        :name (s22n / name
            :op1 "Smith")
        :mod (s22m / mrs))
    :ARG1 (s22v / visit-01
        :ARG0 s22p
        :ARG1 (s22f / field
            :name (s22n2 / name
                :op1 "Sunflower")
            :mod (s22n3 / nearby))
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s22f2 / flip-01
        :ARG0 s22p
        :ARG1 (s22p2 / page
            :refer-number plural)
        :aspect activity
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s22s / suggest-01
    :ARG0 (s22p / person
        :name (s22n / name
            :op1 "Smith"))
    :ARG1 (s22v / visit-01
        :ARG0 s22p
        :ARG1 (s22f / thing
            :name (s22n2 / name
                :op1 "Sunflower"
                :op2 "Field")
            :mod (s22b / beautiful)
            :mod (s22n3 / nearby))
        :aspect performance
        :modal-strength full-affirmative)
    :temporal (s22f2 / flip-01
        :ARG0 s22p
        :ARG1 (s22p2 / page
            :refer-number plural)
        :aspect activity
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-13: d0045-s017

> Three years later he appeared in the satirical action comedy Tropic Thunder and played German army officer Claus von Stauffenberg in the historical thriller Valkyrie (both in 2008).

**Changes:**

- OTHER: `date-entity year 3` → `temporal-quantity 3 years`
- MISSING: `absent` → `mod action on Tropic Thunder`
- ENTITY_TYPE: `german` → `country Germany`
- SENSE: `play-01` → `play-02, :place thriller`
- NAME: `absent` → `Valkyrie name`

<details><summary>old graph</summary>

```
(s17a / and
    :temporal (s17d / date-entity
        :year 2008)
    :op1 (s17a2 / appear-01
        :ARG1 (s17p / person
            :refer-person 3rd
            :refer-number singular)
        :temporal (s17l / later
            :op1 (s17d2 / date-entity
                :year 3))
        :place (s17c / comedy
            :name (s17n / name
                :op1 "Tropic"
                :op2 "Thunder")
            :mod (s17s / satirical))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s17p2 / play-01
        :ARG0 s17p
        :ARG1 (s17p3 / person
            :ARG1-of (s17h / have-org-role-92
                :ARG2 (s17a3 / army
                    :mod (s17g / german))
                :ARG3 (s17o / officer)
                :aspect state
                :modal-strength full-affirmative)
            :name (s17n2 / name
                :op1 "Claus"
                :op2 "von"
                :op3 "Stauffenberg"))
        :ARG2 (s17t / thriller
            :mod (s17h2 / historical))
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s17a / and
    :temporal (s17d / date-entity
        :year 2008)
    :op1 (s17a2 / appear-01
        :ARG1 (s17p / person
            :refer-person 3rd
            :refer-number singular)
        :temporal (s17l / later
            :op1 (s17t2 / temporal-quantity
                :unit (s17y / year)
                :quant 3))
        :place (s17c / comedy
            :name (s17n / name
                :op1 "Tropic"
                :op2 "Thunder")
            :mod (s17s / satirical)
            :mod (s17a4 / action))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s17p2 / play-02
        :ARG0 s17p
        :ARG1 (s17p3 / person
            :ARG1-of (s17h / have-org-role-92
                :ARG2 (s17a3 / army
                    :mod (s17g / country
                    :name (s17n3 / name
                        :op1 "Germany")))
                :ARG3 (s17o / officer)
                :aspect state
                :modal-strength full-affirmative)
            :name (s17n2 / name
                :op1 "Claus"
                :op2 "von"
                :op3 "Stauffenberg"))
        :place (s17t / thriller
            :name (s17n4 / name
                :op1 "Valkyrie")
            :mod (s17h2 / historical))
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-14: d0146-s015

> Extensive API: developers can add both normal plugins and administration plugins.

**Changes:**

- SENSE: `add-01` → `add-02`

<details><summary>old graph</summary>

```
(s15a / add-01
    :ARG0 (s15d / developer
        :refer-number plural)
    :ARG1 (s15a2 / and
        :op1 (s15p / plugin
            :mod (s15n / normal)
            :refer-number plural)
        :op2 (s15p2 / plugin
            :mod (s15a3 / administration)
            :refer-number plural))
    :aspect performance
    :modal-strength neutral-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s15a / add-02
    :ARG0 (s15d / developer
        :refer-number plural)
    :ARG1 (s15a2 / and
        :op1 (s15p / plugin
            :mod (s15n / normal)
            :refer-number plural)
        :op2 (s15p2 / plugin
            :mod (s15a3 / administration)
            :refer-number plural))
    :aspect performance
    :modal-strength neutral-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-15: d0343-s005

> His mom, Mrs. Smart, overheard him and started a conversation.

**Changes:**

- ROLE: `name on relative, mom as theme` → `name on mom node; ARG2 relative is him`
- SENSE: `hear-01` → `overhear-01`
- EVENT_NOUN: `conversation` → `converse-01`

<details><summary>old graph</summary>

```
(s5a / and
    :op1 (s5h / hear-01
        :ARG0 (s5p / person
            :ARG1-of (s5h2 / have-rel-role-92
                :ARG2 (s5p2 / person
                    :name (s5n / name
                        :op1 "Smart"))
                :ARG3 (s5m / mom)
                :aspect state
                :modal-strength full-affirmative))
        :ARG1 (s5p3 / person
            :refer-person 3rd
            :refer-number singular)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s5s / start-01
        :ARG0 s5p
        :ARG1 (s5c / conversation)
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s5a / and
    :op1 (s5h / overhear-01
        :ARG0 (s5p / person
            :ARG1-of (s5h2 / have-rel-role-92
                :ARG2 (s5p3 / person
                    :refer-person 3rd
                    :refer-number singular)
                :ARG3 (s5m / mom)
                :aspect state
                :modal-strength full-affirmative)
            :name (s5n / name
                :op1 "Smart"))
        :ARG1 s5p3
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s5s / start-01
        :ARG0 s5p
        :ARG1 (s5c / converse-01
            :aspect process
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-16: d0045-s012

> In 1999, Cruise starred in the Stanley Kubrick-directed erotic thriller Eyes Wide Shut opposite his then wife Nicole Kidman, and also appeared in the Paul Thomas Anderson-directed drama Magnolia.

**Changes:**

- ROLE: `appear-01 ARG1-of film` → `appear-01 :place film`

<details><summary>old graph</summary>

```
(s12a / and
    :op1 (s12s / star-01
        :ARG1 (s12p / person
            :name (s12n / name
                :op1 "Cruise"))
        :ARG2 (s12f / film
            :ARG1-of (s12d / direct-01
                :ARG0 (s12p2 / person
                    :name (s12n2 / name
                        :op1 "Stanley"
                        :op2 "Kubrick"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s12n3 / name
                :op1 "Eyes"
                :op2 "Wide"
                :op3 "Shut")
            :mod (s12e / erotic)
            :mod (s12t / thriller))
        :temporal (s12d2 / date-entity
            :year 1999)
        :companion (s12p3 / person
            :ARG1-of (s12h / have-rel-role-92
                :ARG2 s12p
                :ARG3 (s12w / wife)
                :temporal (s12t2 / then)
                :aspect state
                :modal-strength full-affirmative)
            :name (s12n4 / name
                :op1 "Nicole"
                :op2 "Kidman"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s12a2 / appear-01
        :ARG1 s12p
        :ARG1-of (s12f2 / film
            :ARG1-of (s12d3 / direct-01
                :ARG0 (s12p4 / person
                    :name (s12n5 / name
                        :op1 "Paul"
                        :op2 "Thomas"
                        :op3 "Anderson"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s12n6 / name
                :op1 "Magnolia")
            :mod (s12d4 / drama))
        :mod (s12a3 / also)
        :temporal s12d2
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s12a / and
    :op1 (s12s / star-01
        :ARG1 (s12p / person
            :name (s12n / name
                :op1 "Cruise"))
        :ARG2 (s12f / film
            :ARG1-of (s12d / direct-01
                :ARG0 (s12p2 / person
                    :name (s12n2 / name
                        :op1 "Stanley"
                        :op2 "Kubrick"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s12n3 / name
                :op1 "Eyes"
                :op2 "Wide"
                :op3 "Shut")
            :mod (s12e / erotic)
            :mod (s12t / thriller))
        :temporal (s12d2 / date-entity
            :year 1999)
        :companion (s12p3 / person
            :ARG1-of (s12h / have-rel-role-92
                :ARG2 s12p
                :ARG3 (s12w / wife)
                :temporal (s12t2 / then)
                :aspect state
                :modal-strength full-affirmative)
            :name (s12n4 / name
                :op1 "Nicole"
                :op2 "Kidman"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s12a2 / appear-01
        :ARG1 s12p
        :place (s12f2 / film
            :ARG1-of (s12d3 / direct-01
                :ARG0 (s12p4 / person
                    :name (s12n5 / name
                        :op1 "Paul"
                        :op2 "Thomas"
                        :op3 "Anderson"))
                :aspect performance
                :modal-strength full-affirmative)
            :name (s12n6 / name
                :op1 "Magnolia")
            :mod (s12d4 / drama))
        :mod (s12a3 / also)
        :temporal s12d2
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-17: d0343-s012

> As they continued talking, Mr. Brainy walked by.

**Changes:**

- NAME: `Mr. brainy` → `Brainy`
- ROLE: `ARG1` → `ARG0`
- ROLE: `ARG0 Brainy` → `ARG0 they`
- ASPECT: `performance` → `endeavor`
- OTHER: `direction` → `path`

<details><summary>old graph</summary>

```
(s12w / walk-01
    :ARG1 (s12p / person
        :name (s12n / name
            :op1 "Mr."
            :op2 "brainy"))
    :temporal (s12c / continue-01
        :ARG1 (s12t / talk-01
            :ARG0 s12p
            :aspect activity
            :modal-strength full-affirmative)
        :aspect activity
        :modal-strength full-affirmative)
    :direction (s12b / by)
    :aspect performance
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s12w / walk-01
    :ARG0 (s12p / person
        :name (s12n / name
            :op1 "Brainy"))
    :temporal (s12c / continue-01
        :ARG1 (s12t / talk-01
            :ARG0 (s12p2 / person
                :refer-person 3rd
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative)
        :aspect activity
        :modal-strength full-affirmative)
    :path (s12b / by)
    :aspect endeavor
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-18: d0343-s015

> Did you know that advertisement businesses rely heavily on geography and demographics when targeting audiences?

**Changes:**

- MISSING: `no mode` → `mode interrogative`

<details><summary>old graph</summary>

```
(s15k / know-01
    :ARG0 (s15p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s15r / rely-01
        :ARG0 (s15b / business
            :mod (s15a / advertisement)
            :refer-number plural)
        :ARG1 (s15a2 / and
            :op1 (s15g / geography)
            :op2 (s15d / demographic
                :refer-number plural))
        :temporal (s15t / target-01
            :ARG0 s15b
            :ARG1 (s15a3 / audience
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :degree intensifier
        :aspect habitual
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength neutral-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s15k / know-01
    :ARG0 (s15p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s15r / rely-01
        :ARG0 (s15b / business
            :mod (s15a / advertisement)
            :refer-number plural)
        :ARG1 (s15a2 / and
            :op1 (s15g / geography)
            :op2 (s15d / demographic
                :refer-number plural))
        :temporal (s15t / target-01
            :ARG0 s15b
            :ARG1 (s15a3 / audience
                :refer-number plural)
            :aspect performance
            :modal-strength full-affirmative)
        :degree intensifier
        :aspect habitual
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength neutral-affirmative
    :mode interrogative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-19: d0343-s007

> They want us to learn about their products, hoping we will buy some.

**Changes:**

- EXTRA: `thing with have-mod-91 around products` → `product directly ARG1 of learn-01`
- ROLE: `cause` → `purpose`

<details><summary>old graph</summary>

```
(s7w / want-01
    :ARG0 (s7p / person
        :refer-person 3rd
        :refer-number plural)
    :ARG1 (s7l / learn-01
        :ARG0 (s7p2 / person
            :refer-person 1st
            :refer-number plural)
        :ARG1 (s7t / thing
            :ARG1-of (s7h / have-mod-91
                :ARG2 (s7p3 / product
                    :possessor s7p
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :refer-number plural)
        :aspect performance
        :modal-strength neutral-affirmative)
    :cause (s7h2 / hope-01
        :ARG0 s7p
        :ARG1 (s7b / buy-01
            :ARG0 s7p2
            :ARG1 (s7t2 / thing
                :quant (s7s / some))
            :aspect performance
            :modal-strength neutral-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

<details><summary>new graph</summary>

```
(s7w / want-01
    :ARG0 (s7p / person
        :refer-person 3rd
        :refer-number plural)
    :ARG1 (s7l / learn-01
        :ARG0 (s7p2 / person
            :refer-person 1st
            :refer-number plural)
        :ARG1 (s7p3 / product
            :possessor s7p
            :refer-number plural)
        :aspect performance
        :modal-strength neutral-affirmative)
    :purpose (s7h2 / hope-01
        :ARG0 s7p
        :ARG1 (s7b / buy-01
            :ARG0 s7p2
            :ARG1 (s7t2 / thing
                :quant (s7s / some))
            :aspect performance
            :modal-strength neutral-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

### A-20: d0146-s014

> File manager: create folders and Copy, upload and rename files in a chrooted environment.

**Changes:**

- ASPECT: `process` → `performance`
- ASPECT: `process` → `performance`

<details><summary>old graph</summary>

```
(s14a / and
    :op1 (s14c / create-01
        :ARG0 (s14m / manager
            :mod (s14f / file))
        :ARG1 (s14f2 / folder
            :refer-number plural)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s14u / upload-01
        :ARG0 s14m
        :ARG1 (s14f3 / file
            :refer-number plural)
        :place (s14e / environment
            :mod (s14c2 / chrooted))
        :aspect process
        :modal-strength full-affirmative)
    :op3 (s14r / rename-01
        :ARG0 s14m
        :ARG1 (s14f4 / file
            :refer-number plural)
        :place s14e
        :aspect performance
        :modal-strength full-affirmative)
    :op4 (s14c3 / copy-01
        :ARG0 s14m
        :ARG1 s14f3
        :place s14e
        :aspect process
        :modal-strength full-affirmative))
```

</details>

<details><summary>new graph</summary>

```
(s14a / and
    :op1 (s14c / create-01
        :ARG0 (s14m / manager
            :mod (s14f / file))
        :ARG1 (s14f2 / folder
            :refer-number plural)
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s14u / upload-01
        :ARG0 s14m
        :ARG1 (s14f3 / file
            :refer-number plural)
        :place (s14e / environment
            :mod (s14c2 / chrooted))
        :aspect performance
        :modal-strength full-affirmative)
    :op3 (s14r / rename-01
        :ARG0 s14m
        :ARG1 (s14f4 / file
            :refer-number plural)
        :place s14e
        :aspect performance
        :modal-strength full-affirmative)
    :op4 (s14c3 / copy-01
        :ARG0 s14m
        :ARG1 s14f3
        :place s14e
        :aspect performance
        :modal-strength full-affirmative))
```

</details>

**Your verdict:** [ ] accept [ ] reject [ ] fix:

## B. (replaced) The old queue is gone

The second judge now decides every held change itself (accept, fix or reject). Nothing blocks on you; all judged items are in `dataset/data/v2/work/*/monitor.jsonl`. Part C below is a small sample of the judge's decisions, so your review also measures the judge.

## C. Sample of the judge's decisions (10)

### C-1: d0169-s008 — judge: fix
> Motorists will be able to tell if an interchange is open as it will be indicated by signs.

**Held because:** unsure. **Judge:** If-clause is not a question; remove interrogative mode

<details><summary>old graph</summary>

```
(s8a / able-01
    :ARG1 (s8t / tell-02
        :ARG0 (s8p / person
            :refer-number plural)
        :ARG1 (s8i / interchange)
        :ARG2 (s8o / open-01
            :ARG1 s8i
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect performance
        :modal-strength neutral-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s8a / able-01
    :ARG1 (s8p / person
        :refer-number plural)
    :ARG2 (s8t / tell-02
        :ARG0 s8p
        :ARG1 (s8o / open-09
            :ARG1 (s8i / interchange)
            :aspect state
            :modal-strength neutral-affirmative
            :mode interrogative)
        :aspect performance
        :modal-strength neutral-affirmative)
    :cause (s8d / indicate-01
        :ARG0 (s8g / sign
            :refer-number plural)
        :ARG1 s8i
        :aspect state
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

<details><summary>final graph</summary>

```
(s8a / able-01
    :ARG1 (s8p / person
        :refer-number plural)
    :ARG2 (s8t / tell-02
        :ARG0 s8p
        :ARG1 (s8o / open-09
            :ARG1 (s8i / interchange)
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect performance
        :modal-strength neutral-affirmative)
    :cause (s8d / indicate-01
        :ARG0 (s8g / sign
            :refer-number plural)
        :ARG1 s8i
        :aspect state
        :modal-strength full-affirmative)
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-2: d0091-s037 — judge: fix
> Don't hesitate to revisit these steps whenever needed.

**Held because:** verifier objected. **Judge:** need-01 ARG1 is the revisiting.

<details><summary>old graph</summary>

```
(s37h / hesitate-01
    :ARG0 (s37p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s37r / revisit-01
        :ARG0 s37p
        :ARG1 (s37s / step
            :mod (s37t / this)
            :refer-number plural)
        :temporal (s37n / need-01
            :ARG1 s37s
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect performance
        :modal-strength neutral-affirmative)
    :polarity -
    :aspect state
    :modal-strength full-negative
    :mode imperative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s37h / hesitate-01
    :ARG0 (s37p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s37r / revisit-01
        :ARG0 s37p
        :ARG1 (s37s / step
            :mod (s37t / this)
            :refer-number plural)
        :temporal (s37n / need-01
            :ARG1 s37s
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect habitual
        :modal-strength neutral-affirmative)
    :polarity -
    :aspect state
    :modal-strength partial-negative
    :mode imperative)
```
</details>

<details><summary>final graph</summary>

```
(s37h / hesitate-01
    :ARG0 (s37p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s37r / revisit-01
        :ARG0 s37p
        :ARG1 (s37s / step
            :mod (s37t / this)
            :refer-number plural)
        :temporal (s37n / need-01
            :ARG1 s37r
            :aspect state
            :modal-strength neutral-affirmative)
        :aspect habitual
        :modal-strength neutral-affirmative)
    :polarity -
    :aspect state
    :modal-strength partial-negative
    :mode imperative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-3: d0148-s011 — judge: fix
> Tom smiled, and said, "Let's watch it for a bit, and then borrow my dad's flashlight when it gets dark."

**Held because:** unsure, verifier objected. **Judge:** predicative dark needs frame dark-02 under get-03

<details><summary>old graph</summary>

```
(s11a / and
    :op1 (s11s / smile-01
        :ARG0 (s11p / person
            :name (s11n / name
                :op1 "Tom"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s11s2 / say-01
        :ARG0 s11p
        :ARG1 (s11a2 / and
            :op1 (s11w / watch-01
                :ARG0 (s11p2 / person
                    :refer-person 1st
                    :refer-number plural)
                :ARG1 (s11t / thing
                    :refer-person 3rd
                    :refer-number singular)
                :duration (s11t2 / temporal-quantity
                    :unit (s11b / bit)
                    :quant (s11a3 / approximately
                        :op1 2))
                :aspect activity
                :modal-strength full-affirmative)
            :op2 (s11b2 / borrow-01
                :ARG0 s11p2
                :ARG1 (s11f / flashlight
                    :possessor (s11p3 / person
                        :ARG1-of (s11h / have-rel-role-92
                            :ARG2 s11p2
                            :ARG3 (s11d / dad)
                            :aspect state
                            :modal-strength full-affirmative))
                    :refer-number plural)
                :temporal (s11d2 / dark)
                :aspect performance
                :modal-strength neutral-affirmative))
        :aspect performance
        :modal-strength full-affirmative))
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s11a / and
    :op1 (s11s / smile-01
        :ARG0 (s11p / person
            :name (s11n / name
                :op1 "Tom"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s11s2 / say-01
        :ARG0 s11p
        :ARG1 (s11a2 / and
            :op1 (s11w / watch-01
                :ARG0 (s11p2 / person
                    :refer-person 1st
                    :refer-number plural)
                :ARG1 (s11t / thing
                    :refer-person 3rd
                    :refer-number singular)
                :duration (s11t2 / temporal-quantity
                    :quant (s11a3 / little)
                    :unit (s11b / time))
                :aspect endeavor
                :modal-strength partial-affirmative)
            :op2 (s11b2 / borrow-01
                :ARG0 s11p2
                :ARG1 (s11f / flashlight
                    :possessor (s11p3 / person
                        :ARG1-of (s11h / have-rel-role-92
                            :ARG2 s11p
                            :ARG3 (s11d / dad)
                            :aspect state
                            :modal-strength full-affirmative)))
                :temporal (s11g / get-03
                    :ARG1 (s11t3 / thing
                        :refer-person 3rd
                        :refer-number singular)
                    :ARG2 (s11d2 / dark)
                    :aspect performance
                    :modal-strength neutral-affirmative)
                :aspect performance
                :modal-strength neutral-affirmative))
        :aspect performance
        :modal-strength full-affirmative))
```
</details>

<details><summary>final graph</summary>

```
(s11a / and
    :op1 (s11s / smile-01
        :ARG0 (s11p / person
            :name (s11n / name
                :op1 "Tom"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s11s2 / say-01
        :ARG0 s11p
        :ARG1 (s11a2 / and
            :op1 (s11w / watch-01
                :ARG0 (s11p2 / person
                    :refer-person 1st
                    :refer-number plural)
                :ARG1 (s11t / thing
                    :refer-person 3rd
                    :refer-number singular)
                :duration (s11t2 / temporal-quantity
                    :quant (s11a3 / little)
                    :unit (s11b / time))
                :aspect endeavor
                :modal-strength partial-affirmative)
            :op2 (s11b2 / borrow-01
                :ARG0 s11p2
                :ARG1 (s11f / flashlight
                    :possessor (s11p3 / person
                        :ARG1-of (s11h / have-rel-role-92
                            :ARG2 s11p
                            :ARG3 (s11d / dad)
                            :aspect state
                            :modal-strength full-affirmative)))
                :temporal (s11g / get-03
                    :ARG1 (s11t3 / thing
                        :refer-person 3rd
                        :refer-number singular)
                    :ARG2 (s11d2 / dark-02
                        :aspect state
                        :modal-strength full-affirmative)
                    :aspect performance
                    :modal-strength neutral-affirmative)
                :aspect performance
                :modal-strength neutral-affirmative))
        :aspect performance
        :modal-strength full-affirmative))
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-4: d0011-s012 — judge: fix
> Having always been passionate about food (and admittedly craving some carbs after the salty sea air), I ventured into Little Italy and enjoyed one of the most delicious meals I've ever had.

**Held because:** unsure. **Judge:** Superlative needs have-degree-91; meal singular

<details><summary>old graph</summary>

```
(s12a / and
    :op1 (s12v / venture-01
        :ARG0 (s12p / person
            :refer-person 1st
            :refer-number singular)
        :goal (s12c / human-settlement
            :name (s12n / name
                :op1 "Little"
                :op2 "Italy"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s12e / enjoy-01
        :ARG0 s12p
        :ARG1 (s12m / meal
            :ARG1-of (s12h / have-91
                :ARG2 s12p
                :mod (s12m2 / most)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s12d / delicious)
            :refer-number plural
            :quant 1)
        :aspect performance
        :modal-strength full-affirmative)
    :op3 (s12h2 / have-mod-91
        :ARG1 s12p
        :ARG2 (s12p2 / passionate)
        :topic (s12f / food)
        :aspect state
        :modal-strength full-affirmative)
    :op4 (s12c2 / crave-01
        :ARG0 s12p
        :ARG1 (s12c3 / carbohydrate
            :refer-number plural
            :quant some)
        :aspect state
        :modal-strength full-affirmative)
    :op5 (s12a2 / air
        :mod (s12s / salty)
        :mod (s12s2 / sea)))
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s12a / and
    :op1 (s12v / venture-01
        :ARG0 (s12p / person
            :refer-person 1st
            :refer-number singular)
        :goal (s12c / city-district
            :name (s12n / name
                :op1 "Little"
                :op2 "Italy"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s12e / enjoy-01
        :ARG0 s12p
        :ARG1 (s12m / meal
            :ARG2-of (s12h / have-91
                :ARG1 s12p
                :temporal (s12e3 / ever)
                :aspect state
                :modal-strength full-affirmative)
            :mod (s12m2 / most)
            :mod (s12d / delicious)
            :refer-number plural
            :quant 1)
        :aspect performance
        :modal-strength full-affirmative)
    :op3 (s12h2 / have-mod-91
        :ARG1 s12p
        :ARG2 (s12p2 / passionate)
        :topic (s12f / food)
        :aspect habitual
        :modal-strength full-affirmative)
    :op4 (s12c2 / crave-01
        :ARG0 s12p
        :ARG1 (s12c3 / carbohydrate
            :refer-number plural
            :quant some)
        :temporal (s12a3 / after
            :op1 (s12a2 / air
                :mod (s12s / salty)
                :mod (s12s2 / sea)))
        :aspect state
        :modal-strength full-affirmative))
```
</details>

<details><summary>final graph</summary>

```
(s12a / and
    :op1 (s12v / venture-01
        :ARG0 (s12p / person
            :refer-person 1st
            :refer-number singular)
        :goal (s12c / city-district
            :name (s12n / name
                :op1 "Little"
                :op2 "Italy"))
        :aspect performance
        :modal-strength full-affirmative)
    :op2 (s12e / enjoy-01
        :ARG0 s12p
        :ARG1 (s12m / meal
            :ARG2-of (s12h / have-91
                :ARG1 s12p
                :temporal (s12e3 / ever)
                :aspect state
                :modal-strength full-affirmative)
            :ARG1-of (s12d2 / have-degree-91
                :ARG2 (s12d / delicious)
                :ARG3 (s12m2 / most)
                :aspect state
                :modal-strength full-affirmative)
            :quant 1)
        :aspect performance
        :modal-strength full-affirmative)
    :op3 (s12h2 / have-mod-91
        :ARG1 s12p
        :ARG2 (s12p2 / passionate)
        :topic (s12f / food)
        :aspect habitual
        :modal-strength full-affirmative)
    :op4 (s12c2 / crave-01
        :ARG0 s12p
        :ARG1 (s12c3 / carbohydrate
            :refer-number plural
            :quant some)
        :temporal (s12a3 / after
            :op1 (s12a2 / air
                :mod (s12s / salty)
                :mod (s12s2 / sea)))
        :aspect state
        :modal-strength full-affirmative))
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-5: d0148-s001 — judge: accept
> Once upon a time, there were two friends named Tom and Jane.

**Held because:** unsure. **Judge:** proposal matches text and rules

<details><summary>old graph</summary>

```
(s1e / exist-91
    :ARG2 (s1a / and
        :op1 (s1p / person
            :name (s1n / name
                :op1 "Tom")
            :mod (s1f / friend
                :refer-number plural))
        :op2 (s1p2 / person
            :name (s1n2 / name
                :op1 "Jane")
            :mod (s1f2 / friend
                :refer-number plural)))
    :temporal (s1t / time
        :mod (s1p3 / past))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s1e / exist-91
    :ARG2 (s1a / and
        :op1 (s1p / person
            :name (s1n / name
                :op1 "Tom")
            :mod (s1f / friend))
        :op2 (s1p2 / person
            :name (s1n2 / name
                :op1 "Jane")
            :mod (s1f2 / friend))
        :quant 2)
    :temporal (s1t / time
        :mod (s1p3 / past))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

<details><summary>final graph</summary>

```
(s1e / exist-91
    :ARG2 (s1a / and
        :op1 (s1p / person
            :name (s1n / name
                :op1 "Tom")
            :mod (s1f / friend))
        :op2 (s1p2 / person
            :name (s1n2 / name
                :op1 "Jane")
            :mod (s1f2 / friend))
        :quant 2)
    :temporal (s1t / time
        :mod (s1p3 / past))
    :aspect state
    :modal-strength full-affirmative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-6: d0055-s017 — judge: accept
> She was so happy that she ran all the way back home!

**Held because:** unsure. **Judge:** run-02, cause on effect, goal/direction correct.

<details><summary>old graph</summary>

```
(s17h / happy-01
    :ARG1 (s17p / person
        :refer-person 3rd
        :refer-number singular)
    :cause (s17r / run-01
        :ARG1 s17p
        :path (s17b / back
            :op1 (s17h2 / home))
        :aspect performance
        :modal-strength full-affirmative)
    :degree intensifier
    :aspect state
    :modal-strength full-affirmative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s17r / run-02
    :ARG0 (s17p / person
        :refer-person 3rd
        :refer-number singular)
    :goal (s17h2 / home)
    :direction (s17b / back)
    :cause (s17h / happy-01
        :ARG1 s17p
        :degree intensifier
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

<details><summary>final graph</summary>

```
(s17r / run-02
    :ARG0 (s17p / person
        :refer-person 3rd
        :refer-number singular)
    :goal (s17h2 / home)
    :direction (s17b / back)
    :cause (s17h / happy-01
        :ARG1 s17p
        :degree intensifier
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-7: d0091-s036 — judge: accept
> Remember, practice makes perfect, especially when dealing with complex geometrical figures.

**Held because:** unsure. **Judge:** make-02 with practice and deal-01 temporal fits.

<details><summary>old graph</summary>

```
(s36r / remember-01
    :ARG0 (s36p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s36a / and
        :op1 (s36p2 / practice-01
            :ARG0 s36p
            :ARG1 (s36m / make-01
                :ARG1 (s36p3 / perfect)
                :ARG2 (s36t / thing
                    :refer-person 3rd
                    :refer-number plural)
                :aspect state
                :modal-strength full-affirmative)
            :aspect process
            :modal-strength full-affirmative)
        :op2 (s36h / have-mod-91
            :ARG1 s36p2
            :ARG2 (s36c / complex
                :topic (s36f / figure
                    :mod (s36g / geometrical)
                    :refer-number plural)
                :refer-number plural)
            :aspect state
            :modal-strength full-affirmative))
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s36r / remember-01
    :ARG0 (s36p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s36m / make-02
        :ARG0 (s36p2 / practice-01
            :aspect process
            :modal-strength full-affirmative)
        :ARG1 (s36p3 / perfect)
        :temporal (s36d / deal-01
            :ARG1 (s36f / figure
                :mod (s36c / complex)
                :mod (s36g / geometrical)
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```
</details>

<details><summary>final graph</summary>

```
(s36r / remember-01
    :ARG0 (s36p / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s36m / make-02
        :ARG0 (s36p2 / practice-01
            :aspect process
            :modal-strength full-affirmative)
        :ARG1 (s36p3 / perfect)
        :temporal (s36d / deal-01
            :ARG1 (s36f / figure
                :mod (s36c / complex)
                :mod (s36g / geometrical)
                :refer-number plural)
            :aspect activity
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength partial-affirmative
    :mode imperative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-8: d0055-s002 — judge: accept
> She was only three years old and she loved to borrow things.

**Held because:** unsure. **Judge:** Age with unit year is correct.

<details><summary>old graph</summary>

```
(s2a / and
    :op1 (s2h / have-mod-91
        :ARG1 (s2p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s2a2 / age
            :mod (s2o / only)
            :quant 3)
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s2l / love-01
        :ARG0 s2p
        :ARG1 (s2b / borrow-01
            :ARG0 s2p
            :ARG1 (s2t / thing
                :refer-number plural)
            :aspect habitual
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative))
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s2a / and
    :op1 (s2h / have-mod-91
        :ARG1 (s2p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s2a2 / temporal-quantity
            :mod (s2o / only)
            :quant 3
            :unit (s2y / year))
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s2l / love-01
        :ARG0 s2p
        :ARG1 (s2b / borrow-01
            :ARG0 s2p
            :ARG1 (s2t / thing
                :refer-number plural)
            :aspect habitual
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative))
```
</details>

<details><summary>final graph</summary>

```
(s2a / and
    :op1 (s2h / have-mod-91
        :ARG1 (s2p / person
            :refer-person 3rd
            :refer-number singular)
        :ARG2 (s2a2 / temporal-quantity
            :mod (s2o / only)
            :quant 3
            :unit (s2y / year))
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s2l / love-01
        :ARG0 s2p
        :ARG1 (s2b / borrow-01
            :ARG0 s2p
            :ARG1 (s2t / thing
                :refer-number plural)
            :aspect habitual
            :modal-strength full-affirmative)
        :aspect state
        :modal-strength full-affirmative))
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-9: d0146-s018 — judge: reject
> Short and search engine friendly URLs: documents are visible are regular files.

**Held because:** verifier objected. **Judge:** source lost a word; repair invents copula, not better

<details><summary>old graph</summary>

```
(s18a / and
    :op1 (s18h / have-mod-91
        :ARG1 (s18d / document
            :refer-number plural)
        :ARG2 (s18s / short)
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s18h2 / have-mod-91
        :ARG1 s18d
        :ARG2 (s18f / friendly
            :topic (s18e / engine
                :mod (s18s2 / search)))
        :aspect state
        :modal-strength full-affirmative)
    :op3 (s18v / visible-00
        :ARG1 s18d
        :aspect state
        :modal-strength full-affirmative)
    :op4 (s18f2 / file
        :mod (s18r / regular)
        :refer-number plural))
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s18a / and
    :op1 (s18h / have-mod-91
        :ARG1 (s18u / url
            :refer-number plural)
        :ARG2 (s18s / short)
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s18h2 / have-mod-91
        :ARG1 s18u
        :ARG2 (s18f / friendly
            :topic (s18e / engine
                :mod (s18s2 / search)))
        :aspect state
        :modal-strength full-affirmative)
    :op3 (s18v / visible-01
        :ARG1 (s18d / document
            :refer-number plural)
        :aspect state
        :modal-strength full-affirmative)
    :op4 (s18h3 / have-role-91
        :ARG1 s18d
        :ARG3 (s18f2 / file
            :mod (s18r / regular)
            :refer-number plural)
        :aspect state
        :modal-strength full-affirmative))
```
</details>

<details><summary>final graph</summary>

```
(s18a / and
    :op1 (s18h / have-mod-91
        :ARG1 (s18d / document
            :refer-number plural)
        :ARG2 (s18s / short)
        :aspect state
        :modal-strength full-affirmative)
    :op2 (s18h2 / have-mod-91
        :ARG1 s18d
        :ARG2 (s18f / friendly
            :topic (s18e / engine
                :mod (s18s2 / search)))
        :aspect state
        :modal-strength full-affirmative)
    :op3 (s18v / visible-00
        :ARG1 s18d
        :aspect state
        :modal-strength full-affirmative)
    :op4 (s18f2 / file
        :mod (s18r / regular)
        :refer-number plural))
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 

### C-10: d0343-s029 — judge: reject
> She finally broke the silence, pointing shakily at the atlas, saying, "Our beloved Sunflower Field has been swallowed up by a gigantic shopping mall!"

**Held because:** unsure. **Judge:** break-19 (pause) does not fit breaking silence

<details><summary>old graph</summary>

```
(s29b / break-01
    :ARG0 (s29p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s29s / silence)
    :mod (s29f / final)
    :manner (s29p2 / point-01
        :ARG0 s29p
        :ARG2 (s29a / atlas)
        :manner (s29s2 / shaky)
        :aspect performance
        :modal-strength full-affirmative)
    :manner (s29s3 / say-01
        :ARG0 s29p
        :ARG1 (s29s4 / swallow_up-02
            :ARG0 (s29m / mall
                :mod (s29g / gigantic)
                :mod (s29s5 / shopping))
            :ARG1 (s29t / thing
                :name (s29n / name
                    :op1 "Sunflower"
                    :op2 "Field")
                :possessor (s29p3 / person
                    :refer-person 1st
                    :refer-number plural)
                :mod (s29b2 / beloved))
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

<details><summary>proposed by the repairer</summary>

```
(s29b / break-19
    :ARG0 (s29p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s29s / silence)
    :mod (s29f / final)
    :manner (s29p2 / point-01
        :ARG0 s29p
        :ARG2 (s29a / atlas)
        :manner (s29s2 / shaky)
        :aspect performance
        :modal-strength full-affirmative)
    :manner (s29s3 / say-01
        :ARG0 s29p
        :ARG1 (s29s4 / swallow_up-02
            :ARG0 (s29m / mall
                :mod (s29g / gigantic)
                :mod (s29s5 / shopping))
            :ARG1 (s29t / thing
                :name (s29n / name
                    :op1 "Sunflower"
                    :op2 "Field")
                :possessor (s29p3 / person
                    :refer-person 1st
                    :refer-number plural)
                :mod (s29b2 / beloved))
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

<details><summary>final graph</summary>

```
(s29b / break-01
    :ARG0 (s29p / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (s29s / silence)
    :mod (s29f / final)
    :manner (s29p2 / point-01
        :ARG0 s29p
        :ARG2 (s29a / atlas)
        :manner (s29s2 / shaky)
        :aspect performance
        :modal-strength full-affirmative)
    :manner (s29s3 / say-01
        :ARG0 s29p
        :ARG1 (s29s4 / swallow_up-02
            :ARG0 (s29m / mall
                :mod (s29g / gigantic)
                :mod (s29s5 / shopping))
            :ARG1 (s29t / thing
                :name (s29n / name
                    :op1 "Sunflower"
                    :op2 "Field")
                :possessor (s29p3 / person
                    :refer-person 1st
                    :refer-number plural)
                :mod (s29b2 / beloved))
            :aspect performance
            :modal-strength full-affirmative)
        :aspect performance
        :modal-strength full-affirmative)
    :aspect performance
    :modal-strength full-affirmative)
```
</details>

**Your verdict on the final graph:** [ ] right  [ ] wrong  [ ] fix: 
