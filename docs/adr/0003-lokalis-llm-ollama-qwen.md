# ADR 0003 – Lokális LLM: Ollama + Qwen 2.5

**Státusz:** elfogadva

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

## Alternatívák

- Felhős modell (pl. Claude, GPT): pontosabb, de ellentmond a problémafelvetésnek.
- `llama3.2` (3B, már telepítve): gyorsabb, de gyengébb strukturált kimenetben.
