import { groupItems, selectedPlatforms, toggle } from '../environment'
import type { EnvironmentItem } from '../types'

interface Props {
  items: EnvironmentItem[]
  selected: string[]
  onChange: (selected: string[]) => void
}

/** Optional: the products and systems of the analyst's environment. */
export function EnvironmentPicker({ items, selected, onChange }: Props) {
  const platforms = selectedPlatforms(items, selected)

  return (
    <details className="environment" open={selected.length > 0}>
      <summary>
        Környezet (opcionális){selected.length > 0 && <span className="muted small"> – {selected.length} kiválasztva</span>}
      </summary>
      <p className="muted small">
        Ha tudod, milyen rendszereken történt, jelöld be. A többi rendszer technikái kimaradnak a
        felismerésből és a javaslatokból, a termékneveket pedig a felismerő modell is megkapja.
      </p>
      {groupItems(items).map((group) => (
        <fieldset key={group.label} className="platform-group">
          <legend className="small muted">{group.label}</legend>
          <div className="chips">
            {group.items.map((i) => (
              <label key={i.id} className={`chip ${selected.includes(i.id) ? 'chip-on' : ''}`}>
                <input type="checkbox" checked={selected.includes(i.id)} onChange={() => onChange(toggle(selected, i.id))} />
                {i.label}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      {selected.length > 0 && (
        <div className="row">
          <span className="muted small">ATT&amp;CK-platformok: {platforms.join(', ')}</span>
          <button type="button" className="secondary small" onClick={() => onChange([])}>
            Nincs szűrés
          </button>
        </div>
      )}
    </details>
  )
}
