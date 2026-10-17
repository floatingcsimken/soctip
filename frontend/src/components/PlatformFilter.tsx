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

  return (
    <section className="card">
      <h2>3. Környezet</h2>
      <p className="muted small">
        Ha tudod, milyen rendszerek érintettek, jelöld be – a többi platform technikái kimaradnak a
        tippek közül. Üresen hagyva nincs szűrés.
      </p>
      <div className="chips">
        {platforms.map((p) => (
          <label key={p} className={`chip ${selected.includes(p) ? 'chip-on' : ''}`}>
            <input type="checkbox" checked={selected.includes(p)} onChange={() => toggle(p)} />
            {p}
          </label>
        ))}
      </div>
    </section>
  )
}
