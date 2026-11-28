# A szakdolgozat egységes standardja

A dolgozat (`dokumentum/`) végső ellenőrzése ez alapján megy. Elfogadva: 2026. 11. 25.

## I. Felépítés

- Sorrend: címlap, témabejelentő, tartalomjegyzék → 1. Bevezetés → 2. Irodalmi áttekintés →
  3. Adatforrások és adatmodell → 4. A rendszer tervezése és megvalósítása → 5. Kiértékelés és
  eredmények → 6. Összegzés → Függelék → Irodalomjegyzék, ábrajegyzék, táblázatjegyzék.
- Üres jegyzék nem marad a dolgozatban (az algoritmus- és a kódjegyzék kikerül, amíg nincs
  algoritmus vagy kódrészlet).
- MI-nyilatkozat az ELTE IK előírása szerint.

**Terjedelem (2026. 11. 25.)**: a teljes PDF kb. **55 oldal** (a 2026. 11. 25-i fordítás 65
oldal). Mérés: `final` módú fordítás (a todók rejtve), a tartalomjegyzék oldalszámai alapján.

| Rész | Most (oldal) | Keret (oldal) |
|---|---|---|
| Címlap, tartalomjegyzék | 3 | 3 |
| 1. Bevezetés | 2 | 2 |
| 2. Irodalmi áttekintés | 8 | 6 |
| 3. Adatforrások és adatmodell | 14 | 10 |
| 4. Tervezés és megvalósítás | 14 | 12 |
| 5. Kiértékelés és eredmények | 12 (az 5.3 még hiányzik) | 11 |
| 6. Összegzés | 2 | 2 |
| A. függelék | 3 | 2 |
| Irodalomjegyzék, ábra- és táblázatjegyzék | 4 (forrás még nincs; üres algoritmus- és kódjegyzék +2) | 6–7 (kb. 25–30 forrással) |
| **Összesen** | **65** | **kb. 55** |

Minden fejezet lektorálása előtt: a fejezet mostani terjedelme a kerethez mérve, és
szakaszonként mi rövidíthető, vonható össze vagy kerülhet a függelékbe / ki.

## II. Szerkezet

**Fejezet**
1. Bevezető bekezdés (2–4 mondat): mit tárgyal, miért itt (kapcsolat az előző fejezethez), és a
   felépítése szakaszhivatkozásokkal.
2. Szakaszok.
3. Záró bekezdés cím nélkül (1–3 mondat): mit tudtunk meg, mire épít a következő fejezet.
   Kivétel: a 2. fejezet „Összegzés és kutatási rés” szakasza (érdemi tartalom).

**Szakasz, alszakasz**
- Cím után mindig szöveg jön; az alszakaszokra bomló szakasznak is van 1–3 mondatos bevezetője.
- Nincs egyetlen alszakasz (beolvad, vagy egy másikkal együtt kettő lesz).
- Legfeljebb `\subsection` mélység.
- Az első mondat megmondja, mit old meg / mutat be; az utolsó lezár vagy átvezet.

**Bekezdés**: egy gondolat, jellemzően 3–7 mondat; az első mondat az állítás.

**Kísérletek (4–5. fejezet)**
- Mindig: kérdés → próbálkozás → eredmény (számmal) → döntés (mi lett a rendszerben).
- Sikertelen változat semlegesen, magyarázkodás nélkül.
- A 4. fejezet a kész rendszert írja le, a döntést egy mondattal indokolja, és az 5. fejezetre
  hivatkozik; az 5. fejezet a mérést és a döntés történetét. Ugyanaz a szám nem szerepel
  részletesen mindkét helyen.

**Ábrák, táblázatok**
- Mindegyikre van szöveges hivatkozás, amely megmondja, mit kell látni rajta (nem ismétli a
  tartalmát).
- Felirat: táblázatnál felül, ábránál alul.
- Felirat felépítése: (1) főnévi cím, (2) egy-két mondat az olvasásáról (mértékegység,
  rövidítés, jelölés), (3) forrás vagy kísérletszám zárójelben. Önmagában is érthető.
- Félkövér: a választott / legjobb érték, a felirat megmondja.

## III. Belső hivatkozások

| Mire | Mondatban | Zárójelben |
|---|---|---|
| ábra | `\Az{\ref{fig:x}}.~ábra mutatja …` / `\az{\ref{fig:x}}.~ábrán` | `(\ref{fig:x}.~ábra)` |
| táblázat | `\az{\ref{tab:x}}.~táblázatban` | `(\ref{tab:x}.~táblázat)` |
| fejezet | `\az{\ref{ch:x}}.~fejezetben` | `(\ref{ch:x}.~fejezet)` |
| szakasz, alszakasz | `\az{\ref{sec:x}}.~szakaszban` | `(\ref{sec:x}.~szakasz)` |
| függelék | `\az{\ref{tab:app:x}}.~táblázat (függelék)` | `(\ref{tab:app:x}.~táblázat, függelék)` |
| kísérlet | – | `(6.~kísérlet)`, `(F4.~kísérlet)` |
| képlet | `\az{\eqref{eq:x}}~képlet` | `(\eqref{eq:x})` |

- Az `\az{}`/`\Az{}` írja ki a névelőt: elé nem kerül másik névelő.
- Szám után pont és `~`; a rag a főnévre kerül („ábrán”, „szakaszban”).
- „Fejezet” = 1. szint; „szakasz” = 2. és 3. szint („alfejezet”, „alszakasz” nem szerepel).
- Nincs „lásd” és „ld.”.
- Címkék: `ch:`, `sec:<fejezet>:…`, `fig:`, `tab:`, `eq:`; üres vagy felesleges címke törlendő.

**Mikor utalunk**: (1) a máshol kifejtett fogalomra vagy döntésre, újramagyarázás helyett;
(2) mérésen alapuló állításnál a mérésre; (3) korlátnál vagy továbbfejlesztésnél arra, ahol
kiderült. Bekezdésenként legfeljebb 2–3 utalás.

**Bevezetés használat előtt**: minden fogalom, rövidítés, jelölés, adat és eszköz ott vagy
korábban van bevezetve, ahol először használjuk; ha később kell, de egy korábbi fejezet
természetes helye, ott vezetjük be.

## IV. Források

- Forrás kell: idegen definíció és fogalom; adat és tudásbázis (verzióval / commit-tal);
  módszer (kNN, IDF, koszinusz, bootstrap, McNemar, Bonferroni, P@k, MRR); eszköz és modell első
  említéskor; minden nem saját mérésből származó tényállítás.
- Nem kell: saját mérés, saját rendszer leírása, általános informatikai tudás.
- Forma: `~\cite{kulcs}` a mondatvégi írásjel előtt; numerikus stílus.
- Bejegyzéstípus: `@article`, `@inproceedings`; `@online` `urldate`-tel; `@software` / `@online`
  verzióval; `@techreport` szabványhoz. A sablon példabejegyzései törlendők.
- A források helye: `dokumentum/elteikthesis.bib`.
- Menet: (1) jelölés: hol kell, és melyik állítást támasztja alá; (2) 2–3 javaslat, mindegyik
  webes kereséssel ellenőrizve (csak létező, megtalált forrás, linkkel); (3) a szerző ellenőriz
  és választ; (4) segítség a mondatba illesztéshez; (5) `.bib`-bejegyzés kérésre.

## V. Nyelv és forma

- Egyes szám első személy; múlt idő a mérésekre és döntésekre, jelen idő a rendszer és a
  fogalmak leírására.
- Terminológia:

| Fogalom | Használt alak | Kerülendő |
|---|---|---|
| szövegből technika felismerése | technikafelismerés | technika-felismerés |
| csoport- és kampányprofilok | mintatár | adatbázis, profiltár |
| valós incidensekből tanuló modell | sorrend-modell | szekvencia-modell |
| alapvonal | popularitás (alapvonal) | baseline |
| bootstrap-intervallum nem tartalmazza a 0-t | kimutatható | bizonyítható |
| p < 0,05 | szignifikáns | – |
| a bemenet technikái | megfigyelt technikák | felismert (ha nem a felismerésről van szó) |
| nyelvi modell | nyelvi modell; első említéskor nagy nyelvi modell (LLM) | AI, MI-modell |
| a saját sorrendből tanuló modell | sorrend-modell (csak a saját modell; az általános módszerek körülírással: „sorrendből tanuló módszerek, pl. Markov-lánc”; a 2.3.2 címe: Sorrend-alapú előrejelzés) | szekvencia-modell, szekvenciamodell |
| a nem észlelt, korábbi lépés | kimaradt lépés | elmulasztott |
| az adathalmaz | Attack Flow-korpusz | Attack Flow korpusz, gyűjtemény, Flow |
| a mitigáció pontszáma vs. a metrika | lefedettség, coverage(m) vs. coverage@k | – |
| a jelölt | a felismerésnél keresési jelölt, a rangsornál jelölt | – |
| a szivárgás | szivárgás (teszt–tanítás átfedés) vs. a modell előzetes ismerete | – |
| az embedding | embedding-modell (első említéskor: beágyazás, angolul embedding) | embeddingmodell |

**Szinonimák**: a fenti szakkifejezések nem cserélhetők szinonimára, mert az olvasó a más szót
más dolognak érti. A szóismétlés elkerülhető (1) egyértelmű rövid visszautalással („a modell”,
„ez a lépés”, „a korpusz”), ha csak egy dologra vonatkozhat; (2) névmással; (3) a mondat
átszerkesztésével (két mondat összevonása, alanyváltás). A nem szakkifejezésnek számító szavak
(igék, általános főnevek) szabadon változtathatók.

- Rövidítés: első említéskor kiírva, zárójelben a rövidítés.
- Számok: tizedesvessző (matekban `0{,}5`), ezres tagolás ötjegyűtől (`10\,000`, de `4484`), tartomány `4--10`, `45\%`, „1,7-szer”
  (a `×` csak táblázatban).
- `\texttt{}`: azonosítók (modell-tag, fájlnév, konfigurációs kulcs, API-végpont); sima szöveg:
  terméknevek és ATT&CK-azonosítók; idézőjel: `\enquote{}`.
- Kerülendő: kettős kötőszó („Mivel …, így”, „Bár …, de”), „amiben” (→ „amelyben”), mondatkezdő
  „Illetve”, nagykötőjel a „-e” előtt; vegyes felsorolás (vagy mind teljes mondat ponttal, vagy
  mind töredék pont nélkül).
- Olvashatóság: a gondolatmenet követhető legyen (miért → mit → mi lett), az elvont állítás
  mellé példa vagy szám kerüljön, és ne legyen egymás után sok szám magyarázat nélkül.

## VI. Generált szöveg jelölése

- A lektorálás válaszában külön lista soronként, legalább fél mondat hosszúságtól; a fájlba nem
  kerül jelölés. A szerző dönt: átírja, vagy az MI-nyilatkozatban jelzi.
- Biztosan generált (2026. 11. 25-i munkamenet): `tab:sum:answers` KK2–KK4 sora;
  `images/kozvetlen.tex` (táblázat és felirat).
- Valószínűleg generált (korábbi munkamenetek, ellenőrizendő): a generált ábrák és táblázatok
  feliratai (`figures.py` kimenetei: `sorrend_ci.tex`, `meret.tex`, `kiertekeles_modok.tex` stb.),
  táblázatcellák, todo-javaslattal szó szerint egyező mondatok; a meglévő `\todo{ai mondat}`
  jelölések.

## VII. Átfogó döntések (2026. 11. 25.)

1. A követelmények azonosítója **K1–K7** (és B1 marad), hogy ne ütközzön a felismerési
   kísérletek F1–F12 számozásával; a kutatási kérdések KK1–KK4.
2. A kísérletszámozást az 5. fejezet bevezetője vezeti be (rangsor: 1–11, felismerés:
   F1–F12, ugyanígy a reprodukálásban, A függelék).
3. „Kill chain” helyett: **az ATT&CK taktikáinak sorrendje**.
4. A felület gráfja: **az eredmény gráfja** / **gráfnézet** (a „támadási gráf” a 2. fejezetben
   egy elvetett módszer neve).
5. A mintatár csak a csoport- és kampányprofilokat jelenti; az architektúraábra ehhez igazodik.
6. Elvetett funkciók (platformszűrés, GraphRAG, MCP, generált magyarázat): a táblában
   „elvetve” maradhatnak, de a hivatkozás létező helyre mutat, a rövidítés meg van magyarázva,
   a platformszűrés szöveges említései kikerülnek. A fejezetnél vezetjük be, ahol tartunk.

A bevezetés nélkül használt fogalmak listája fejezetenként: `docs/dolgozat_bevezetesek.md`
(minden fejezet lektorálásakor átnézendő).

## VIII. A lektorálás menete

- Fejezetenként: (1) a fejezet professzionális íve (feladat, jó felépítés, mi tartozik máshova);
  (2) szerkezeti ellenőrzés (bevezető, zárás, sorrend, egyetlen alszakasz).
- Szakaszonként először a szakasz értelme és lényege a dolgozaton belül: mit kell elérnie, mire
  épít az előzőből, és mit készít elő a következő szakaszokban.
- Ezután bekezdésenként: mi nem kell oda (vagy máshová tartozik), mi hiányzik még, hogyan lesz
  jobb az íve, és hogyan kötődik az előtte és az utána álló bekezdéshez, hogy a szakasz egy
  koherens egész legyen.
- Minden javasolt változtatáshoz magyarázat tartozik: mi a gond a mostani szöveggel, és miért
  jobb a javaslat (melyik szabály, fogalom vagy kapcsolódás miatt), hogy a szerző értse, ne csak
  átvegye.
- Ha egy bekezdésben több dolgot kell változtatni (tartalom, sorrend, kötés), a bekezdés
  mondatonként végigmegy: mondatonként mit kell átadnia (mi az állítása, hová kerül a
  sorrendben), és miért. A mondatokat nem fogalmazom meg helyette, csak a tartalmukat és a
  szerepüket adom meg.
- Mondatonként mindig ugyanaz a felépítés, és a magyarázat és a kapcsolódás együtt szerepel,
  egyik sem helyettesíti a másikat: (1) a mostani szöveg; (2) mi a gond vele, és miért gond
  (mit ért félre az olvasó, melyik szabályt vagy fogalmat sérti); (3) mit kell átadnia, és miért
  ez kell ide; (4) kapcsolódás, és miért így.
- A mondatonkénti javaslatban a mondatok közti kapcsolódás is benne van: mondatonként mit vesz
  át az előzőből (visszautaló szó vagy kulcsszó), milyen a logikai viszonya hozzá (ok,
  következmény, ellentét, példa, kiegészítés – és melyik kötőszó fejezi ki), és mit ad tovább a
  következőnek. A végén a teljes bekezdés váza egyben, a mondatok sorrendjében, a kapcsolódó
  szavakkal, hogy a javaslat egy lépésben alkalmazható legyen.
- A bekezdés egységként számít: a mondatok szabadon átírhatók, összevonhatók, szétbonthatók és
  átrendezhetők, a szerző nem ragaszkodik a meglévő megfogalmazáshoz. A cél, hogy a mondatok
  együtt legyenek jók, nem az, hogy egyenként minél kevesebb változzon.
- A kapcsolódás nem lehet szomszédos mondatokban szó szerinti szóismétlés. Ahol a logikai
  kötőszó (ezért, viszont, ehhez) elég, ott nem kell ismételni. Ahol visszautalás kell, ott
  névmás, rövid visszautalás („az előbbi”, „ez a hiány”) vagy átszerkesztés (V. pont,
  szinonimák) a megoldás.
- Végül szakaszonként egy táblázatban, sorszámokkal: tárgyi hibák; hivatkozások (forma, hiányzó és
  lehetséges utalás); forráshelyek javaslattal; generált szöveg; nyelvi és formai eltérés; ív.
- A fájlokba csak kifejezett kérésre kerül módosítás.
- Sorrend: 1 → 6 → függelék, végül átfogó kör (fejezetek közti utalások, terminológia,
  irodalomjegyzék, ábra- és táblázatjegyzék).
