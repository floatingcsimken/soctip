import { PREPARATION, PRESETS, groupPlatforms, presetPlatforms, sameSet, toggleGroup } from '../platforms'

interface Props {
  platforms: string[]
  selected: string[]
  onChange: (selected: string[]) => void
}

export function PlatformFilter({ platforms, selected, onChange }: Props) {
  function toggle(platform: string) {
    onChange(
      selected.includes(platform) ? selected.filter((p) => p !== platform) : [...selected, platform],
    )
  }

  const presets = PRESETS.map((preset) => ({ ...preset, platforms: presetPlatforms(preset, platforms) })).filter(
    (preset) => preset.platforms.length > 0,
  )

  return (
    <section className="card">
      <h2>3. Környezet</h2>
      <p className="muted small">
        Ha tudod, milyen rendszerek érintettek, jelöld be – a többi platform technikái kimaradnak a
        tippek közül. Üresen hagyva nincs szűrés.
      </p>
      <div className="presets">
        <span className="muted small">Gyors választás:</span>
        {presets.map((preset) => (
          <button
            type="button"
            key={preset.label}
            className={`chip ${sameSet(preset.platforms, selected) ? 'chip-on' : ''}`}
            onClick={() => onChange(preset.platforms)}
          >
            {preset.label}
          </button>
        ))}
        {selected.length > 0 && (
          <button type="button" className="secondary small" onClick={() => onChange([])}>
            Nincs szűrés
          </button>
        )}
      </div>
      {groupPlatforms(platforms).map((group) => (
        <fieldset key={group.label} className="platform-group">
          <legend>
            <button
              type="button"
              className="link small"
              title="Az egész csoport be- vagy kikapcsolása"
              onClick={() => onChange(toggleGroup(selected, group.platforms))}
            >
              {group.label}
            </button>
          </legend>
          <div className="chips">
            {group.platforms.map((p) => (
              <label key={p} className={`chip ${selected.includes(p) ? 'chip-on' : ''}`}>
                <input type="checkbox" checked={selected.includes(p)} onChange={() => toggle(p)} />
                {p}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      {selected.length > 0 && !selected.includes(PREPARATION) && platforms.includes(PREPARATION) && (
        <p className="warning small">
          A PRE (felderítés, erőforrás-előkészítés) a támadó oldalán zajlik, nem a te rendszereiden: szűréskor
          érdemes bekapcsolva hagyni, különben ezek a lépések kimaradnak.
        </p>
      )}
    </section>
  )
}
