# Tervezési megfontolások és buktatók

Azok a kérdések, amelyekre a fejlesztés közben figyelni kellett: mi volt a probléma, hogyan
kezeltük, és hol látható a megoldás. A mérési eredmények a [kísérleti naplóban](experiments.md),
az architekturális döntések az [ADR-ekben](adr/) vannak.

## 1. Adat

| Probléma | Kezelés | Hol |
|---|---|---|
| Az ATT&CK STIX visszavont (`revoked`) és elavult (`deprecated`) objektumokat is tartalmaz; a rájuk mutató kapcsolatok hamis mintákat adnának. | Az import kiszűri őket a rájuk mutató kapcsolatokkal együtt. | [attack_import.py](../backend/app/ingest/attack_import.py) |
| A taktikák sorrendje nem az objektumokban, hanem a mátrixban van; az új ATT&CK-verzióban a *Defense Evasion* helyett *Stealth* és *Defense Impairment* szerepel. | A sorrendet a mátrix `tactic_refs` listájából olvassuk, így verzióváltáskor is helyes. | [attack_import.py](../backend/app/ingest/attack_import.py) |
| A szoftverek (malware, tool) technika-listái eszköz-képességek, nem támadói viselkedések; mintaként felhígítanák a mintatárat. | A mintatár csak csoportokból és kampányokból áll; a szoftverek csak dúsításként, kisebb súllyal számítanak. | [ADR 0004](adr/0004-memoriabeli-szamitas.md) |
| A csoportprofilok csak a nyilvánosan jelentett viselkedést tartalmazzák, ezért hiányosak. | A csoport által használt szoftverek technikái kisebb súllyal (0,25) beépülnek a profilba. | [patterns.py](../backend/app/analysis/patterns.py), 4. kísérlet |
| Az ATT&CK-ban nincs sorrend: a profilok halmazok. | A MITRE CTID Attack Flow valós incidensei adják a sorrend-adatot. | [attack_flow_import.py](../backend/app/ingest/attack_flow_import.py) |
| Az Attack Flow két fájlformátumot használ (`technique_id`, illetve újabban `ttp`); az első verzió csak az egyiket ismerte, így 4 incidens csendben kimaradt. | Mindkét formátum támogatott, teszttel. Tanulság: az importnál mindig ellenőrizni kell, *mi* maradt ki és *miért*. | [attack_flow_import.py](../backend/app/ingest/attack_flow_import.py) |
| Az Attack Flow diagramok, nem listák: a lépések sorrendje a nyilakból következik, és lehetnek benne körök, operátorok (AND/OR) és eszköz-csomópontok is. | Topologikus rendezés a nyilak alapján, körnél és döntetlennél a diagram elrendezése dönt; az operátorokon és az ismeretlen technikájú lépéseken át a lánc nem szakad meg. | [attack_flow_import.py](../backend/app/ingest/attack_flow_import.py) |
| Az Attack Flow régebbi technika-azonosítókat is használ. | A STIX `revoked-by` láncain keresztül leképezzük őket a mai azonosítókra. | [attack_flow_import.py](../backend/app/ingest/attack_flow_import.py) |
| Két Attack Flow incidens a MITRE ATLAS (MI-rendszerek elleni támadások) technikáit használja, egy pedig bemutató diagram. | Kimaradnak; a napló jelzi, melyik és miért. | 7. kísérlet |
| A letöltött adat idővel változik, így az eredmények nem lennének megismételhetők. Az ATT&CK importja eleinte a mindenkori legfrissebb fájlt töltötte le. | Az Attack Flow egy konkrét commitra, az ATT&CK a v20.0 kiadásra van rögzítve; betöltéskor a kód ellenőrzi a fájlban lévő verziót. Az eddig használt fájl bájtra azonos a hivatalos v20.0-val (SHA-256), így minden korábbi eredmény erre a verzióra vonatkozik. | [config.py](../backend/app/config.py), [attack_import.py](../backend/app/ingest/attack_import.py) |

## 2. Kiértékelési módszertan

| Probléma | Kezelés | Hol |
|---|---|---|
| A recall@10 félrevezető: egy 43 rejtett technikás mintánál a tökéletes rendszer is legfeljebb 0,23-at érhet el. | Minden mérés mellett a lehetséges maximum (`max_recall@k`) is szerepel; a P@10 jobban értelmezhető. | 1. kísérlet, [evaluate.py](../backend/evaluation/evaluate.py) |
| A popularitás nagyon erős alapvonal, mert néhány technikát szinte minden támadó használ; a P@10 elfedi, hogy a modell tud-e *jellegzetes* tippet adni. | Külön metrika a nem triviális (nem a 20 leggyakoribb) technikákra: nP@10, nR@10. | 3. kísérlet |
| Ha egy altechnika (T1558.003) megfigyelt, a szülőjét (T1558) a rendszer szándékosan nem javasolja – ha a szülő a „megoldókulcsban” maradna, olyan találatot kérnénk számon, amit a modell sosem adhat. | A rejtett halmazból a megfigyelt technikák szülői is kimaradnak. | [evaluate.py](../backend/evaluation/evaluate.py) |
| A szoftverekkel dúsított profilokból a „megoldókulcs” is dúsulna, ami csalás lenne. | A rejtett technikák mindig csak a minta *saját* technikáiból állnak. | 4. kísérlet |
| Egy „majdnem jó” tipp (pl. cmd a PowerShell helyett) a pontos metrikában teljes tévedésnek számít, holott az analystnek hasznos. | Kiegészítő metrika technika-család szinten. | 7. kísérlet |
| Alacsony eredménynél nem világos, hogy a modell rossz, vagy az adat nem fedi le a választ. | Lefedettség-ellenőrzés: a valós incidensek rejtett technikáinak csak 1,8%-a hiányzik a mintatárból. | 7. kísérlet |
| A paraméter-söprésben a legjobb k (40) a rács szélén volt – ilyenkor nem tudható, hogy a valódi optimum nincs-e még kijjebb. | Dokumentált korlát; a k-n túli vizsgálat továbbfejlesztési lehetőség. | 2. kísérlet |
| Ha a paramétereket ugyanazokon az adatokon hangoljuk, amelyeken mérünk, túl optimista számot kapunk. | Hangolás a 0–2. seeden, jelentés a 100–104. seeden; valós incidenseknél beágyazott (leave-one-out) kiválasztás. | 2., 8. kísérlet |
| A véletlen felosztások közötti szórás akkora volt, mint a módszerek közötti különbségek egy része. | Több seed, szórás minden számnál; valós incidenseknél páros bootstrap konfidencia-intervallum. | 5., 8. kísérlet |
| Egy alapértelmezett érték megváltoztatása (szoftver-súly) csendben az alapvonalat is megváltoztatta, így a javulás egy részét tévesen a modellnek tulajdonítottuk. | Helyesbítés a naplóban; a kiértékelésben minden módszer explicit adja meg a beállításait. | 4. kísérlet helyesbítése, [evaluate.py](../backend/evaluation/evaluate.py) |
| **Szivárgás:** ha egy valós incidens kampányként vagy attribuált csoportként a mintatárban is szerepel, a modell „ismeri a választ”. | Kézzel összeállított, nyilvános attribúción alapuló tábla; a teszt idejére ezek a minták kimaradnak. Az automatikus egyeztetés nem működött (a technika-átfedés és a névegyezés is téves eredményt adott). | [flow_leakage.py](../backend/evaluation/flow_leakage.py) |
| **Szivárgás az incidensek között:** több Attack Flow ugyanazt az incidenst vagy szereplőt írja le (3 Conti, 3 CISA AA22-138B, 2 FIN13, 2 Turla, Cobalt Kitty + OceanLotus). | Rokon incidens-csoportok; a sorrend-modell tanításából a teljes csoport kimarad. | [flow_leakage.py](../backend/evaluation/flow_leakage.py) |
| A szimulált „korai” mód a taktikák sorrendjére épül, ami nem valódi idővonal. | Valós sorrendű kiértékelés (`flow` mód) az Attack Flow incidenseken. | 7. kísérlet |
| 38 valós incidens kevés; a determinisztikus futás ±0 szórása hamis biztonságot ad. | Bootstrap konfidencia-intervallum; a dolgozatban korlátként kezelendő. | 8. kísérlet |
| A felismerés mérésénél az Attack Flow leírásai néha szó szerint tartalmazzák a technika azonosítóját, ami egy valós logban nem lenne ott. | Az azonosítókat a mérés előtt kitöröljük a szövegből. | [extraction_eval.py](../backend/evaluation/extraction_eval.py) |
| Néhány mérés ideiglenes szkripttel készült (9. kísérlet, a 10. kísérlet páros összevetése), az LLM-es futások esetenkénti eredménye pedig csak a terminálban látszott – ezek így nem voltak ellenőrizhetők. | A két mérés bekerült a mérő szkriptekbe (`--filter-platforms`, `mitigation_eval`), és a naplóban közölt számokat adja vissza. Az esetenkénti eredmények naplói a repóban vannak, a páros tesztek ezekből újraszámolhatók (`compare_runs`). | [meresek.md](meresek.md) |
| A felismerés mérésénél minden leíráshoz csak egy címke tartozik, holott egy leírás több viselkedést is tartalmazhat. | A pontosság (precision) ezért alsó becslés; így is jelentjük. | [extraction_eval.py](../backend/evaluation/extraction_eval.py) |

## 3. Modellezési döntések

| Probléma | Kezelés | Hol |
|---|---|---|
| Egy LLM által adott rangsor nem mérhető és nem megismételhető. | A rangsort saját, determinisztikus algoritmus adja; az LLM csak technikát ismer fel (a magyarázó szerep az F8. kísérlet után kikerült). | [ADR 0002](adr/0002-rangsor-sajat-algoritmus-graphrag.md) |
| A lift szerinti rendezés a ritka technikák zaját nagyítja fel. | A lift csak magyarázó érték marad. | 3. kísérlet |
| A rangsor és a felület közös számot használ, de más célra: a rangsor sorrendet ad, a felület valószínűséget mutat. | Külön `score` (rendezési kulcs) és `probability` (megjelenített becslés); a rendezés finomítása sosem torzítja a kijelzett valószínűséget. | [ranking.py](../backend/app/analysis/ranking.py) |
| A kritikus mitigációkat a *következő* vagy a *kimaradt* lépések alapján érdemes számolni? | Először a következő lépések alapján számoltuk – ez a mérésen rosszabb volt egy statikus listánál, mert a fázis-felosztás az ATT&CK taktika-sorrendjén alapul, ami nem idővonal. Most minden jelölt számít. Tanulság: egy korábbi mérés tanulságát (6. kísérlet) minden olyan helyen érvényesíteni kell, ahol ugyanaz a feltevés szerepel. | [service.py](../backend/app/service.py), 10. kísérlet |
| A „várhatóan blokkolt lépések száma” definíció szerint a teljes eloszlásra vett összeg, de a kód csak a top 20 jelöltet összegezte. | A teljes eloszlás számít; a felület a legvalószínűbb lefedett technikákat mutatja elöl. | [mitigation.py](../backend/app/analysis/mitigation.py), 10. kísérlet |
| Egy állítás (pl. „a rendszer jó védekezési pontokat javasol”) csak akkor védhető, ha mértük. | Külön mérés a mitigációkra, statikus és popularitás-alapvonallal. | 10. kísérlet |
| A koszinusz-hasonlóság a kis profilú mintákat részesíti előnyben. | Ismert, dokumentált tulajdonság; a hibrid modell részben kiegyenlíti. | 2., 5. kísérlet |
| Az ATT&CK taktika-sorrendje nem idővonal (a C2 a gyakorlatban korán jön), így a taktikai közelség-súlyozás ront. | Kikapcsolva maradt; a valódi sorrendet az Attack Flow-ból tanuljuk. | 6. kísérlet |
| A „mi következik közvetlenül” eloszlás (összege 1) nem keverhető az előfordulási valószínűséggel. | A sorrend-modell azt becsüli, mi következik *valamikor később* – ez azonos skálájú. | [sequence.py](../backend/app/analysis/sequence.py) |
| A technika-párok túl ritkák (848 átmenetből 791 különböző pár, ebből 742 csak egyetlen incidensben fordul elő). | Háromszintű visszalépés: technika → technika-család → taktika. | [sequence.py](../backend/app/analysis/sequence.py) |
| A sorrend-modell a későbbi lépéseket becsüli, ezért a „kimaradt” (korábbi) lépéseknél nem ideális. | Ismert korlát; továbbfejlesztés: fordított irányú modell. | 8. kísérlet |
| Az automatikusan kikövetkeztetett platform túl tág ahhoz, hogy szűrjön. | A platformszűrés felhasználói beállítás. | 9. kísérlet |

## 4. Technika-felismerés (LLM)

| Probléma | Kezelés | Hol |
|---|---|---|
| Egy 7B-s modell megbízhatatlanul emlékszik a ~700 technika-azonosítóra. | „Keresd meg, aztán válassz”: embedding-keresés ad jelöltlistát, az LLM csak abból választhat (JSON-séma `enum`), és a választ ellenőrizzük. | [extractor.py](../backend/app/extraction/extractor.py) |
| A bemenet magyar is lehet, az első embedding modell viszont főleg angol szövegen tanult. | Az LLM először angolra fordít, és egyszerű szavakkal, ATT&CK-kifejezések nélkül írja le a lépéseket (F3); a keresés ezekkel és az eredeti szöveggel is fut. Az embedding modell azóta többnyelvű, de magyar bemenetnél a fordító lépés így is javít (F5). | [extractor.py](../backend/app/extraction/extractor.py) |
| Több viselkedést leíró szöveg egyetlen embeddingbe olvad, így egyik technikához sem hasonlít igazán. | Az LLM külön kifejezésekre bontja a viselkedéseket, mindegyikre külön keresés fut, és a jelöltlista felváltva veszi a találatokat, hogy egy viselkedés se szoruljon ki. | [extractor.py](../backend/app/extraction/extractor.py), F2. kísérlet |
| A felbontás egy LLM-hívással több lépést jelentene, ami CPU-n drága. | A felbontás a korábbi összefoglaló helyére lépett, így a hívások száma (2) és a medián idő nem változott. | F2. kísérlet |
| Hosszú mérés közben a gép alvó állapotba mehet, ami egy-egy kérést órákig elhúz és torzítja az átlagot. | Medián idő jelentése; hosszú mérés előtt az alvó állapotot érdemes kikapcsolni. | F2. kísérlet |
| Egy prompt-változtatás az egyik példán (magyar SPN-leírás) javított, a mérőhalmazon viszont szignifikánsan rontott. | Egyedi példák alapján nem döntünk; minden változtatást a rögzített mintán mérünk. | F3. kísérlet |
| A mérőhalmaz angol, szakmai szövegekből áll, a fő felhasználási eset viszont a magyar, pontatlan leírás. | Magyar mérőkészlet: 60 eset hű fordítással, 32 pontatlan változattal, azonos címkékkel (páros összevetés). | F4. kísérlet |
| Az angol-központú embedding gyengeségét a fordító lépés eltakarta: a magyar keresés fordítás nélkül feleannyira volt jó. | Minden komponenst külön is mérni kell (itt: keresés LLM nélkül), nem csak a teljes folyamatot. Többnyelvű embedding (`qwen3-embedding`). | F4. kísérlet |
| A keresés szignifikáns javulása a teljes folyamatban nem jelent meg: a szűk keresztmetszet áthelyeződött a kiválasztó modellre. | A következő fejlesztés a kiválasztó modell; a végső összevetésekhez nagyobb minta (60 eset). | F5. kísérlet |
| Embedding-modell cseréjekor a gyorsítótár felülíródott volna, és a modellek más előtagokat várnak. | Modellenkénti gyorsítótár-fájl és modellenkénti előtagok. | [index.py](../backend/app/extraction/index.py) |
| Ugyanarra a szövegre két böngészőből más felismerés jött: az Ollama a párhuzamos kéréseket közös kötegben számolja, ami apró numerikus eltérést okoz. | Az Ollama-kérések sorba állítva, fix seed-del futnak. | [llm.py](../backend/app/llm.py) |
| Az LLM-es mérések lassúak, ezért csak mintán futnak; kis mintán a különbség lehet véletlen. | Mindig ugyanaz a rögzített minta (páros összevetés) és egzakt McNemar-teszt. | F2. kísérlet |
| A modell CPU-n fut: egy felismerés a `qwen2.5:7b`-vel 80–90 s volt, a `qwen3:4b`-vel 30–70 s; az index első felépítése (eljárás-példákkal) 30–45 perc. Egy percig tartó, mozdulatlan kérésről a felhasználó azt hiszi, lefagyott. | Rövid promptok, a modell 30 percig a memóriában marad, az embeddingek gyorsítótárban. A felület eltelt időt és a folyamat aktuális lépését (fordítás → keresés → kiválasztás) mutatja; ezt a backend soronkénti JSON-folyamként küldi (`/api/extract/stream`). | [config.py](../backend/app/config.py), [index.py](../backend/app/extraction/index.py) |
| Az LLM nem mindig elérhető, vagy hibás választ ad. | Visszaesés a keresés legjobb találataira, ezt a válasz jelzi; az elemzés LLM nélkül is működik. | [extractor.py](../backend/app/extraction/extractor.py), [service.py](../backend/app/service.py) |
| A lokális modellek magyar szövegalkotása gyenge: a magyarázatokat a vak értékelés mind elfogadhatatlannak találta, és percekig készültek. A promptok további hangolása csak tünetet kezelne. | A szabad szöveges magyarázat kikerült; az indoklás strukturált adatként jelenik meg, az LLM csak strukturált kimenetet ad (felismerés), a szöveges indoklását a felület nem mutatja. | F8. kísérlet, [ADR 0002](adr/0002-rangsor-sajat-algoritmus-graphrag.md) |
| Nyelvi minőséget a fejlesztő nem tud megbízhatóan megítélni egy nem anyanyelvi nyelven, és a saját rendszerét elfogultan látja. | Vak összehasonlítás anyanyelvi értékelővel: a szövegek véletlen sorrendben, a modell neve nélkül; a kulcs külön fájlban. | F8. kísérlet |
| A kisebb modell (4B) kevésbé pontosnak tűnhet, de a gyorsasága a használhatóságot döntően javítja. | Mérés: nem mutathatóan rosszabb, 1,7-szer gyorsabb – ezt választottuk. | F7. kísérlet |
| A felismerés tévedhet. | A felület mindig mutatja a közeli javaslatokat is, a lista szerkeszthető (F2). | [requirements.md](requirements.md) |

## 5. Környezet és eszközök

| Probléma | Kezelés | Hol |
|---|---|---|
| Windowson a `localhost` először IPv6-on próbálkozik, ez kérésenként ~2 s késést okoz. | Mindenhol `127.0.0.1` (Ollama, Neo4j, fejlesztői proxy). A Neo4j-kapcsolat sokáig `localhost` maradt, ezt csak a kódátnézés találta meg. | [config.py](../backend/app/config.py) |
| A Neo4j a Docker alapbeállításával minden hálózati interfészen elérhető volt, alapértelmezett jelszóval; egy SOC-eszköz adatbázisa ne legyen elérhető a helyi hálózatról. | A portok csak a `127.0.0.1`-en nyílnak meg. | [docker-compose.yml](../docker-compose.yml) |
| **DNS rebinding:** egy rosszindulatú weboldal a saját domainjét a `127.0.0.1`-re irányíthatja, és így a böngészőből a CORS-védelmet megkerülve hívhatja a helyi API-t. Beírt adatot nem lophat el, mert az API semmit nem tárol, de a szolgáltatást használhatná. | Az API csak a `127.0.0.1` és a `localhost` Host fejlécre válaszol, másra 400-zal; a Vite fejlesztői szerver eleve ugyanígy szűr (403). | [main.py](../backend/app/api/main.py), [config.py](../backend/app/config.py) |
| A beírt szöveg a böngészőben nyílt szövegként van; ha idegen kód kerülne az oldalba (pl. XSS), elküldhetné. Az elkódolás nem segítene: a gépelés nyílt szövegben történik, és a kulcs is ugyanabban az oldalban lenne. A rosszindulatú bővítmények és a billentyűnaplózók ellen weboldal nem tud védekezni. | *Content-Security-Policy*: szkript, stílus és kérés csak a saját címről; az inline szkriptek egyenként, tartalom-hash alapján engedélyezettek (`unsafe-inline` nélkül), az oldal keretbe nem ágyazható. Ellenőrizve böngészőben: az oldal működik, egy bejuttatott kód kérése és képes „jeladója” tiltva. Nem tiltja: hogy a kód egy linkkel elnavigáljon (ezt a CSP nem fedi le). A React amúgy is semlegesíti a kiírt szöveget, `innerHTML` nincs a kódban. | [csp.ts](../frontend/csp.ts) |
| Vegyes sorvégek: a git Windowson CRLF-re alakít, a Python `csv` modulja CRLF-et ír, a többi fájl LF; minden commitnál figyelmeztetés jött, és egész fájlos diffek fenyegettek. | `.gitattributes`: mindenhol LF; a mérő szkriptek is LF-fel írnak. | [.gitattributes](../.gitattributes), [results_io.py](../backend/evaluation/results_io.py) |
| Az Attack Flow repó Windowson nem klónozható teljesen (túl hosszú fájlnevek). | Csak a `corpus` mappát töltjük le, a GitHub API-n keresztül. | – |
| Python 3.14-re nem minden ATT&CK-könyvtár kompatibilis. | Saját, egyszerű STIX-parser. | – |
| A Neo4j tájékoztató üzenetei elárasztják a naplót. | A kapcsolat csak a figyelmeztetéseket és hibákat mutatja. | – |
| A modellek 30 percig a memóriában maradnak (gyors felület); modell-összevetéskor így három ~5–6 GB-os modell halmozódott fel 16 GB RAM-on, a gép lapozott, és minden kérés időtúllépéssel elbukott (az első vak összevetés eredménytelen lett). | A mérő szkriptek modellváltáskor kiveszik a memóriából a nem használt modelleket; mérés alatt a backend-szerver nem fut. | [llm.py](../backend/app/llm.py) |
| A Windows PowerShell 5.1 a `Set-Content -Encoding utf8` paranccsal BOM-mal ment; a BOM-os `package.json`-t a Vite nem tudja beolvasni, és a fájl újraírása a BOM-ot megőrizte. | Konfigurációs fájlokat nem PowerShell-lel írunk; ha mégis, akkor BOM nélküli UTF-8-ként (`UTF8Encoding($false)`), és bájtszinten ellenőrizzük. | – |
| A VS Code nem a projekt környezetét használja, ezért hiányzó csomagokat jelez. | *Python: Select Interpreter* → `backend\.venv\Scripts\python.exe`. | – |
