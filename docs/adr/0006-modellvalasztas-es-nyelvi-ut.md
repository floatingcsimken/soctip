# ADR 0006 – Modellválasztás kérésenként, nyelv szerinti feldolgozási út

**Státusz:** elfogadva (2026-11-13)

## Kontextus

- A felhős modellt eddig csak a `.env`-ben (`CHAT_PROVIDER`) lehetett bekapcsolni, az egész
  backendre, újraindítással. Az F10. kísérlet szerint a felhős modellek többször és gyorsabban
  ismernek fel, a lokális modell viszont a gépen tartja a szöveget: ez esetenként eldöntendő, nem
  telepítéskor.
- A felbontó lépés (ADR 0005) minden szöveget lefordított angolra, az angolt is. Angol szövegnél a
  modell így csak kimásolja a bemenetet, ami a lépés kimenetének nagyjából a fele: a lokális,
  részben CPU-n futó modellnél ez a leglassabb rész (a napló szerint egy rövid szövegnél is 10–15 s).
- A lokális modell magyar szövegen pontatlanabb (F7, F10); a magyar bemenetet mégsem szabad
  elutasítani, csak jelezni, hogy angolul gyorsabb és pontosabb.

## Döntés

- **Modellválasztás kérésenként:** a `/api/models` a lokális modellt és a beállított felhős
  modelleket adja vissza (`CLOUD_MODELS`, alapból OpenRouteren: Gemini 3.8 Flash, Claude Sonnet 5.5,
  Claude Opus 5.5); egy felhős modell csak akkor választható, ha a szolgáltató kulcsa megvan. A
  felismerés kérése megnevezi a modellt; a keresési index közös, csak a nyelvi modell cserélődik.
  A felület a választást a böngészőben megjegyzi, és felhős modellnél figyelmeztet, hogy a szöveg a
  szolgáltatóhoz kerül.
- **Nyelv szerinti út:** a backend egy egyszerű szabállyal (magyar ékezetes betűk és gyakori magyar
  szavak aránya) eldönti, magyar-e a szöveg. Magyar szövegnél a felbontás fordít, mint eddig; angolnál
  csak lépésekre bont, fordítás nélkül, és a keresés az eredeti szöveggel fut. Az út a nyelvtől
  függ, nem a modelltől. Kétes esetben (pl. magyar jegyzet angol logsorokkal) magyar: a fordító út az
  angolt is kezeli, fordítva nem.
- A felület ugyanezzel a szabállyal, gépelés közben jelzi a nyelvet; lokális modellnél magyar
  szövegre figyelmeztet, de engedi elküldeni. A két szabályt közös tesztesetek tartják egyezésben.

## Alternatívák

- Nyelvfelismerő könyvtár (pl. lingua): pontosabb rövid szövegen, de nagy függőség, és a két nyelv
  szétválasztásához a szabály elég; a döntés így átlátható és tesztelhető.
- Magyar szöveg tiltása lokális modellnél: egyszerűbb, de a felhasználó szerint a magyar bemenetet
  a lokális modellnek is fel kell dolgoznia, csak lassabban.
- A modell a `.env`-ben marad: egy beállítás az egész gépre, a felhasználó nem dönthet esetenként.

## Következmények

- Az angol út viselkedése megváltozott, ezért az angol mérőkészleten újra kellett mérni (F11. kísérlet,
  [experiments.md](../experiments.md)). A magyar út változatlan, de nem minden magyar szöveg jut
  rá: a magyar mérőkészletből 60-ból 1, a pontatlan változatból 32-ből 3 rövid, ékezetszegény esetet a
  szabály angolnak lát (F11, helyesbítés).
- A felhős mód többé nem rejtett beállítás: a felületen egy kattintás, ezért a figyelmeztetés kötelező
  része a felületnek. A korábbi globális `CHAT_PROVIDER` beállítás megszűnt, mert a „lokális” opciót
  figyelmeztetés nélkül felhős modellre irányíthatta volna.
- Ékezet nélkül írt, rövid magyar szöveget a szabály angolnak nézhet; ilyenkor a keresés a magyar
  eredetivel fut (a beágyazó modell többnyelvű, F4), csak a felbontó lépés nem fordít.
