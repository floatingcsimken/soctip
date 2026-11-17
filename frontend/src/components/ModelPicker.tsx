import { LOCAL_MODEL } from '../models'
import type { ModelOption } from '../types'

interface Props {
  options: ModelOption[]
  value: string
  onChange: (id: string) => void
  disabled?: boolean
}

/** Local model (the text stays on this machine) or a cloud model (faster, more accurate). */
export function ModelPicker({ options, value, onChange, disabled = false }: Props) {
  const cloud = options.filter((o) => o.cloud)
  const usableCloud = cloud.filter((o) => o.available)
  const selected = options.find((o) => o.id === value)
  const isCloud = selected?.cloud ?? false

  return (
    <fieldset className="model-picker" disabled={disabled}>
      <legend>Language model for the extraction</legend>
      <div className="row tight">
        <label className={`chip ${!isCloud ? 'chip-on' : ''}`}>
          <input type="radio" name="model-kind" checked={!isCloud} onChange={() => onChange(LOCAL_MODEL)} />
          Local – the text stays on this machine
        </label>
        <label className={`chip ${isCloud ? 'chip-on' : ''}`}>
          <input
            type="radio"
            name="model-kind"
            checked={isCloud}
            disabled={usableCloud.length === 0}
            onChange={() => onChange(usableCloud[0].id)}
          />
          Cloud
        </label>
        {isCloud && (
          <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Cloud model">
            {cloud.map((o) => (
              <option key={o.id} value={o.id} disabled={!o.available}>
                {o.available ? o.label : `${o.label} – ${o.reason}`}
              </option>
            ))}
          </select>
        )}
      </div>
      {isCloud && (
        <p className="warning small">
          The incident text is sent to the cloud provider. Send confidential data (names, internal
          addresses) only if your organisation allows it.
        </p>
      )}
      {cloud.length > 0 && usableCloud.length === 0 && (
        <p className="muted small">No cloud model can be chosen now: {cloud[0].reason}.</p>
      )}
    </fieldset>
  )
}
