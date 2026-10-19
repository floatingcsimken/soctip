# CLAUDE.md

SOC analysteknek szóló döntéstámogató eszköz (diplomamunka): incidensleírásból
MITRE ATT&CK technikák felismerése, hasonlóság-alapú valószínűségi rangsor a következő
lépésekről, mitigációk, interaktív gráf-vizualizáció.

- Követelmények: [docs/requirements.md](docs/requirements.md)
- Architektúra-döntések: [docs/adr/](docs/adr/)
- Kísérleti napló (mérések, döntések): [docs/experiments.md](docs/experiments.md)
- Tervezési megfontolások és buktatók: [docs/megfontolasok.md](docs/megfontolasok.md)
- A mérések reprodukálása (commit, parancs, kimenet): [docs/meresek.md](docs/meresek.md)

## Munkafolyamat (kötelező)

1. Minden funkció előtt **rövid terv** (érintett fájlok, megközelítés) → a felhasználó jóváhagyja.
2. Implementáció **modulonként**, kis, áttekinthető diffekben; a felhasználó minden kódot jóváhagy.
3. Az algoritmikus kódhoz **tesztek** tartoznak, és le is futnak.
4. **Commit csak a felhasználó jóváhagyása után**, egy funkció = egy commit, angol commit-üzenet.
5. Új architekturális döntés → új ADR a `docs/adr/` alatt.
6. Minden mérés és az abból hozott döntés → `docs/experiments.md`; minden menet közben
   felmerült buktató vagy megfontolás → `docs/megfontolasok.md`.

## Konvenciók

- Kód, azonosítók, kommentek: **angol**. Dokumentáció (`docs/`): **magyar**.
- Backend: Python, FastAPI, típusannotációk, Pydantic modellek, pytest.
- Frontend: React + TypeScript (Vite), Cytoscape.js.
- A rangsort determinisztikus algoritmus adja; az LLM csak technikát ismer fel, strukturált
  kimenettel – szabad szöveget nem generál a felhasználónak (ADR 0002, F8. kísérlet).
- LLM/embedding hívások csak a cserélhető interfészen keresztül (ADR 0003).
