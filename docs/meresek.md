# A mérések reprodukálása

Melyik kísérlet ([experiments.md](experiments.md)) melyik kódállapoton, melyik paranccsal
készült, és hol van a kimenete. A parancsok a `backend/` mappából futnak
(`.\.venv\Scripts\python -m ...`); a kimenetek a
[backend/evaluation/results/](../backend/evaluation/results/) alá kerülnek.

## Környezet

| Elem | Érték |
|---|---|
| Adat | MITRE ATT&CK Enterprise **v20.0** (rögzítve, betöltéskor ellenőrizve); Attack Flow commit `5c8bf4c` |
| Ollama | 0.40.5, CPU (AMD Ryzen 5 PRO 7530U, 16 GB RAM) |
| Nyelvi modellek (Ollama ID) | `qwen2.5:7b` 845dbda0ea48 · `qwen3:8b` 500a1f067a9f · `qwen3:4b-instruct-2507-q4_K_M` 0edcdef34593 · `gemma3:4b` 68ceab7e468a · `hf.co/gabriellarson/Foundation-Sec-8B-Instruct-GGUF:Q4_K_M` 8e2b560b2dbb |
| Embedding modellek | `nomic-embed-text` 0a109f422b47 · `bge-m3` 790764642607 · `qwen3-embedding:0.6b` ac6da0dfba84 |
| Determinizmus | rangsor: teljesen determinisztikus; LLM: `temperature = 0`, `seed = 0`, egyszerre egy kérés. Más CPU-n vagy Ollama-verzión az LLM-es eredmények kissé eltérhetnek. |

Egy korábbi kódállapot: `git checkout <commit>`, a mérés után `git checkout main`.

## Rangsor (1–11. kísérlet)

| Kísérlet | Commit | Parancs | Kimenet |
|---|---|---|---|
| 1. Alapvonalak | `74959d6` | `evaluation.evaluate --mode random` és `--mode early` | `ranking_{random,early}.csv`\* |
| 2. Paraméter-söprés | `4ba7f1e` | `evaluation.sweep --mode random` és `--mode early` | `sweep_{random,early}.csv` |
| 3. Lift, nem triviális metrikák | `794e39c` | `evaluation.evaluate --mode random\|early --fractions 0.25 1.0` | lásd a megjegyzést |
| 4. Szoftveres dúsítás | `3a5e3e8` | `evaluation.evaluate --mode random\|early --fractions 0.25 1.0` | `ranking_{random,early}.csv`\* |
| 5. Együttes előfordulás, hibrid | `91bf1c2` | hangolás: `--fractions 1.0 --first-seed 0 --tag tuning`; végleges: `--fractions 0.25 1.0 --seeds 5`; alapvonal: `--methods popularity_no_software --tag baseline` | `ranking_*_tuning.csv`, `ranking_*_baseline.csv` |
| 6. Taktikai közelség | `1a86adf` | `--mode random\|early --fractions 1.0 --first-seed 0 --tag proximity_tuning --methods popularity idf_cosine_knn cooccurrence hybrid knn_proximity_0.1 …` | `ranking_*_proximity_tuning.csv` |
| 7. Valós incidensek (`flow`) | `3a4bf36` | `--mode flow --fractions 0.25 1.0 --seeds 5`; szivárgással: `--keep-leaks --tag with_leaks` | `ranking_flow.csv`, `ranking_flow_with_leaks.csv` |
| 8. Sorrend-modell | `d7fd51b` | `--mode flow --fractions 1.0 --seeds 1 --methods popularity idf_cosine_knn cooccurrence hybrid hybrid_sequence_0.25 hybrid_sequence_0.5 hybrid_sequence_0.75 hybrid_sequence_0.9 hybrid_sequence_1.0 --tag sequence`; szimulált: `--mode random\|early --fractions 1.0 --seeds 3 --methods popularity hybrid hybrid_sequence_0.5 hybrid_sequence_0.75 --tag sequence` | `ranking_flow_sequence.csv`, `ranking_flow_sequence_ci.csv` (bootstrap + beágyazott γ), `ranking_{random,early}_sequence.csv`; kiegészítés (γ = 1 a szimulált módokban, jelenlegi commit): `--mode random\|early --fractions 1.0 --seeds 3 --methods popularity hybrid hybrid_sequence_0.5 hybrid_sequence_0.75 hybrid_sequence_1.0 --tag sequence_gamma1` → `ranking_{random,early}_sequence_gamma1.csv` |
| 9. Platformszűrés | jelenlegi | `--mode flow --fractions 1.0 --seeds 1 --methods hybrid hybrid_sequence_0.5`, egyszer `--filter-platforms`-szal, egyszer anélkül | csak a terminál |
| 10. Mitigációk | jelenlegi | `evaluation.mitigation_eval` (statikus és popularitás elleni páros összevetéssel) | `mitigation_flow.csv` |
| 12. Sorrend-modell ellenőrzése | jelenlegi | `evaluation.sequence_checks markov`, `calibration`, `phase`, `stats` | `sequence_markov.csv`, `calibration_flow.csv`, `phase_flow.csv` (a `stats` csak a terminálra ír) |
| 13. TIE módszere (WMF) | jelenlegi | `evaluation.wmf_baseline` | `wmf_flow.csv`, `wmf_flow.log` |
| 11. Mintatár mérete | jelenlegi | `--mode flow --fractions 0.1 0.25 0.5 1.0 --seeds 5 --methods popularity hybrid hybrid_sequence_0.5 --tag size`; `--mode early`, ugyanígy, `--seeds 3` | `ranking_flow_size.csv`, `ranking_flow_size_ci.csv`, `ranking_early_size.csv` |

\* Az azonos nevű kimenetet a későbbi futások felülírták; a fájl a legutóbbi futás eredménye. A
napló táblázatainak számai az adott kísérlet futásából valók, a fenti commiton reprodukálhatók.

A „jelenlegi” jelölésű sorok a mostani kódállapoton futnak. A 9. kísérlet kapcsolója és a 10.
kísérlet popularitás elleni összevetése később került a szkriptekbe; ellenőrizve, hogy a naplóban
közölt számokat pontosan visszaadják. A 10. kísérlet mérése a `8d13a47` commiton készült.

A dolgozat 8. és 11. kísérletből készült ábráit (`dokumentum/images/meret.tex`,
`sorrend_ci.tex`) az `evaluation.figures` állítja elő a fenti CSV-kből.

## Technika-felismerés (F1–F9. kísérlet)

Minden futás esetenkénti eredménye megvan a
[results/logs/](../backend/evaluation/results/logs/) alatt; a páros összevetések (McNemar) ebből
számolhatók újra:

```powershell
.\.venv\Scripts\python -m evaluation.compare_runs evaluation\results\logs\F1_full_baseline.log evaluation\results\logs\F2_full_decomposed.log
.\.venv\Scripts\python -m evaluation.compare_runs "evaluation\results\logs\F6_models.log:f6_qwen3-8b_hu60" "evaluation\results\logs\F7_speed_variants.log:f7_qwen3-4b_hu60_decompose"
```

Egy napló több futást is tartalmazhat: `napló.log:név` a `=== név ===` fejléc alatti, `napló.log#2`
a második futást választja. Az új futások esetenkénti eredményét a mérő szkript maga is elmenti
(`results/logs/extraction_full_<tag>.log`).

| Kísérlet | Commit | Parancs (`evaluation.extraction_eval ...`) | Napló |
|---|---|---|---|
| F1 keresés | `4fbce42` | `--stage retrieval --tag baseline` | `F1_retrieval_baseline.log` |
| F1 teljes folyamat | – | lásd a megjegyzést | `F1_full_baseline.log` |
| F2 | `4fbce42` | `--stage candidates --sample 30 --tag decomposed`; `--stage full --sample 30 --tag decomposed` | `F2_candidates_decomposed.log`, `F2_full_decomposed.log` |
| F3 | `bf3d6a7` | `--stage retrieval --procedures 5 --tag procedures5`; `--stage full --sample 30 --tag plain`; `--stage full --sample 30 --procedures 5 --tag plain_procedures5` | `F3_retrieval_procedures5.log`, `F3_full_plain_and_procedures5.log` (#1 egyszerű szavas, #2 eljárás-példákkal) |
| F4 | `8d13a47` | `--stage retrieval --embedding-model <modell> --cases en\|hu\|hu-vague` | `F4_retrieval_embeddings.log` |
| F5 | `8d13a47` | `--stage full --embedding-model qwen3-embedding:0.6b --cases hu\|en [--no-decompose]`; `--stage full --embedding-model nomic-embed-text --cases hu` | `F5_full_qwen3emb.log`, `F5_full_nomic_hu.log` |
| F6 | `c1b8e1f` | `--stage full --chat-model <modell> --cases hu --hu-all`; angol: `--cases en` | `F6_models.log` |
| F7 | `c1b8e1f` | `--stage full --chat-model qwen3:4b-instruct-2507-q4_K_M --cases hu --hu-all [--no-decompose]`; `--chat-model qwen3:8b --cases hu --hu-all --no-decompose` | `F7_speed_variants.log` |
| F8 | – | lásd a megjegyzést | `explanations_blind.md`, `explanations_key.json` |
| F9 | `e10829f` | `--stage full --chat-model gemma3:4b --cases hu --hu-all` | `F9_gemma3.log` |
| F10 lokális (8192 token) | jelenlegi | `--stage full --cases hu --hu-all --tag ctx8192_hu60` (alapbeállítás: `qwen3:4b`, `OLLAMA_NUM_CTX=8192`) | `extraction_full_ctx8192_hu60.log` |
| F10 felhős | jelenlegi | `--stage full --chat-provider openrouter --chat-model <modell> --cases hu --hu-all --tag f10_<modell>_hu60`; modellek: `qwen/qwen3-30b-a3b-instruct-2507`, `qwen/qwen3-235b-a22b-2507`, `anthropic/claude-haiku-5.5`, `anthropic/claude-sonnet-5.5`, `google/gemini-3.8-flash` | `extraction_full_f10_<modell>_hu60.log` |
| F11 előtte | `da76697` | `--stage full --cases en --tag f11_before_en` | `extraction_full_f11_before_en.log` |
| F11 utána | a nyelvi út commitja | `--stage full --cases en --tag f11_after_en` | `extraction_full_f11_after_en.log` |
| F12 közvetlen kérdezés | `e59916c` | `--stage full --direct` + angol: `--cases en --sample 60`, magyar: `--cases hu --hu-all`; `--tag f12_<modell>_direct_<en60\|hu60>`; a folyamat: ugyanez `--direct` nélkül, `--tag f12_<modell>_pipeline_...`; felhős modellekhez `--chat-provider openrouter --chat-model anthropic/claude-sonnet-5.5\|google/gemini-3.8-flash` | `extraction_full_f12_*.log`, `extraction_full_f12_*.csv` |
| F13 szivárgás a keresésben | jelenlegi | `python -m evaluation.retrieval_leakage` | `retrieval_leakage.csv`, `retrieval_leakage.log` |

Az F11 két futásának páros összevetése: `evaluation.compare_runs evaluation\results\logs\extraction_full_f11_before_en.log evaluation\results\logs\extraction_full_f11_after_en.log`.

Az F10 felhős futásaihoz `OPENROUTER_API_KEY` kell a gyökérkönyvtári `.env`-ben (git-ignorált). A
páros összevetés: `evaluation.compare_runs evaluation\results\logs\extraction_full_ctx8192_hu60.log evaluation\results\logs\extraction_full_f10_<modell>_hu60.log`.

## Amit nem lehet pontosan reprodukálni

- **3. kísérlet, lift szerinti rendezés:** a változatot a mérés után elvetettük, és a kódja a
  commit előtt kikerült; a számok csak a naplóban szerepelnek. A többi sor reprodukálható.
- **4. kísérlet, 0,5 és 1,0 szoftver-súly**, illetve **5. kísérlet, β = 1 és 4:** ezek a
  mérési változatok a döntés után kikerültek a módszerlistából; a megfelelő `RankingConfig`
  beállítással (`software_weight`, `cooccurrence_beta`) újra felvehetők.
- **F1 teljes folyamat:** a korábbi (egy összefoglalós) változat sosem került commitba; az
  esetenkénti eredmény a naplóban megvan, így a páros összevetés (F1 vs. F2) ellenőrizhető.
- **F8 vak összevetés:** a magyarázó modul a `8d13a47` commitban van, az összevető szkript
  nem került verziókövetésbe; a kimenet és a kulcs a repóban van.
- **F10 felhős futások:** nem teljesen determinisztikusak. A Claude 5.5-modellek nem fogadják el
  a `temperature`/`seed` paramétert, a Gemini 3.8 Flash gondolkodó módja nem kapcsolható ki, és
  az OpenRouter kérésenként más-más szolgáltatóhoz irányíthat; ismételt futás kissé eltérhet. A
  modellek idővel le is kerülhetnek a kínálatból.
- **Időadatok:** a gépet a mérések egy része alatt más feladatok is terhelték, egyszer alvó
  állapotba is került (F2); a mediánt jelentjük, de az idők csak tájékoztató jellegűek.
