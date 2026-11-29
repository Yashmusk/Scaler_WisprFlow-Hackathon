import { useEffect, useState } from 'react'
import { api } from './api'
import Play from './Play'
import Teacher from './Teacher'

export default function App() {
  const [tab, setTab] = useState(location.hash === '#teacher' ? 'teacher' : 'play')
  const [mock, setMock] = useState(false)
  const [online, setOnline] = useState(true)

  useEffect(() => {
    api.health().then((h) => setMock(h.mock_mode)).catch(() => setOnline(false))
  }, [])

  const go = (t) => { setTab(t); location.hash = t === 'teacher' ? 'teacher' : '' }

  return (
    <div className="app">
      <header>
        <div className="brand">
          <img src="/icon.svg" alt="" width="34" height="34" />
          <div>
            <h1>बोली सेतु</h1>
            <small>Boli Setu · घर की बोली → स्कूल की भाषा</small>
          </div>
        </div>
        <nav>
          <button className={tab === 'play' ? 'active' : ''} onClick={() => go('play')}>🎮 Play</button>
          <button className={tab === 'teacher' ? 'active' : ''} onClick={() => go('teacher')}>📊 Teacher</button>
        </nav>
      </header>
      {!online && <div className="error">Backend not reachable — start it with <code>uvicorn app.main:app</code></div>}
      <main>{tab === 'play' ? <Play mock={mock} /> : <Teacher />}</main>
      <footer>Speech-to-text by Wispr Flow</footer>
    </div>
  )
}
