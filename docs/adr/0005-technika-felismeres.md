# ADR 0005 – Technika-felismerés: felbontás, keresés, kiválasztás

**Státusz:** elfogadva

## Kontextus

A felhasználó szabad szöveget ad meg (bemásolt log, riasztás vagy saját, akár pontatlan,
magyar nyelvű leírás), amelyből ATT&CK technikákat kell felismerni. A lokális modell
(`qwen2.5:7b`, ADR 0003) CPU-n fut, és megbízhatatlanul emlékszik a ~700 technika-azonosítóra;
az embedding modell (`nomic-embed-text`) főleg angol szövegen tanult.

## Döntés

Háromlépéses folyamat ([extractor.py](../../backend/app/extraction/extractor.py)):

1. **Felbontás:** az LLM legfeljebb 5 rövid, angol, ATT&CK-terminológiájú kifejezésre bontja
   a szöveg viselkedéseit (JSON-séma).
2. **Keresés:** viselkedésenként és az eredeti szövegre külön embedding-keresés a technikák
   leírásai között; a 15 jelölt felváltva kerül ki a keresésekből.
3. **Kiválasztás:** az LLM a jelöltek közül választ, megbízhatósággal és indoklással; a
   JSON-séma `enum`-ja csak jelölt-azonosítókat enged, és a választ ellenőrizzük is.

Ha az LLM nem elérhető vagy hibás választ ad, a keresés legjobb találatai jelennek meg,
jelölve. A felület a nem kiválasztott közeli jelölteket javaslatként mutatja.

## Alternatívák

- **Az LLM fejből adja meg az azonosítókat:** kis modellnél gyakori a kitalált vagy rossz
  azonosító.
- **Csak embedding-keresés:** gyors, de pontatlan (hit@1 = 0,17, F1. kísérlet).
- **Egyetlen összefoglaló a felbontás helyett:** mérhetően rosszabb (pontos találat 0,10 vs.
  0,33, p = 0,016, F2. kísérlet).
- **Felhős modell:** pontosabb lenne, de ellentmond a problémafelvetésnek (ADR 0003).

## Következmények

Két LLM-hívás felismerésenként, CPU-n medián ~65 s; a felületen folyamatjelző kell. A szűk
keresztmetszet a keresés (a helyes technika a jelöltek ~47%-ában szerepel), ezért a
továbbfejlesztés iránya a keresési index gazdagítása.
