# ADR 0002 – A rangsort saját algoritmus adja, az LLM kinyer és magyaráz

**Státusz:** elfogadva, módosítva (F8. kísérlet: az LLM már nem magyaráz)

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

## Módosítás – a magyarázó szerep elvetése (F8. kísérlet)

A szabad szöveges magyarázatot négy lokális modellel vak értékelésnek vetettük alá; mind a 12 magyar
szöveg nyelvileg elfogadhatatlan volt, és CPU-n percekig készült. Az LLM ezért **csak a
technika-felismerést** végzi (strukturált kimenet: azonosítók, megbízhatóság). Az indoklást a
felület az algoritmus saját adataiból mutatja (valószínűség, lift, alátámasztó támadók, blokkolt
technikák, gráf). A GraphRAG-ból a visszakeresés – a releváns részgráf algoritmikus kiválasztása –
marad meg.

## Kiegészítés – sablonos angol indoklás

Az elemző kérésére minden jelölt és felismert technika kap egy rövid **angol** indoklást. Ezt
nem a modell írja: rögzített mondatsablonokba a kód tölti be az algoritmus számait (hány hasonló
támadó használja, melyik megfigyelt technikával fordul elő együtt, az Attack Flow-ban hányszor
következett utána, a valószínűség modellenkénti megoszlása, miért került a „következő” vagy a
„kimaradt” listába; [explain.py](../../backend/app/explain.py)). Így determinisztikus, és nem
állíthat többet a bizonyítéknál. Egyetlen kivétel: a felismerésnél a modell legfeljebb 12 szavas,
strukturált mezőben adott indoklása – idézőjelben, „The model's note” jelöléssel, a keresési
bizonyíték mellett. Ez nem az F8-ban elvetett magyar nyelvű szabad szöveg: angol, egy mondatnyi,
és a forrása látható.

2026. 11. 18. óta a jelöltek indoklása felsorolás helyett **egy rövid bekezdés**, ugyanezekből a
sablonokból és számokból: elöl a becslés, utána a források a valószínűségből való részesedésük
sorrendjében, a végén a fázis. Az ATT&CK-leírás alatta, alapból zárt, lenyitható részben áll.

2026. 11. 19. óta a **mitigációk** is kapnak ilyen bekezdést (addig csak a lefedettség száma és a
blokkolt technikák azonosítói látszottak, így a szám nem volt visszakereshető): miből adódik össze a
lefedettség – az 5 legvalószínűbb lefedett jelölt névvel és valószínűséggel, mennyit adnak együtt
(ebből látszik, célzott vagy széles a mitigáció), a többi összesítve –, és közülük hány szerepel a
listázott következő, illetve kimaradt lépések között. A pontozás nem változott.

Ugyanezen az elven készül a mitigációk lenyitható **„How to apply”** kártyája (2026. 11. 19.): ugyanarra
az 5 jelöltre lépésenként egy YAML-dokumentum, csak forrásadatból – a mitigáció és a technika, a mi
valószínűségünk és fázisunk, a technika platformjai, és az ATT&CK saját, az adott
mitigáció–technika párra írt szövege (a `MITIGATES` kapcsolat leírása) a benne hivatkozott
forrásokkal. Ami nincs meg, az nem jelenik meg; semmi sem generált. A formátum Sigma-szabályra
emlékeztet, mert a SOC-ban ez megszokott és másolható, de szándékosan saját kulcsokkal
(`mitigation`, `technique`, `guidance`): ez olvasnivaló útmutatás, nem futtatható észlelési szabály,
és egy Sigma-konverter ne fogadja el.

## Következmények

A rangsor offline kiértékelhető (recall@k) LLM nélkül is; az LLM minősége csak a
felismerést befolyásolja (a magyarázó szerep elvetése óta).
