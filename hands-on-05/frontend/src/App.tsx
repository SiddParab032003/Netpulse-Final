import { useEffect, useState } from 'react'
import { Activity, ArrowDownRight, ArrowUpRight, Boxes, CircleAlert, Network, RefreshCw, Router, Server, Waypoints } from 'lucide-react'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

type LoadState = 'loading' | 'ready' | 'error'

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false
  const device = value as Record<string, unknown>
  return typeof device.device_id === 'string'
    && typeof device.name === 'string'
    && typeof device.ip_address === 'string'
    && ['router', 'switch', 'server'].includes(String(device.device_type))
    && ['online', 'offline'].includes(String(device.status))
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [state, setState] = useState<LoadState>('loading')
  const [revision, setRevision] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setState('loading')
    fetch('/devices', { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error('Unable to load devices')
        const data: unknown = await response.json()
        if (!Array.isArray(data) || !data.every(isDevice)) throw new Error('Invalid device response')
        setDevices(data)
        setUpdatedAt(new Date())
        setState('ready')
      })
      .catch(() => {
        if (!controller.signal.aborted) setState('error')
      })
    return () => controller.abort()
  }, [revision])

  const online = devices.filter((device) => device.status === 'online').length
  const offline = devices.filter((device) => device.status === 'offline').length
  const stats = [
    { label: 'Total devices', value: devices.length, icon: Boxes, tone: 'total', note: 'In inventory' },
    { label: 'Online devices', value: online, icon: ArrowUpRight, tone: 'online', note: 'Reported online' },
    { label: 'Offline devices', value: offline, icon: ArrowDownRight, tone: 'offline', note: 'Reported offline' },
  ]

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <a className="brand" href="/" aria-label="NetPulse home">
            <span className="brand-mark"><Activity size={21} strokeWidth={2.2} /></span>
            <span>NetPulse</span><span className="brand-divider" /><span className="brand-context">Operations</span>
          </a>
          <div className="connection"><span className={`connection-dot ${state}`} />{state === 'ready' ? 'Connected' : state === 'error' ? 'Unavailable' : 'Connecting'}</div>
        </div>
      </header>

      <main className="workspace">
        <div className="page-heading">
          <div>
            <div className="eyebrow"><Network size={14} /> Network overview <span>/</span> Inventory</div>
            <h1>NetPulse<span className="heading-period">.</span></h1>
            <p className="page-subtitle">Your network, at a glance.</p>
          </div>
          <div className="heading-actions">
            {updatedAt && state === 'ready' && <span className="updated">Updated {updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>}
            <button className="refresh-button" type="button" title="Refresh inventory" aria-label="Refresh inventory" onClick={() => setRevision((value) => value + 1)} disabled={state === 'loading'}><RefreshCw size={17} /></button>
          </div>
        </div>

        <section className="overview" aria-label="Device overview" aria-busy={state === 'loading'}>
          {stats.map(({ label, value, icon: Icon, tone, note }, index) => (
            <article className={`stat stat-${tone}`} key={label} style={{ animationDelay: `${index * 70}ms` }}>
              <div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={18} /></span></div>
              <div className="stat-value">{state === 'ready' ? value.toString().padStart(2, '0') : '--'}</div>
              <div className="stat-note"><span className="stat-indicator" />{note}</div>
            </article>
          ))}
        </section>

        <section className="inventory" aria-labelledby="inventory-title" aria-busy={state === 'loading'}>
          <div className="inventory-heading">
            <div><div className="section-kicker">REGISTERED ASSETS</div><h2 id="inventory-title">All devices <span>{state === 'ready' ? devices.length : '--'}</span></h2></div>
            <span className="inventory-caption">NETWORK INVENTORY</span>
          </div>

          <div className="table-region" aria-live="polite">
            {state === 'loading' && <div className="table-state"><RefreshCw className="loading-icon" size={20} /><span>Loading devices...</span></div>}
            {state === 'error' && <div className="table-state error-state"><CircleAlert size={20} /><strong>Unable to load devices</strong><button type="button" onClick={() => setRevision((value) => value + 1)}>Try again</button></div>}
            {state === 'ready' && devices.length === 0 && <div className="table-state"><Network size={22} /><strong>No devices registered</strong></div>}
            {state === 'ready' && devices.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead><tr><th scope="col">Device</th><th scope="col">Device ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
                  <tbody>{devices.map((device) => {
                    const Icon = device.device_type === 'router' ? Router : device.device_type === 'switch' ? Waypoints : Server
                    return <tr key={device.device_id}>
                      <td><div className="device-name"><span className="device-icon"><Icon size={17} /></span><span>{device.name}</span></div></td>
                      <td className="device-id">{device.device_id}</td>
                      <td className="device-type">{device.device_type}</td>
                      <td className="ip-address">{device.ip_address}</td>
                      <td><span className={`status status-${device.status}`}><span />{device.status}</span></td>
                    </tr>
                  })}</tbody>
                </table>
              </div>
            )}
          </div>
          <div className="inventory-footer"><span>NetPulse / Device inventory</span><span>{state === 'ready' ? `${devices.length} ${devices.length === 1 ? 'device' : 'devices'}` : ' '}</span></div>
        </section>
        <footer className="page-footer"><span>NETPULSE</span><span>Network operations</span></footer>
      </main>
    </div>
  )
}

export default App