import client from './client'

export interface Listener {
  id: number
  certificate_id: number
  name: string
  listener_type: string
  ssh_host: string | null
  ssh_port: number
  ssh_user: string | null
  ssh_auth_type: string | null
  remote_cert_path: string | null
  remote_key_path: string | null
  remote_fullchain_path: string | null
  post_deploy_command: string | null
  webhook_url: string | null
  cdn_domains: string | null
  is_active: number
  last_deploy_at: string | null
  last_deploy_status: string | null
  last_deploy_message: string | null
  created_at: string
  updated_at: string
}

export interface ListenerListResponse {
  total: number
  items: Listener[]
}

export interface ListenerCreate {
  certificate_id: number
  name: string
  listener_type: string
  ssh_host?: string
  ssh_port?: number
  ssh_user?: string
  ssh_auth_type?: string
  ssh_password?: string
  ssh_private_key?: string
  remote_cert_path?: string
  remote_key_path?: string
  remote_fullchain_path?: string
  post_deploy_command?: string
  webhook_url?: string
  webhook_headers?: string
  cloud_secret_id?: string
  cloud_secret_key?: string
  cdn_domains?: string
}

export interface ListenerUpdate {
  certificate_id?: number
  name?: string
  ssh_host?: string
  ssh_port?: number
  ssh_user?: string
  ssh_auth_type?: string
  ssh_password?: string
  ssh_private_key?: string
  remote_cert_path?: string
  remote_key_path?: string
  remote_fullchain_path?: string
  post_deploy_command?: string
  webhook_url?: string
  webhook_headers?: string
  cloud_secret_id?: string
  cloud_secret_key?: string
  cdn_domains?: string
  is_active?: number
}

export const listenersApi = {
  list(params?: { skip?: number; limit?: number; certificate_id?: number }) {
    return client.get<ListenerListResponse>('/listeners', { params })
  },
  get(id: number) {
    return client.get<Listener>(`/listeners/${id}`)
  },
  create(data: ListenerCreate) {
    return client.post<Listener>('/listeners', data)
  },
  update(id: number, data: ListenerUpdate) {
    return client.put<Listener>(`/listeners/${id}`, data)
  },
  delete(id: number) {
    return client.delete(`/listeners/${id}`)
  },
  duplicate(id: number) {
    return client.post<Listener>(`/listeners/${id}/duplicate`)
  },
  test(id: number) {
    return client.post<{ success: boolean; message: string }>(`/listeners/${id}/test`)
  },
  push(id: number) {
    return client.post<{ success: boolean; message: string; details?: Record<string, unknown> }>(`/listeners/${id}/push`)
  },
}
