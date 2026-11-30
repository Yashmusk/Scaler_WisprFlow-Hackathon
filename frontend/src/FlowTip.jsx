import { useState } from 'react'
import Chintu from './Chintu'

// A one-time tip (per browser) suggesting Wispr Flow so people can speak instead of typing. It is optional:
// the microphone button works without it. Closing it either way remembers the choice.
export default function FlowTip({ id, title, body, get, ok }) {
  const key = `bolona.flowtip.${id}`
  const [open, setOpen] = useState(() => !localStorage.getItem(key))
  if (!open) return null
  const close = () => { localStorage.setItem(key, '1'); setOpen(false) }
  return (
    <div className="modal-back" role="dialog" aria-label={title}>
      <div className="modal card pop">
        <Chintu mood="happy" size={100} />
        <h2>{title}</h2>
        <p className="sub">{body}</p>
        <a className="btn btn-primary big" href="https://wisprflow.ai/downloads" target="_blank" rel="noopener noreferrer" onClick={close}>{get}</a>
        <button className="btn btn-ghost big" onClick={close}>{ok}</button>
      </div>
    </div>
  )
}
