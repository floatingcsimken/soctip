# ADR 0005 – Technika-felismerés: felbontás, keresés, kiválasztás

**Státusz:** elfogadva (a jelenlegi változat az F1–F9. kísérlet eredményeit tükrözi); kiegészítve:
angol szövegnél a felbontás nem fordít, a nyelvi modell kérésenként választható (ADR 0006, F11)

## Kontextus

A felhasználó szabad szöveget ad meg (bemásolt log, riasztás vagy saját, akár pontatlan, magyar
nyelvű leírás), amelyből ATT&CK technikákat kell felismerni. A nyelvi modell alapból lokálisan,
részben CPU-n fut (ADR 0003; felhős modell felismerésenként választható, ADR 0006), és
megbízhatatlanul emlékszik a ~700 technika-azonosítóra. A felismert technikákat
a felület automatikusan felveszi az elemzésbe, ezért a téves választás torzítja a rangsort; az
analyst a listát szerkesztheti, és a közeli javaslatokat egy kattintással felveheti.

## Döntés

Háromlépéses folyamat ([extractor.py](../../backend/app/extraction/extractor.py)):

1. **Felbontás:** a nyelvi modell legfeljebb 5 **egyszerű mondatban** leírja a lépéseket
   (eszköz, protokoll, célpont) – technika-megnevezés *nélkül*. Magyar szöveget előbb
   **lefordít** angolra; angol szövegnél a fordítás kimarad (ADR 0006, F11). JSON-séma köti a
   kimenetet.
2. **Keresés:** lépésenként, az eredeti szövegre és (magyar szövegnél) a fordításra külön
   embedding-keresés (`qwen3-embedding:0.6b`, többnyelvű) az index dokumentumai között. Az index a
   technikák leírásait és technikánként legfeljebb 5 ATT&CK **eljárás-példát** tartalmaz; egy
   technika a legjobban illeszkedő dokumentuma szerint pontozódik. A 15 jelölt felváltva kerül ki
   a keresésekből, hogy egy lépés se szoruljon ki. (Egy ideig a megadott környezet más platformú
   technikái nem lehettek jelöltek; a környezetválasztó 2026. 11. 18-án kikerült.)
3. **Kiválasztás:** a nyelvi modell a jelöltek közül választ, megbízhatósággal és egy legfeljebb
   12 szavas indoklással; a JSON-séma `enum`-ja csak jelölt-azonosítókat enged, és a választ
   ellenőrizzük is. A riasztás taktika-tagjei tippként kerülnek a promptba.

Ha a nyelvi modell nem elérhető vagy hibás választ ad, a keresés legjobb találatai jelennek
meg, jelölve. A felület a nem kiválasztott közeli jelölteket javaslatként mutatja. A modell rövid
indoklása idézetként, a modellnek tulajdonítva jelenik meg; más szabad szöveget a modell nem ír a
felhasználónak (ADR 0002, F8. kísérlet).

## Az út a jelenlegi változatig

| Kísérlet | Változtatás | Eredmény |
|---|---|---|
| F1 | kiindulás: egy összefoglaló → keresés → kiválasztás | a helyes technika a jelöltek ~52%-ában; pontos találat 10% |
| F2 | lépésenkénti felbontás és keresés | pontos találat 10% → 33% (p = 0,016) |
| F3 | egyszerű szavas felbontás fordítással + eljárás-példák | a magyar példán helyes; önmagában ront, eljárás-példákkal kiegyenlít |
| F4 | többnyelvű embedding (`qwen3-embedding:0.6b`) | magyar keresés recall@15: 0,25 → 0,52; angolul is a legjobb |
| F5, F7 | kell-e a felbontás? | elhagyása magyarul szignifikánsan ront (60 eset) – marad |
| F6, F7, F9 | nyelvi modellek (5 db) | `qwen3:4b-instruct`: nem mutathatóan rosszabb a nagyobbaknál, 1,7× gyorsabb |

## Alternatívák

- **A nyelvi modell fejből adja meg az azonosítókat:** kis modellnél gyakori a kitalált vagy rossz
  azonosító.
- **Csak embedding-keresés:** gyors, de pontatlan (hit@1 = 0,17, F1. kísérlet).
- **Egyetlen összefoglaló a felbontás helyett:** mérhetően rosszabb (F2. kísérlet).
- **ATT&CK-kifejezéses felbontás:** a kis modell rossz szakkifejezést választ (pl. „SPN-lekérdezés”
  → „exfiltration”); az illesztést a keresés jobban végzi (F3. kísérlet).
- **Felbontás nélkül (egy LLM-hívás):** kétszer gyorsabb, de magyar bemeneten szignifikánsan
  rosszabb (F7. kísérlet).
- **Felhős modell alapértelmezésként:** pontosabb, de a szöveget külső szolgáltatóhoz küldi, ami
  ellentmond a problémafelvetésnek (ADR 0003); ezért csak felismerésenként, kifejezett választással
  érhető el (ADR 0006).

## Következmények

Két LLM-hívás felismerésenként; a lokális modellel (részben CPU-n) kb. 30–70 s, felhős modellel kb.
10–20 s. A magyar 60 esetes
készleten a helyes technika az esetek 65%-ában látható az analystnek (kiválasztva vagy
javaslatként), a modell első választása 40%-ban helyes. A felület folyamatjelzőt mutat, és a
javaslatokból egy kattintással javítható a lista. Lokális, CPU-n futó modellel a további javulás
mozgástere kicsi (a 4–8B-s modellek között nincs szignifikáns különbség).
