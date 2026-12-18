# Alignment pilot: changes to review

131 sentences, 1690 nodes. Accepted corrections: 272 (16.1% of the nodes); rejected by the checks: 0; words still claimed by two nodes: 4.

By rule: AL4 66, AL6 41, AL10 38, AL7 30, AL15 30, AL8 29, AL9 18, AL5 11, AL14 6, AL12 3

Mark each line: keep it, or write the right span. Rules: dataset/guidelines/ALIGNMENT_GUIDELINES.md.

## d0020-s002

Principal Peach organized a meeting with the whole school and invited all the important people from around town.

- [ ] `s2p3` person: 12-12 "all" -> 15-15 "people", AL4 (people, not all)

## d0020-s003

At the meeting, they talked about how they could help each other.

- [ ] `s3p` person: 9-9 "they" -> 5-5 "they", AL7
- [ ] `s3p2` person: 5-5 "they" -> 12-13 "each other", AL7 (each other)

## d0020-s005

Mr. Fixit from the hardware store thought it would be cool if they built birdhouses and learned about different types of birds in Harmonyville.

- [ ] `s5t2` thing: 0-0 "(none)" -> 9-9 "it", AL7 (it)
- [ ] `s5h2` house: 0-0 "(none)" -> 16-16 "birdhouses", AL14 (birdhouses matches house)
- [ ] `s5b2` bird: 16-16 "birdhouses" -> 0-0 "(none)", AL14

## d0020-s007

Coach Carla from the fitness center wanted to teach kids about exercise and healthy eating habits.

- [ ] `s7e2` eat-01: 0-0 "(none)" -> 15-15 "eating", AL4 (eating)

## d0020-s008

Chef Charlie offered to show students how to cook yummy meals while keeping things nutritious.

- [ ] `s8t` thing: 0-0 "(none)" -> 14-14 "things", AL4 (things)

## d0020-s009

They couldn't wait to see what else they could do!

- [ ] `s9p` person: 9-9 "they" -> 1-1 "They", AL7
- [ ] `s9t` thing: 0-0 "(none)" -> 7-7 "what", AL12 (what is a word)

## d0020-s010

One day, something unexpected happened.

- [ ] `s10t` thing: 0-0 "(none)" -> 4-4 "something", AL4 (something)

## d0020-s012

But because of their preparation and collaboration, the school and community worked hand-in-hand to clean up the mess.

- [ ] `s12a` and: 6-6 "and" -> 11-11 "and", AL10 (school and community)
- [ ] `s12a2` and: 8-8 "," -> 6-6 "and", AL10 (preparation and collaboration)

## d0020-s013

With everyone pitching in, including parents and teachers, they managed to bring back harmony to their beloved town.

- [ ] `s13p` person: 18-18 "their" -> 11-11 "they", AL7
- [ ] `s13l` love-01: 0-0 "(none)" -> 19-19 "beloved", AL4 (beloved)
- [ ] `s13a` and: 5-5 "," -> 8-8 "and", AL10 (parents and teachers)

## d0020-s014

In the end, although the storm was sad and scary, it taught everyone an essential lesson - working together makes us stronger than facing challenges alone.

- [ ] `s14a2` and: 4-4 "," -> 10-10 "and", AL10 (sad and scary)
- [ ] `s14h2` have-mod-91: 0-0 "(none)" -> 8-8 "was", AL9 (copula was)
- [ ] `s14p2` person: 0-0 "(none)" -> 15-15 "everyone", AL4 (everyone)

## d0020-s015

And when it comes to exploring science, whether it's growing plants, understanding animals, cooking healthily, or fixing broken objects, we always achieve better results when we join forces.

- [ ] `s15p` person: 32-32 "we" -> 26-26 "we", AL7
- [ ] `s15b2` break-01: 0-0 "(none)" -> 23-23 "broken", AL4 (broken)
- [ ] `s15c` come-12: 4-4 "comes" -> 4-5 "comes to", AL5 (comes to)

## d0059-s001

Elizabeth "Liz" Taylor, an English born U.S. actress, died on Wednesday at the age of 79, in the Cedars-Senai Medical Center, in Los Angeles, California, where she was admitted six weeks ago.

- [ ] `s1p` person: 1-1 "Elizabeth" -> 1-5 "Elizabeth " Liz " Taylor", AL6
- [ ] `s1n` name: 1-1 "Elizabeth" -> 1-5 "Elizabeth " Liz " Taylor", AL6
- [ ] `s1c` country: 0-0 "(none)" -> 8-8 "English", AL4
- [ ] `s1n2` name: 0-0 "(none)" -> 8-8 "English", AL6
- [ ] `s1c2` country: 0-0 "(none)" -> 10-13 "U . S .", AL6
- [ ] `s1n3` name: 0-0 "(none)" -> 10-13 "U . S .", AL6
- [ ] `s1d2` date-entity: 23-23 "79" -> 18-18 "Wednesday", AL8
- [ ] `s1t` temporal-quantity: 0-0 "(none)" -> 23-23 "79", AL8
- [ ] `s1t2` temporal-quantity: 0-0 "(none)" -> 41-42 "six weeks", AL8

## d0059-s002

The cause of death was announced as a heart ailment that she had suffered for years.

- [ ] `s2t` temporal-quantity: 0-0 "(none)" -> 16-16 "years", AL8

## d0059-s003

Taylor made her film debut in 1941 at Universal Pictures, and won two Academy Awards, for "Butterfield 8" (1960), and "Who's Afraid of Virginia Woolf" (1966).

- [ ] `s3a` and: 11-11 "," -> 12-12 "and", AL10
- [ ] `s3d2` date-entity: 7-37 "1941 at Universal Pictures , and won two Academy Awards , for " Butterfield 8 " ( 1960 ) , and " Who 's Afraid of Virginia Woolf " ( 1966" -> 7-7 "1941", AL8
- [ ] `s3o` organization: 0-0 "(none)" -> 9-10 "Universal Pictures", AL6
- [ ] `s3n2` name: 0-0 "(none)" -> 9-10 "Universal Pictures", AL6
- [ ] `s3w` win-01: 0-0 "(none)" -> 13-13 "won", AL4
- [ ] `s3a2` award: 0-0 "(none)" -> 15-16 "Academy Awards", AL6
- [ ] `s3n3` name: 0-0 "(none)" -> 15-16 "Academy Awards", AL6
- [ ] `s3a3` and: 0-0 "(none)" -> 27-27 "and", AL10
- [ ] `s3f2` film: 0-0 "(none)" -> 20-21 "Butterfield 8", AL6
- [ ] `s3n4` name: 0-0 "(none)" -> 20-21 "Butterfield 8", AL6
- [ ] `s3d3` date-entity: 7-37 "1941 at Universal Pictures , and won two Academy Awards , for " Butterfield 8 " ( 1960 ) , and " Who 's Afraid of Virginia Woolf " ( 1966" -> 24-24 "1960", AL8
- [ ] `s3f3` film: 0-0 "(none)" -> 29-34 "Who 's Afraid of Virginia Woolf", AL6
- [ ] `s3n5` name: 0-0 "(none)" -> 29-34 "Who 's Afraid of Virginia Woolf", AL6
- [ ] `s3d4` date-entity: 7-37 "1941 at Universal Pictures , and won two Academy Awards , for " Butterfield 8 " ( 1960 ) , and " Who 's Afraid of Virginia Woolf " ( 1966" -> 37-37 "1966", AL8

## d0059-s004

Widely known for her personality, described as "sexy, glamorous, untimely, and fragile," the actress was always surrounded by her fans and the media.

- [ ] `s4a3` and: 11-11 "," -> 16-16 "and", AL10

## d0059-s005

As a child actress, she was known for having two sets of eyelashes because of a genetic mutation, distinguishing her face from other actresses.

- [ ] `s5p` person: 22-22 "her" -> 6-6 "she", AL7
- [ ] `s5a` actress: 26-26 "actresses" -> 4-4 "actress", AL15
- [ ] `s5a2` actress: 4-4 "actress" -> 26-26 "actresses", AL15
- [ ] `s5h2` have-91: 0-0 "(none)" -> 10-10 "having", AL9

## d0059-s006

Recently, Taylor had been using an account on Twitter to keep herself in touch with her fans and friends.

- [ ] `s6c` contact-01: 0-0 "(none)" -> 14-15 "in touch", AL5
- [ ] `s6a2` and: 2-2 "," -> 19-19 "and", AL10

## d0059-s007

"I like the connection with fans and people who have been supportive of me, [...] [a]nd I love the idea of real feedback and a two-way street, which is very, very modern.

- [ ] `s7a` and: 8-8 "and" -> 23-25 "a ] nd", AL10 ([a]nd)
- [ ] `s7a2` and: 16-16 "," -> 8-8 "and", AL10
- [ ] `s7p` person: 15-15 "me" -> 2-2 "I", AL7
- [ ] `s7p2` person: 0-0 "(none)" -> 9-9 "people", AL4
- [ ] `s7t` two-way: 0-0 "(none)" -> 35-35 "two-way", AL4

## d0059-s008

But sometimes I think we know too much about our idols and that spoils the dream," Taylor said in a 2011 interview for Harper's Bazaar.

- [ ] `s8p2` person: 10-10 "our" -> 5-5 "we", AL7
- [ ] `s8m` magazine: 26-26 "Harper" -> 26-28 "Harper 's Bazaar", AL6
- [ ] `s8n2` name: 26-26 "Harper" -> 26-28 "Harper 's Bazaar", AL6

## d0059-s009

Taylor had to overcome an addiction to alcohol and drugs in the 80s through admissions to the Betty Ford Clinic in California, and had been for a number of days admitted to a Los Angeles hospital for heart failure.

- [ ] `s9a` and: 9-9 "and" -> 24-24 "and", AL10
- [ ] `s9a3` and: 23-23 "," -> 9-9 "and", AL10
- [ ] `s9d2` date-entity: 0-0 "(none)" -> 13-13 "80s", AL8
- [ ] `s9r` range: 0-0 "(none)" -> 13-13 "80s", AL8
- [ ] `s9t` temporal-quantity: 0-0 "(none)" -> 28-31 "a number of days", AL8
- [ ] `s9s2` several: 0-0 "(none)" -> 28-30 "a number of", AL5

## d0059-s010

Taylor is survived by four children, who reported that Taylor's last wish for her fans was that "they shouldn't be sending flowers for her, that money should be sent to charitable works, or otherwise to her 'Elizabeth Taylor AIDS Foundation,'" in order to continue with her struggle in favour of patients with the disease.

- [ ] `s10s2` send-01: 34-34 "sent" -> 25-25 "sending", AL15
- [ ] `s10s3` send-01: 25-25 "sending" -> 34-34 "sent", AL15

## d0105-s001

Once upon a time, there was a small mouse who was very nervous.

- [ ] `s1e` exist-91: 0-0 "(none)" -> 6-7 "there was", AL5 (there was)
- [ ] `s1h` have-mod-91: 0-0 "(none)" -> 12-12 "was", AL9 (copula)

## d0105-s002

He wanted to go explore the nearby corn field, but he was unsure if it was safe.

- [ ] `s2p` person: 12-12 "he" -> 1-1 "He", AL7

## d0105-s004

The small mouse was so afraid as he made his way through the corn stalks.

- [ ] `s4f` fear-01: 0-0 "(none)" -> 6-6 "afraid", AL4 (afraid)

## d0105-s006

But after a while he began to feel a little bit braver and he started to explore.

- [ ] `s6p` person: 14-14 "he" -> 5-5 "he", AL7

## d0105-s008

He ate some until he was full, then made his way out of the cornfield.

- [ ] `s8p` person: 5-5 "he" -> 1-1 "He", AL7
- [ ] `s8f2` field: 0-0 "(none)" -> 16-16 "cornfield", AL4 (cornfield shared with corn)

## d0105-s009

The little mouse felt so happy and proud that he had braved the cornfield and come out safely.

- [ ] `s9f2` field: 0-0 "(none)" -> 14-14 "cornfield", AL4 (cornfield shared with corn)
- [ ] `s9e` emerge-01: 0-0 "(none)" -> 16-17 "come out", AL5 (come out)

## d0105-s010

From then on, he visited the cornfield every day and enjoyed all the delicious corn he could find.

- [ ] `s10p` person: 17-17 "he" -> 5-5 "he", AL7
- [ ] `s10s` since: 0-0 "(none)" -> 1-1 "From", AL4 (From = since)
- [ ] `s10d` daily: 0-0 "(none)" -> 9-10 "every day", AL5 (every day)
- [ ] `s10a` and: 4-4 "," -> 11-11 "and", AL10

## d0171-s002

Here, we develop an analytical framework to study the structural stability of these networks including both mutualistic and competitive interactions.

- [ ] `s2t` this: 0-0 "(none)" -> 14-14 "these", AL4 (these)
- [ ] `s2i` include-91: 0-0 "(none)" -> 16-16 "including", AL9 (including)

## d0171-s004

Using 50 real mutualistic networks, we show that when the relative importance of shared partners is incorporated via weighted competition, the feasibility area in the parameter space is highly correlated with May's stability criteria and can be predicted by a functional relationship between the number of species, the network connectance and the average interaction strength in the community.

- [ ] `s4a` and: 22-22 "," -> 38-38 "and", AL10
- [ ] `s4r` relative: 45-45 "relationship" -> 12-12 "relative", AL15 (relative importance)
- [ ] `s4r2` relationship: 12-12 "relative" -> 45-45 "relationship", AL15 (relationship)
- [ ] `s4n3` network: 5-5 "networks" -> 53-53 "network", AL15 (network connectance)
- [ ] `s4n4` network: 53-53 "network" -> 5-5 "networks", AL15 (50 real networks)

## d0171-s005

Our work reopens a decade-long debate about the complexity-stability relationship in ecological communities, and highlights the role of the relative structures of different interaction types.

- [ ] `s5a` and: 14-14 "," -> 15-15 "and", AL10
- [ ] `s5t` temporal-quantity: 0-0 "(none)" -> 5-5 "decade-long", AL8 (decade-long)

## d0177-s001

The Syrian Interior Minister, Ghazi Kanaan, has committed suicide-according to the official Syrian News Agency SANA.

- [ ] `s1c` country: 0-0 "(none)" -> 2-2 "Syrian", AL4 (Syrian = country)
- [ ] `s1n` name: 0-0 "(none)" -> 2-2 "Syrian", AL6

## d0177-s003

Kanaan had been under investigation two weeks earlier by a United Nations team probing the assassination of former Lebanese Prime Minister Rafik al-Hariri.

- [ ] `s3t2` temporal-quantity: 0-0 "(none)" -> 6-7 "two weeks", AL8 (two weeks)
- [ ] `s3c` country: 0-0 "(none)" -> 19-19 "Lebanese", AL4 (Lebanese)
- [ ] `s3n2` name: 0-0 "(none)" -> 19-19 "Lebanese", AL6

## d0177-s004

The assassination of Hariri took place on February 14, 2005 when explosives equivalent to around 1000 kg of TNT were detonated as his motorcade drove past the St. George Hotel in the Lebanese capital, Beirut.

- [ ] `s4o` occur-01: 0-0 "(none)" -> 5-6 "took place", AL5 (took place)
- [ ] `s4d` date-entity: 8-17 "February 14 , 2005 when explosives equivalent to around 1000" -> 8-11 "February 14 , 2005", AL8
- [ ] `s4e` explosive: 0-0 "(none)" -> 13-13 "explosives", AL4
- [ ] `s4e2` equivalent-01: 0-0 "(none)" -> 14-14 "equivalent", AL9 (equivalent)
- [ ] `s4m` mass: 0-0 "(none)" -> 17-18 "1000 kg", AL8 (1000 kg)
- [ ] `s4a2` approximately: 0-0 "(none)" -> 16-16 "around", AL4 (around)
- [ ] `s4h` hotel: 29-29 "St" -> 29-32 "St . George Hotel", AL6
- [ ] `s4n3` name: 29-29 "St" -> 29-32 "St . George Hotel", AL6
- [ ] `s4c2` country: 0-0 "(none)" -> 35-35 "Lebanese", AL4 (Lebanese)
- [ ] `s4n5` name: 0-0 "(none)" -> 35-35 "Lebanese", AL6

## d0177-s005

Syrian President Bashar al-Assad told CNN that he was not aware of any evidence suggesting Hariri's death was not suicide.

- [ ] `s5c` country: 0-0 "(none)" -> 1-1 "Syrian", AL4 (Syrian)
- [ ] `s5n` name: 0-0 "(none)" -> 1-1 "Syrian", AL6
- [ ] `s5i` identity-91: 0-0 "(none)" -> 19-19 "was", AL9 (copula was)

## d0177-s006

"If indeed there is a Syrian national implicated in it, he would be considered a traitor and most severely punished," the President said.

- [ ] `s6c` country: 0-0 "(none)" -> 7-7 "Syrian", AL4 (Syrian)
- [ ] `s6n` name: 0-0 "(none)" -> 7-7 "Syrian", AL6
- [ ] `s6p3` person: 0-0 "(none)" -> 8-8 "national", AL4 (national)
- [ ] `s6t` thing: 0-0 "(none)" -> 11-11 "it", AL7 (it)
- [ ] `s6e` exist-91: 0-0 "(none)" -> 4-5 "there is", AL5 (there is)
- [ ] `s6a` and: 12-12 "," -> 19-19 "and", AL10 (and, not comma)

## d0177-s007

"The minister of interior died in his office this afternoon after committing suicide, and the authorities are investigating the incident," the SANA report stated.

- [ ] `s7a` and: 15-15 "," -> 16-16 "and", AL10
- [ ] `s7a2` after: 11-11 "afternoon" -> 12-12 "after", AL10 (after)
- [ ] `s7a3` afternoon: 12-12 "after" -> 11-11 "afternoon", AL4 (afternoon)
- [ ] `s7t` today: 0-0 "(none)" -> 10-10 "this", AL4 (this = today)

## d0177-s009

Earlier in the day, Kanaan went on Lebanese radio station, Voice of Lebanon, denying that he showed the U.N. investigators cheques paid to him by the late Hariri.

- [ ] `s9c` country: 0-0 "(none)" -> 9-9 "Lebanese", AL4 (Lebanese)
- [ ] `s9n3` name: 0-0 "(none)" -> 9-9 "Lebanese", AL6
- [ ] `s9o` organization: 0-0 "(none)" -> 22-25 "U . N .", AL6 (U . N .)
- [ ] `s9n5` name: 0-0 "(none)" -> 22-25 "U . N .", AL6

## d0177-s011

He returned to Damascus in 2002 as political intelligence chief and joined the cabinet in 2004.

- [ ] `s11d` date-entity: 6-16 "2002 as political intelligence chief and joined the cabinet in 2004" -> 6-6 "2002", AL8
- [ ] `s11d2` date-entity: 6-16 "2002 as political intelligence chief and joined the cabinet in 2004" -> 16-16 "2004", AL8
- [ ] `s11j` join-04: 0-0 "(none)" -> 12-12 "joined", AL4 (joined)
- [ ] `s11c2` cabinet: 0-0 "(none)" -> 14-14 "cabinet", AL4

## d0177-s012

The UN report on Hariri's assassination is expected to be out at the end of October.

- [ ] `s12p` publish-01: 0-0 "(none)" -> 12-12 "out", AL4 (out = published)

## d0177-s013

The UN investigator, Detlev Mehlis, questioned senior Syrian officials in Damascus during a visit at the end of September.

- [ ] `s13c` country: 0-0 "(none)" -> 10-10 "Syrian", AL4 (Syrian)
- [ ] `s13n3` name: 0-0 "(none)" -> 10-10 "Syrian", AL6

## d0177-s015

Some parties have suggested that Kanaan's death was arranged to protect others involved in the assassination of Hariri, thus preempting action against others as a result of the pending UN report.

- [ ] `s15o` other: 25-25 "others" -> 13-13 "others", AL15 (others introduced at protect)
- [ ] `s15a4` act-02: 0-0 "(none)" -> 23-23 "action", AL4 (action)

## d0213-s001

Animal Atlas is a half-hour educational wildlife television series that "takes children on a tour of discovery, uncovering the secrets of how animals live and thrive.

- [ ] `s1h` have-role-91: 0-0 "(none)" -> 3-3 "is", AL9 (copula)

## d0213-s002

Young viewers meet animals from the familiar to the astounding, and the domesticated to the wild, including the diverse creatures of the African savanna, the finned and flippered of the big deep, and the colorful cast of the equatorial rainforest."

- [ ] `s2i` include-91: 0-0 "(none)" -> 19-19 "including", AL9 (including)
- [ ] `s2a2` and: 11-11 "," -> 37-37 "and", AL10
- [ ] `s2a4` and: 27-27 "," -> 30-30 "and", AL10
- [ ] `s2f` fin: 0-0 "(none)" -> 29-29 "finned", AL4 (finned)

## d0213-s003

The series is produced by Longneedle Entertainment, LLC, a subsidiary of Bellum Entertainment Group.

- [ ] `s3c` company: 6-6 "Longneedle" -> 6-9 "Longneedle Entertainment , LLC", AL6 (full name incl. LLC)
- [ ] `s3n` name: 6-6 "Longneedle" -> 6-9 "Longneedle Entertainment , LLC", AL6

## d0213-s004

It premiered in national syndication in 2004.

- [ ] `s4t` thing: 0-0 "(none)" -> 1-1 "It", AL7 (It)

## d0213-s005

As of 2018, 286 episodes had been produced, all in high-definition.

- [ ] `s5d` date-entity: 3-5 "2018 , 286" -> 3-3 "2018", AL8 (date only)

## d0213-s007

In September 2008, LongNeedle partnered with home entertainment distributor NCircle Entertainment to release Animal Atlas on DVD and distribute the show online, with fourteen titles released by NCircle.

- [ ] `s7a` and: 4-4 "," -> 24-24 ",", AL10 (last comma, no and)
- [ ] `s7d` distribute-01: 20-20 "distribute" -> 10-10 "distributor", AL15 (distributor goes to company's distribute-01)
- [ ] `s7d4` distribute-01: 10-10 "distributor" -> 20-20 "distribute", AL15
- [ ] `s7r` release-01: 28-28 "released" -> 14-14 "release", AL15 (release Animal Atlas on DVD)
- [ ] `s7r2` release-01: 14-14 "release" -> 28-28 "released", AL15 (titles released by NCircle)

## d0213-s009

Fourteen Animal Atlas home entertainment titles have been released, including Puppy Party, Animal ABC's, Animal Atlas Family Time, Kitten Party, and Monkeying Around.

- [ ] `s9a` and: 23-23 "," -> 27-27 "and", AL10
- [ ] `s9t4` thing: 15-16 "Animal ABC" -> 15-17 "Animal ABC 's", AL6 (ABC 's)
- [ ] `s9n3` name: 15-16 "Animal ABC" -> 15-17 "Animal ABC 's", AL6
- [ ] `s9t5` thing: 21-21 "Family" -> 19-22 "Animal Atlas Family Time", AL6 (Animal Atlas Family Time)
- [ ] `s9n4` name: 21-21 "Family" -> 19-22 "Animal Atlas Family Time", AL6

## d0213-s010

The most recent release was Pet Party, in October 2012.

- [ ] `s10i` identity-91: 0-0 "(none)" -> 5-5 "was", AL9 (was)

## d0295-s001

Facebook groups can be a great way to connect with like-minded individuals, stay updated on topics that interest you, or engage in discussions about shared hobbies.

- [ ] `s1h` have-role-91: 0-0 "(none)" -> 4-4 "be", AL9 (copula be)

## d0295-s003

If you've decided that it's best to stop seeing updates from a specific Facebook group but aren't sure how to do so on your Android device, this step-by-step guide is here to help.

- [ ] `s3p` person: 27-27 "your" -> 2-2 "you", AL7 (introducing you)
- [ ] `s3h` have-place-91: 0-0 "(none)" -> 34-34 "is", AL9 (copula is)

## d0295-s004

Before we start, it is important to note that blocking a Facebook group will prevent you from receiving any notifications related to that group, as well as hiding its posts from your news feed.

- [ ] `s4a` and: 26-26 "," -> 27-29 "as well as", AL10 (as well as)
- [ ] `s4p2` person: 34-34 "your" -> 17-17 "you", AL7

## d0295-s005

This action does not delete the group nor remove you as a member; you simply unfollow the group without leaving it permanently.

- [ ] `s5a` and: 14-14 ";" -> 8-8 "nor", AL10 (nor)
- [ ] `s5f` follow-02: 0-0 "(none)" -> 17-17 "unfollow", AL4 (unfollow)

## d0295-s007

Now let's begin!

- [ ] `s7p` person: 0-0 "(none)" -> 3-3 "'s", AL7 (let's = us)

## d0295-s009

The first step is to launch the official Facebook application installed on your smartphone or tablet.

- [ ] `s9i` identity-91: 0-0 "(none)" -> 4-4 "is", AL9 (copula is)
- [ ] `s9o` ordinal-entity: 0-0 "(none)" -> 2-2 "first", AL4 (first)

## d0295-s010

Locate the familiar blue icon with a white 'f' lettermark, then tap on it to open the app.

- [ ] `s10l2` lettermark: 9-9 "'f" -> 11-11 "lettermark", AL4 (word lettermark; name node keeps 'f)

## d0295-s011

Sign in to your account (if necessary).

- [ ] `s11l` log-01: 0-0 "(none)" -> 1-2 "Sign in", AL5 (Sign in)

## d0295-s012

If you are already logged into your Facebook account, you will be taken directly to your News Feed.

- [ ] `s12p` person: 17-17 "your" -> 11-11 "you", AL7

## d0295-s013

Otherwise, enter your email address or phone number along with your password to sign in.

- [ ] `s13a` and: 2-2 "," -> 10-11 "along with", AL10 (along with)
- [ ] `s13l` log-01: 0-0 "(none)" -> 15-16 "sign in", AL5 (sign in)

## d0295-s016

Tap on it and type in the name of the group you want to block using your virtual keyboard.

- [ ] `s16t2` thing: 0-0 "(none)" -> 3-3 "it", AL7 (it)

## d0295-s020

Tapping these dots will reveal a contextual menu with various options related to the group.

- [ ] `s20h` have-91: 0-0 "(none)" -> 9-9 "with", AL9 (with)

## d0295-s022

Scroll down until you see the option labeled 'Unfollow', which should be somewhere in the middle of the list.

- [ ] `s22h` have-place-91: 0-0 "(none)" -> 14-14 "be", AL9 (copula be)

## d0295-s023

By choosing this option, you effectively block the group, preventing its content from appearing in your News Feed while remaining a member.

- [ ] `s23a` and: 5-5 "," -> 11-11 ",", AL10
- [ ] `s23p` person: 18-18 "your" -> 6-6 "you", AL7

## d0295-s028

After refreshing, scroll through your feed for a few minutes - you should no longer see any posts originating from the group you just blocked.

- [ ] `s28t` temporal-quantity: 0-0 "(none)" -> 9-11 "a few minutes", AL8 (a few minutes)
- [ ] `s28a` and: 3-3 "," -> 0-0 "(none)", AL12 (comma belongs to After-clause; only a dash joins)

## d0295-s030

It only stops you from seeing their content on your News Feed and mutes notifications related to the group.

- [ ] `s30t` thing: 0-0 "(none)" -> 1-1 "It", AL7 (It)

## d0295-s031

If you ever decide to rejoin the group, you can do so by visiting the group page again and tapping the 'Join' button.

- [ ] `s31r` rejoin-01: 6-6 "rejoin" -> 12-13 "do so", AL15 (do so = rejoin)
- [ ] `s31r2` rejoin-01: 0-0 "(none)" -> 6-6 "rejoin", AL15
- [ ] `s31g` group: 17-17 "group" -> 8-8 "group", AL15 (object of rejoin)

## d0295-s032

Note that joining a previously blocked group will automatically refollow it, causing its posts to once again appear in your News Feed.

- [ ] `s32b2` before: 0-0 "(none)" -> 5-5 "previously", AL4 (previously)

## d0295-s033

Remember that muting a group does not affect other members' ability to interact with you within the group.

- [ ] `s33a2` able-01: 0-0 "(none)" -> 12-12 "ability", AL4 (ability)

## d0295-s036

Snoozing a group hides its posts for 30 days before they reappear in your News Feed unless you choose to extend the period.

- [ ] `s36t` temporal-quantity: 0-0 "(none)" -> 8-9 "30 days", AL8 (30 days)
- [ ] `s36p2` person: 18-18 "you" -> 14-14 "your", AL7 (first appears as possessor of feed)

## d0306-s001

Stead Mashushire, a 28-year-old Zimbabwean, has admitted today to stealing a Takaz commuter bus in Harare, Zimbabwe on August 7.

- [ ] `s1c` country: 20-20 "Zimbabwe" -> 6-6 "Zimbabwean", AL15
- [ ] `s1n` name: 20-20 "Zimbabwe" -> 6-6 "Zimbabwean", AL6
- [ ] `s1t` temporal-quantity: 0-0 "(none)" -> 5-5 "28-year-old", AL8
- [ ] `s1y` year: 0-0 "(none)" -> 5-5 "28-year-old", AL8
- [ ] `s1b` bus: 14-14 "Takaz" -> 16-16 "bus", AL4

## d0306-s002

He told the court he stole it because he needed transport to the Vehicle Inspection Department to collect his driving licence.

- [ ] `s2p` person: 5-5 "he" -> 1-1 "He", AL7
- [ ] `s2t2` thing: 0-0 "(none)" -> 7-7 "it", AL7

## d0306-s003

The man waited at the Charge Office Bus Terminus in central Harare until the driver exited the bus, destined for the nearby town of Chitungwiza, and proceeded to a nearby supermarket to buy food, leaving the engine running.

- [ ] `s3p` person: 0-0 "(none)" -> 2-2 "man", AL4
- [ ] `s3a` and: 19-19 "," -> 28-28 "and", AL10
- [ ] `s3i` intend-01: 0-0 "(none)" -> 20-20 "destined", AL4
- [ ] `s3n4` nearby: 32-32 "nearby" -> 23-23 "nearby", AL15
- [ ] `s3n5` nearby: 23-23 "nearby" -> 32-32 "nearby", AL15

## d0306-s004

Mashushire then entered the vehicle and told all the passengers and the conductor inside to exit it; when they did this, he drove away in the vehicle.

- [ ] `s4a2` and: 18-18 ";" -> 11-11 "and", AL10

## d0306-s005

He informed those on board that the police had impounded the bus, which fitted with events in the area at the time, when police were impounding numerous buses after ordering fares to be drastically cut.

- [ ] `s5p2` person: 0-0 "(none)" -> 3-3 "those", AL4
- [ ] `s5h` have-place-91: 0-0 "(none)" -> 4-4 "on", AL9
- [ ] `s5p3` police: 26-26 "police" -> 8-8 "police", AL15
- [ ] `s5b2` bus: 30-30 "buses" -> 12-12 "bus", AL15
- [ ] `s5b3` bus: 12-12 "bus" -> 30-30 "buses", AL15
- [ ] `s5e` event: 0-0 "(none)" -> 17-17 "events", AL4

## d0306-s006

The bus driver then returned to his bus, in time to see it being driven away without the passengers.

- [ ] `s6p` person: 0-0 "(none)" -> 7-7 "his", AL7
- [ ] `s6d` drive-01: 16-16 "driven" -> 3-3 "driver", AL4
- [ ] `s6d2` drive-01: 3-3 "driver" -> 16-16 "driven", AL4
- [ ] `s6b` bus: 2-2 "bus" -> 8-8 "bus", AL15

## d0306-s007

He then attempted to chase the bus, and managed to receive help from a passing motorist, who pursued the stolen vehicle, leading to Mashushire being caught 7km from the scene of the theft.

- [ ] `s7a` and: 8-8 "," -> 9-9 "and", AL10
- [ ] `s7p2` person: 0-0 "(none)" -> 17-17 "motorist", AL4
- [ ] `s7s3` steal-01: 0-0 "(none)" -> 36-36 "theft", AL4
- [ ] `s7d` distance-quantity: 0-0 "(none)" -> 30-30 "7km", AL8
- [ ] `s7k` km: 0-0 "(none)" -> 30-30 "7km", AL8

## d0306-s009

I did not use my own keys to start the bus,".

- [ ] `s9p` person: 5-5 "my" -> 1-1 "I", AL7

## d0306-s010

The court convicted Mashushire of theft of a motor vehicle based on his own guilty plea, and ordered him to undergo a psychiatric test due to questions about his sanity, per the Mental Health Act.

- [ ] `s10a` and: 17-17 "," -> 18-18 "and", AL10
- [ ] `s10s` steal-01: 0-0 "(none)" -> 6-6 "theft", AL4

## d0306-s011

He has been remanded in custody until August 29, when he will be sentenced.

- [ ] `s11p` person: 12-12 "he" -> 1-1 "He", AL7

## d0320-s001

The suspected military chief of the Basque nationalist group ETA was arrested in a pre-dawn raid on Monday in the town of Cauterets in Southern France.

- [ ] `s1d` date-entity: 0-0 "(none)" -> 18-18 "Monday", AL8
- [ ] `s1p2` pre-dawn: 0-0 "(none)" -> 15-15 "pre-dawn", AL4 (pre-dawn)

## d0320-s003

He was arrested in a joint operation by Spanish and French police.

- [ ] `s3c` country: 0-0 "(none)" -> 9-9 "Spanish", AL4 (Spanish)
- [ ] `s3n` name: 0-0 "(none)" -> 9-9 "Spanish", AL6
- [ ] `s3c2` country: 0-0 "(none)" -> 11-11 "French", AL4 (French)
- [ ] `s3n2` name: 0-0 "(none)" -> 11-11 "French", AL6

## d0320-s004

He is being held in France in connection with the killing of two Spanish Civil Guards in Capbreton, France, December 1, 2007.

- [ ] `s4g` guard: 0-0 "(none)" -> 16-16 "Guards", AL4 (Guards)

## d0320-s005

Spanish Prime Minister José Luis Rodríguez Zapatero said, "Today Eta is weaker and Spanish democracy is stronger."

- [ ] `s5c` country: 0-0 "(none)" -> 1-1 "Spanish", AL4 (Spanish)
- [ ] `s5n` name: 0-0 "(none)" -> 1-1 "Spanish", AL6
- [ ] `s5a` and: 9-9 "," -> 15-15 "and", AL10
- [ ] `s5c2` country: 0-0 "(none)" -> 16-16 "Spanish", AL4 (Spanish)
- [ ] `s5n4` name: 0-0 "(none)" -> 16-16 "Spanish", AL6

## d0320-s007

It also illustrates once again the admirable collaboration between France and Spain in the fight against Basque terrorism," read a statement from French Interior Minister Michèle Alliot-Marie's office.

- [ ] `s7c` country: 10-10 "France" -> 25-25 "French", AL15 (French)
- [ ] `s7n` name: 10-10 "France" -> 25-25 "French", AL6
- [ ] `s7c3` country: 0-0 "(none)" -> 10-10 "France", AL15 (France)
- [ ] `s7n3` name: 0-0 "(none)" -> 10-10 "France", AL6
- [ ] `s7t` thing: 0-0 "(none)" -> 1-1 "It", AL7 (It)
- [ ] `s7a3` and: 19-19 "," -> 0-0 "(none)", AL12 (reentrant and, no word; comma is not its list)
- [ ] `s7a4` again: 5-5 "again" -> 4-5 "once again", AL5 (once again)

## d0320-s008

The ETA organization is blamed by authorities for the deaths of 820 people since it began campaigning for a separate Basque state in the 1960s.

- [ ] `s8d` die-01: 0-0 "(none)" -> 10-10 "deaths", AL4 (deaths)
- [ ] `s8p` person: 12-12 "820" -> 13-13 "people", AL4 (people, not the quantity)
- [ ] `s8r` range: 0-0 "(none)" -> 24-25 "the 1960s", AL8 (the 1960s)
- [ ] `s8d2` date-entity: 12-12 "820" -> 0-0 "(none)", AL14
- [ ] `s8d3` date-entity: 12-12 "820" -> 0-0 "(none)", AL14

## d0320-s009

According to CNN, Txeroki is thought to have joined the ETA in 2000, rising to become the military chief in 2004.

- [ ] `s9d` date-entity: 14-23 "2000 , rising to become the military chief in 2004" -> 14-14 "2000", AL8
- [ ] `s9r` rise-01: 0-0 "(none)" -> 16-16 "rising", AL4 (rising)
- [ ] `s9d2` date-entity: 14-23 "2000 , rising to become the military chief in 2004" -> 23-23 "2004", AL8

## d0361-s001

Thursday at the Taipei International Convention Center, the winners of the Gold and Silver Awards were announced at the "2008 16th-annual Taiwan Excellence Awards", an event created to promote products made in Taiwan.

- [ ] `s1w` win-01: 0-0 "(none)" -> 10-10 "winners", AL4 (winners)
- [ ] `s1a2` and: 28-28 "," -> 14-14 "and", AL10
- [ ] `s1a4` award: 26-26 "Awards" -> 0-0 "(none)", AL14 (Awards at 26 is part of event name; 16 kept by s1a3)
- [ ] `s1d` date-entity: 22-22 "2008" -> 1-1 "Thursday", AL8 (Thursday)
- [ ] `s1e` event: 23-23 "16th-annual" -> 22-26 "2008 16th-annual Taiwan Excellence Awards", AL6
- [ ] `s1n3` name: 23-23 "16th-annual" -> 22-26 "2008 16th-annual Taiwan Excellence Awards", AL6
- [ ] `s1c2` country: 24-24 "Taiwan" -> 37-37 "Taiwan", AL15 (made in Taiwan)
- [ ] `s1n2` name: 24-24 "Taiwan" -> 37-37 "Taiwan", AL15

## d0361-s002

They were announced by the Taiwan External Trade Development Council (TAITRA), which also organized the event.

- [ ] `s2e` event: 0-0 "(none)" -> 19-19 "event", AL4 (event)

## d0361-s003

This year, 601 products competed for the eight gold medals and twenty-one silver awards.

- [ ] `s3d` date-entity: 4-4 "601" -> 1-2 "This year", AL8 (This year)

## d0361-s004

In the ICT category, the competition was especially fierce as 388 ICT products were on display from the IT industry.

- [ ] `s4h` have-mod-91: 0-0 "(none)" -> 8-8 "was", AL9 (was)
- [ ] `s4i` ict: 0-0 "(none)" -> 13-13 "ICT", AL4 (ICT products)

## d0361-s005

In total, 308 products from 102 companies were entitled as "Taiwan Excellent Products".

- [ ] `s5p` product: 15-15 "Products" -> 5-5 "products", AL15

## d0361-s006

Several world-class experts judged the nominated products, in order to select the final twenty-nine based on four critical factors including R&D, design, quality, and marketing.

- [ ] `s6a` and: 25-25 "," -> 30-30 "and", AL10
- [ ] `s6a2` and: 27-27 "," -> 23-23 "&", AL10 (R & D)
- [ ] `s6r` research-01: 0-0 "(none)" -> 22-22 "R", AL4 (R)
- [ ] `s6d` develop-02: 0-0 "(none)" -> 24-24 "D", AL4 (D)

## d0361-s007

In addition, the TAITRA also had categories where people could vote over the Internet or using their mobile phones.

- [ ] `s7h` have-91: 0-0 "(none)" -> 7-7 "had", AL9 (had)
- [ ] `s7p` person: 0-0 "(none)" -> 10-10 "people", AL7 (people)

## d0361-s008

ASUSTeK picked up two Gold Awards and six Silver Awards and was the biggest winner in the "Taiwan Excellence Awards".

- [ ] `s8a` and: 7-7 "and" -> 11-11 "and", AL10 (top-level and)
- [ ] `s8a2` and: 11-11 "and" -> 7-7 "and", AL10 (Gold and Silver awards)
- [ ] `s8a3` award: 21-21 "Awards" -> 6-6 "Awards", AL15
- [ ] `s8a4` award: 6-6 "Awards" -> 10-10 "Awards", AL15
- [ ] `s8i` identity-91: 0-0 "(none)" -> 12-12 "was", AL9 (was)
- [ ] `s8w` win-01: 0-0 "(none)" -> 15-15 "winner", AL4 (winner)

## d0361-s009

Eee PC 4G, with features like mobility, reliability, and connectively, not only won a Gold Award, but was also voted as the "Most Popular Product" as awarded by Internet and mobile users.

- [ ] `s9a` and: 4-4 "," -> 22-22 "but", AL10 (but)
- [ ] `s9a2` and: 9-9 "," -> 12-12 "and", AL10
- [ ] `s9m` mobility: 38-38 "mobile" -> 8-8 "mobility", AL4 (mobility)
- [ ] `s9m2` mobile: 8-8 "mobility" -> 38-38 "mobile", AL4 (mobile)
- [ ] `s9a4` also: 24-24 "also" -> 0-0 "(none)", AL14 (also at 24 belongs to s9a7)
- [ ] `s9a7` also: 0-0 "(none)" -> 24-24 "also", AL4 (also voted)

## Words still claimed by two nodes

- d0320-s004 token 16 "Guards": s4o, s4g
- d0177-s004 token 18 "kg": s4m, s4k
- d0105-s008 token 16 "cornfield": s8f2, s8c
- d0105-s009 token 14 "cornfield": s9f2, s9c

## Possible graph problems (not changed)

- d0295-s031: Top-level rejoin-01 (via 'do so') and the condition's rejoin-01 duplicate the same event; spans assigned per AL15 but graph may be redundant.
- d0295-s010: lettermark and its name 'f share no span after the lettermark change; name keeps 'f per request not to touch names.
- d0295-s003: person node first appears as implicit ARG0 of stop-01 inside the purpose clause, not at the subject of decide.
- d0177-s006: s6p3 (the Syrian national) is given :mod s6c, the country node reused as a modifier of a person; also s6p has no word of its own.
- d0105-s004: s4f fear-01 has :degree intensifier but also :temporal make-19 for 'as he made his way'; fine, but 'so' is only an attribute.
- d0177-s011: s11p has refer-person 3rd but the graph reuses it as ARG0 of join-04; fine. Both date-entity nodes are separate years, no issue.
- d0320-s004: organization/name 'Spanish Civil Guards' (14-16) includes Guards, which is also the guard role node (s4g); both cannot own token 16. Name op3 'Guards' duplicates the role.
- d0320-s008: range with two date-entities (1960, 1969) for a single token '1960s'; only the range can carry the span.
- d0320-s005: have-degree-91 and its 'more' node have no separate word ('-er' in weaker/stronger goes to weak/strong), so left 0-0.
- d0020-s001: s1l2 (second 'local') has no token of its own; 'local' 18 is shared with s1l, left 0-0.
- d0361-s001: s1a4 (silver award) has no own word: 'Gold and Silver Awards' shares one 'Awards'; set to 0-0 since s1a3 keeps 16.
- d0361-s009: s9a4 'also' under win-01 duplicates s9a7 'also' under vote-01; only one 'also' in the sentence (graph probably wrong).
- d0361-s002: s2p person has no refer link to the winners of s001; fine, but 'They' refers to s001's winners.
- d0213-s002: Range nodes s2r2 and s2r3 left 0-0; the 'from ... to' construction might warrant spans (8 and 15 'to'); left for decision.
- d0059-s001: s1d2 date-entity has only :weekday wednesday; ok, but s1t (age) has quant 79 and unit year with no word for year; left year [0,0].
- d0059-s004: s4p (actress) has no pronoun in its introducing role (ARG2 of surround); aligner chose 'her' 4 (possessor of personality); 'her' 26 (fans) is equally possible. Left unchanged; needs a decision.
- d0306-s006: s6t2 'then' duplicated under see-01 with no second word; left [0,0]. s6p person aligned to possessive 'his' (AL7) since 'driver' goes to drive-01.
- d0306-s001: s1c (country) is both the nationality of Stead (:mod) and the part-of of Harare ('Zimbabwe' 20); one node, two words. Aligned to 'Zimbabwean' 6 by its role under person; the name node s1n follows.
