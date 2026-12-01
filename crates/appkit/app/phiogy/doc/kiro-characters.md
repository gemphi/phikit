# Kiro characters

64 characters for Phigal, each with its own face, skin, make-up and hair. 32 were written by hand
(`kiro.tsv` to `kiro-v4.tsv`); 32 more (`kiro-v5.tsv` to `kiro-v8.tsv`) were written from named
traits: a face shape, eyes, brows, nose and lips, each a set of face controls, with a small
variation of its own on top, seeded by the name so it is the same every run. Their make-up is
worked out from the skin and the lips.

## Hair

Two styles are the file's own meshes: `strand` (centre part, a framing strand and four loose
strands) and `tail` (the ponytail). Their length, swing and wave are face controls (`hair.*`).

Nine more are built in code by `script/character/hairdo.py` from `data/character/hairdo.tsv`.
Each stands on a copy of the file's scalp cap, which keeps the cap's weights, so it follows the
face; what lies on it is placed by rays cast onto the cap. A braid is three strands plaited over
and under, so its relief is real geometry (after the braided bands of 30 November 2026). A
braid's strands wear the looks `braid1` to `braid6`: a character's own `colour` rows, or its
hair colour where it names none.

| Style | Kind | What it is |
|---|---|---|
| `slick` | cap | the cap alone, slicked back |
| `afro` | puff | curls grown out of the cap, fullest on top and behind |
| `curly-crop` | puff | a close crop of small curls |
| `puffs` | balls | two round puffs of curls high on either side |
| `top-knot` | coil | a braid wound up into a knot on the crown |
| `braided-bun` | coil | a braid wound flat into a bun at the back |
| `box-braids` | braids | about 100 plaits from roots spread over the head, swept back and let fall, kept clear of the face, body and jacket |
| `cornrows` | rows | nine plaits lying on the head from the hairline to the nape, their ends let fall |
| `crown-braid` | crown | one thick plait laid round the head behind the hairline |

## Earrings

64 pairs built in code by `script/character/earring.py` from `data/character/earring.tsv`,
after the runway studies (large hoops, drop earrings, beaded dangles). Each pair hangs from the
pierce where the file's own pair hangs, weighted to its ear's lobe bone so it follows the ear
as the face moves it. The table also says who wears which: every kiro character a different pair.

| Kind | Pairs |
|---|---|
| `hoop` | hoop-huggie-gold, hoop-small-gold, hoop-medium-gold, hoop-large-gold, hoop-huggie-silver, hoop-small-silver, hoop-medium-silver, hoop-large-silver, hoop-huggie-rose, hoop-small-rose, hoop-medium-rose, hoop-large-rose, hoop-bold-gold, hoop-bold-silver, hoop-oversized-gold, hoop-oversized-silver |
| `tear` | tear-small-gold, tear-medium-gold, tear-large-gold, tear-small-silver, tear-medium-silver, tear-large-silver, tear-medium-rose, tear-large-black |
| `drop` | drop-crystal-small, drop-crystal-large, drop-pearl, drop-jet, drop-amber, drop-pink |
| `pearl` | pearl-small, pearl-medium, pearl-large, pearl-blush, pearl-double, pearl-double-blush, pearl-triple, pearl-black |
| `beads` | beads-pink-3, beads-pink-8, beads-turquoise-3, beads-turquoise-5, beads-red-5, beads-red-8, beads-pearl-5, beads-jet-5 |
| `stud` | stud-pearl, stud-gold, stud-crystal, stud-jet, stud-turquoise, stud-silver |
| `chandelier` | chandelier-pink, chandelier-crystal, chandelier-turquoise, chandelier-red |
| `ringpearl` | ringpearl-gold, ringpearl-silver, ringpearl-rose, ringpearl-grand |
| `letter` | letter-p-gold, letter-h-silver, letter-i-rose, letter-o-gold |

## The hat

The clear PVC hat (`script/character/hat.py`) is fitted to the head and the file's hair: measured
round at every height from its seat up and set 4 mm clear of the furthest of them, with a 1.6 cm
black band and a 4.8 cm brim. The first hat was a fixed 10 cm circle with a 16 cm brim that stood
6 cm over the scalp.

## The 64

| Key | Name | Hair | Earrings | After |
|---|---|---|---|---|
| kiro-01 | Mina | `tail` | `hoop-huggie-gold` | East Asian editorial: softly lifted almond eyes, delicate brows, petite features, sleek center-parted hair |
| kiro-02 | Yuna | `strand` | `pearl-black` | Korean model: monolid-inspired calm eyes, full lips, high cheekbones, side-swept hair with gentle wave |
| kiro-03 | Adaeze | `strand` | `hoop-medium-rose` | African runway: strong jaw, full nose and lips, wide-set eyes, proud features, textured waves |
| kiro-04 | Amara | `tail` | `stud-gold` | Ethiopian elegance: long oval face, refined nose bridge, deep-set almond eyes, swept-back hair |
| kiro-05 | Isla | `strand` | `tear-medium-silver` | Nordic fashion: pale coloring, wide eyes, soft features, blonde waves |
| kiro-06 | Zara | `tail` | `ringpearl-silver` | Middle Eastern: strong brows, large expressive eyes, defined nose, dark sleek hair |
| kiro-07 | Freya | `strand` | `pearl-small` | Editorial pixie: short textured look, elfin features, strong cheekbones |
| kiro-08 | Nia | `strand` | `hoop-large-gold` | Caribbean glow: warm undertones, wide smile, soft waves |
| kiro-v2-01 | Suki | `strand` | `beads-turquoise-3` | Japanese idol: round soft face, large bright eyes, short bob with bangs effect |
| kiro-v2-02 | Thandie | `tail` | `hoop-bold-silver` | South African: strong cheekbones, defined features, sleek pulled-back hair |
| kiro-v2-03 | Priya | `strand` | `stud-turquoise` | Indian beauty: almond eyes, defined brows, long flowing waves |
| kiro-v2-04 | Lucia | `tail` | `tear-large-black` | Brazilian: mixed features, warm golden skin, beachy texture |
| kiro-v2-05 | Mei | `strand` | `letter-p-gold` | Chinese elegance: refined oval face, calm expression, center-parted sleek |
| kiro-v2-06 | Fatima | `tail` | `pearl-blush` | Moroccan: strong nose, expressive eyes, dark dramatic hair |
| kiro-v2-07 | Ingrid | `strand` | `hoop-medium-silver` | Swedish: angular features, pale coloring, platinum waves |
| kiro-v2-08 | Keisha | `puffs` | `beads-red-8` | African American: warm undertones, full features, defined curls |
| kiro-v3-01 | Yuki | `strand` | `tear-small-gold` | Japanese street: sharp features, asymmetric short bob, edgy undercut effect |
| kiro-v3-02 | Zuri | `curly-crop` | `chandelier-crystal` | Kenyan model: sculpted cheekbones, shaved sides with top volume |
| kiro-v3-03 | Maya | `strand` | `drop-pearl` | Mexican-American: warm features, long dramatic side-swept bangs |
| kiro-v3-04 | Aisha | `braided-bun` | `letter-o-gold` | Somali supermodel: elongated features, sleek pulled-tight bun effect |
| kiro-v3-05 | Saoirse | `strand` | `pearl-triple` | Irish: pale freckled look, wild curly red waves |
| kiro-v3-06 | Lin | `tail` | `hoop-small-rose` | Taiwanese: refined oval face, pin-straight long hair, minimalist |
| kiro-v3-07 | Nadia | `strand` | `stud-pearl` | Egyptian: dramatic eyes, voluminous blowout waves |
| kiro-v3-08 | Valentina | `strand` | `tear-small-silver` | Italian: strong Roman nose, Mediterranean glamour, big loose curls |
| kiro-v4-01 | Daria | `strand` | `ringpearl-gold` | Russian: angular slavic features, platinum blonde straight bob |
| kiro-v4-02 | Ama | `top-knot` | `drop-pink` | Ghanaian: radiant dark skin, sculptural bone structure, twisted updo |
| kiro-v4-03 | Hana | `strand` | `hoop-medium-gold` | Vietnamese: delicate features, soft layered cut with curtain bangs |
| kiro-v4-04 | Paloma | `braided-bun` | `beads-pink-8` | Spanish flamenco: dramatic features, sleek center-parted chignon |
| kiro-v4-05 | Leilani | `strand` | `hoop-bold-gold` | Hawaiian: sun-kissed features, beachy long textured waves |
| kiro-v4-06 | Chandra | `tail` | `stud-jet` | Bangladeshi: refined features, dramatic side-swept long hair |
| kiro-v4-07 | Ezra | `afro` | `tear-medium-rose` | Ethiopian-Israeli: striking mixed features, natural tight coils |
| kiro-v4-08 | Astrid | `strand` | `ringpearl-grand` | Danish: porcelain features, ash blonde loose romantic waves |
| kiro-v5-01 | Imani | `box-braids` | `pearl-large` | Tanzanian: oval, almond, arched, broad, full; long black box braids |
| kiro-v5-02 | Ayo | `box-braids` | `hoop-small-silver` | Yoruba Nigerian: heart, upturned, bold, broad, full; purple box braids, as the purple band |
| kiro-v5-03 | Sade | `box-braids` | `beads-red-5` | Nigerian-British: round, round-eyed, soft, broad, wide-mouth; rainbow box braids, as the braided band |
| kiro-v5-04 | Nala | `box-braids` | `hoop-oversized-silver` | Rwandan: long, almond, straight, straight-nose, full; honey-blonde box braids |
| kiro-v5-05 | Mariam | `box-braids` | `chandelier-pink` | Sudanese: diamond, hooded, arched, aquiline, full; burgundy box braids |
| kiro-v5-06 | Jada | `cornrows` | `drop-crystal-large` | African American: oval, wide-set, soft, broad, full; straight-back cornrows |
| kiro-v5-07 | Rosa | `cornrows` | `letter-i-rose` | Afro-Dominican: heart, round-eyed, arched, straight-nose, bow; brown cornrows |
| kiro-v5-08 | Wanjiru | `cornrows` | `pearl-double-blush` | Kikuyu Kenyan: square, almond, bold, broad, full; cornrows in sunset colours |
| kiro-v6-01 | Tiana | `cornrows` | `hoop-huggie-rose` | Afro-Brazilian: round, upturned, soft, broad, wide-mouth; cornrows in ocean blues |
| kiro-v6-02 | Elif | `crown-braid` | `beads-jet-5` | Turkish: oval, almond, arched, aquiline, bow; dark brown crown braid |
| kiro-v6-03 | Anya | `crown-braid` | `tear-large-gold` | Ukrainian: heart, round-eyed, soft, button, petite; blonde crown braid |
| kiro-v6-04 | Maren | `crown-braid` | `chandelier-red` | Norwegian: long, wide-set, straight, straight-nose, thin; strawberry-blonde crown braid |
| kiro-v6-05 | Mai | `braided-bun` | `drop-amber` | Thai: round, monolid, straight, button, petite; braided bun at the back |
| kiro-v6-06 | Gulnara | `braided-bun` | `hoop-small-gold` | Kazakh: diamond, monolid, straight, straight-nose, bow; braided bun, dark |
| kiro-v6-07 | Esperanza | `braided-bun` | `beads-pink-3` | Quechua Peruvian: square, almond, bold, aquiline, full; black braided bun |
| kiro-v6-08 | Kiri | `top-knot` | `hoop-large-rose` | Maori: square, almond, bold, broad, full; braided top-knot |
| kiro-v7-01 | Ji-woo | `top-knot` | `stud-crystal` | Korean: heart, monolid, straight, button, petite; high braided top-knot |
| kiro-v7-02 | Amani | `top-knot` | `tear-large-silver` | Eritrean: long, almond, arched, straight-nose, full; top-knot braided with copper |
| kiro-v7-03 | Zola | `afro` | `ringpearl-rose` | Congolese: round, wide-set, bold, broad, full; full round afro |
| kiro-v7-04 | Marisol | `afro` | `pearl-medium` | Afro-Cuban: oval, round-eyed, arched, straight-nose, wide-mouth; dark brown afro |
| kiro-v7-05 | Ines | `afro` | `hoop-huggie-silver` | Afro-French: heart, upturned, soft, button, bow; auburn afro |
| kiro-v7-06 | Folake | `puffs` | `beads-turquoise-5` | Igbo Nigerian: round, round-eyed, soft, broad, full; two afro puffs |
| kiro-v7-07 | Aaliyah | `puffs` | `hoop-oversized-gold` | African American: heart, almond, arched, straight-nose, bow; two brown puffs |
| kiro-v7-08 | Lulu | `puffs` | `stud-silver` | Afro-Colombian: diamond, upturned, bold, broad, wide-mouth; two high puffs |
| kiro-v8-01 | Kemi | `curly-crop` | `drop-crystal-small` | Jamaican: square, almond, straight, broad, full; close curly crop |
| kiro-v8-02 | Leila | `curly-crop` | `letter-h-silver` | Iranian: oval, hooded, bold, roman, bow; short dark curls |
| kiro-v8-03 | Rania | `curly-crop` | `pearl-double` | Lebanese: heart, round-eyed, arched, aquiline, full; chestnut curly crop |
| kiro-v8-04 | Ayaka | `slick` | `hoop-large-silver` | Japanese: oval, monolid, soft, button, petite; slicked back, under the clear hat |
| kiro-v8-05 | Sofia | `slick` | `beads-pearl-5` | Greek: long, almond, arched, roman, full; slicked back, dark |
| kiro-v8-06 | Malia | `slick` | `tear-medium-gold` | Samoan: round, almond, bold, broad, wide-mouth; slicked back, under the clear hat |
| kiro-v8-07 | Catalina | `strand` | `chandelier-turquoise` | Chilean: heart, round-eyed, soft, straight-nose, bow; long loose waves |
| kiro-v8-08 | Meera | `tail` | `drop-jet` | Tamil: oval, almond, arched, straight-nose, full; long sleek ponytail |

Wearing the clear hat: kiro-01, kiro-03, kiro-05, kiro-07, kiro-v2-01, kiro-v2-04, kiro-v2-07, kiro-v3-05, kiro-v3-08, kiro-v4-01, kiro-v4-06, kiro-v8-04, kiro-v8-06, kiro-v8-07.

## Making them

```
cd crates/appkit/app/phiogy
py -3.13 -I script/character make                 # every character
py -3.13 -I script/character make kiro-v5 kiro-v6-02  # only those whose keys begin so
```

It writes each character's USD into `asset/character/` (`<key>.usda`, `head/`, `hair/`, and
`<key>.tsv` of what defines it), and its front and three-quarter pictures into the work
folder's `picture/`, with a sheet for each table (`kiro.png`, `kiro-v2.png` to `kiro-v8.png`)
and one of all 64 (`kiro-all.png`).
