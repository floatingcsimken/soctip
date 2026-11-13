# ADR 0003 – Lokális LLM: Ollama + Qwen 2.5

**Státusz:** elfogadva, módosítva (F4–F7, F9. kísérlet: jelenleg `qwen3:4b-instruct-2507` és
`qwen3-embedding:0.6b`)

## Kontextus

A problémafelvetés egyik eleme a felhős AI-megoldások költsége és adatbiztonsági
kockázata. Az Ollama a fejlesztői gépen elérhető.

## Döntés

- **Generatív modell:** `qwen2.5:7b` Ollamán keresztül.
- **Embedding modell:** `nomic-embed-text` Ollamán keresztül.
- Mindkettő egy **cserélhető interfész** mögött, hogy később felhős modell is
  bekapcsolható legyen (B3 összehasonlítás).
- A kisebb modell pontatlanságát ellensúlyozza, hogy a felismerés csak létező ATT&CK
  azonosítókat fogadhat el, és embedding-alapú keresés egészíti ki.

## Módosítás – embedding modell (F4–F5. kísérlet)

A `nomic-embed-text` főleg angol szövegen tanult: magyar bemeneten a keresés fele olyan jó volt,
mint angolon, amit eddig a fordító lépés takart el. A mért összevetés alapján az embedding modell
**`qwen3-embedding:0.6b`** (többnyelvű, 639 MB): angolul és magyarul is a legjobb keresést adta.
A gyorsítótár modellenként külön fájl, így a modell visszacserélhető.

## Módosítás – generatív modell (F6–F7. kísérlet)

Négy modell összevetése a technika-felismerésen (magyar készlet, 60 eset): a `qwen3:8b` és a
Foundation-Sec-8B szignifikánsan jobb a `qwen2.5:7b`-nél, egymástól nem különböznek; a
**`qwen3:4b-instruct-2507`** ezektől nem mutathatóan rosszabb, de 1,7-szer gyorsabb. Mivel a
modell a magyarázó szerep elvetése után csak felismerést végez (ADR 0002), a generatív modell a
`qwen3:4b-instruct-2507`. Egy többnyelvű alternatíva (`gemma3:4b`) sem volt jobb (F9).

## Kiegészítés – felhős összevetés (F10. kísérlet)

A cserélhető interfész mögé két felhős kliens került (Anthropic Messages API, OpenRouter), a
szolgáltató a `CHAT_PROVIDER` beállítással választható. Öt felhős modell a lokális 4B-s modellnél
7–10 esettel (60-ból) többször találta el a helyes technikát, és 4–8-szor gyorsabb volt; ez a
tendencia következetes, de többszörös összehasonlításra korrigálva 60 eseten nem szignifikáns, a
költség pedig elhanyagolható (legfeljebb fél cent elemzésenként). A döntés nem változik: az
alapértelmezés lokális, mert a felhős mód az incidensleírást külső szolgáltatóhoz küldené; a
felhős mód ott kapcsolható be, ahol ez megengedett.

## Kiegészítés – választás a felületen (ADR 0006)

A felhős modell már nem a `.env`-ben, az egész backendre kapcsolható be, hanem a felületen,
felismerésenként választható; az alapértelmezés továbbra is a lokális modell, és felhős modellnél a
felület figyelmeztet, hogy a szöveg a szolgáltatóhoz kerül.

## Alternatívák

- Felhős modell (pl. Claude, GPT): pontosabb, de ellentmond a problémafelvetésnek; az F10 óta
  opcionálisan bekapcsolható.
- `llama3.2` (3B, már telepítve): gyorsabb, de gyengébb strukturált kimenetben.
