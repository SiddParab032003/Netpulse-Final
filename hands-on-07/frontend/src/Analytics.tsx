import { useEffect, useState } from 'react'
import { CircleAlert, RefreshCw } from 'lucide-react'
import { getAnalytics, type DeviceAnalytics } from './api'

type Props = { revision: number }
type LoadState = 'loading' | 'ready' | 'error'

export default function Analytics({ revision }: Props) {
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [state, setState] = useState<LoadState>('loading')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setState('loading')
    getAnalytics(controller.signal)
      .then((data) => { setAnalytics(data); setState('ready') })
      .catch(() => { if (!controller.signal.aborted) setState('error') })
    return () => controller.abort()
  }, [revision, retry])

  return (
    <section className="analytics" aria-label="Network analytics" aria-busy={state === 'loading'}>
      {state === 'loading' && <div className="analytics-state" role="status"><RefreshCw className="loading-icon" size={17} /> Loading analytics...</div>}
      {state === 'error' && <div className="analytics-state error-state" role="alert"><CircleAlert size={18} /> Unable to load analytics <button type="button" onClick={() => setRetry((value) => value + 1)}>Try again</button></div>}
      {state === 'ready' && analytics && <div className="analytics-grid">
        <section className="analytics-section" aria-labelledby="device-analytics-title">
          <div className="analytics-heading"><div><div className="section-kicker">FLEET HEALTH</div><h2 id="device-analytics-title">Device analytics</h2></div><div className="chart-legend"><span><i className="legend-online" />Online</span><span><i className="legend-offline" />Offline</span></div></div>
          {analytics.total_devices === 0 ? <p className="analytics-empty">No devices registered</p> : <div className="type-bars">
            {analytics.device_types.map((group) => <div className="type-row" key={group.device_type}>
              <div className="type-row-label"><strong>{group.device_type}</strong><span>{group.total_devices} {group.total_devices === 1 ? 'device' : 'devices'}</span></div>
              <div className="stacked-bar" role="img" aria-label={`${group.device_type}: ${group.online_count} online, ${group.offline_count} offline`}>
                <span className="bar-online" style={{ width: `${group.total_devices ? group.online_count / group.total_devices * 100 : 0}%` }} />
                <span className="bar-offline" style={{ width: `${group.total_devices ? group.offline_count / group.total_devices * 100 : 0}%` }} />
              </div>
              <div className="type-row-counts"><span>{group.online_count} online</span><span>{group.offline_count} offline</span></div>
            </div>)}
          </div>}
        </section>
        <section className="analytics-section" aria-labelledby="alert-analytics-title">
          <div className="analytics-heading"><div><div className="section-kicker">ALERT ACTIVITY</div><h2 id="alert-analytics-title">Alert analytics</h2></div></div>
          <div className="alert-metrics"><div><strong>{analytics.total_alerts}</strong><span>Total alerts</span></div><div><strong>{analytics.repeated_alert_device_count}</strong><span>Devices with repeated alerts</span></div></div>
          <h3>Repeated-alert devices</h3>
          {analytics.repeated_alert_devices.length === 0 ? <p className="analytics-empty">No repeated alerts</p> : <div className="repeat-scroll"><table className="repeat-table"><thead><tr><th scope="col">Device</th><th scope="col">Device ID</th><th scope="col">Alerts</th></tr></thead><tbody>{analytics.repeated_alert_devices.map((device) => <tr key={device.device_id}><td>{device.name}</td><td className="device-id">{device.device_id}</td><td>{device.alert_count}</td></tr>)}</tbody></table></div>}
          <h3>Latest alerts</h3>
          {analytics.latest_alerts.length === 0 ? <p className="analytics-empty">No alerts recorded</p> : <div className="latest-alerts">{analytics.latest_alerts.map((alert) => <article className="latest-alert" key={alert.device_id}><div><strong>{alert.name}</strong><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></div><p>{alert.message}</p><span>{alert.device_id}</span></article>)}</div>}
        </section>
      </div>}
    </section>
  )
}