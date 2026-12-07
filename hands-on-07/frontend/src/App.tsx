import { useEffect, useRef, useState } from 'react'
import { Activity, ArrowDownRight, ArrowUpRight, Boxes, CircleAlert, Network, Plus, RefreshCw, Router, Search, Server, Waypoints } from 'lucide-react'
import { listDevices, type Device, type DeviceStatus, type DeviceType } from './api'
import DeviceForm from './DeviceForm'
import Analytics from './Analytics'

type LoadState = 'loading' | 'ready' | 'error'

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [state, setState] = useState<LoadState>('loading')
  const [revision, setRevision] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const addButton = useRef<HTMLButtonElement>(null)
  const wasFormOpen = useRef(false)
  const [success, setSuccess] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | ''>('')
  const [typeFilter, setTypeFilter] = useState<DeviceType | ''>('')
  const [filteredDevices, setFilteredDevices] = useState<Device[]>([])
  const [filterState, setFilterState] = useState<LoadState>('loading')
  const hasFilters = Boolean(search.trim() || statusFilter || typeFilter)

  useEffect(() => {
    if (wasFormOpen.current && !formOpen) addButton.current?.focus()
    wasFormOpen.current = formOpen
  }, [formOpen])

  useEffect(() => {
    const controller = new AbortController()
    setState('loading')
    listDevices(controller.signal)
      .then((data) => {
        setDevices(data)
        setUpdatedAt(new Date())
        setState('ready')
      })
      .catch(() => {
        if (!controller.signal.aborted) setState('error')
      })
    return () => controller.abort()
  }, [revision])

  useEffect(() => {
    if (!hasFilters) return
    const controller = new AbortController()
    setFilterState('loading')
    listDevices(controller.signal, {
      search: search.trim() || undefined,
      status: statusFilter || undefined,
      device_type: typeFilter || undefined,
    })
      .then((data) => {
        setFilteredDevices(data)
        setFilterState('ready')
      })
      .catch(() => {
        if (!controller.signal.aborted) setFilterState('error')
      })
    return () => controller.abort()
  }, [search, statusFilter, typeFilter, hasFilters, revision])

  const shownDevices = hasFilters ? filteredDevices : devices
  const shownState = hasFilters ? filterState : state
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
            <button ref={addButton} className="primary-button add-button" type="button" onClick={() => { setSuccess(''); setFormOpen(true) }}><Plus size={17} /> Add device</button>
          </div>
        </div>

        {success && <div className="success-message" role="status">{success} added to inventory.</div>}

        <section className="overview" aria-label="Device overview" aria-busy={state === 'loading'}>
          {stats.map(({ label, value, icon: Icon, tone, note }, index) => (
            <article className={`stat stat-${tone}`} key={label} style={{ animationDelay: `${index * 70}ms` }}>
              <div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={18} /></span></div>
              <div className="stat-value">{state === 'ready' ? value.toString().padStart(2, '0') : '--'}</div>
              <div className="stat-note"><span className="stat-indicator" />{note}</div>
            </article>
          ))}
        </section>

        <Analytics revision={revision} />

        <section className="inventory" aria-labelledby="inventory-title" aria-busy={shownState === 'loading'}>
          <div className="inventory-heading">
            <div><div className="section-kicker">REGISTERED ASSETS</div><h2 id="inventory-title">All devices <span>{shownState === 'ready' ? shownDevices.length : '--'}</span></h2></div>
            <span className="inventory-caption">NETWORK INVENTORY</span>
          </div>

          <div className="filter-bar">
            <label className="search-control"><span className="sr-only">Search devices</span><Search size={16} aria-hidden="true" /><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search devices" /></label>
            <label className="filter-control"><span>Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as DeviceStatus | '')}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
            <label className="filter-control"><span>Device type</span><select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value as DeviceType | '')}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
            <button type="button" className="clear-filters" disabled={!hasFilters} onClick={() => { setSearch(''); setStatusFilter(''); setTypeFilter('') }}>Clear filters</button>
          </div>

          <div className="table-region" aria-live="polite">
            {shownState === 'loading' && <div className="table-state"><RefreshCw className="loading-icon" size={20} /><span>Loading devices...</span></div>}
            {shownState === 'error' && <div className="table-state error-state"><CircleAlert size={20} /><strong>Unable to load devices</strong><button type="button" onClick={() => setRevision((value) => value + 1)}>Try again</button></div>}
            {shownState === 'ready' && shownDevices.length === 0 && <div className="table-state"><Network size={22} /><strong>{hasFilters ? 'No devices match your filters' : 'No devices registered'}</strong></div>}
            {shownState === 'ready' && shownDevices.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead><tr><th scope="col">Device</th><th scope="col">Device ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
                  <tbody>{shownDevices.map((device) => {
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
          <div className="inventory-footer"><span>NetPulse / Device inventory</span><span>{shownState === 'ready' ? `${shownDevices.length} ${shownDevices.length === 1 ? 'device' : 'devices'}` : ' '}</span></div>
        </section>
        <footer className="page-footer"><span>NETPULSE</span><span>Network operations</span></footer>
      </main>
      {formOpen && <DeviceForm onClose={() => setFormOpen(false)} onSuccess={(name) => { setFormOpen(false); setSuccess(name); setRevision((value) => value + 1) }} />}
    </div>
  )
}

export default App