import { useEffect, useRef, useState, type FormEvent } from 'react'
import { X } from 'lucide-react'
import { ApiError, registerDevice, type DeviceType } from './api'

type Props = {
  onClose: () => void
  onSuccess: (name: string) => void
}

function isIPv4(value: string): boolean {
  const parts = value.split('.')
  return parts.length === 4 && parts.every((part) =>
    /^\d{1,3}$/.test(part) && (part.length === 1 || !part.startsWith('0')) && Number(part) <= 255,
  )
}

export default function DeviceForm({ onClose, onSuccess }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [deviceId, setDeviceId] = useState('')
  const [name, setName] = useState('')
  const [deviceType, setDeviceType] = useState<DeviceType | ''>('')
  const [ipAddress, setIpAddress] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    dialog.current?.showModal()
  }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!deviceId.trim() || !name.trim() || !deviceType || !ipAddress.trim()) {
      setError('Complete all fields before adding a device.')
      return
    }
    if (!isIPv4(ipAddress.trim())) {
      setError('Enter a valid IPv4 address, such as 192.168.80.10.')
      return
    }
    setError('')
    setSubmitting(true)
    try {
      await registerDevice({ device_id: deviceId.trim(), name: name.trim(), device_type: deviceType, ip_address: ipAddress.trim() })
      onSuccess(name.trim())
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : 'Could not connect to NetPulse. Please try again.')
      setSubmitting(false)
    }
  }

  return (
    <dialog ref={dialog} className="device-dialog" aria-labelledby="dialog-title" onClose={onClose} onCancel={(event) => { if (submitting) event.preventDefault() }} onKeyDown={(event) => { if (event.key === 'Escape') { event.preventDefault(); if (!submitting) onClose() } }}>
      <div className="dialog-heading">
        <div><div className="section-kicker">NETWORK INVENTORY</div><h2 id="dialog-title">Add device</h2></div>
        <button className="dialog-close" type="button" title="Close" aria-label="Close" disabled={submitting} onClick={onClose}><X size={19} /></button>
      </div>
      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          <label>Device ID<input autoFocus required value={deviceId} onChange={(event) => setDeviceId(event.target.value)} placeholder="RTR-106" autoComplete="off" /></label>
          <label>Device name<input required value={name} onChange={(event) => setName(event.target.value)} placeholder="Chennai-Edge-Router" autoComplete="off" /></label>
          <label>Device type<select required value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType | '')}><option value="" disabled>Select type</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
          <label>IP address<input required value={ipAddress} onChange={(event) => setIpAddress(event.target.value)} placeholder="192.168.80.10" inputMode="decimal" autoComplete="off" /></label>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="dialog-actions"><button className="secondary-button" type="button" disabled={submitting} onClick={onClose}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Adding...' : 'Add device'}</button></div>
      </form>
    </dialog>
  )
}