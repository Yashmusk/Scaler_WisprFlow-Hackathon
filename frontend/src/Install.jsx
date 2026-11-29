import { useEffect, useState } from 'react'

// "Download the app" = install Bolona as an app from the browser (works on Android, desktop Chrome/Edge, iPhone via Share).
let deferred = null
if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); deferred = e; window.dispatchEvent(new Event('bolona-installable')) })
}

function useInstall() {
  const [can, setCan] = useState(!!deferred)
  const [installed, setInstalled] = useState(() => matchMedia('(display-mode: standalone)').matches)
  useEffect(() => {
    const a = () => setCan(true)
    const b = () => { setInstalled(true); setCan(false) }
    window.addEventListener('bolona-installable', a)
    window.addEventListener('appinstalled', b)
    return () => { window.removeEventListener('bolona-installable', a); window.removeEventListener('appinstalled', b) }
  }, [])
  const install = async () => {
    if (!deferred) return
    deferred.prompt()
    await deferred.userChoice
    deferred = null
    setCan(false)
  }
  return { can, installed, install }
}

export default function InstallCard({ what = 'Bolona' }) {
  const { can, installed, install } = useInstall()
  return (
    <div className="card soft install">
      <h3>📲 Download the {what} app</h3>
      {installed ? <p>✅ Already installed on this device.</p> : can ? (
        <button className="btn btn-primary big" onClick={install}>📲 Install {what}</button>
      ) : (
        <p className="sub">
          <b>Android (Chrome):</b> ⋮ menu → <i>Install app</i>. <b>iPhone (Safari):</b> Share → <i>Add to Home Screen</i>.
          <b> Laptop (Chrome/Edge):</b> install icon in the address bar.
        </p>
      )}
      <p className="fine">It installs like a normal app with its own icon. Installing needs the site to be opened over https (or localhost).</p>
    </div>
  )
}
