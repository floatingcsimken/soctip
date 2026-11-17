# Követelmények

## 1. Cél

SOC analysteknek szóló döntéstámogató eszköz, amely egy hiányos incidensleírásból
(log vagy saját megfogalmazás) felismeri a MITRE ATT&CK technikákat, a Neo4j-ben
tárolt mintatárral összevetve **valószínűségi rangsort** ad a támadó lehetséges
következő lépéseiről, mitigációkat javasol, és mindezt interaktív gráfon jeleníti meg.
A rendszer lehetőség szerint lokálisan fut (költség, adatbiztonság).

## 2. Adatforrás

MITRE ATT&CK Enterprise (STIX): taktikák, technikák/altechnikák, csoportok, kampányok,
szoftverek, mitigációk és ezek kapcsolatai.

**Mintatár:** a csoportok és kampányok technika-profiljai alkotják a „use case-eket”;
a fix tulajdonságok a platformok és a taktikai fázisok.

## 3. Funkcionális követelmények (MVP)

| ID | Név | Leírás |
|----|-----|--------|
| F1 | Bevitel | Szabad szöveg: bemásolt log/riasztás vagy saját (akár pontatlan) leírás. |
| F2 | Technika-felismerés | LLM + embedding alapú leképezés ATT&CK technikákra, megbízhatósági értékkel; a felhasználó szerkesztheti a listát. |
| F3 | Hasonlóság-elemzés | A megfigyelt technikahalmaz összevetése a mintatárral; leghasonlóbb minták listája indoklással. |
| F4 | Valószínűségi rangsor | Még nem látott technikák pontozása a hasonló minták súlyozott előfordulása és a taktikai előrehaladás alapján, normalizált valószínűségként. |
| F5 | Mitigációk | A top-k jelölthöz tartozó mitigációk; **kritikus pont** az, ahol egy mitigáció sok valószínű lépést lefed. |
| F6 | Vizualizáció | Interaktív gráf: megfigyelt technikák, jósolt lépések (valószínűség szerint kiemelve, a valószínűleg már megtörtént, de nem látott lépések jelölve). A kritikus mitigációk a gráf alatt, külön listában (2026. 11. 18. óta nem a gráfon). |
| F7 | ~~Magyarázat (GraphRAG)~~ | ~~Az LLM a kinyert részgráf alapján érthető összefoglalót és teendőlistát ír.~~ **Elvetve** (F8. kísérlet): a lokális modellek magyar szövege a vak értékelésen elfogadhatatlan volt. Helyette az indoklás strukturáltan jelenik meg (valószínűség, lift, alátámasztó támadók, blokkolt technikák, gráf). |

## 4. Bővítések (ha belefér)

- **B1** ~~MCP szerver – ugyanaz a mag eszközként elérhetővé téve.~~ **Elvetve** (2026-11-13): elkészült,
  de nincs rá szükség; a rendszer egyetlen felülete a REST API és a webes felület.
- **B2** Chat-alapú utókérdezés.
- **B3** Lokális és felhős LLM összehasonlítása.

## 5. Kiértékelés

- Ismert csoportok technikáinak egy részét elrejtjük, és mérjük, hogy a rangsor
  top-k-ban visszaadja-e őket (recall@k).
- A mérést különböző méretű mintatárral megismételjük („korlátozott adathalmaz” kérdés).
- Egységtesztek az algoritmusra és az importra.

## 6. Nem cél

Valós idejű SIEM-integráció, felhasználókezelés, éles üzemeltetés.

## 7. Ütemterv (4 nap)

| Nap | Feladat |
|-----|---------|
| 1 | Projektváz, git, Neo4j (Docker), ATT&CK import, adatmodell |
| 2 | Hasonlóság- és rangsoroló algoritmus, mitigációk, tesztek, kiértékelő szkript |
| 3 | FastAPI backend, technika-felismerés (LLM), React UI gráf-vizualizációval |
| 4 | GraphRAG magyarázat, MCP szerver (ha belefér), csiszolás, mérési eredmények |
