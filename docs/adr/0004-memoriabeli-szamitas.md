# ADR 0004 – Hasonlóság és rangsor memóriabeli számítása

**Státusz:** elfogadva

## Kontextus

A mintatár ~235 mintából (csoportok, kampányok) és ~700 technikából áll. A
rangsoroló algoritmust offline is ki kell értékelni (leave-one-out, ritkított
mintatár), és minden lépésének átláthatónak kell lennie.

## Döntés

- A Neo4j az **adatforrás** (single source of truth); a mintatárat egyszer betöltjük
  egy tiszta Python adatstruktúrába (`PatternStore`).
- A hasonlóság (IDF-súlyozott koszinusz, hierarchikus kiterjesztéssel), a kNN, a
  simított valószínűség és a mitigációs lefedettség **Pythonban, memóriában** számolódik.
- A mintatár alapértelmezésben a **csoportokat és kampányokat** tartalmazza; a
  szoftverek opcionális változatként vonhatók be a kiértékelésbe.
- Neo4j Graph Data Science plugin nem szükséges.

## Alternatívák

- Neo4j GDS (pl. Node Similarity): kész algoritmusok, de extra plugin, nehezebben
  paraméterezhető és tesztelhető, a leave-one-out kiértékelés pedig minden lépésnél
  gráfprojekciót igényelne.

## Következmények

Az algoritmus adatbázis nélkül egységtesztelhető; a kiértékelés gyors. Nagyságrendekkel
nagyobb mintatár esetén a döntést újra kell vizsgálni.
