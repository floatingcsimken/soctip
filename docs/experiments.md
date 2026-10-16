# Kísérleti napló

A rangsoroló algoritmus kiértékelésének menete, eredményei és az ezek alapján hozott
döntések, időrendben. A nyers eredmények: [backend/evaluation/results/](../backend/evaluation/results/).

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
