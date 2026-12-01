# Kísérleti napló

A rangsoroló algoritmus (1–10. kísérlet) és a technika-felismerés, illetve a magyarázat
(F1–F9. kísérlet)
kiértékelésének menete, eredményei és az ezek alapján hozott döntések, időrendben. A nyers
eredmények: [backend/evaluation/results/](../backend/evaluation/results/).

## Kiértékelési protokoll

- **Leave-one-out:** minden legalább 10 technikás mintát (169 db) kiveszünk a mintatárból,
  technikái 30%-át megfigyeltnek tekintjük, a többit (rejtett) kell visszajósolni.
- **Megfigyelési módok:**
  - `random` – véletlen 30%;
  - `early` – a legkorábbi taktikák technikái („mi jön ezután?” helyzet).
- **Ritkított mintatár:** a háttér-mintatár 10/25/50/100%-a („korlátozott adathalmaz”).
- **Seedek:** paraméterhangolás a 0–2. seeden, a jelentett számok a 100–102. seeden
  (held-out), 3 futás átlaga.
- **Metrikák:**
  - `P@10` – a top 10 tippből hány helyes;
  - `R@10` – a rejtett technikák hány %-a van a top 10-ben; **elméleti maximuma ~0,596**,
    mert sok mintának 10-nél több rejtett technikája van;
  - `MRR` – az első helyes tipp rangjának reciproka;
  - `nP@10`, `nR@10` – ugyanez, de csak a **nem triviális** (nem a 20 leggyakoribb)
    technikákat számolva; ez méri, mennyit tud a módszer a „mindenki ezt csinálja”
    tippeken túl. A popularitás-alapvonal értéke itt definíció szerint 0.

## 1. kísérlet – Alapvonalak és első változat

k = 10, β = 1, szülő-súly = 0,5, 100%-os mintatár.

| Módszer | R@10 random | R@10 early |
|---|---|---|
| Popularitás | 0,194 | 0,158 |
| Jaccard-kNN | 0,216 | 0,160 |
| IDF-koszinusz-kNN | 0,220 | 0,162 |

**Megfigyelés:** a saját módszer a legjobb, de az előnye szerény, `early` módban szinte
nincs. Az ATT&CK-ban néhány technika (Ingress Tool Transfer: a minták 52%-a, PowerShell: 45%)
nagyon gyakori, ezért a popularitás erős alapvonal.

## 2. kísérlet – Paraméter-söprés

k ∈ {5, 10, 20, 40}, β ∈ {0; 0,25; 1; 4}, szülő-súly ∈ {0; 0,5; 1}; 48 kombináció módonként.

| Mód | Popularitás P@10 | Eredeti P@10 | Legjobb P@10 |
|---|---|---|---|
| random | 0,379 | 0,434 | 0,444 |
| early | 0,321 | 0,329 | 0,350 |

**Megfigyelés:** érdemben csak a k számít (a k = 40 a legjobb mindkét módban); β és a
szülő-súly hatása elhanyagolható. `early` módban az MRR-ben a popularitás jobb marad.

**Döntés:** az alapértelmezett k = 40.

## 3. kísérlet – Lift és nem triviális metrikák

`lift(t) = P(t) / prior(t)`; kipróbálva a lift szerinti rendezés is (k = 40, 100%-os mintatár).

| Módszer | P@10 random | P@10 early | nP@10 random | nP@10 early |
|---|---|---|---|---|
| Popularitás | 0,379 | 0,321 | 0,000 | 0,000 |
| Jaccard-kNN | 0,441 | 0,338 | 0,058 | 0,064 |
| IDF-koszinusz-kNN | 0,439 | 0,342 | 0,055 | 0,056 |
| kNN, lift szerint | 0,016 | 0,014 | 0,016 | 0,014 |

**Megfigyelések:**

- A **lift szerinti rendezés használhatatlan**: a csak 1–2 mintában szereplő ritka technikák
  egyetlen támogató szomszéd esetén is óriási liftet kapnak, így a zaj kerül előre.
- A kNN a top 10-ben átlagosan ~0,55–0,65 helyes **nem triviális** technikát talál, amire a
  popularitás képtelen. Ez a mintatár méretével nő (25%-os mintatárnál nP@10 = 0,025,
  100%-nál 0,055): a jellegzetes jóslatokhoz több háttéradat kell.
- Jaccard és IDF-koszinusz között nincs érdemi különbség → a hasonlóság-mérték további
  finomítása helyett az adat és a modell a szűk keresztmetszet.

**Döntés:** a lift megmarad magyarázó értékként (UI), a lift szerinti rendezés kikerül;
az nP/nR metrikák a kiértékelés részei.

## 4. kísérlet – Mintaprofilok dúsítása szoftverekkel

Ha egy csoport/kampány egy szoftvert használ, annak technikái `software_weight` súllyal
bekerülnek a profiljába (a saját technikák súlya 1). A rejtett „megoldókulcs” továbbra is
csak a saját technikákból áll. A dúsítás jelentős: 230-ból 208 minta érintett, a medián
19 saját technika mellé medián 34,5 szoftveres technika kerül.

| Szoftver-súly | P@10 random | P@10 early | MRR early | nP@10 random | nP@10 early |
|---|---|---|---|---|---|
| Popularitás | 0,379 | 0,321 | 0,716 | 0 | 0 |
| 0 | 0,439 | 0,342 | 0,678 | 0,055 | 0,056 |
| 0,25 | 0,435 | 0,383 | 0,708 | 0,062 | 0,035 |
| 0,5 | 0,412 | 0,391 | 0,745 | 0,034 | 0,020 |
| 1,0 | 0,340 | 0,387 | 0,724 | 0,043 | 0,021 |

**Megfigyelések:**

- `early` módban (csak a támadás eleje látszik) a dúsítás sokat segít: 0,5-ös súllyal
  P@10 +14%, és az MRR először előzi meg a popularitást. A szoftverek (pl. Cobalt Strike,
  Mimikatz) a későbbi fázisok technikáit hordozzák, amelyek a csoportprofilokból gyakran
  hiányoznak – ez a „hiányzó részletek kiegészítése” adatszinten.
- `random` módban a nagy súly árt: a népszerű eszközök miatt a profilok összemosódnak, a
  hasonlóság kevésbé különböztet.
- `early` módban a nem triviális találatok száma csökken: a dúsítás főleg a gyakoribb,
  következő fázisbeli technikák eltalálásában segít.

**Döntés:** `software_weight = 0,25` (kompromisszum: `early` módban P@10 +12%, `random`
módban semleges). A 3–4. lépés után újra megvizsgálandó.

> **Helyesbítés (5. kísérlet után):** a fenti táblázatban a popularitás-alapvonal még
> dúsítás *nélküli* gyakoriságokkal számolt. A dúsított gyakoriságokkal a popularitás is
> javul (`early` P@10: 0,321 → 0,358), vagyis az `early` módbeli javulás nagyrészt
> **adathatás**, amelyből minden módszer profitál – nem a hasonlóság-modell érdeme. A
> kNN előnye a *saját* adatával számoló popularitáshoz képest dúsítás nélkül és dúsítással
> is ~+0,024 P@10. A dúsítás ettől még hasznos (abszolút értékben jobb jóslatok), de a két
> hatást külön kell jelenteni.

## 5. kísérlet – Együttes előfordulás és hibrid modell

**Együttes előfordulás:** minden megfigyelt *a* technika külön szavaz,
`P(t | a)` = az *a*-t tartalmazó minták közül hányban van *t* is; a szavazatok
`megbízhatóság · idf(a)` súllyal átlagolódnak. **Hibrid:** a kNN és az együttes előfordulás
valószínűségeinek átlaga (α = 0,5). A simítás (β) hangolása a 0–2. seeden: β = 0 a legjobb
(a pontosság azonos, a nem triviális találatok száma β növelésével csökken).

Held-out seedek (100–104, **5 futás, ± szórás**), 100%-os mintatár, `software_weight = 0,25`
(kivéve, ahol jelölve):

| Módszer | P@10 random | MRR random | P@10 early | MRR early | nP@10 random | nP@10 early |
|---|---|---|---|---|---|---|
| Popularitás, dúsítás nélkül | 0,379 ± 0,004 | 0,702 | 0,321 ± 0,002 | 0,715 | 0 | 0 |
| Popularitás, dúsítva | 0,374 ± 0,004 | 0,702 | 0,358 ± 0,002 | 0,717 | 0 | 0 |
| kNN, dúsítás nélkül | **0,439** ± 0,009 | **0,760** | 0,344 ± 0,005 | 0,676 | 0,058 | **0,056** |
| kNN, dúsítva | 0,433 ± 0,010 | 0,750 | 0,382 ± 0,003 | 0,707 | **0,065** | 0,036 |
| Együttes előfordulás | 0,407 ± 0,006 | 0,711 | **0,390** ± 0,001 | 0,722 | 0,031 | 0,029 |
| Hibrid | 0,423 ± 0,010 | 0,741 | 0,386 ± 0,001 | **0,727** | 0,046 | 0,029 |

**Megfigyelések:**

- **Nincs egyértelmű győztes.** `random` módban a kNN a legjobb; `early` módban az együttes
  előfordulás és a hibrid kissé jobb (P@10 +0,004…0,008, ami 2–3 szórásnyi különbség).
- `early` módban a hibrid az egyetlen modell, amely MRR-ben érdemben megelőzi a popularitást
  (0,727 vs. 0,717).
- Az együttes előfordulás kevesebb nem triviális technikát talál: a technikánkénti
  szavazás a gyakori társ-technikák felé húz.
- Kis mintatárnál (25%) a különbségek a szórás nagyságrendjébe esnek.
- **Következtetés:** a szavazás módjának (csoport-szomszédok vs. technika-párok) finomítása
  már csak kis javulást hoz. A szűk keresztmetszet az, hogy a minták **halmazok, sorrend
  nélkül** – a „következő lépés” kérdéshez időbeli információ kellene.

**Döntés:** az alkalmazás alapértelmezett modellje a **hibrid**, mert a fő felhasználási
eset a valósághű „mi jön ezután?” helyzet (`early` mód), ahol ez a legjobb MRR-ben és közel
a legjobb P@10-ben. A kNN és az együttes előfordulás összehasonlításként megmarad.

Megjegyzés: az nP@10 „triviális” halmaza (a 20 leggyakoribb technika) az adott módszer
priorjából számolódik, így a dúsított és nem dúsított változatok nP@10 értéke csak
közelítőleg vethető össze.

## 6. kísérlet – Taktikai közelség

A rangsor kulcsa `score(t) = P(t) · e^(−λ·d(t))`, ahol *d(t)* a jelölt legközelebbi
taktikájának távolsága a legkésőbbi megfigyelt taktikától (a megjelenített P(t) nem változik).
Hangolás a 0–2. seeden, 100%-os mintatár, hibrid modell (a kNN és az együttes előfordulás
ugyanezt a mintát mutatja):

| λ | P@10 random | P@10 early | MRR early | nP@10 early |
|---|---|---|---|---|
| 0 | 0,429 | 0,382 | 0,725 | 0,030 |
| 0,1 | 0,327 | 0,374 | 0,630 | 0,054 |
| 0,25 | 0,263 | 0,321 | 0,614 | 0,090 |
| 0,5 | 0,207 | 0,298 | 0,601 | 0,100 |

**Megfigyelések:**

- A közelség már λ = 0,1-nél is rontja a pontosságot, mindkét módban.
- **Az ATT&CK taktikák sorrendje nem idővonal:** a leggyakoribb technikák közül az
  Ingress Tool Transfer és a Web Protocols a C2 taktikába tartozik (12. pozíció), holott a
  C2-csatorna a gyakorlatban közvetlenül a bejutás után épül ki. A súlyozás épp a
  legvalószínűbb lépéseket bünteti.
- `early` módban a rejtett technikák átlagos taktikai távolsága 3,2, 54%-uk legalább
  3 fázisnyira van – a „közeli következő lépés” feltevés az adatban nem teljesül.
- A nem triviális találatok száma viszont erősen nő (nP@10: 0,030 → 0,100): a közelség
  a messzi, generikus technikákat specifikus, közeli lépésekre cseréli.
- **Következtetés:** sorrend nélküli adatból a taktikai sorrend nem pótolja az időbeliséget;
  a „mi jön ezután?” kérdéshez valódi sorrend-adat kell (→ Attack Flow).

**Döntés:** λ = 0 az alapérték; a közelség opcióként megmarad (később UI-kapcsoló:
„kevesebb, de specifikusabb tipp”).

## 7. kísérlet – Kiértékelés valós incidensek sorrendjén (Attack Flow)

**Adat:** MITRE CTID Attack Flow korpusz (rögzített commit: `5c8bf4c`), 38 Enterprise
ATT&CK-os folyamat, 787 lépés valódi végrehajtási sorrendben, 848 átmenet. Kimaradt: 2 MITRE
ATLAS-os (MI-rendszerek elleni) és 1 bemutató folyamat.

**`flow` mód:** minden incidens első 30%-a megfigyelt, az utána *valóban* következő
technikák rejtettek. **Szivárgás-kezelés:** az ugyanazt az incidenst vagy annak
attribuált szereplőjét leíró ATT&CK mintákat ([flow_leakage.py](../backend/evaluation/flow_leakage.py),
21 incidenshez kézzel, nyilvános attribúció alapján) a teszt idejére kivesszük. Az
automatikus egyeztetés megbízhatatlan volt: a technika-átfedés nagy, független profilokat
jelöl (az APT41 a SWIFT Heist technikáinak 100%-át tartalmazza), a névegyezés pedig
téves (Black Basta → Deep Panda „Black Vine” álneve) vagy hiányos (MuddyWater).

100%-os mintatár:

| Módszer | P@10 | MRR | nP@10 |
|---|---|---|---|
| Popularitás, dúsítás nélkül | 0,095 | 0,343 | 0 |
| Popularitás, dúsítva | 0,108 | 0,409 | 0 |
| kNN | 0,124 | 0,340 | 0,008 |
| Együttes előfordulás | 0,121 | 0,406 | 0,016 |
| Hibrid | 0,129 | 0,374 | 0,011 |

**Megfigyelések:**

- A P@10 jóval alacsonyabb, mint a szimulált módokban, mert a feladat nehezebb: egy valós
  incidensben medián 9 rejtett technika van (~700-ból; vak tippelés P@10 ≈ 0,013), míg a
  csoportprofilok több év aggregált viselkedését tartalmazzák. A hibrid a vak tippelés
  ~10-szerese, a dúsított popularitásnál relatíve +19%.
- A lefedettség nem korlát: a rejtett technikák 1,8%-a hiányzik a mintatárból.
- A valós incidensek kevésbé triviálisak: a rejtett technikák 17%-a tartozik a 20
  leggyakoribb közé.
- Technika-család szinten (pl. PowerShell helyett cmd is találat) a hibrid P@10-e 0,179.
- A szivárgás hatása kicsi (hibrid P@10 szűrés nélkül 0,134): a modellek nem az adott
  incidens kampányának „bemagolásán” múlnak.
- MRR-ben a dúsított popularitás a legjobb.
- **Korlát:** 38 incidens kevés; a ±0 szórás csak azt jelenti, hogy nincs véletlen
  felosztás. A különbségek megbízhatóságához bootstrap konfidencia-intervallum kell (8. kísérlet).

## 8. kísérlet – Sorrend-modell valós incidensekből

**Modell** ([sequence.py](../backend/app/analysis/sequence.py)):
`P_after(b | a)` = azon incidensek aránya, ahol *a* után valamikor *b* következett (előfordulási
valószínűség, ezért a hibrid P(t)-vel azonos skálán keverhető; a közvetlen átmenetek túl
ritkák: 848 átmenetből 791 különböző pár, ebből 742 csak egyetlen incidensben fordul elő). Háromszintű visszalépés: technika → technika-család
→ taktika, szintenként `n / (n + κ)` súllyal (κ = 1). Keverés: `P = (1 − γ)·P_hibrid + γ·P_after`.

**Szivárgás:** a sorrend-modell tanításából a tesztelt incidens *és a vele rokon* incidensek
kimaradnak (3 Conti-, 3 CISA AA22-138B-, 2 FIN13-, 2 Turla-folyamat, valamint Cobalt Kitty +
OceanLotus = APT32). A szimulált módokban a tesztelt csoporthoz attribuált incidensek maradnak ki.

**Bizonytalanság:** páros bootstrap (10 000 újramintavétel az incidenseken), 95% CI a
popularitáshoz képesti különbségre. **γ kiválasztása:** beágyazott leave-one-out (minden
incidensnél csak a többi 37 alapján) – mértékenként mind a 38 esetben ugyanaz a γ adódott, a választás stabil:
P@10 szerint γ = 0,9, MRR szerint γ = 0,75 (`hybrid_sequence_nested` sor a
`ranking_flow_sequence_ci.csv`-ben). A két mérték mást választ, és a γ = 0,5 / 0,75 / 0,9
intervallumai átfedik egymást, tehát a legjobb γ 38 incidensen nem határozható meg megbízhatóan.

`flow` mód, 100%-os mintatár, különbség a dúsított popularitáshoz képest:

| Módszer | P@10 | ΔP@10 [95% CI] | MRR | ΔMRR [95% CI] |
|---|---|---|---|---|
| kNN | 0,124 | +0,016 [−0,016; +0,050] | 0,340 | −0,068 [−0,164; +0,023] |
| Együttes előfordulás | 0,121 | +0,013 [−0,008; +0,034] | 0,406 | −0,003 [−0,057; +0,042] |
| Hibrid (γ = 0) | 0,129 | +0,021 [−0,003; +0,047] | 0,374 | −0,035 [−0,101; +0,024] |
| Hibrid + sorrend, γ = 0,25 | 0,132 | +0,024 [+0,003; +0,045] | 0,438 | +0,029 [−0,015; +0,072] |
| **Hibrid + sorrend, γ = 0,5** | 0,161 | **+0,053 [+0,029; +0,076]** | 0,472 | **+0,063 [+0,037; +0,093]** |
| Hibrid + sorrend, γ = 0,75 | 0,179 | +0,071 [+0,042; +0,100] | 0,500 | +0,092 [+0,034; +0,161] |
| Hibrid + sorrend, γ = 0,9 | 0,184 | +0,076 [+0,037; +0,116] | 0,469 | +0,060 [−0,024; +0,151] |
| Csak sorrend, γ = 1 | 0,168 | +0,061 [+0,018; +0,100] | 0,428 | +0,019 [−0,084; +0,125] |
| Hibrid + sorrend, beágyazott γ-választás | 0,184 | +0,076 [+0,037; +0,116] | 0,500 | +0,092 [+0,034; +0,161] |

Szimulált módok (held-out seedek, 3 futás):

| γ | P@10 / MRR `early` | P@10 / MRR `random` |
|---|---|---|
| Popularitás | 0,359 / 0,717 | 0,376 / 0,702 |
| 0 (hibrid) | 0,386 / 0,731 | 0,425 / 0,735 |
| 0,5 | 0,396 / 0,746 | 0,396 / 0,707 |
| 0,75 | 0,367 / 0,741 | 0,329 / 0,665 |

**Megfigyelések:**

- **Valós incidenseken a sorrend nélküli modellek egyike sem bizonyíthatóan jobb a
  popularitásnál** (minden CI tartalmazza a 0-t). A sorrend-modellel a javulás már 95%-os
  biztonsággal kimutatható: γ = 0,5-nél P@10 relatíve +49%, MRR +15%.
- **Robusztus a γ-ra:** P@10-ben minden γ ∈ [0,25; 1] CI-ja 0 fölött van; MRR-ben a 0,5-é és a
  0,75-é. A beágyazott γ-választással (a γ-t sosem a tesztelt incidensen választva) a javulás
  szintén kimutatható, tehát nem a tesztadaton történt paraméterválasztás eredménye.
- **Fő eredmény:** egy kicsi (38 incidens), de sorrendet tartalmazó adathalmaz mérhetően
  többet ad a „mi jön ezután?” kérdéshez, mint a nagy, de sorrend nélküli ATT&CK.
- A tisztán sorrend-alapú modell (γ = 1) rosszabb a kevertnél: a két információforrás kiegészíti
  egymást.
- `early` módban γ = 0,5 a legjobb; `random` módban a sorrend-modell ront – ez várható, mert ott a
  rejtett technikák a támadás korábbi részéből is jöhetnek, a modell pedig a *későbbi* lépéseket
  becsüli.

**Kiegészítés (2026-11-29) – a KK2 fordított iránya:** mennyit ad a mintatár az Attack Flow-hoz?
Valós incidenseken P@10-ben keveset: a csak sorrend-modell (γ = 1) P@10-e 0,168, a γ = 0,5-é 0,161
(a különbség kicsi, az intervallumok nagyrészt átfedik egymást). Az ATT&CK-rész előnye az MRR-ben
látszik (0,472 vs. 0,428; a γ = 1 MRR-intervalluma tartalmazza a 0-t), és a γ = 0,75 / 0,9 keverék
P@10-ben is a γ = 1 fölött van (0,179 / 0,184). Szimulált módokban a csak sorrend-modell a
popularitás alá esik (held-out seedek, 3 futás, `--tag sequence_gamma1`; a többi sor egyezik a
fenti táblázattal):

| γ | P@10 / MRR `early` | P@10 / MRR `random` |
|---|---|---|
| 1 (csak sorrend) | 0,311 / 0,654 | 0,257 / 0,591 |

Óvatosan: a szimulált esetek a mintatár profiljaiból készülnek, ezért ez a mérés az ATT&CK-résznek
kedvez. Következtetés: a két rész kiegészíti egymást – a sorrend-modell a valós folytatást, a
mintatár a rangsor elejét (MRR) és a sorrendtől független (kimaradt) technikákat becsli jobban.

**Döntés:** γ = 0,5 az alapérték. Valós incidenseken mindkét mértékben csak a 0,5 és a 0,75 ad
kimutatható javulást; a kettő közül a `random` mód dönt, mert nem épül a taktikasorrendre, és a
kimaradt lépések feladatát közelíti: ott a 0,5 a popularitás fölött marad (P@10 0,396 vs. 0,376),
a 0,75 alá esik (0,329). (Korábban az indok az `early` mód volt; elvetve, mert az `early` mód a
taktikasorrendre épül, amely a 6. kísérlet szerint csak durva irányt ad.)

**Továbbfejlesztési lehetőség:** a „valószínűleg megtörtént, de nem látott” listához fordított
irányú modell (`P_before`), így mindkét lista a neki megfelelő irányt használná.

## 9. kísérlet – Platformszűrés

A jelöltek közül kiesnek azok, amelyek egyik megadott platformon sem fordulnak elő (platform
nélküli technikák maradnak). Gyors ellenőrzés `flow` módban, az incidens platformja = azon
platformok, amelyeken a megfigyelt technikák legalább fele fut.

| | P@10 | MRR |
|---|---|---|
| Szűrés nélkül | 0,161 | 0,472 |
| Szűréssel | 0,161 | 0,472 |

(Alkalmazott modell: hibrid + sorrend-modell, γ = 0,5. Parancs: `evaluate --mode flow --fractions
1.0 --seeds 1 --methods hybrid hybrid_sequence_0.5 [--filter-platforms]`. Kiegészítő ellenőrzés a
mérés beépítésekor: sorrend-modell nélkül, a sima hibriden a szűrés kissé javít, P@10 0,129 →
0,134, MRR 0,374 → 0,396; 38 incidensen ez nem tekinthető kimutatott különbségnek.)

**Megfigyelés:** nincs hatás – a technikák többsége több platformon fut, így a kikövetkeztetett
platformhalmaz 38-ból 19 esetben „Linux + Windows + macOS”, a többiben még tágabb.

**Döntés:** a szűrő **felhasználói beállításként** marad meg (pl. „csak Linux-szervereink
vannak”), automatikus kikövetkeztetés nélkül.

> **Módosítás (2026. 11. 18.):** a felhasználói beállítás (környezetválasztó) a felhasználó döntése
> alapján kikerült a rendszerből. A rangsoroló platformszűrője és a `--filter-platforms` kapcsoló
> megmaradt, így a fenti mérés továbbra is megismételhető.

## 10. kísérlet – Lefedik-e a javasolt mitigációk a támadás folytatását?

A témabejelentő kulcsállítása a „javasolt védekezési pontok”. Mérés valós incidenseken (`flow`
mód felosztása és szivárgás-kezelése): az első 30%-ból ajánlott top-k mitigáció a *valóban
ezután bekövetkezett* technikák hány százalékát mitigálja (`coverage@k`). Plafon: a rejtett
technikák 80,4%-ához tartozik egyáltalán ATT&CK-mitigáció. Statikus alapvonal: a legtöbb
technikát lefedő 3 mitigáció (User Account Management, Privileged Account Management, Audit),
minden incidenshez ugyanaz. ([mitigation_eval.py](../backend/evaluation/mitigation_eval.py))

| Módszer (pontozás: Σ P(t) a lefedett jelöltekre) | cov@1 | cov@3 | cov@5 | cov@3 vs. statikus [95% CI] |
|---|---|---|---|---|
| Első változat: csak „következő” fázis, top 20 jelölt | 0,159 | 0,268 | 0,372 | −0,110 [−0,193; −0,026] |
| Minden fázis, top 20 | 0,168 | 0,393 | 0,493 | +0,015 [−0,043; +0,073] |
| „Következő” fázis, teljes eloszlás | 0,162 | 0,283 | 0,402 | −0,095 [−0,172; −0,015] |
| **Minden fázis, teljes eloszlás** | **0,203** | **0,434** | **0,577** | **+0,056 [+0,024; +0,092]** |
| Popularitás-rangsor, minden fázis, teljes eloszlás | 0,214 | 0,443 | 0,549 | +0,064 [+0,021; +0,110] |
| Statikus | 0,189 | 0,378 | 0,456 | – |

cov@5 vs. statikus: saját +0,121 [+0,073; +0,168]. Saját vs. popularitás (páros): cov@1
−0,011 [−0,035; +0,009], cov@3 −0,008 [−0,045; +0,024], cov@5 +0,029 [+0,000; +0,065]. (Mindkét
összevetést a szkript számolja; a CSV `delta@k` és `vs_popularity@k` oszlopai.)

**Megfigyelések:**

- Az első változat **rosszabb volt a statikus listánál**. Két elvi hiba: (1) csak a „következő”
  fázisú jelölteket számolta, holott a fázis az ATT&CK taktika-sorrendjén alapul, ami nem
  idővonal (6. kísérlet) – a valóban később jövő lépések egy része a „kimaradt” listára került;
  (2) a várható blokkolt lépésszámot csak a top 20 jelöltre összegezte, ami a széles hatókörű
  mitigációkat bünteti.
- A javított számítással a javasolt mitigációk **szignifikánsan többet fednek le** a támadás
  folytatásából, mint a statikus lista (top 5: 58% vs. 46%).
- Az incidensre szabott rangsor és a popularitás-rangsor között itt **nincs kimutatható
  különbség**: a mitigációknál a nyereség a helyes pontozásból jön; az incidensre szabott rangsor
  előnye a következő lépések jóslásában van (8. kísérlet).

**Döntés:** a kritikus pontok számítása minden jelöltet, a teljes eloszlást figyelembe veszi.

## 11. kísérlet – A mintatár méretének hatása a végleges modellel

**Kérdés (KK2):** mennyire függ a rangsor a mintatár méretétől, és mennyit pótol a sorrend-adat? A
korábbi mérések (3., 5. kísérlet) csak 25 és 100%-on futottak, és még sorrend-modell nélkül. A
háttér-mintatár (ATT&CK-csoportok és -kampányok) 10/25/50/100%-át véletlenszerűen megtartva;
**a sorrend-modell tanítóadata (Attack Flow) nem ritkul**. Held-out seedek; `flow` mód 5, `early`
mód 3 véletlen ritkítással (100%-nál nincs ritkítás, ezért ott nincs szórás).

P@10 (± a ritkítások szórása):

| Mintatár | Popularitás `flow` | Hibrid `flow` | Hibrid + sorrend `flow` | Popularitás `early` | Hibrid `early` | Hibrid + sorrend `early` |
|---|---|---|---|---|---|---|
| 10% | 0,104 ± 0,008 | 0,114 ± 0,006 | **0,147** ± 0,009 | 0,328 ± 0,011 | 0,341 ± 0,012 | **0,371** ± 0,008 |
| 25% | 0,114 ± 0,006 | 0,118 ± 0,010 | **0,157** ± 0,011 | 0,349 ± 0,004 | 0,361 ± 0,008 | **0,381** ± 0,003 |
| 50% | 0,109 ± 0,006 | 0,116 ± 0,006 | **0,153** ± 0,003 | 0,356 ± 0,006 | 0,379 ± 0,005 | **0,394** ± 0,002 |
| 100% | 0,108 | 0,129 | **0,161** | 0,359 | 0,386 | **0,396** |

A 100%-os sorok a 7–8. kísérlet számait adják vissza (a `flow` bootstrap-intervallumai is
azonosak), a mérés tehát reprodukálható.

**Megfigyelések:**

- **Szimulált felosztáson (`early`) minden módszer javul a mintatárral**, és a hibrid előnye a
  popularitáshoz képest a mérettel nő (10%-nál +0,013, 100%-nál +0,027): a hasonlóságalapú
  modellnek több minta kell.
- **A sorrend-modell a hiányzó mintatár nagy részét pótolja:** `early` módban a 10%-os mintatárral
  a sorrend-modell (0,371) annyit ér, mint a hibrid 25–50%-os mintatárral (0,361–0,379).
- **Valós incidenseken (`flow`) a mintatár mérete alig számít:** a popularitás és a sorrend-modell
  a ritkítások szórásán belül marad; a hibrid csak a teljes mintatárral emelkedik (0,116 → 0,129).
  Ezzel szemben **a sorrend-modell minden méretnél felette van a teljes mintatárral futó hibridnek**
  (10%-nál is 0,147 vs. 0,129). Óvatosan: a méretek között nincs bootstrap-intervallum, a
  különbségek egy része a szórás (~0,01) nagyságrendjébe esik.
- **Következtetés (KK2):** kis, nyilvános adatból a mintatár bővítése lassan és csak a szimulált
  felosztáson ad, valós incidenseken a 38 sorrendes incidens többet ér, mint a csoport- és
  kampányprofilok 90%-a.

**Döntés:** nincs változás; a mérés a KK2 megválaszolásához kellett. Ábra: `dokumentum/images/meret.tex`.

## 12. kísérlet – A sorrend-modell és a kimenetek ellenőrzése (konzulensi kérdések, 2026-11-30)

Szkript: [sequence_checks.py](../backend/evaluation/sequence_checks.py), `flow` mód, a 8. kísérlet
szivárgáskezelésével. Az alábbi „after” sorok pontosan visszaadják a 8. kísérlet számait.

**a) „Valamikor később” vs. elsőrendű Markov-lánc.** A Markov-változat ugyanaz a háromszintű
visszalépés, de csak a flow-gráf közvetlen éleit számolja (`markov`). Különbség a dúsított
popularitáshoz, 95% CI (`sequence_markov.csv`):

| γ | after P@10 | after ΔP@10 | Markov P@10 | Markov ΔP@10 | after MRR | Markov MRR |
|---|---|---|---|---|---|---|
| 0,5 | 0,161 | +0,053 [+0,029; +0,076] | 0,126 | +0,018 [−0,008; +0,047] | 0,472 | 0,431 |
| 0,75 | 0,179 | +0,071 [+0,042; +0,100] | 0,132 | +0,024 [−0,003; +0,050] | 0,500 | 0,440 |
| 1 | 0,168 | +0,061 [+0,018; +0,100] | 0,103 | −0,005 [−0,053; +0,037] | 0,428 | 0,287 |
| beágyazott γ | 0,184 | +0,076 [+0,037; +0,116] | 0,153 | +0,045 [+0,013; +0,076] | 0,500 | 0,440 |

Közvetlen páros különbség (after − Markov): γ = 0,5-nél P@10 +0,034 [+0,011; +0,058], MRR +0,041
[−0,017; +0,095]; γ = 1-nél P@10 +0,066 [+0,029; +0,105], MRR +0,141 [+0,037; +0,241].
**Megfigyelés:** a „valamikor később” számolás P@10-ben kimutathatóan jobb a közvetlen átmeneteknél;
a Markov-lánc γ = 0,5-nél nem is bizonyíthatóan jobb a popularitásnál.

**b) Kalibráció.** Minden jelölt (P, része-e a rejtett folytatásnak) párja, `calibration_flow.csv`:

| P sáv | hibrid + sorrend (γ = 0,5): átlagos P | találati arány | n |
|---|---|---|---|
| [0; 0,02) | 0,006 | 0,003 | 11 407 |
| [0,02; 0,05) | 0,033 | 0,011 | 4 633 |
| [0,05; 0,1) | 0,071 | 0,020 | 3 156 |
| [0,1; 0,2) | 0,140 | 0,044 | 2 104 |
| [0,2; 0,3) | 0,244 | 0,105 | 755 |
| [0,3; 0,5) | 0,349 | 0,137 | 343 |
| [0,5; 1] | 0,549 | 0,348 | 23 |

ECE 0,030 (hibrid: 0,057); top 10: átlagos P 0,355, valódi találati arány (P@10) 0,161.
**Megfigyelés:** a sorrend monoton (nagyobb P → több találat), de az értékek 2–3-szorosan
túlbecsülnek. (Az Attack Flow-incidensek hiányosak, ezért a valódi arány kissé alulbecsült, de ez
nem magyarázza a 2–3-szoros eltérést.) **Döntés:** a P(t) rangsorpontszám, nem kalibrált
valószínűség; a coverage(m) „várhatóan blokkolt lépések száma” olvasata ennek megfelelően
gyengítendő.

**c) Következő / kimaradt szétválasztás.** Az incidens *középső* 30%-a a megfigyelt rész; ami előtte
volt, valóban kimaradt, ami utána, valóban következő (mindkét oldalon előforduló technika kimarad).
γ = 0,5, `phase_flow.csv`:

| | technikák | pontosság | többségi alapvonal | „következő” címke pontossága | „kimaradt” címke pontossága |
|---|---|---|---|---|---|
| az incidens minden jelöltje | 363 | 0,60 | 0,50 | 0,81 (47/58) | 0,56 (172/305) |
| csak a top 10 találatai | 58 | 0,47 | 0,55 | 0,54 (7/13) | 0,44 (20/45) |

**Megfigyelés:** az összes jelöltön a „következő” címke ritkán téved, de a valóban későbbi technikák háromnegyede (133/180)
„kimaradt” címkét kap, mert a megfigyelt középső rész már késői taktikákat is tartalmaz. A top 10-en
(58 eset) a szétválasztás nem jobb a többségi tippnél. A taktikasorrend tehát csak durva irányt ad (vö. 6.
kísérlet). Továbbfejlesztés: a címkét a sorrend-modell irányából (`P_after` vs. `P_before`) képezni.

**d) Statisztikák.** A 38 incidensből 21-ben 10-nél kevesebb a rejtett technika, ezért a P@10
felülről korlátos; a `flow` mód R@10 plafonja (max R@10) 0,886. R@10: popularitás 0,105, hibrid
0,130, hibrid + sorrend (γ = 0,5) 0,170. Az ATT&CK 706 technikájából 477 (68%) nem szerepel az Attack
Flow-ban; ezek közül 186-nak a családja sem – ezeknél a sorrend-modell becslése a taktikaszintből jön.

## 13. kísérlet – A TIE módszere a mintatáron (2026-11-30)

A TIE implicit visszajelzéses mátrixfaktorizációja (WMF, Hu–Koren–Volinsky 2008), a mintatáron
tanítva (profilok × technikák, dúsított súlyokkal), az új incidens „fold-in” vektorával
([wmf_baseline.py](../backend/evaluation/wmf_baseline.py)). A TIE saját, 6236 jelentésen tanított
modellje nem mérhető szivárgás nélkül, mert a jelentések a tesztelt incidenseket is leírják.
`flow` mód, a hiperparamétereket (faktorok száma k ∈ {2, 4, 8, 16}, α ∈ {3, 10, 40}, λ = 1) beágyazott
leave-one-out választja (`wmf_flow.csv`, `wmf_flow.log`); a legjobb a rács belsejében van (k = 4).

| Módszer | P@10 | ΔP@10 [95% CI] | MRR | ΔMRR [95% CI] |
|---|---|---|---|---|
| WMF (TIE módszere), beágyazott választás | 0,108 | −0,000 [−0,029; +0,029] | 0,232 | −0,177 [−0,313; −0,045] |
| WMF, legjobb (k = 4, α = 3 / 10) | 0,116 | +0,008 [−0,016; +0,032] | 0,302 | −0,107 [−0,239; +0,019] |
| Hibrid | 0,129 | +0,021 [−0,003; +0,047] | 0,374 | −0,035 [−0,100; +0,025] |
| Hibrid + sorrend (γ = 0,5) | 0,161 | +0,053 [+0,029; +0,076] | 0,472 | +0,063 [+0,038; +0,092] |

Páros különbség a WMF-hez (beágyazott): hibrid P@10 +0,021 [−0,011; +0,055], MRR +0,142
[+0,035; +0,257]; hibrid + sorrend P@10 +0,053 [+0,021; +0,084], MRR +0,240 [+0,116; +0,365].

**Megfigyelések:** 230 profilon a TIE módszere a popularitás szintjén marad, MRR-ben alatta; a
hibrid MRR-ben, a hibrid + sorrend mindkét mértékben kimutathatóan jobb. Óvatosan: a TIE sokkal
nagyobb adaton (6236 jelentés) készült, a WMF-nek több adat kell; ez a mérés a *módszert* veti össze
ugyanazon a kis adaton, nem a TIE kész modelljét.

---

# Technika-felismerés

## Kiértékelési protokoll

- **Adat:** az Attack Flow lépéseinek analyst által írt leírásai a hozzájuk rendelt technikával
  (745 egyedi leírás–technika pár, legalább 30 karakter). A leírásokból a technika-azonosítókat
  (pl. „T1059”) kitöröljük, mert valós logban nem szerepelnének.
- **Szakaszok:** `retrieval` – a keresés minősége LLM nélkül, minden eseten; `candidates` – a
  keresés az LLM viselkedés-felbontásával; `full` – a teljes folyamat a kiválasztó lépéssel.
  Az LLM-es szakaszok CPU-n lassúak, ezért egy rögzített, 30 elemű véletlen mintán futnak
  (seed = 0, mindig ugyanaz a minta → páros összevetés).
- **Metrikák:** recall@15 – a helyes technika bekerül-e a 15 jelölt közé (ez a kiválasztás
  felső korlátja); pontos / család-találat a kiválasztottak között; „látható” – a kiválasztottak
  vagy a javaslatok között szerepel-e (az analyst egy kattintással felveheti); pontosság – a
  kiválasztottak közül hány helyes. Mivel leírásonként csak egy címke van, a pontosság alsó becslés.
- **Környezet:** `qwen2.5:7b` és `nomic-embed-text` Ollamán, 100% CPU (~5,7 token/s).

## F1. kísérlet – Kiinduló állapot

Folyamat: az LLM egy-két angol mondatban összefoglalja a szöveget → keresés az összefoglalóval
és az eredetivel → az LLM választ a 15 jelöltből.

| Metrika | Érték |
|---|---|
| hit@1 / hit@5 / recall@15 (keresés, 745 eset) | 0,166 / 0,373 / **0,518** |
| család recall@15 (keresés, 745 eset) | 0,623 |
| Pontos találat (teljes folyamat, 30 eset) | **0,100** |
| Család-találat / látható | 0,200 / 0,300 |
| Pontosság (alsó becslés) | 0,083 |
| Medián idő | 66 s |

**Megfigyelés:** az esetek ~48%-ában a helyes technika be sem kerül a jelöltek közé, így a
kiválasztás nem találhatja el. Több viselkedést leíró szövegnél az egyetlen embedding egyik
technikához sem hasonlít igazán.

## F2. kísérlet – Viselkedésenkénti keresés

Folyamat: az LLM külön kifejezésként listázza a szöveg viselkedéseit (legfeljebb 5, JSON-séma)
→ viselkedésenként külön keresés, plusz az eredeti szövegre → a jelöltlista felváltva veszi a
keresések legjobb találatait → az LLM választ.

Ugyanazon a 30 eseten:

| Metrika | F1 | F2 |
|---|---|---|
| recall@15 (jelöltek) | 0,367 | **0,467** |
| Család recall@15 | 0,433 | 0,533 |
| Pontos találat | 0,100 | **0,333** |
| Család-találat | 0,200 | 0,400 |
| Látható | 0,300 | 0,433 |
| Pontosság (alsó becslés) | 0,083 | 0,253 |
| Medián idő | 66 s | 65 s |

**Páros összevetés:** 7 eset javult, egy sem romlott; egzakt McNemar-teszt **p = 0,016**.

**Megfigyelések:**

- A felbontás a kiválasztás pontosságát is javítja (0,08 → 0,25): a modell külön viselkedésekre
  kap jelölteket, nem felszínes szóegyezésekre.
- A medián idő nem nő: a felbontó lépés nem lassabb a korábbi összefoglalónál.
- A mérés közben a gép alvó állapotba került; két kérés 66 percig, illetve 9 óráig tartott és
  időtúllépéssel a keresési visszaesésre váltott. Ezért a medián időt jelentjük.
- A szűk keresztmetszet továbbra is a keresés (recall@15 = 0,467 a mintán).

**Döntés:** a viselkedésenkénti keresés az alapértelmezett folyamat.

## F3. kísérlet – Egyszerű szavas felbontás és eljárás-példák

**Motiváció:** a felhasználó magyar SPN-példáján az F2 folyamat a viselkedést „SPN information
exfiltration”-ként nevezte meg, és kiszivárogtatást választott. A fordítás hibátlan volt; a hiba
az, hogy a 7B-s modell rossz ATT&CK-kifejezést „talál ki”. Ezért két változtatás:

- **Egyszerű szavas felbontás:** az LLM előbb lefordítja a szöveget, aztán egyszerű mondatokban
  írja le a lépéseket (eszköz, protokoll, célpont), technika-megnevezés *nélkül*; a fordítás is
  külön keresés.
- **Eljárás-példák:** technikánként legfeljebb 5 ATT&CK „procedure example” (konkrét leírás arról,
  hogyan használta egy csoport/kampány/szoftver a technikát) az indexben; a technika a legjobban
  illeszkedő dokumentuma szerint pontozódik. **Szivárgás:** a tesztelt incidens csoportjától vagy
  kampányától származó példák a teszt idejére kimaradnak (szivárgási tábla).

Keresés (LLM nélkül, 745 eset): recall@15 **0,518 → 0,561** az eljárás-példákkal
(hit@5 0,373 → 0,384).

Teljes folyamat, ugyanaz a 30 eset:

| Változat | Pontos | Család | Látható | Pontosság | vs. F2 |
|---|---|---|---|---|---|
| F2: ATT&CK-kifejezéses felbontás | 10/30 | 0,40 | 0,43 | 0,25 | – |
| F3a: egyszerű szavas | 4/30 | 0,20 | 0,33 | 0,13 | rosszabb, p = 0,031 |
| F3b: egyszerű szavas + eljárás-példák | 11/30 | 0,40 | 0,43 | 0,32 | +4 / −3, p = 1,0 |

**Megfigyelések:**

- Az egyszerű szavas felbontás önmagában **szignifikánsan ront**: az angol, szakmai mérőhalmazon
  a modell ATT&CK-kifejezései többnyire helyesek, és segítik a keresést.
- Az eljárás-példák ezt ellensúlyozzák, és a pontosságot is javítják.
- **A mérőhalmaz korlátja:** angol, analyst által írt szövegekből áll, a fő felhasználási eset
  viszont a magyar, akár pontatlan leírás – ezen a két felbontás másként viselkedhet.
- A medián idő ~80 s: a mérés közben a felületről is futott felismerés.

**Döntés:** nyitott – a két felbontás kombinációja és egy magyar mérőkészlet szükséges (F4).

## F4. kísérlet – Magyar mérőkészlet és embedding modellek

**Magyar mérőkészlet** ([extraction_hu.json](../backend/evaluation/data/extraction_hu.json)): az
angol minta 30 esete és további 30 eset magyarra fordítva (hű fordítás, analyst-stílusban; az
eszköz-, fájl- és gépnevek változatlanok), 32 esetnek „pontatlan”, sietős jegyzet-változata is van.
A címkék az eredetiek. A fordításokat LLM (Claude) készítette, anyanyelvi lektorálásuk még hátra van.

**Keresés, LLM nélkül** (a szöveg közvetlenül, fordítás nélkül megy a keresésbe), eljárás-példákkal:

| Embedding (méret) | Angol (745): R@15 / hit@5 / hit@1 | Magyar (60): R@15 / hit@5 / hit@1 | Pontatlan (32): R@15 / hit@5 / hit@1 |
|---|---|---|---|
| `nomic-embed-text` (274 MB) | 0,561 / 0,384 / 0,161 | 0,250 / 0,183 / 0,150 | 0,312 / 0,156 / 0,031 |
| `bge-m3` (1,2 GB) | 0,572 / 0,361 / 0,156 | 0,517 / 0,333 / 0,067 | 0,500 / 0,250 / 0,156 |
| `qwen3-embedding:0.6b` (639 MB) | **0,666 / 0,460 / 0,207** | **0,517 / 0,467 / 0,233** | **0,625 / 0,344 / 0,250** |

**Megfigyelések:**

- A `nomic-embed-text` magyar szövegen a helyes technikát kevesebb mint feleannyi esetben hozza a
  jelöltek közé, mint angolon; eddig ezt az LLM-es fordító lépés takarta el.
- Mindkét többnyelvű modell kb. megduplázza a magyar recallt; a `qwen3-embedding` ráadásul a
  helyes technikát jóval előrébb rangsorolja (hit@5 0,47 vs. 0,33), és angolul is a legjobb
  (+10 százalékpont recall@15, 745 eset).
- A `qwen3-embedding` fele akkora, mint a `bge-m3`, és az index-építés ideje hasonló (~45 perc
  ~3200 dokumentumra, CPU-n).
- A `bge-m3` magyar mérése közben a gép alvó állapotba került; ez csak az időt érinti.

**Döntés:** a teljes folyamat további mérése `qwen3-embedding:0.6b`-vel (F5); mellette azt is
vizsgáljuk, elhagyható-e a fordító/felbontó LLM-lépés, mert a többnyelvű keresésnek már nincs
szüksége fordításra.

## F5. kísérlet – Teljes folyamat a többnyelvű embeddinggel; kell-e a felbontás?

Ugyanaz a 30 eset angolul és magyarul (hű fordítás), eljárás-példákkal, `qwen2.5:7b`. „Felbontás
nélkül”: az első LLM-lépés (fordítás + lépésekre bontás) kimarad, a keresés az eredeti szöveggel
fut, csak a kiválasztó LLM-hívás marad.

| Embedding | Felbontás | Nyelv | Pontos | Család | Látható | Pontosság | Idő (30 eset) |
|---|---|---|---|---|---|---|---|
| `nomic` (F3b) | igen | angol | 11/30 | 0,40 | 0,43 | 0,32 | – |
| `qwen3-embedding` | igen | angol | 8/30 | 0,33 | 0,53 | 0,21 | 44 perc |
| `qwen3-embedding` | nem | angol | 12/30 | 0,50 | 0,60 | 0,30 | 32 perc |
| `nomic` | igen | magyar | 9/30 | 0,43 | 0,40 | 0,20 | 49 perc |
| `qwen3-embedding` | igen | magyar | 9/30 | 0,40 | 0,47 | 0,24 | 58 perc* |
| `qwen3-embedding` | nem | magyar | 6/30 | 0,27 | 0,43 | 0,14 | 31 perc |

\* párhuzamosan más mérés is futott.

Páros összevetések (egzakt McNemar, pontos találat):

| Összevetés | Találatok | p |
|---|---|---|
| angol: felbontással vs. nélküle (`qwen3-embedding`) | 8 vs. 12 | 0,29 |
| magyar: felbontással vs. nélküle | 9 vs. 6 | 0,45 |
| angol, felbontással: `nomic` vs. `qwen3-embedding` | 11 vs. 8 | 0,51 |
| magyar, felbontással: `nomic` vs. `qwen3-embedding` | 9 vs. 9 | 1,00 |
| felbontás nélkül: angol vs. magyar | 12 vs. 6 | 0,07 |
| felbontással: angol vs. magyar | 8 vs. 9 | 1,00 |

**Megfigyelések:**

- **Egyik különbség sem szignifikáns** 30 eseten. A keresésben mért erős javulás (F4) a teljes
  folyamatban nem jelenik meg kimutathatóan a pontos találatokban: a szűk keresztmetszet a
  kiválasztó 7B-s modell, amely a jó jelöltek közül sem mindig a helyeset választja.
- **Felbontás nélkül a magyar bemenet közel fele olyan jó, mint az angol** (6 vs. 12, p = 0,07);
  **felbontással a teljesítmény nyelvfüggetlen** (9 vs. 8). A fő felhasználási esetnél (magyar,
  pontatlan leírás) ez a lépés a robusztusság záloga – az ára kb. kétszeres idő.
- A felbontással együtt az embedding-csere a pontos találatokban nem hoz kimutatható különbséget
  (a fordítás a gyengébb embeddinget is ellensúlyozza); az analystnek látható helyes javaslatok
  aránya magyarul 0,40 → 0,47.

**Döntés:** alapértelmezés `qwen3-embedding:0.6b` (erősebb keresés, a teljes folyamatban sem
rosszabb, és a fordítás nélküli működést is lehetővé teszi) **felbontással**. A következő lépés a
kiválasztó modell cseréje; a végső összevetésekhez a magyar készlet mind a 60 esete kell, mert
30 eseten a különbségek a véletlen hatásával összemérhetők.

## F6. kísérlet – Nyelvi modellek összevetése

Jelöltek (mind lokálisan, CPU-n, Q4 kvantálással): `qwen2.5:7b` (eddigi), `qwen3:8b` (újabb
generáció, 119 nyelv; a „gondolkodó” mód kikapcsolva), **Foundation-Sec-8B-Instruct** (Cisco,
Llama 3.1 alapú, biztonsági szövegeken továbbtanítva; a modellkártya szerint csak angol). A
folyamat: felbontással, `qwen3-embedding:0.6b`, eljárás-példák. Magyar: mind a 60 eset; angol:
a 30 elemű minta. Mérés közben egyszerre csak egy nyelvi modell volt a memóriában (lásd
megfontolások: az első futás a memóriában felhalmozódott modellek miatt eredménytelen volt).

| Modell | Magyar (60): pontos / első választás / család / látható | Átl. kiválasztott | Pontosság | Idő / eset |
|---|---|---|---|---|
| `qwen2.5:7b` | 22 / 17 / 0,48 / 0,57 | 1,4 | 0,31 | ~92 s |
| `qwen3:8b` | **33** / 21 / **0,65** / **0,70** | 2,5 | 0,27 | ~123 s |
| Foundation-Sec-8B | **35** / 22 / 0,62 / 0,68 | 4,1–4,5 | 0,19 | ~163 s |

| Modell | Angol (30): pontos / első választás / látható | Átl. kiválasztott |
|---|---|---|
| `qwen2.5:7b` (F5) | 8 / – / 0,53 | 1,5 |
| `qwen3:8b` | **17** / 9 / **0,67** | 2,6 |
| Foundation-Sec-8B | 13 / 7 / 0,47 | 4,4 |

Páros összevetések (egzakt McNemar):

| Összevetés | Bármelyik kiválasztott helyes | Az első választás helyes |
|---|---|---|
| magyar: `qwen2.5` vs. `qwen3` | 22 vs. 33, **p = 0,007** | 17 vs. 21, p = 0,42 |
| magyar: `qwen2.5` vs. Foundation-Sec | 22 vs. 35, **p = 0,004** | 17 vs. 22, p = 0,33 |
| magyar: `qwen3` vs. Foundation-Sec | 33 vs. 35, p = 0,79 | 21 vs. 22, p = 1,0 |
| angol: `qwen3` vs. Foundation-Sec | 17 vs. 13, p = 0,22 | 9 vs. 7, p = 0,69 |

**Megfigyelések:**

- Mindkét új modell **szignifikánsan** többször választja ki a helyes technikát, mint a
  `qwen2.5:7b` (magyarul 37% → 55–58%).
- A javulás egy része abból fakad, hogy több technikát választanak: a `qwen2.5` „alul-megerősít”
  (ugyanezt figyelte meg egy 2026-os preprint is), a Foundation-Sec viszont túl sokat választ
  (pontosság 0,19). Az első, legbiztosabb választás találati aránya nem különbözik szignifikánsan.
- A `qwen3` és a Foundation-Sec között nincs kimutatható különbség; angolul a `qwen3` jobbnak
  tűnik. A biztonsági szakosítás e feladatban nem adott mérhető előnyt.
- A Foundation-Sec a magyar bemenetet is kezelte (a felbontó lépés fordít), annak ellenére, hogy
  a modellkártya csak angolt említ.

**Döntés:** a felismerés alapján a `qwen3` család; a méretről az F7 döntött.

## F7. kísérlet – Gyorsabb változatok

A felismerés CPU-n esetenként ~1,5–2 perc volt. Két gyorsítási lehetőség: kisebb modell
(`qwen3:4b-instruct-2507`, 2,5 GB, nem „gondolkodó” változat) és a felbontó LLM-lépés elhagyása
(egy hívás kettő helyett; a többnyelvű embeddingnek nem kell fordítás). Magyar készlet, mind a 60
eset; viszonyítás: `qwen3:8b` felbontással (33/60, ~123 s/eset).

| Változat | Pontos | Első választás | Látható | Átl. kiválasztott | Idő / eset | vs. `qwen3:8b` + felbontás |
|---|---|---|---|---|---|---|
| `qwen3:4b`, felbontással | 27/60 | 24/60 | 0,65 | 2,0 | **~71 s** | p = 0,18 (pontos), p = 0,55 (első) |
| `qwen3:4b`, felbontás nélkül | 23/60 | 16/60 | 0,50 | 1,7 | ~47 s | **p = 0,031** (pontos) |
| `qwen3:8b`, felbontás nélkül | 23/60 | 19/60 | 0,52 | 2,5 | ~96 s | **p = 0,006** (pontos) |

**Megfigyelések:**

- A `qwen3:4b` felbontással **1,7-szer gyorsabb**, a találati aránya nem mutathatóan rosszabb,
  az első választása pedig még jobb is (24 vs. 21).
- A felbontás elhagyása nagyobb mintán már **szignifikánsan ront** magyar bemeneten (az F5-ben
  30 eseten csak tendencia volt) – a felbontó lépés szükséges.

**Döntés:** a felismerés modellje `qwen3:4b-instruct-2507` felbontással.

## F9. kísérlet – Ellenőrzés egy többnyelvű alternatívával (`gemma3:4b`)

A `gemma3:4b` (3,3 GB, 140+ nyelv) hasonló méretű, de erősebb többnyelvű szövegértésű jelölt.
Magyar készlet, 60 eset, felbontással, ugyanúgy, mint az F6–F7-ben.

| Modell | Pontos | Első választás | Látható | Átl. kiválasztott | Pontosság | Idő / eset |
|---|---|---|---|---|---|---|
| `qwen3:4b-instruct-2507` | 27/60 | 24/60 | 0,65 | 2,0 | 0,27 | ~71 s |
| `gemma3:4b` | 31/60 | 21/60 | 0,65 | 2,8 | 0,21 | ~90 s |

Páros összevetés: pontos 27 vs. 31 (p = 0,45), első választás 24 vs. 21 (p = 0,55).

**Döntés:** marad a `qwen3:4b-instruct-2507` – a különbség nem szignifikáns, a `gemma3:4b` pedig
lassabb, több téves tételt választ, és az első választása gyengébb.

## F8. kísérlet – Magyar nyelvű magyarázatok vak értékelése

Három rögzített incidensre (Kerberoasting-előkészítés; adathalász csatolmány → makró →
PowerShell; webshell Linux-szerveren) mind a négy modell (`qwen2.5:7b`, `qwen3:8b`,
Foundation-Sec-8B, `qwen3:4b`) megírta a GraphRAG-magyarázatot ugyanabból a kontextusból. A
szövegek incidensenként véletlen sorrendben, A–D jelöléssel, a modell neve nélkül kerültek a
szerzőhöz anyanyelvi értékelésre ([explanations_blind.md](../backend/evaluation/results/explanations_blind.md),
kulcs: [explanations_key.json](../backend/evaluation/results/explanations_key.json)).

**Eredmény:** a szerző **mind a 12 szöveget elfogadhatatlannak** ítélte a magyar nyelvi minőség
miatt (nyelvtanilag hibás, „fordításízű” mondatok); rangsor felállítására nem volt értelmes
különbség. A generálás modellenként átlagosan 5–6,5 percig tartott CPU-n (a modell betöltésével).
Az alátámasztottság-ellenőrzés működött: a modellek nem hivatkoztak a kontextuson kívüli
technikára vagy mitigációra.

**Döntés:** a szabad szöveges magyarázat (F7 követelmény) **kikerül** a rendszerből. Az indoklást
a felület strukturáltan mutatja (valószínűség, lift, alátámasztó támadók, a mitigációk által
blokkolt technikák, gráf) – a döntés okai így közvetlenül ellenőrizhetők (*interpretable by
design*). A nyelvi modell ezután csak ott dolgozik, ahol a kimenete strukturált (technika-
felismerés: azonosítók és megbízhatóság), így a gyenge magyar szövegalkotás nem jelenik meg a
felhasználó előtt; a felismerés szöveges indoklását a felület ezért nem mutatja. A GraphRAG-ból a
visszakeresés (a releváns részgráf kiválasztása) marad meg. A magyarázó modul kódja a
`8d13a47` commitban hivatkozható.

## F10. kísérlet – Lokális és felhős nyelvi modellek összevetése

Mennyit veszít a rendszer azzal, hogy a felismerés lokálisan, egy kis modellen fut? A kérdés a
B3 követelményből fakad. A folyamat ugyanaz, mint az F7-ben: felbontással, `qwen3-embedding:0.6b`
(a keresés lokális marad), eljárás-példák, magyar készlet, mind a 60 eset. Csak a nyelvi modell
cserélődik; a felhős modellek az OpenRouteren keresztül futnak, JSON-sémás kimenettel (csak
olyan szolgáltatóhoz kerül a kérés, amely a sémát támogatja).

**Lokális viszonyítás, nagyobb kontextusablakkal.** A lokális modell kontextusablaka ebben a
körben 4096-ról 8192 tokenre nőtt (hosszabb riasztások, logok miatt). Az F7 legjobb változatát
ezért újra lefuttattuk: pontos 26 vs. 27 (F7), első választás 23 vs. 24, mindkettő p = 1,0; a
medián idő 68 s. A két futás egyetlen esetben tér el; a mérés esetei rövidek, mind belefértek a
régi ablakba is, az eltérés a megváltozott memóriafoglalás miatti apró numerikus különbség. A
nagyobb ablak tehát nem ront és nem lassít; az alábbi összevetés viszonyítási pontja ez a futás.

| Modell | Pontos | Első választás | Család | Látható | Átl. kiválasztott | Pontosság | Medián idő / eset | Tokenek (be / ki) | Költség (60 eset) |
|---|---|---|---|---|---|---|---|---|---|
| `qwen3:4b-instruct-2507` (lokális, 8192) | 26/60 | 23/60 | 0,52 | 0,63 | 2,0 | 0,25 | 68 s | – | – |
| Qwen3 30B-A3B Instruct 2507 | 34/60 | 31/60 | 0,63 | 0,67 | 2,8 | 0,26 | 9 s | 49k / 12k | 0,009 USD |
| Qwen3 235B-A22B 2507 | 30/60 | 23/60 | 0,60 | 0,55 | 2,1 | 0,29 | 19 s | 42k / 53k | 0,033 USD |
| Claude Haiku 5.5 | **36/60** | 30/60 | 0,65 | 0,67 | 1,6 | 0,37 | 15 s | 110k / 11k | 0,017 USD |
| Claude Sonnet 5.5 | 34/60 | **32/60** | 0,65 | 0,65 | 1,5 | 0,40 | 14 s | 108k / 10k | 0,32 USD |
| Gemini 3.8 Flash | 33/60 | 30/60 | 0,62 | **0,68** | 1,2 | **0,44** | 12 s | 46k / 9k | 0,076 USD |

A költség az OpenRouter 2026. október 28-i listaáraiból és a ténylegesen kiszámlázott tokenekből
számolt érték.

Páros összevetések a lokális modellel szemben (egzakt McNemar):

| Modell | Bármelyik kiválasztott helyes | Az első választás helyes |
|---|---|---|
| Qwen3 30B-A3B | 26 vs. 34, p = 0,039 | 23 vs. 31, p = 0,039 |
| Qwen3 235B-A22B | 26 vs. 30, p = 0,39 | 23 vs. 23, p = 1,0 |
| Claude Haiku 5.5 | 26 vs. 36, p = 0,021 | 23 vs. 30, p = 0,14 |
| Claude Sonnet 5.5 | 26 vs. 34, p = 0,077 | 23 vs. 32, p = 0,049 |
| Gemini 3.8 Flash | 26 vs. 33, p = 0,12 | 23 vs. 30, p = 0,12 |

**Megfigyelések:**

- A felhős modellek **7–10 esettel** (12–17 százalékponttal) többször választják ki a helyes
  technikát, mint a lokális 4B-s modell; kivétel a Qwen3 235B (+4, lásd lent). Három modellnél van
  0,05 alatti p-érték, de öt modellt
  hasonlítottunk össze: többszörös összehasonlításra korrigálva (Bonferroni, α = 0,01) egyik sem
  szignifikáns. A tendencia egyirányú és következetes, 60 eseten a hatás mégsem bizonyított.
- A felhős modellek között nincs számottevő különbség: a legdrágább (Sonnet) és a legolcsóbb
  (Qwen3 30B-A3B) modell ugyanannyit talál. A felhős előny nagy része tehát már egy
  közepes modellel elérhető; a „látható” arány (a helyes technika a jelöltek között volt) mindenütt
  0,55–0,68, vagyis a felső korlátot a lokális keresés szabja meg, nem a nyelvi modell.
- A Claude- és a Gemini-modellek **kevesebb, de pontosabb** technikát választanak (1,2–1,6 tétel,
  pontosság 0,37–0,44 a lokális 0,25-tel szemben): az elemzőnek kevesebb téves tételt kell
  kigyomlálnia.
- A Qwen3 235B **11 esetben nem adott használható választ**, ezekben a rendszer a keresési
  találatokra esett vissza (`llm_used` = 0,82). A kimeneti tokenek száma (53k, a többi modell
  9–12k-ja helyett) arra utal, hogy ezekben a válasz a 4096 tokenes korlátig ismétlődött, és a
  JSON csonka maradt. Ezt a mérés nem naplózta, ezért valószínű magyarázat, nem ellenőrzött tény.
  A Sonnet egy esetben szintén nem adott választ.
- A felhős futás esetenként **4–8-szor gyorsabb** (9–19 s a 68 s helyett). Az idők azonban a
  hálózattól és attól függenek, hogy az OpenRouter melyik szolgáltatóhoz irányítja a kérést; a
  235B-s futásban kilenc eset 200–370 s-ig tartott a szolgáltatói túlterhelés és az újrapróbálások
  miatt.
- A teljes 60 esetes mérés modellenként 1 cent és 32 cent közötti költség; egy elemzés költsége
  így legfeljebb fél cent.

**Reprodukálhatóság:** a felhős futások nem teljesen determinisztikusak. A Claude 5.5-modellek a
`temperature` és a `seed` paramétert nem fogadják el; a Gemini 3.8 Flash gondolkodó módja nem
kapcsolható ki (csak „minimal” szintre), és a Qwen-modelleket is több szolgáltató szolgálja ki.
Ugyanarra a kérésre így egy ismételt futás kissé eltérhet.

**Döntés:** a rendszer alapértelmezésben **lokális marad**. A felhős modell a mért
pontosságtöbbletet (ami 60 eseten nem szignifikáns) azon az áron adná, hogy az incidensleírás –
belső hostnevekkel, felhasználónevekkel – egy külső szolgáltatóhoz kerül, ami egy SOC-ban
adatvédelmi és szerződéses kérdés. A felhős szolgáltató a `.env`-ben (`CHAT_PROVIDER`, `CHAT_MODEL`) kapcsolható
be ott, ahol ez megengedett; ilyenkor a legjobb ár–érték arányú választás egy közepes modell
(Qwen3 30B-A3B vagy Claude Haiku 5.5).

> **Kiegészítés (ADR 0006):** a felhős modell azóta nem a `.env`-ben, hanem a felületen,
> felismerésenként választható; a lista: Gemini 3.8 Flash, Claude Sonnet 5.5, Claude Opus 5.5.

## F11. kísérlet – Angol szöveg fordítás nélkül

**Motiváció:** a felbontó lépés minden szöveget lefordított angolra, az angolt is; angol szövegnél a
modell így csak kimásolja a bemenetet, ami a lépés kimenetének nagyjából a fele. A napló szerint a
lokális modellnél (részben CPU-n) ez a lépés egy rövid szövegnél is 10–15 s. Az új változat egy
egyszerű szabállyal ([language.py](../backend/app/extraction/language.py): magyar ékezetes betűk és
gyakori magyar szavak aránya) felismeri a nyelvet; magyar szövegnél a régi úton fordít, angolnál
csak lépésekre bont, és a keresés fordítás helyett az eredeti szöveggel fut (ADR 0006).

**Mérés:** az angol készlet rögzített 30 esete (seed = 0), teljes folyamat, `qwen3:4b-instruct-2507`,
`qwen3-embedding:0.6b`, eljárás-példák. Előtte a régi kód (`da76697`, külön git worktree-ből, hogy a
módosítás ne keveredjen bele), utána az új; a két futás egymás után, ugyanazon a gépen.

| Változat | Pontos | Első választás | Család | Látható | Átl. kiválasztott | Pontosság | Medián idő / eset | Átlagos idő / eset |
|---|---|---|---|---|---|---|---|---|
| Fordítással (régi) | 11/30 | 8/30 | 0,47 | 0,60 | 2,6 | 0,22 | 38,8 s | 42,6 s |
| Fordítás nélkül (új) | 12/30 | 7/30 | 0,47 | 0,60 | 2,3 | 0,23 | **32,4 s** | **31,9 s** |

Páros összevetés (egzakt McNemar): bármelyik kiválasztott helyes 11 vs. 12 (+2 / −1), p = 1,0; az
első választás helyes 8 vs. 7 (−1), p = 1,0.

**Megfigyelések:**

- A pontosság nem változott mérhetően: a jelöltek közé ugyanannyiszor került be a helyes technika
  (látható: 0,60 mindkét futásban), a kiválasztás egy esettel többször és egy esettel kevesebbszer
  talált. A kihagyott fordítás – angol szövegnél az eredeti majdnem szó szerinti mása – a keresésnek
  nem hiányzik.
- Gyorsabb: a medián idő 17%-kal, az összidő 25%-kal csökkent (1278 s → 956 s), 30 esetből 19-ben
  gyorsabb. Az átlag a mediánnál jobban esik, mert a régi futás egy esetben 131 s-ig írta a választ
  (15 kiválasztott technika); az új futásban ilyen elszabadult válasz nem volt, de ez egyetlen eset,
  nem következtetés.
- A modell valamivel kevesebb technikát választ (2,6 → 2,3), a pontosság (alsó becslés) nem romlik.

**Döntés:** az angol szöveg fordítás nélküli úton fut (ADR 0006); a magyar út változatlan.

> **Helyesbítés (a kódátnézés után):** a magyar út maga nem változott, de nem minden magyar eset
> jut rá. A szabály a magyar készletből 60-ból 1 esetet („Az msedge.exe HTTP-n csatlakozik a …
> címhez.”), a pontatlan változatból 32-ből 3 rövid, ékezetszegény mondatot (pl. „rdp-vel bementek a
> dc-re”) angolnak lát; ezek most fordítás nélkül futnának. A korábbi F5–F10 magyar mérések újrafuttatása
> ezért legfeljebb ebben a 4 esetben térne el. A szabályt nem hangoltuk rájuk (az a mérőkészletre
> szabás lenne); a keresés ezekben is működik, mert a beágyazó modell többnyelvű (F4). A kiértékelő
> szkript azóta esetenként kiírja, melyik úton ment az eset (`translated` oszlop).

## F12. kísérlet – Közvetlen kérdezés: kell-e a keresés? (2026-11-20)

**Kérdés:** a „keresd meg, aztán válassz” folyamat (felbontás → keresés → kiválasztás) azért kell,
mert a nyelvi modell fejből nem tudja az ATT&CK-azonosítókat. Igaz-e ez, és a nagy felhős modelleknél
is? **Mérés:** közvetlen kérdezés ([direct_extraction.py](../backend/evaluation/direct_extraction.py)):
egy hívás, felbontás és keresés nélkül, a modell legfeljebb 5 azonosítót ad fejből. A JSON-séma csak
az azonosító alakját köti meg, ezért a modell nem létező azonosítót is mondhat; ezeket a betöltött
ATT&CK-kiadáshoz mérve eldobjuk és megszámoljuk (visszavont vagy soha nem létezett). Ugyanaz a 60
angol és 60 magyar eset, három modell: `qwen3:4b` (lokális), Claude Sonnet 5.5, Gemini 3.8 Flash
(OpenRouter). Összevetés a folyamattal, ugyanazzal a modellel; páros, egzakt McNemar (`compare_runs`).

| Modell | Angol közvetlen | Angol folyamat | p | Magyar közvetlen | Magyar folyamat | p | Érvénytelen azonosító |
|---|---|---|---|---|---|---|---|
| `qwen3:4b`, lokális | 0/60 | **31/60** | < 0,001 | 0/60 | **26/60** | < 0,001 | 15/104 (14%) |
| Claude Sonnet 5.5 | **45/60** | 37/60 | 0,039 | **43/60** | 34/60* | 0,012 | 6/252 (2,4%) |
| Gemini 3.8 Flash | **41/60** | 33/60 | 0,057 | **39/60** | 33/60* | 0,15 | 3/183 (1,6%) |

\* A felhős magyar folyamat az F10 futásából való (ugyanaz a 60 eset, korábbi időpont). A lokális
magyar folyamat ebben a futásban 26/60 (az F7-es futásban 27/60; a különbség a CPU-s futás nem
determinisztikus voltából ered, a p-értéket nem változtatja meg). Kimenetek: `results/extraction_full_f12_*.csv`,
`results/logs/extraction_full_f12_*.log`.

**Megfigyelések:**

- A kis lokális modell fejből egyetlen esetet sem talál el, és a megnevezett azonosítók 14%-a nem
  létezik vagy visszavont; neki a keresés feltétel.
- A felhős modellek közvetlen kérdezéssel 6–9 esettel többet találnak el, mint a folyamattal. Négy
  összevetésre korrigálva (Bonferroni, küszöb 0,0125) csak a Claude Sonnet magyar különbsége
  szignifikáns. A folyamat felső korlátját a keresés szabja meg (látható arány kb. 0,67), a közvetlen
  kérdezésnek ilyen korlátja nincs.
- **Szivárgás:** a közvetlen kérdezésből nem zárható ki semmi; a felhős modellek láthatták a tanításuk
  során az ATT&CK eljárás-példáit és az Attack Flow leírásait, ami ennek a változatnak kedvez.

**Döntés:** az alkalmazás a felhős módban is a folyamatot használja (ADR 0005): mindig érvényes
azonosítót ad, és az előnye szivárgásmentesen mérhető; a közvetlen kérdezés előnye a szivárgás miatt
nem biztos.

## F13. kísérlet – Szivárgás a keresőindexben; Wilson-intervallumok (2026-11-30)

**a) Szivárgás.** Az indexbe kerülő ATT&CK-eljáráspéldák forrás-URL-jei vs. az Attack Flow-k
forrásjelentései (a flow-objektum `external_references`-e; normalizált URL, séma/`www`/query nélkül)
([retrieval_leakage.py](../backend/evaluation/retrieval_leakage.py), `retrieval_leakage.csv`, `.log`).

- A 41 flow-ból 40-nek van forrás-URL-je; 10 flow-nál van olyan eljáráspélda, amely ugyanazt a
  jelentést idézi. Ezek túlnyomó többsége a tesztelt incidens saját szereplőjéé (G0050, G1016,
  C0029, G0034, G0115, C0058), amelyet a kiértékelés eddig is kizárt (`flow_leakage`).
- Ami ezen felül átfed: 3 szoftveres példa (S1070 – Black Basta, S0481 – Ragnar Locker,
  S0140 – Shamoon).
- Az átfedő példák kizárásával a keresés eredménye **változatlan**: angol (745) R@15 0,666,
  hit@5 0,460, hit@1 0,207; magyar (60) R@15 0,517; pontatlan (32) R@15 0,625 – mindkét változatban
  ugyanennyi. Érintett eset (a helyes technikának van átfedő példája): angol 21, magyar 1, pontatlan 1.

**Megfigyelés:** a szereplő szerinti kizárás a jelentés-szintű átfedést is lefedi; a recall@15-öt
ez nem torzítja felfelé. **Korlát:** csak azonos URL-t ismer fel; ugyanaz a jelentés más címen
(pl. PDF vs. blogbejegyzés) nem látszik, és csak a flow-szintű hivatkozásokat nézi.

**b) Wilson-féle 95%-os intervallumok (F6, F10, 60 eset, pontos találat):** qwen3:4b 27/60 = 0,45
[0,33; 0,58]; qwen3:8b 0,55 [0,42; 0,67]; Foundation-Sec-8B 0,58 [0,46; 0,70]; gemma3:4b 0,52
[0,39; 0,64]; qwen2.5:7b 0,37 [0,26; 0,49]; Qwen3 30B 0,57 [0,44; 0,68]; Qwen3 235B 0,50
[0,38; 0,62]; Claude Haiku 0,60 [0,47; 0,71]; Claude Sonnet 0,57 [0,44; 0,68]; Gemini Flash 0,55
[0,42; 0,67]. Az intervallumok kb. ±0,12 szélesek, a különbségek nem mutathatók ki, de ez nem
egyenértékűség (kis próbaerő). **Döntés:** a qwen3:4b választását a futási idő (kb. 71 s, a 8B-s
modellek 120–160 s) és a lokálisak közt legjobb első választás (24/60) indokolja, nem a
„nem rosszabb”.
