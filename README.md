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

Szükséges: Docker, Python 3.11+, Node.js 20+, [Ollama](https://ollama.com).

```powershell
# 1. Neo4j
copy .env.example .env
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

# 3. Adatok (egyszer): ATT&CK, majd az Attack Flow incidensek
.\.venv\Scripts\python -m app.ingest.attack_import
.\.venv\Scripts\python -m app.ingest.attack_flow_import

# 4. Helyi modellek
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull qwen3-embedding:0.6b
```

Az első indításkor a backend kiszámolja a technika-leírások és eljárás-példák embeddingjeit
(CPU-n kb. 30–45 perc); ezek a `backend/data/cache/` alá kerülnek, utána az indulás gyors.

## Futtatás

```powershell
# Backend (backend/ mappából)
.\.venv\Scripts\python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000

# Felület (frontend/ mappából)
npm install
npm run dev        # http://127.0.0.1:5173
```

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

A kiértékelés módjait és eredményeit a [kísérleti napló](docs/experiments.md) írja le; azt, hogy
melyik kísérlet melyik commiton és paranccsal reprodukálható, a [meresek.md](docs/meresek.md).

## Megjegyzések

- Windowson mindenhol `127.0.0.1`-et használunk: a `localhost` először IPv6-on próbálkozik, ami
  kérésenként ~2 s késést okoz.
- A helyi modell lassú (egy technika-felismerés 30–70 s, részben CPU-n; felhős modellel 10–20 s),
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
