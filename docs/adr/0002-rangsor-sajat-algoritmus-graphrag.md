# ADR 0002 – A rangsort saját algoritmus adja, az LLM kinyer és magyaráz

**Státusz:** elfogadva

## Kontextus

A témabejelentő fókusza a hasonlóság-alapú, valószínűségi rangsor. Ennek mérhetőnek,
reprodukálhatónak és megindokolhatónak kell lennie, ami egy LLM generált válaszára
nem teljesül.

## Döntés

- A **valószínűségi rangsort determinisztikus, saját algoritmus** állítja elő a Neo4j
  mintatár alapján (hasonlóság + taktikai előrehaladás).
- Az **LLM szerepe**: (1) szabad szövegből ATT&CK technikák kinyerése, (2) az eredmény
  magyarázata.
- **GraphRAG értelmezés:** a saját algoritmus a *retrieval* lépés – ez választja ki és
  rangsorolja a releváns részgráfot, amelyre az LLM a magyarázatot alapozza.

## Következmények

A rangsor offline kiértékelhető (recall@k) LLM nélkül is; az LLM minősége csak a
felismerést és a magyarázatot befolyásolja.
