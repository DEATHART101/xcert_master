import client from './client'

export interface DNSProvider {
  id: number
  name: string
  provider_type: string
  is_active: number
  created_at: string
  updated_at: string
}

export interface DNSProviderListResponse {
  total: number
  items: DNSProvider[]
}

export interface DNSProviderCreate {
  name: string
  provider_type: string
  access_key: string
  secret_key?: string
  config?: string
}

export interface DNSProviderUpdate {
  name?: string
  access_key?: string
  secret_key?: string
  config?: string
  is_active?: number
}

export const dnsProvidersApi = {
  list(params?: { skip?: number; limit?: number }) {
    return client.get<DNSProviderListResponse>('/dns-providers', { params })
  },
  get(id: number) {
    return client.get<DNSProvider>(`/dns-providers/${id}`)
  },
  create(data: DNSProviderCreate) {
    return client.post<DNSProvider>('/dns-providers', data)
  },
  update(id: number, data: DNSProviderUpdate) {
    return client.put<DNSProvider>(`/dns-providers/${id}`, data)
  },
  delete(id: number) {
    return client.delete(`/dns-providers/${id}`)
  },
  test(id: number, testDomain: string) {
    return client.post<{ success: boolean; message: string }>(`/dns-providers/${id}/test`, null, {
      params: { test_domain: testDomain },
    })
  },
  supportedTypes() {
    return client.get<{ types: string[] }>('/dns-providers/supported-types')
  },
}
