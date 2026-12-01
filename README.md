# SOC TIP

Döntéstámogató eszköz SOC analysteknek, MITRE ATT&CK alapon. Egy incidens leírásából (bemásolt
log, riasztás vagy saját, akár magyar nyelvű megfogalmazás) felismeri a technikákat, majd
megbecsüli, **mi jöhet ezután**, **mi történhetett már észrevétlenül**, és **hol a leghatékonyabb
védekezni**. Alapból minden lokálisan fut: Neo4j, Python backend, helyi nyelvi modell (Ollama);
felhős nyelvi modell csak felismerésenként, kifejezett választással (lásd lent).

- Követelmények: [docs/requirements.md](docs/requirements.md)
- Architektúra-döntések: [docs/adr/](docs/adr/)
- Mérések és döntések: [docs/experiments.md](docs/experiments.md)
- Tervezési megfontolások és buktatók: [docs/megfontolasok.md](docs/megfontolasok.md)

## Felépítés

```
             szöveg ──► technika-felismerés (LLM + többnyelvű keresés)  ─┐
                                                                         ▼
 MITRE ATT&CK ─┐                                                   megfigyelt technikák
 Attack Flow ──┴► Neo4j ──► mintatár + sorrend-modell ──► rangsor (saját, determinisztikus algoritmus)
                                                                         │
                                                                         │
                                                    REST API + webes felület (gráf)
```

- A **rangsort saját algoritmus** adja (hibrid kNN + együttes előfordulás + valós incidensekből
  tanult sorrend-modell), az indoklással együtt (valószínűség, lift, alátámasztó támadók,
  blokkolt technikák). Az LLM csak a szövegből való technika-felismerésre kell, strukturált
  kimenettel ([ADR 0002](docs/adr/0002-rangsor-sajat-algoritmus-graphrag.md)).

## Telepítés

Szükséges: Docker, Python 3.11+, Node.js 20+, [Ollama](https://ollama.com); a Docker és az
Ollama fusson.

Egy paranccsal (frontend/ mappából), utána jöhet az `npm run start`:

```powershell
npm run setup                 # .env, Neo4j, backend venv + csomagok, adatimport, modellek, npm install
npm run setup -- --reimport   # az adatokat akkor is újra betölti, ha már bent vannak
```

A szkript ([frontend/scripts/setup.mjs](frontend/scripts/setup.mjs)) újrafuttatható: a kész
lépéseket kihagyja. Ugyanez kézzel:

```powershell
# 1. Neo4j
copy .env.example .env
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

# 3. Adatok (egyszer): ATT&CK, majd az Attack Flow incidensek
#    (a 2026. 11. 19. előtti betöltést az attack_import újrafuttatása kiegészíti a
#    mitigációk lépésenkénti szövegével; nem töröl semmit)
.\.venv\Scripts\python -m app.ingest.attack_import
.\.venv\Scripts\python -m app.ingest.attack_flow_import

# 4. Helyi modellek
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull qwen3-embedding:0.6b
```

Az első indításkor a backend kiszámolja a technika-leírások és eljárás-példák embeddingjeit
(CPU-n kb. 30–45 perc); ezek a `backend/data/cache/` alá kerülnek, utána az indulás gyors.

## Futtatás

Az Ollamának futnia kell. Minden egyben, egy terminálban (frontend/ mappából):

```powershell
npm install        # egyszer (az npm run setup ezt is elvégzi)
npm run start      # Neo4j + backend + felület: http://127.0.0.1:5173
```

A Ctrl+C a backendet és a felületet is leállítja, a Neo4j fut tovább (`docker compose stop`).
Külön-külön (frontend/ mappából):

```powershell
npm run neo4j      # docker compose up -d
npm run backend    # uvicorn a backend/.venv Pythonjával, 127.0.0.1:8000
npm run dev        # csak a felület
```

A `backend` script a Windows-os venv-útvonalat használja; Linuxon és macOS-en a backendet a
`backend/` mappából kell indítani: `.venv/bin/python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000`.

### Napló

A backend a konzolra és a `backend/logs/soctip.log` fájlba naplóz (5 MB-onként új fájl, az
utolsó öt marad meg). Minden sorban ott a kérés azonosítója, így egy felismerés lépései
(felbontás, keresés, kiválasztás, a modellhívások ideje, tokenszáma és a sorban várakozás)
együtt követhetők. Az incidens szövege nem kerül a naplóba, csak a hossza; a belőle képzett
lépésmondatok csak `LOG_LEVEL=DEBUG` mellett (`.env`).

## Tesztek és mérések

```powershell
# backend/ mappából
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m evaluation.evaluate --mode flow       # rangsor, valós incidenseken
.\.venv\Scripts\python -m evaluation.extraction_eval --stage retrieval --cases hu

# frontend/ mappából
npm test
```

## Hogyan működik a kód

### Egy elemzés útja

1. **Indulás.** A backend egyszer betölti a Neo4j-ből a mintatárat (csoportok és kampányok
   technika-profiljai), az Attack Flow-incidenseket, a mitigációkat és a technikák leírásait,
   felépíti a keresési indexet, majd bezárja a kapcsolatot. Kérés közben az adatbázist nem éri el,
   minden számítás memóriában fut ([ADR 0004](docs/adr/0004-memoriabeli-szamitas.md)).
2. **Technikafelismerés** (`/api/extract/stream`, lokálisan CPU-n medián 67 s). A riasztás ATT&CK-tagjei modell
   nélkül, teljes bizonyossággal kerülnek be. A szabad szöveget a nyelvi modell legfeljebb 5
   egyszerű angol lépésre bontja (magyarnál előbb fordít), lépésenként szemantikus keresés fut a
   technikaleírások és az eljárás-példák között, a 15 jelöltből pedig a modell választ, és a
   JSON-séma csak jelöltazonosítót enged ([ADR 0005](docs/adr/0005-technika-felismeres.md)). A
   folyamat lépésenként jelzi az állapotát, és leállítható.
3. **Elemzés** (`/api/analyze`, ~60 ms). A megfigyelt technikákból a rangsoroló minden további
   technikára valószínűséget becsül (kNN + együttes előfordulás + sorrend-modell), a jelölteket a
   taktikájuk alapján „következő” és „kimaradt” lépésekre bontja (a kimaradtak csak a gráfon
   jelennek meg), majd a mitigációkat a várhatóan blokkolt lépések szerint pontozza. Minden javaslathoz sablonos,
   számokból összeállított indoklás tartozik.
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
| `analysis/mitigation.py` | a mitigációk pontozása: a lefedett jelöltek valószínűségének összege; a „How to apply” lépések az ATT&CK páronkénti szövegéből |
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
| `components/IncidentInput.tsx`, `TagPicker.tsx` | bevitel: szöveg, tagek legördülő listából, folyamatjelző és leállítás |
| `components/ObservedList.tsx` | a megfigyelt technikák szerkeszthető listája, javaslatok, a leírás konkrét értékei |
| `components/Results.tsx`, `GraphView.tsx`, `Pager.tsx`, `CandidateTable.tsx`, `CandidateDetails.tsx`, `DefencePoints.tsx`, `ApplyCard.tsx`, `KnownUsers.tsx`, `Explanation.tsx`, `AttackText.tsx`, `Indicators.tsx` | az eredmény: összefoglaló, gráf (taktika-oszlopok, Cytoscape.js), alatta körbeérő lapozó: a következő lépések táblázata indoklással és forrásolt „Known users” linkekkel, majd a kritikus védekezési pontok „How to apply” kártyával; mindkettőnél az incidens odaillő konkrét értékei |
| `graph.ts`, `summary.ts`, `changes.ts`, `observed.ts`, `format.ts`, `indicators.ts`, `pager.ts` | tiszta segédfüggvények: a gráf elrendezése, az összefoglaló, az újraelemzés változásai, a lista műveletei, a számformázás, hogy melyik érték melyik lépéshez és mitigációhoz illik, a körbeérő lapozás |
| `language.ts`, `tagPicker.ts`, `models.ts` | a backenddel közös nyelvszabály, a modellválasztás megjegyzése, a tagválasztó logikája |

### Mérések (`backend/evaluation/`)

| Szkript | Feladat |
|---|---|
| `evaluate.py` | a rangsor kiértékelése (random, early, flow mód; P@k, R@k, MRR; bootstrap-intervallum) |
| `sweep.py` | paramétersöprés (k, β, szülő-súly) |
| `flow_leakage.py` | szivárgás-kezelés: az incidensekhez tartozó ATT&CK-minták és a rokon incidensek kizárása |
| `mitigation_eval.py` | lefedik-e a javasolt mitigációk a támadás valódi folytatását |
| `extraction_eval.py`, `compare_runs.py` | a felismerés mérése (angol és magyar készlet), két futás páros összevetése (McNemar) |
| `figures.py`, `results_io.py` | a dolgozat ábrái a CSV-kből; a kimenetek írása |

A kiértékelés módjait és eredményeit a [kísérleti napló](docs/experiments.md) írja le; azt, hogy
melyik kísérlet melyik commiton és paranccsal reprodukálható, a [meresek.md](docs/meresek.md).

## Megjegyzések

- Windowson mindenhol `127.0.0.1`-et használunk: a `localhost` először IPv6-on próbálkozik, ami
  kérésenként ~2 s késést okoz.
- A helyi modell lassú (egy technika-felismerés CPU-n medián 67 s; felhős modellel 9–19 s),
  ezért a felület lépésenként mutatja, hol tart (`/api/extract/stream`), és a Leállítás gomb a
  modellhívást is megszakítja; az elemzés ~60 ms. A riasztás ATT&CK-tagjeiből
  (pl. `attack.t1558.003`) a technikák modell nélkül, azonnal bekerülnek.
- A modell kontextusablaka 8192 token (`OLLAMA_NUM_CTX`), a bemenet legfeljebb 8000 karakter
  (`EXTRACTION_MAX_CHARS`); mindkettő `.env`-ben állítható.
- Felhős nyelvi modell (opcionális, F10–F11. kísérlet, ADR 0006): a felület tetején, felismerésenként
  választható a lokális modell és a felhős modellek közül (alapból OpenRouteren: Gemini 3.8 Flash,
  Claude Sonnet 5.5, Claude Opus 5.5; a lista a `CLOUD_MODELS` beállítással cserélhető). Egy felhős
  modell akkor választható, ha a `.env`-ben megvan a kulcs: `OPENROUTER_API_KEY` (ill.
  `ANTHROPIC_API_KEY`). Ilyenkor az incidensleírás a szolgáltatóhoz kerül; a keresés lokális marad.
- A felismerés felismeri, magyar-e a szöveg. Magyar szöveget a modell előbb lefordít; angol
  szövegnél ez a lépés kimarad, ezért angolul gyorsabb (ADR 0006).
- A Neo4j portjai csak a helyi gépen (`127.0.0.1`) nyílnak meg. A `docker-compose.yml` változása
  után a konténert újra kell indítani: `docker compose up -d`.
- Adatforrások: [MITRE ATT&CK](https://attack.mitre.org) és a
  [MITRE CTID Attack Flow](https://github.com/center-for-threat-informed-defense/attack-flow) korpusz
  (rögzített commit, lásd `backend/app/config.py`).
