# SOC TIP

Döntéstámogató eszköz SOC-elemzőknek, MITRE ATT&CK alapon. Egy incidens leírásából (bemásolt
log, riasztás vagy saját, akár magyar nyelvű megfogalmazás) felismeri a technikákat, majd
megbecsüli, **mi jöhet ezután**, **mi történhetett már észrevétlenül**, és **hol a leghatékonyabb
védekezni**. Alapból minden lokálisan fut: Neo4j, Python backend, helyi nyelvi modell (Ollama);
felhős nyelvi modell csak felismerésenként, kifejezett választással (lásd lent).

A projekt egy diplomamunka része; a dolgozat forrása a [dokumentum/](dokumentum/) mappában van.

- Követelmények: [docs/requirements.md](docs/requirements.md)
- Architektúra-döntések: [docs/adr/](docs/adr/)
- Kísérleti napló (minden mérés és az abból hozott döntés): [docs/experiments.md](docs/experiments.md)
- A mérések reprodukálása (commit, parancs, kimenet): [docs/meresek.md](docs/meresek.md)
- Tervezési megfontolások és buktatók: [docs/megfontolasok.md](docs/megfontolasok.md)

## Felépítés

```
             szöveg ──► technikafelismerés (LLM + többnyelvű keresés)  ─┐
                                                                        ▼
 MITRE ATT&CK ─┐                                                  megfigyelt technikák
 Attack Flow ──┴► Neo4j ──► mintatár + sorrend-modell ──► rangsor (saját, determinisztikus algoritmus)
                                                                        │
                                                   REST API + webes felület (gráf)
```

A **rangsort saját algoritmus** adja (hibrid kNN + együttes előfordulás + valós incidensekből
tanult sorrend-modell), indoklással (pontszám, lift, alátámasztó támadók, lefedett technikák). Az
LLM csak a szövegből való technikafelismerésre kell, strukturált kimenettel
([ADR 0002](docs/adr/0002-rangsor-sajat-algoritmus-graphrag.md)).

## Gyors indítás

Szükséges: Docker, Python 3.11+, Node.js 20+ és [Ollama](https://ollama.com); a Docker és az
Ollama fusson. A `frontend/` mappából:

```powershell
npm run setup      # egyszer: minden telepítés és az adatok betöltése
npm run start      # Neo4j + backend + felület: http://127.0.0.1:5173
```

A keresési index (a technikaleírások és eljáráspéldák embeddingjei) előre kiszámolva a repóban van
(`backend/data/bundled/`), így az első indítás is csak néhány másodperc. Ha mégis újra kell
számolni (más embedding-modell vagy megváltozott szöveg), az CPU-n dokumentumonként kb. 1,25 s,
a teljes index kb. 1 óra; ez alatt a felület egy folyamatjelzőt mutat a hátralévő idővel, és
magától megnyílik, amint a backend kész.

## Telepítés

### Egy paranccsal

```powershell
# frontend/ mappából
npm run setup                 # .env, Neo4j, backend venv + csomagok, adatimport, modellek, npm install
npm run setup -- --reimport   # az adatokat akkor is újra betölti, ha már bent vannak
```

A szkript ([frontend/scripts/setup.mjs](frontend/scripts/setup.mjs)) Windowson, Linuxon és macOS-en
is fut, és újrafuttatható: a kész lépéseket kihagyja. Sorban:

1. ellenőrzi a Pythont (3.11+), a Dockert (fut-e) és az Ollamát;
2. ha nincs `.env`, létrehozza a `.env.example`-ből;
3. elindítja a Neo4j-t (`docker compose up -d`), és megvárja, hogy fogadjon kapcsolatot;
4. létrehozza a `backend/.venv`-et, és telepíti a backendet (`pip install -e ".[dev]"`);
5. betölti az ATT&CK v20.0-t és az Attack Flow-korpuszt, ha a Neo4j még üres;
6. letölti a két helyi modellt, ha még nincsenek meg;
7. `npm install` a felülethez.

### Kézzel (Windows, PowerShell)

```powershell
# 1. Neo4j (a repó gyökeréből)
copy .env.example .env
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

# 3. Adatok (egyszer): ATT&CK, majd az Attack Flow-incidensek
.\.venv\Scripts\python -m app.ingest.attack_import
.\.venv\Scripts\python -m app.ingest.attack_flow_import

# 4. Helyi modellek
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull qwen3-embedding:0.6b

# 5. Felület
cd ..\frontend
npm install
```

Linuxon és macOS-en a venv Pythonja `.venv/bin/python`.

## Futtatás

Az Ollamának futnia kell. Minden egyben, egy terminálban (`frontend/` mappából):

```powershell
npm run start      # Neo4j + backend + felület: http://127.0.0.1:5173
```

A Ctrl+C a backendet és a felületet leállítja, a Neo4j fut tovább (`docker compose stop`).
Külön-külön (`frontend/` mappából):

```powershell
npm run neo4j      # docker compose up -d
npm run backend    # uvicorn a backend/.venv Pythonjával, 127.0.0.1:8000
npm run dev        # csak a felület
```

Az `npm run backend` a Windows-os venv-útvonalat használja; Linuxon és macOS-en a backendet a
`backend/` mappából kell indítani:
`.venv/bin/python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000`.

### Használat

1. Írd be vagy másold be a leírást (legfeljebb 500 karakter a felületen), és/vagy válaszd ki a
   riasztás ATT&CK-tagjeit; a tagek modell nélkül, teljes bizonyossággal kerülnek be.
2. A felismerés CPU-n esetenként medián kb. 67 s; a felület lépésenként mutatja, hol tart, és
   leállítható.
3. A felismert technikák szerkeszthető listába kerülnek, a közeli, a modell által nem választott
   technikák javaslatként egy kattintással felvehetők.
4. Az eredmény: felül a gráfnézet (taktika-oszlopok: megfigyelt, valószínű következő és valószínűleg
   megtörtént, de nem látott lépések), alatta lapozva a következő lépések és a kritikus védekezési
   pontok, indoklással. A lista minden módosítása után az elemzés (~60 ms) újrafut.

### Felhős nyelvi modell (opcionális)

A felület tetején felismerésenként választható a lokális modell vagy egy felhős modell (alapból
OpenRouteren: Gemini 3.8 Flash, Claude Sonnet 5.5, Claude Opus 5.5; a lista a `CLOUD_MODELS`
beállítással cserélhető). Egy felhős modell akkor választható, ha a `.env`-ben megvan a kulcs:
`OPENROUTER_API_KEY` (illetve `ANTHROPIC_API_KEY`). Ilyenkor az incidensleírás a szolgáltatóhoz
kerül, ezt a felület jelzi; a keresés lokális marad ([ADR 0006](docs/adr/0006-modellvalasztas-es-nyelvi-ut.md)).

## Mérések futtatása

A mérések a `backend/` mappából futnak, a venv Pythonjával; a kimenetek (CSV, napló) a
[backend/evaluation/results/](backend/evaluation/results/) alá kerülnek. A Neo4j-nek futnia kell (a
mintatár és az incidensek innen töltődnek be); a technikafelismerés méréseihez az Ollama is kell.

```powershell
cd backend
# Windows: .\.venv\Scripts\python   Linux/macOS: .venv/bin/python
```

**Rangsor** (gyors, percek; teljesen determinisztikus):

| Parancs | Mit mér | Kísérlet |
|---|---|---|
| `python -m evaluation.evaluate --mode random` (`early`, `flow`) | a modellek P@k, R@k, MRR értékei; `flow` módban 95%-os páros bootstrap-intervallum a popularitáshoz | 1–8., 11. |
| `python -m evaluation.evaluate --mode flow --fractions 1.0 --seeds 1 --methods popularity hybrid hybrid_sequence_0.5 --tag sequence` | a sorrend-modell (γ = 0,5) valós incidenseken | 8. |
| `python -m evaluation.sweep --mode random` (`early`) | a kNN paramétersöprése (k, β, szülő-súly) | 2. |
| `python -m evaluation.mitigation_eval` | a javasolt mitigációk lefedettsége (coverage@k) | 10. |
| `python -m evaluation.sequence_checks markov` (`calibration`, `phase`, `stats`) | Markov-lánc, kalibráció, következő/kimaradt szétválasztás, statisztikák | 12. |
| `python -m evaluation.wmf_baseline` | a TIE módszere (WMF) a mintatáron | 13. |
| `python -m evaluation.figures` | a dolgozat ábrái a CSV-kből | – |

Hasznos kapcsolók az `evaluate`-hez: `--fractions` (a mintatár mérete), `--seeds` és
`--first-seed` (a véletlen felosztások), `--methods` (mely modellek), `--keep-leaks` (szivárgásszűrés
nélkül), `--tag` (a kimeneti fájl utótagja).

**Technikafelismerés** (lassú: a teljes folyamat CPU-n esetenként kb. 1–2 perc):

| Parancs | Mit mér | Kísérlet |
|---|---|---|
| `python -m evaluation.extraction_eval --stage retrieval --cases en` (`hu`, `hu-vague`) | csak a keresés: recall@15, nyelvi modell nélkül, minden eseten | F1, F3, F4 |
| `python -m evaluation.extraction_eval --stage full --cases hu --hu-all` | a teljes folyamat a 60 magyar eseten | F5–F10 |
| ugyanez `--chat-model <modell>` | másik lokális modell | F6, F7, F9 |
| ugyanez `--chat-provider openrouter --chat-model <modell>` | felhős modell (`.env`-ben kulcs kell) | F10 |
| ugyanez `--direct` | közvetlen kérdezés, felbontás és keresés nélkül | F12 |
| `python -m evaluation.retrieval_leakage` | szivárgás a keresőindexben (URL-átfedés) | F13 |
| `python -m evaluation.compare_runs RUN_A RUN_B` | két futás páros összevetése (egzakt McNemar) | – |

Hasznos kapcsolók az `extraction_eval`-hoz: `--sample` (az esetek száma, alapból 30), `--seed`,
`--no-decompose` (felbontás nélkül), `--embedding-model`, `--procedures` (eljáráspéldák
technikánként), `--tag`.

A dolgozat minden számának pontos parancsa és kódállapota a [docs/meresek.md](docs/meresek.md)
fájlban van; egy korábbi kódállapot: `git checkout <commit>`, a mérés után `git checkout main`. A
rangsor mérései bitre pontosan megismételhetők; a nyelvi modelles mérések CPU-n 0-s hőmérséklet
mellett is eltérhetnek egy-egy esetben, a felhős futások pedig nem determinisztikusak.

## Tesztek

```powershell
# backend/ mappából
.\.venv\Scripts\python -m pytest      # 220 teszt: algoritmusok, API, végponttól végpontig

# frontend/ mappából
npm test                              # 90 teszt: komponensek, folyamatjelzés, nyelvszabály
npm run lint
```

## A dolgozat fordítása

```powershell
# dokumentum/ mappából
latexmk -pdf elteikthesis_hu.tex
```

Ha a fordítás „invalid character” vagy `\BKM@entry` hibával áll le (például mert az editor
párhuzamosan fordít), a segédfájlok törlése segít: `latexmk -c`.

## Hogyan működik a kód

### Egy elemzés útja

1. **Indulás.** A szerver azonnal válaszol, a szolgáltatás a háttérben töltődik be: a Neo4j-ből
   a mintatár (csoportok és kampányok technikaprofiljai), az Attack Flow-incidensek, a mitigációk
   és a technikák leírásai, majd a keresési index (a gyorsítótárból, ennek hiányában a repóban
   lévő előre kiszámolt indexből). Addig a `/api/health` a haladást adja vissza, a többi végpont
   503-at, a felület pedig egy betöltőképernyőt mutat. Utána a kapcsolat bezárul. Kérés közben az adatbázist nem éri el,
   minden számítás memóriában fut ([ADR 0004](docs/adr/0004-memoriabeli-szamitas.md)).
2. **Technikafelismerés** (`/api/extract/stream`). A riasztás ATT&CK-tagjei modell nélkül, teljes
   bizonyossággal kerülnek be. A szabad szöveget a nyelvi modell legfeljebb 5 egyszerű angol
   lépésre bontja (magyarnál előbb fordít), lépésenként szemantikus keresés fut a technikaleírások
   és az eljáráspéldák között, a 15 jelöltből pedig a modell választ; a JSON-séma csak
   jelöltazonosítót enged ([ADR 0005](docs/adr/0005-technika-felismeres.md)).
3. **Elemzés** (`/api/analyze`, ~60 ms). A megfigyelt technikákból a rangsoroló minden további
   technikára pontszámot becsül (kNN + együttes előfordulás + sorrend-modell), a jelölteket a
   taktikájuk alapján „következő” és „kimaradt” lépésekre bontja (a kimaradtak csak a gráfon
   jelennek meg), majd a mitigációkat a lefedett jelöltek pontszámainak összegével rangsorolja. A
   pontszám rangsorolásra alkalmas, valószínűségként nem (nem kalibrált, 12. kísérlet). Minden
   javaslathoz sablonos, számokból összeállított indoklás tartozik.
4. **Felület.** A felismert technikák szerkeszthető listába kerülnek; a lista minden módosítására
   az elemzés magától újrafut, és a felület jelzi, mi változott.

### Backend (`backend/app/`)

| Modul | Feladat |
|---|---|
| `api/main.py` | REST API (FastAPI): végpontok, Host-fejléc-ellenőrzés, kérésnaplózás |
| `api/schemas.py`, `api/convert.py` | a kérések és válaszok modelljei (a felülettel kötött szerződés), és az átalakításuk |
| `service.py` | az alkalmazás magja: induláskor egyszer mindent betölt, és összeköti a felismerést, a rangsort, a mitigációkat, az indoklást és a források linkjeit |
| `model_catalog.py` | a felismeréshez választható nyelvi modellek (lokális és felhős), elérhetőségük, és a választott modellhez kötött felismerő |
| `analysis/patterns.py` | a mintatár memóriában: technikák (szülő, taktikák, platformok) és a profilok (saját technikák, szoftveren keresztüliek) |
| `analysis/similarity.py` | IDF-súlyozott koszinusz-hasonlóság az incidens és a profilok között (a szülő–altechnika viszonnyal) |
| `analysis/ranking.py` | a rangsor: kNN, együttes előfordulás, hibrid, a sorrend-modell bekeverése, a lift, a következő és kimaradt lépések szétválasztása |
| `analysis/sequence.py` | a sorrend-modell: mi következik valamikor később a valós incidensekben (technika → család → taktika visszalépéssel) |
| `analysis/flows.py` | az Attack Flow-incidensek mint rendezett technikasorozatok |
| `analysis/mitigation.py` | a mitigációk pontozása: a lefedett jelöltek pontszámainak összege; a „How to apply” lépések az ATT&CK páronkénti szövegéből |
| `explain.py` | az indoklás (jelöltek, mitigációk, felismert technikák): rögzített angol mondatsablonok, az algoritmus számaival kitöltve |
| `extraction/extractor.py` | a felismerés három lépése (felbontás, keresés, kiválasztás) és a tartalék út, ha a modell nem elérhető |
| `extraction/index.py` | a szemantikus keresési index (embeddingek, lemezre gyorsítótárazva) |
| `extraction/language.py`, `extraction/tags.py` | a szöveg nyelvének felismerése; a riasztás ATT&CK-tagjeinek kiolvasása modell nélkül |
| `extraction/indicators.py` | az incidens konkrét értékei (IP, domain, URL, hash, fájl, fiók) a szövegből, reguláris kifejezésekkel |
| `llm.py` | cserélhető nyelvi- és embedding-kliensek: Ollama (lokális), Anthropic és OpenRouter (felhős, az elemző választja) |
| `cancellation.py`, `logging_config.py` | a felismerés leállítása (a futó modellhívást is megszakítja); naplózás az incidens szövege nélkül |
| `ingest/attack_import.py`, `ingest/attack_flow_import.py` | egyszeri betöltés a Neo4j-be: ATT&CK v20.0 (verzió-ellenőrzéssel) és az Attack Flow-korpusz (rögzített commit) |
| `config.py`, `db.py` | beállítások (`.env`), Neo4j-kapcsolat |

### Felület (`frontend/src/`)

| Fájl | Feladat |
|---|---|
| `App.tsx`, `components/Incident.tsx`, `useAnalysis.ts` | a fejléc és egy incidens; az incidens minden állapota egy komponensben él, így az új incidens egy újracsatolás; az elemzés minden módosításra újrafut |
| `api.ts` | a backend hívása, a felismerés lépésenkénti válaszának feldolgozása, a leállítás |
| `components/IncidentInput.tsx`, `TagPicker.tsx`, `ModelPicker.tsx` | bevitel: szöveg, tagek legördülő listából, modellválasztás, folyamatjelző és leállítás |
| `components/ObservedList.tsx` | a megfigyelt technikák szerkeszthető listája, javaslatok, a leírás konkrét értékei |
| `components/Results.tsx`, `GraphView.tsx`, `Pager.tsx`, `CandidateTable.tsx`, `CandidateDetails.tsx`, `DefencePoints.tsx`, `ApplyCard.tsx`, `KnownUsers.tsx`, `Explanation.tsx`, `AttackText.tsx`, `Indicators.tsx` | az eredmény: összefoglaló, gráf (taktika-oszlopok, Cytoscape.js), alatta körbeérő lapozó: a következő lépések táblázata indoklással és forrásolt „Known users” linkekkel, majd a kritikus védekezési pontok „How to apply” kártyával |
| `graph.ts`, `summary.ts`, `changes.ts`, `observed.ts`, `format.ts`, `indicators.ts`, `pager.ts` | tiszta segédfüggvények: a gráf elrendezése, az összefoglaló, az újraelemzés változásai, a lista műveletei, a számformázás, az értékek hozzárendelése, a körbeérő lapozás |
| `language.ts`, `tagPicker.ts`, `models.ts` | a backenddel közös nyelvszabály, a tagválasztó logikája, a modellválasztás megjegyzése |

### Mérések (`backend/evaluation/`)

| Szkript | Feladat |
|---|---|
| `evaluate.py` | a rangsor kiértékelése (*random*, *early*, *flow* mód; P@k, R@k, MRR; bootstrap-intervallum, beágyazott γ-választás) |
| `sweep.py` | paramétersöprés (k, β, szülő-súly) |
| `flow_leakage.py` | szivárgáskezelés: az incidensekhez tartozó ATT&CK-minták és a rokon incidensek kizárása |
| `mitigation_eval.py` | lefedik-e a javasolt mitigációk a támadás valódi folytatását |
| `sequence_checks.py` | a sorrend-modell ellenőrzései: Markov-lánc, kalibráció, szétválasztás, statisztikák |
| `wmf_baseline.py` | a TIE módszere (implicit visszajelzéses mátrixfaktorizáció) a mintatáron |
| `extraction_eval.py`, `direct_extraction.py`, `compare_runs.py` | a felismerés mérése (angol és magyar készlet), a közvetlen kérdezés, két futás páros összevetése (McNemar) |
| `retrieval_leakage.py` | szivárgás a keresőindexben: a flow-k forrásjelentéseinek URL-jei az eljáráspéldákban |
| `figures.py`, `results_io.py` | a dolgozat ábrái a CSV-kből; a kimenetek írása |

## Napló

A backend a konzolra és a `backend/logs/soctip.log` fájlba naplóz (5 MB-onként új fájl, az
utolsó öt marad meg). Minden sorban ott a kérés azonosítója, így egy felismerés lépései
(felbontás, keresés, kiválasztás, a modellhívások ideje, tokenszáma és a sorban várakozás)
együtt követhetők. Az incidens szövege nem kerül a naplóba, csak a hossza; a belőle képzett
lépésmondatok csak `LOG_LEVEL=DEBUG` mellett (`.env`).

## Megjegyzések

- Windowson mindenhol `127.0.0.1`-et használunk: a `localhost` először IPv6-on próbálkozik, ami
  kérésenként ~2 s késést okoz.
- A modell kontextusablaka 8192 token (`OLLAMA_NUM_CTX`), a backend legfeljebb 8000 karakteres
  bemenetet fogad (`EXTRACTION_MAX_CHARS`); mindkettő `.env`-ben állítható. A felület a beviteli
  mezőt 500 karakterre korlátozza.
- A felismerés felismeri, magyar-e a szöveg (vegyes szövegnél magyarnak veszi). Magyar szöveget a
  modell előbb lefordít; angol szövegnél ez a lépés kimarad, ezért angolul gyorsabb (ADR 0006).
- A Neo4j portjai csak a helyi gépen (`127.0.0.1`) nyílnak meg. A `docker-compose.yml` változása
  után a konténert újra kell indítani: `docker compose up -d`.
- Adatforrások: [MITRE ATT&CK](https://attack.mitre.org) v20.0 és a
  [MITRE CTID Attack Flow](https://github.com/center-for-threat-informed-defense/attack-flow) korpusz
  (rögzített commit `5c8bf4c`, lásd `backend/app/config.py`).
