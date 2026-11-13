# ADR 0001 – Architektúra és tech stack

**Státusz:** elfogadva

## Kontextus

Diplomamunka-projekt, 4 napos fejlesztési idő. A Neo4j adott, a fejlesztő React-ben
tapasztalt. Szükség van LLM-, embedding- és gráfkezelésre, illetve később MCP szerverre.

## Döntés

- **Adatbázis:** Neo4j (Docker), szükség esetén Graph Data Science pluginnal.
- **Backend:** Python + FastAPI – az AI/ML, Neo4j és MCP ökoszisztéma itt a legérettebb.
- **Frontend:** React + TypeScript (Vite), gráf-vizualizáció Cytoscape.js-szel.
- **Felépítés:** egyetlen központi mag (import, felismerés, rangsor, magyarázat),
  amelyet vékony rétegek használnak: REST API (web UI) és később MCP szerver. (A magyarázat
  később kikerült, lásd ADR 0002; az MCP szerver elkészült, majd 2026-11-13-án kikerült,
  mert nem volt rá szükség, lásd requirements.md, B1.)

## Alternatívák

- Teljes TypeScript stack: egységes nyelv, de gyengébb ML/LLM eszközkészlet.
- Neo4j NVL a vizualizációhoz: natív, de kevésbé rugalmas stílusozás, mint a Cytoscape.

## Következmények

Két nyelv (Python, TS) a projektben; az API-szerződést (Pydantic modellek) egyértelműen
rögzíteni kell.
