# SOC TIP

Döntéstámogató eszköz SOC analysteknek, MITRE ATT&CK alapon. Egy incidens leírásából (bemásolt
log, riasztás vagy saját, akár magyar nyelvű megfogalmazás) felismeri a technikákat, majd
megbecsüli, **mi jöhet ezután**, **mi történhetett már észrevétlenül**, és **hol a leghatékonyabb
védekezni**. Minden lokálisan fut: Neo4j, Python backend, helyi nyelvi modell (Ollama).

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
                                      ┌──────────────────────────────────┤
                         REST API + webes felület (gráf)            MCP szerver
```

- A **rangsort saját algoritmus** adja (hibrid kNN + együttes előfordulás + valós incidensekből
  tanult sorrend-modell), az indoklással együtt (valószínűség, lift, alátámasztó támadók,
  blokkolt technikák). Az LLM csak a szövegből való technika-felismerésre kell, strukturált
  kimenettel ([ADR 0002](docs/adr/0002-rangsor-sajat-algoritmus-graphrag.md)).
- A REST API és az MCP szerver ugyanazt a szolgáltatást és ugyanazokat a válasz-modelleket használja.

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

### MCP szerver

MCP-klienshez (pl. asszisztens vagy IDE az analyst gépén) stdio-n csatlakozik. Eszközök:
`search_techniques`, `analyze_incident`, `extract_techniques`.

```json
{
  "mcpServers": {
    "soc-tip": {
      "command": "C:\\...\\kód\\backend\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.mcp_server"],
      "cwd": "C:\\...\\kód\\backend"
    }
  }
}
```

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
- A helyi modell CPU-n lassú (egy technika-felismerés 30–70 s), ezért a felület lépésenként
  mutatja, hol tart (`/api/extract/stream`); az elemzés ~60 ms. A riasztás ATT&CK-tagjeiből
  (pl. `attack.t1558.003`) a technikák modell nélkül, azonnal bekerülnek.
- A modell kontextusablaka 8192 token (`OLLAMA_NUM_CTX`), a bemenet legfeljebb 8000 karakter
  (`EXTRACTION_MAX_CHARS`); mindkettő `.env`-ben állítható.
- Felhős nyelvi modell (opcionális, F10. kísérlet): `.env`-ben `CHAT_PROVIDER=openrouter` (vagy
  `anthropic`), `CHAT_MODEL=<modell>` és `OPENROUTER_API_KEY` (ill. `ANTHROPIC_API_KEY`). Ekkor az
  incidensleírás a szolgáltatóhoz kerül; a keresés lokális marad. Alapértelmezés: lokális Ollama.
- A Neo4j portjai csak a helyi gépen (`127.0.0.1`) nyílnak meg. A `docker-compose.yml` változása
  után a konténert újra kell indítani: `docker compose up -d`.
- Adatforrások: [MITRE ATT&CK](https://attack.mitre.org) és a
  [MITRE CTID Attack Flow](https://github.com/center-for-threat-informed-defense/attack-flow) korpusz
  (rögzített commit, lásd `backend/app/config.py`).
