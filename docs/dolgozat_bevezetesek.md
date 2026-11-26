# Bevezetés használat előtt – nyitott pontok

A teljes dolgozat átolvasásának eredménye (2026. 11. 25.). Minden fejezet lektorálásakor az
adott fejezethez tartozó pontokat át kell nézni; a kész pontokat `[x]` jelöli. A sorszámok a
2026. 11. 25-i állapotra vonatkoznak, közben elcsúszhatnak.

## 1. Bevezetés (intro.tex)
- [x] ATT&CK: első használat intro:27, magyarázat csak lit:183 → egy félmondat itt.
- [x] Attack Flow: intro:34 (KK2), magyarázat csak lit:208 → egy félmondat itt.
- [x] Sorrend-modell, hibrid rangsoroló: intro:42–43, magyarázat plan:339, 347 → egy mondat itt.
- [x] SOC rövidítés: intro:14-ben kibontva, lit:75-ben újra → csak egyszer.

## 2. Irodalmi áttekintés (literature.tex)
- [ ] Döntés (2026. 11. 25.): a „CTI szintjei” táblázat kikerül (a fájdalom piramisa marad), a 2.1.1 alszakasz megszűnik.
- [ ] Döntés: a „Tudásgráfok a CTI-ben” alszakasz kikerül (RDF vs. tulajdonsággráf → 3. fejezet, gráf-adatmodell); a 2.3 alszakaszok nélkül, „Támadások előrejelzése” címmel.
- [ ] Döntés: a RAG megvalósítási részlete (lit:288–291) → 4.5; a 2.4-ben csak az irány.
- [ ] Bib: a `usenix2024aicyberattacks` szerzője hibás („Lin, and others”) → ellenőrizni.
- [ ] ATT&CK-fogalmak (technika, csoport, T-azonosító, FIN7) a 2.1 táblázatában (lit:56–60),
  a 2.2.1 előtt → előrehivatkozás a 2.2.1-re.
- [ ] TTP betűinek jelentése: lit:118 használja, lit:184 bontja ki (eltérő írásmóddal) → lit:118-ban.
- [ ] STIX: lit:173 használja, lit:199 bontja ki; data:73 újra kibontja → első említésnél, egyszer.
- [ ] kNN: lit:239 magyarul, plan:297 angolul bontja ki → egyszer, egységesen.
- [ ] RAG: lit:285 csak magyarul → angol kibontás is.
- [ ] Embedding: lit:286 és findings:319 is definiálja → csak a 2.4-ben.
- [ ] Kibontatlan rövidítések: CISO, SIEM, RDP (lit:95–101), RDF (lit:261).
- [ ] MI: lit:9 „mesterséges intelligencia” után „(MI)”; első rövidítés data:183.
- [ ] Popularitás-alapvonal: legalább egy mondat a 2.5-ben (kutatási rés).
- [ ] GraphRAG (plan:80 használja): 2.4-ben egy mondat, vagy a táblából magyarázattal.
- [ ] „Támadási gráf”: itt elvetett módszer; a felületi elem neve „az eredmény gráfja” (VII.4).
- [ ] „Szekvencia-modell” csak az általános módszerosztály neve (lit:231, 308).

## 3. Adatforrások és adatmodell (data.tex)
- [ ] A 2.3-ból átkerül: RDF vs. tulajdonsággráf, és miért tulajdonsággráf (a kapcsolatoknak is vannak tulajdonságai); a gráf csak adatforrás, a számítás memóriában fut (1–2 mondat a gráf-adatmodell szakaszban).
- [ ] „Kill chain” (data:328) → az ATT&CK taktikáinak sorrendje (VII.3).
- [ ] MERGE (Cypher), data:333 → egy félmondat.
- [ ] Riasztás tagjei: data:409 használja, data:580 (3.5.2) magyarázza → előrehivatkozás.
- [ ] Rokon incidensek: data:231 használja, data:255–259 magyarázza → előrehivatkozás.
- [ ] ATLAS: data:198 → data:183-ban kibontva.
- [ ] CTID (data:171), EDR (data:580) kibontása.
- [ ] Szivárgás: data:258 körülírja, de nem nevezi meg; findings:53 már a nevén hívja → itt
  vagy az 5.1.1-ben megnevezni.
- [ ] 230 minta (174+56) vs. 235 csoport+kampány (178+57), data:101–102, 501, 537 → a 3.4.1-ben
  megmagyarázni, hová lett 5 objektum.
- [ ] A profilok időbeli hiányossága („főleg a támadás elejét tartalmazzák”, plan:253–254)
  adatállítás → a 3.4.2-be (ott data:510–515 más indokot ír).
- [ ] „Szekvenciamodell” (data:465, 591, 619) → sorrend-modell.
- [ ] „Elmulasztott” (data:440) → kimaradt.
- [ ] „Attack Flow korpusz/gyűjtemény” (data:44, 171, 190) → Attack Flow-korpusz.
- [ ] Platformszűrés említése (data:437–438, sec:plan:platform) → kikerül (VII.6).
- [ ] Hibás hivatkozás: data:416 → sec:plan:knn; az egyeztetés a sec:plan:formal-ban van.
- [ ] STIX újbóli kibontása (data:73) → törölni.

## 4. Tervezés és megvalósítás (plan.tex)
- [ ] A 2.4-ből átkerül a RAG megvalósítása (a keresés 15 jelöltet ad, a modell csak közülük választhat, a séma csak érvényes azonosítót enged) → 4.5.
- [ ] Követelmény-azonosítók F1–F7 → K1–K7 (VII.1).
- [ ] „Kill chain” (plan:47) → az ATT&CK taktikáinak sorrendje (VII.3).
- [ ] „Támadási gráf” a felület leírásában (plan:41, 47) → az eredmény gráfja (VII.4).
- [ ] Kritikus védekezési pontok: plan:42 használja, plan:427 magyarázza → előrehivatkozás.
- [ ] GraphRAG (plan:80), MCP-szerver (plan:82): magyarázat vagy lábjegyzet (VII.6).
- [ ] IDF: a jelöléstábla (plan:220–221) előbb használja, mint plan:305 kibontja; az idf(t)
  képlete sehol → 4.3.2-ben képlet.
- [ ] Szülő-súly: plan:286 rögzített „fél súlyt” ír, findings:96 paraméterként kezeli →
  egységesen paraméter a jelöléstáblában.
- [ ] Leave-one-out: plan:388 használja, findings:45 magyarázza → előrehivatkozás; ráadásul a
  γ-választás leírása („leave-one-out során 0,5”) tárgyilag ellenőrizendő.
- [ ] „Futó példa”: plan:547–548 ábrafelirat hivatkozik rá, a szövegben nincs (a
  peldaincidens.tex nincs \input-olva) → a 4.1.1-ben bemutatni.
- [ ] A technikafelismerés folyamata a 4.5-ben szinte csak ábra; szövegben először
  findings:260 → a 4.5-ben szövegesen (felbontás, keresés, kiválasztás, bizonyosság,
  javaslatok, visszaesés); a c(o) (plan:264) és a findings:292 „javaslatok” erre épít.
- [ ] A felismerés ábrája (fig:plan:extraction) szövegben nincs hivatkozva.
- [ ] „SOC-analyst” (plan:31) → SOC-elemző.
- [ ] Kibontatlan: REST API (plan:139), GDPR (plan:122), MCP (plan:82), JSON (felismeres ábra).
- [ ] „Flow”, „Flow-korpusz” (plan:356, 364, 366) → Attack Flow-korpusz.
- [ ] „Felismert” a megfigyelt helyett (plan:148, architektura ábra) → megfigyelt.
- [ ] Architektúraábra: a „Memóriabeli mintatár” felirat a sorrend-adatot és a mitigációkat is
  ide sorolja → a mintatár csak a profilok (VII.5).
- [ ] coverage(m) és J(m): plan:421 „jelölt mitigációk”, plan:230 „lefedett jelöltek”; a képlet
  technikákon összegez → pontosítani.
- [ ] Hibás hivatkozások: plan:80, 95 → sec:res:ext:blind (az 5.2.3-ban nincs vak értékelés);
  plan:435 → sec:plan:hybrid (a „taktika nem időrend” a sec:plan:sequence-ben és a
  sec:res:tactic-ban van); követelménytábla → sec:plan:tags, sec:plan:language (üres),
  sec:impl:api, sec:impl:ui (helyőrző), sec:plan:platform; plan:19 → sec:impl:ai (üres).

## 5. Kiértékelés (findings.tex)
- [ ] Kísérletszámozás bevezetése (1–11, F1–F12) az 5. fejezet elején (VII.2); a 2., 3., 4.
  és 9. kísérlet a szövegben nem szerepel.
- [ ] Vak tippelés: findings:99 használja, findings:153 magyarázza → első használatnál.
- [ ] CI: findings:163 „[95% CI]”, sehol nincs a konfidencia-intervallumhoz kötve.
- [ ] Szülő-súly (findings:96) → a 4. fejezettel egyeztetni.
- [ ] Szivárgás két jelentése: findings:53 (teszt–tanítás átfedés) vs. findings:454 (a modell
  tanítóadata) → az utóbbi: a modell előzetes ismerete.
- [ ] Alapvonal két jelentése: popularitás (rangsor) vs. statikus lista (mitigáció,
  findings:222) → egyértelműsíteni.
- [ ] coverage@k vs. coverage(m) → egy mondat a különbségről az 5.1.4-ben.
- [ ] „Jelölt” két jelentése (a felismerés 15 jelöltje vs. a rangsor jelöltjei) → keresési
  jelölt / jelölt.
- [ ] Embedding újbóli definíciója (findings:319) → törölni, hivatkozni a 2.4-re.
- [ ] „Valós mód (flow)” (kiertekeles_modok ábra) vs. „flow mód” → egységesen.
- [ ] F8 (vak értékelés) bekezdés hiányzik, pedig a sec:res:ext:blind-ra hivatkoznak.

## 6. Összegzés (sum.tex)
- (Az átolvasás nem talált külön pontot; a fejezetközi egyeztetésnél ellenőrizendő.)

## Függelék (sim.tex)
- [ ] hit@1, hit@5, „Család”, „Pontosság” oszlopok (sim:89, 102, 128) → a feliratokban
  megmagyarázni.
- [ ] „Háttér-mintatár” (sim:58) → mintatár.

## Egységes elnevezések (2026. 11. 25-én elfogadva, a standard V. pontjába átvezetve)

| Fogalom | Javaslat |
|---|---|
| a saját modell | sorrend-modell (a „szekvencia-modell” csak az általános módszerosztály) |
| a nem észlelt, korábbi lépés | kimaradt lépés |
| a bemenet technikái | megfigyelt (a „felismert” csak a felismerés kimenetére) |
| az adathalmaz | Attack Flow-korpusz |
| a mitigáció pontszáma vs. a metrika | lefedettség, coverage(m) vs. coverage@k |
| a jelölt | a felismerésnél keresési jelölt, a rangsornál jelölt |
| a szivárgás | szivárgás (teszt–tanítás átfedés) vs. a modell előzetes ismerete |
| az embedding | embedding-modell (első említéskor: beágyazás, angolul embedding) |
