export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type DeviceRegistration = Omit<Device, 'status'>
export type DeviceFilters = {
  search?: string
  status?: DeviceStatus
  device_type?: DeviceType
}

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message)
  }
}

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false
  const device = value as Record<string, unknown>
  return typeof device.device_id === 'string'
    && typeof device.name === 'string'
    && typeof device.ip_address === 'string'
    && ['router', 'switch', 'server'].includes(String(device.device_type))
    && ['online', 'offline'].includes(String(device.status))
}

export async function listDevices(signal: AbortSignal, filters: DeviceFilters = {}): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search) params.set('search', filters.search)
  if (filters.status) params.set('status', filters.status)
  if (filters.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  const response = await fetch(`/devices${query ? `?${query}` : ''}`, { signal })
  if (!response.ok) throw new ApiError('Unable to load devices.', response.status)
  const data: unknown = await response.json()
  if (!Array.isArray(data) || !data.every(isDevice)) throw new Error('Invalid device response')
  return data
}

export async function registerDevice(device: DeviceRegistration): Promise<void> {
  const response = await fetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) {
    if (response.status === 409) throw new ApiError('A device with this ID already exists.', response.status)
    if (response.status === 422) throw new ApiError('Check the device details and try again.', response.status)
    throw new ApiError('Unable to add the device. Please try again.', response.status)
  }
}