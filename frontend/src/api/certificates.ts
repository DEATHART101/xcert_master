import client from './client'

export interface Certificate {
  id: number
  domain: string
  san_domains: string | null
  status: string
  issuer: string | null
  serial_number: string | null
  issued_at: string | null
  expire_at: string | null
  auto_renew: boolean
  renew_days: number
  key_type: string
  key_size: number
  dns_provider_id: number
  acme_account_id: number | null
  created_at: string
  updated_at: string
}

export interface CertificateListResponse {
  total: number
  items: Certificate[]
}

export interface CertificateCreate {
  domain: string
  san_domains?: string[]
  dns_provider_id: number
  acme_account_id?: number
  auto_renew?: boolean
  renew_days?: number
  key_size?: number
}

export interface CertificateUpdate {
  dns_provider_id?: number
  auto_renew?: boolean
  renew_days?: number
}

export interface PushResult {
  listener_id: number
  listener_name: string
  status: string
  message: string
}

export const certificatesApi = {
  list(params?: { skip?: number; limit?: number; status_filter?: string; dns_provider_id?: number; domain?: string }) {
    return client.get<CertificateListResponse>('/certificates', { params })
  },
  get(id: number) {
    return client.get<Certificate>(`/certificates/${id}`)
  },
  create(data: CertificateCreate) {
    return client.post<Certificate>('/certificates', data)
  },
  update(id: number, data: CertificateUpdate) {
    return client.put<Certificate>(`/certificates/${id}`, data)
  },
  delete(id: number) {
    return client.delete(`/certificates/${id}`)
  },
  renew(id: number) {
    return client.post<Certificate>(`/certificates/${id}/renew`)
  },
  download(id: number) {
    return client.get(`/certificates/${id}/download`, { responseType: 'blob' })
  },
  push(id: number) {
    return client.post<{ message: string; results: PushResult[] }>(`/certificates/${id}/push`)
  },
}
