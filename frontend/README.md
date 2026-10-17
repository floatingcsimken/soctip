# Frontend

React + TypeScript (Vite) felület a SOC TIP-hez. A backend REST API-ját használja
(`/api/...`, fejlesztéskor a Vite proxyzza a `http://127.0.0.1:8000` címre).

## Futtatás

```powershell
npm install
npm run dev      # http://127.0.0.1:5173 (a backendnek futnia kell)
```

## Ellenőrzés

```powershell
npm test         # vitest: a tiszta logika (lista-kezelés, formázás, gráf-elrendezés)
npm run lint     # oxlint
npx tsc -b       # típusellenőrzés
```

## Felépítés

- `src/App.tsx` – állapot; az elemzés minden módosításra automatikusan újrafut
- `src/components/` – bevitel, szerkeszthető technika-lista, platformszűrő, eredmények, gráf
- `src/graph.ts` – a kill-chain gráf elrendezése (tiszta függvény, tesztelve)
- `src/types.ts` – a backend `app/api/schemas.py` sémáinak tükre; a kettőt együtt kell módosítani
