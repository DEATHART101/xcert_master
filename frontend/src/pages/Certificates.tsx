import { useEffect, useState, useCallback, type Dispatch, type SetStateAction } from 'react'
import {
  Table, Button, Tag, Space, Modal, Form, Input, Select, InputNumber,
  Switch, message, Popconfirm, Card, Typography, Tooltip,
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, DownloadOutlined, SendOutlined, DeleteOutlined,
  EditOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { certificatesApi, Certificate, CertificateCreate } from '../api/certificates'
import { dnsProvidersApi, DNSProvider } from '../api/dnsProviders'

const statusColors: Record<string, string> = {
  active: 'green',
  pending: 'blue',
  processing: 'orange',
  expired: 'red',
  failed: 'red',
  revoked: 'volcano',
}

export default function Certificates() {
  const [loading, setLoading] = useState(false)
  const [certs, setCerts] = useState<Certificate[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [statusFilter, setStatusFilter] = useState<string>()
  const [providerFilter, setProviderFilter] = useState<number>()
  const [domainSearch, setDomainSearch] = useState<string>()
  const [modalOpen, setModalOpen] = useState(false)
  const [editModalOpen, setEditModalOpen] = useState(false)
  const [editingCert, setEditingCert] = useState<Certificate | null>(null)
  const [creating, setCreating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [togglingIds, setTogglingIds] = useState<number[]>([])
  const [renewingIds, setRenewingIds] = useState<number[]>([])
  const [downloadingIds, setDownloadingIds] = useState<number[]>([])
  const [pushingIds, setPushingIds] = useState<number[]>([])
  const [deletingIds, setDeletingIds] = useState<number[]>([])
  const [providers, setProviders] = useState<DNSProvider[]>([])
  const [form] = Form.useForm()
  const [editForm] = Form.useForm()

  const loadCerts = useCallback(async () => {
    setLoading(true)
    try {
      const res = await certificatesApi.list({
        skip: (page - 1) * pageSize,
        limit: pageSize,
        status_filter: statusFilter,
        dns_provider_id: providerFilter,
        domain: domainSearch,
      })
      setCerts(res.data.items)
      setTotal(res.data.total)
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [page, pageSize, statusFilter, providerFilter, domainSearch])

  const loadProviders = useCallback(async () => {
    try {
      const res = await dnsProvidersApi.list({ limit: 100 })
      setProviders(res.data.items)
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    loadCerts()
  }, [loadCerts])

  useEffect(() => {
    loadProviders()
  }, [loadProviders])

  const setRowLoading = (
    setter: Dispatch<SetStateAction<number[]>>,
    id: number,
    loading: boolean
  ) => {
    setter((ids) => {
      if (loading) return ids.includes(id) ? ids : [...ids, id]
      return ids.filter((rowId) => rowId !== id)
    })
  }

  const handleCreate = async (values: CertificateCreate & { san_domains_input?: string }) => {
    setCreating(true)
    try {
      const payload: CertificateCreate = {
        domain: values.domain,
        dns_provider_id: values.dns_provider_id,
        auto_renew: values.auto_renew ?? true,
        renew_days: values.renew_days ?? 5,
        key_size: values.key_size ?? 2048,
      }
      if (values.san_domains_input) {
        payload.san_domains = values.san_domains_input
          .split(/[,\n]/)
          .map((s: string) => s.trim())
          .filter(Boolean)
      }
      await certificatesApi.create(payload)
      message.success('Certificate creation started')
      setModalOpen(false)
      form.resetFields()
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setCreating(false)
    }
  }

  const handleToggleAutoRenew = async (cert: Certificate) => {
    setRowLoading(setTogglingIds, cert.id, true)
    try {
      await certificatesApi.update(cert.id, { auto_renew: !cert.auto_renew })
      message.success('Updated')
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setRowLoading(setTogglingIds, cert.id, false)
    }
  }

  const openEdit = (cert: Certificate) => {
    setEditingCert(cert)
    editForm.setFieldsValue({
      dns_provider_id: cert.dns_provider_id,
      auto_renew: cert.auto_renew,
      renew_days: cert.renew_days,
    })
    setEditModalOpen(true)
  }

  const handleEdit = async (values: { dns_provider_id: number; auto_renew?: boolean; renew_days?: number }) => {
    if (!editingCert) return
    setSaving(true)
    try {
      await certificatesApi.update(editingCert.id, {
        dns_provider_id: values.dns_provider_id,
        auto_renew: values.auto_renew ?? false,
        renew_days: values.renew_days,
      })
      message.success('Updated')
      setEditModalOpen(false)
      setEditingCert(null)
      editForm.resetFields()
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const handleRenew = async (id: number) => {
    setRowLoading(setRenewingIds, id, true)
    try {
      await certificatesApi.renew(id)
      message.success('Renewed')
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setRowLoading(setRenewingIds, id, false)
    }
  }

  const handleDownload = async (cert: Certificate) => {
    setRowLoading(setDownloadingIds, cert.id, true)
    try {
      const res = await certificatesApi.download(cert.id)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const a = document.createElement('a')
      a.href = url
      a.download = `${cert.domain.replace(/\*/g, '_wildcard')}.zip`
      a.click()
      window.URL.revokeObjectURL(url)
      message.success('Download started')
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setRowLoading(setDownloadingIds, cert.id, false)
    }
  }

  const handlePush = async (id: number) => {
    setRowLoading(setPushingIds, id, true)
    try {
      const res = await certificatesApi.push(id)
      const results = res.data.results
      const failed = results.filter((r) => r.status === 'failed')
      const skipped = results.filter((r) => r.status === 'skipped')
      const succeeded = results.filter((r) => r.status === 'success')

      if (failed.length > 0) {
        message.warning(`${failed.length} listener(s) failed deployment`)
        Modal.error({
          title: 'Push Failed',
          width: 720,
          content: (
            <Space direction="vertical" style={{ width: '100%' }}>
              {results.map((result) => (
                <div key={result.listener_id}>
                  <Typography.Text strong>
                    {result.listener_name}: {result.status.toUpperCase()}
                  </Typography.Text>
                  <pre style={{ whiteSpace: 'pre-wrap', margin: '6px 0 0' }}>{result.message}</pre>
                </div>
              ))}
            </Space>
          ),
        })
      } else {
        message.success(`${succeeded.length} listener(s) deployed${skipped.length ? `, ${skipped.length} skipped` : ''}`)
        Modal.success({
          title: 'Push Complete',
          width: 720,
          content: (
            <Space direction="vertical" style={{ width: '100%' }}>
              {results.map((result) => (
                <div key={result.listener_id}>
                  <Typography.Text strong>
                    {result.listener_name}: {result.status.toUpperCase()}
                  </Typography.Text>
                  <pre style={{ whiteSpace: 'pre-wrap', margin: '6px 0 0' }}>{result.message}</pre>
                </div>
              ))}
            </Space>
          ),
        })
      }
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setRowLoading(setPushingIds, id, false)
    }
  }

  const handleDelete = async (id: number) => {
    setRowLoading(setDeletingIds, id, true)
    try {
      await certificatesApi.delete(id)
      message.success('Deleted')
      loadCerts()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setRowLoading(setDeletingIds, id, false)
    }
  }

  const columns = [
    {
      title: 'Domain',
      dataIndex: 'domain',
      key: 'domain',
      render: (text: string, record: Certificate) => (
        <div>
          <Typography.Text strong>{text}</Typography.Text>
          {record.san_domains && (
            <div>
              <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                SANs: {record.san_domains}
              </Typography.Text>
            </div>
          )}
        </div>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (status: string) => (
        <Tag color={statusColors[status] || 'default'}>{status.toUpperCase()}</Tag>
      ),
    },
    {
      title: 'Issuer',
      dataIndex: 'issuer',
      key: 'issuer',
      width: 180,
      render: (val: string | null) => val || '-',
    },
    {
      title: 'Expires',
      dataIndex: 'expire_at',
      key: 'expire_at',
      width: 120,
      render: (val: string | null) => {
        if (!val) return '-'
        const days = dayjs(val).diff(dayjs(), 'day')
        const color = days <= 7 ? 'red' : days <= 30 ? 'orange' : undefined
        return (
          <Typography.Text style={color ? { color } : undefined}>
            {dayjs(val).format('YYYY-MM-DD')}
          </Typography.Text>
        )
      },
    },
    {
      title: 'Auto Renew',
      dataIndex: 'auto_renew',
      key: 'auto_renew',
      width: 100,
      render: (val: boolean, record: Certificate) => (
        <Switch
          checked={val}
          size="small"
          loading={togglingIds.includes(record.id)}
          onChange={() => handleToggleAutoRenew(record)}
        />
      ),
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 200,
      render: (_: unknown, record: Certificate) => (
        <Space size="small">
          <Tooltip title="Renew">
            <Button
              type="text"
              size="small"
              icon={<ReloadOutlined />}
              loading={renewingIds.includes(record.id)}
              disabled={renewingIds.includes(record.id)}
              onClick={() => handleRenew(record.id)}
            />
          </Tooltip>
          <Tooltip title="Download">
            <Button
              type="text"
              size="small"
              icon={<DownloadOutlined />}
              loading={downloadingIds.includes(record.id)}
              onClick={() => handleDownload(record)}
              disabled={record.status !== 'active' || downloadingIds.includes(record.id)}
            />
          </Tooltip>
          <Tooltip title="Push to Listeners">
            <Button
              type="text"
              size="small"
              icon={<SendOutlined />}
              loading={pushingIds.includes(record.id)}
              onClick={() => handlePush(record.id)}
              disabled={record.status !== 'active' || pushingIds.includes(record.id)}
            />
          </Tooltip>
          <Tooltip title="Edit">
            <Button
              type="text"
              size="small"
              icon={<EditOutlined />}
              onClick={() => openEdit(record)}
            />
          </Tooltip>
          <Popconfirm title="Delete this certificate?" onConfirm={() => handleDelete(record.id)}>
            <Tooltip title="Delete">
              <Button
                type="text"
                size="small"
                danger
                icon={<DeleteOutlined />}
                loading={deletingIds.includes(record.id)}
                disabled={deletingIds.includes(record.id)}
              />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div>
      <Card>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16, flexWrap: 'wrap', gap: 8 }}>
          <Space wrap>
            <Input.Search
              placeholder="Search domain..."
              allowClear
              onSearch={(v) => { setDomainSearch(v || undefined); setPage(1) }}
              style={{ width: 200 }}
            />
            <Select
              placeholder="Status"
              allowClear
              style={{ width: 140 }}
              onChange={(v) => { setStatusFilter(v); setPage(1) }}
              options={[
                { label: 'Active', value: 'active' },
                { label: 'Pending', value: 'pending' },
                { label: 'Processing', value: 'processing' },
                { label: 'Expired', value: 'expired' },
                { label: 'Failed', value: 'failed' },
              ]}
            />
            <Select
              placeholder="DNS Provider"
              allowClear
              style={{ width: 160 }}
              onChange={(v) => { setProviderFilter(v); setPage(1) }}
              options={providers.map((p) => ({ label: p.name, value: p.id }))}
            />
          </Space>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            New Certificate
          </Button>
        </div>

        <Table
          dataSource={certs}
          columns={columns}
          rowKey="id"
          loading={loading}
          size="middle"
          pagination={{
            current: page,
            pageSize,
            total,
            showSizeChanger: true,
            showTotal: (t) => `Total ${t} certificates`,
            onChange: (p, ps) => { setPage(p); setPageSize(ps) },
          }}
        />
      </Card>

      <Modal
        title="Create Certificate"
        open={modalOpen}
        onCancel={() => { setModalOpen(false); form.resetFields() }}
        footer={null}
        width={520}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item name="domain" label="Domain" rules={[{ required: true, message: 'Domain is required' }]}>
            <Input placeholder="e.g. *.example.com" />
          </Form.Item>
          <Form.Item name="san_domains_input" label="SAN Domains">
            <Input.TextArea placeholder="One per line or comma-separated" rows={2} />
          </Form.Item>
          <Form.Item
            name="dns_provider_id"
            label="DNS Provider"
            rules={[{ required: true, message: 'DNS provider is required' }]}
          >
            <Select
              placeholder="Select DNS provider"
              options={providers.map((p) => ({ label: `${p.name} (${p.provider_type})`, value: p.id }))}
            />
          </Form.Item>
          <Form.Item name="key_size" label="Key Size" initialValue={2048}>
            <Select options={[
              { label: '2048', value: 2048 },
              { label: '3072', value: 3072 },
              { label: '4096', value: 4096 },
            ]} />
          </Form.Item>
          <Form.Item name="auto_renew" label="Auto Renew" valuePropName="checked" initialValue={true}>
            <Switch />
          </Form.Item>
          <Form.Item name="renew_days" label="Renew Days Before Expiry" initialValue={5}>
            <InputNumber min={1} max={30} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" loading={creating} block>
              Create Certificate
            </Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="Edit Certificate"
        open={editModalOpen}
        onCancel={() => { setEditModalOpen(false); setEditingCert(null); editForm.resetFields() }}
        footer={null}
        width={520}
      >
        {editingCert && (
          <Form form={editForm} layout="vertical" onFinish={handleEdit}>
            <Form.Item label="Domain">
              <Input value={editingCert.domain} disabled />
            </Form.Item>
            <Form.Item
              name="dns_provider_id"
              label="DNS Provider"
              rules={[{ required: true, message: 'DNS provider is required' }]}
            >
              <Select
                placeholder="Select DNS provider"
                options={providers.map((p) => ({ label: `${p.name} (${p.provider_type})`, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="auto_renew" label="Auto Renew" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="renew_days" label="Renew Days Before Expiry">
              <InputNumber min={1} max={30} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item>
              <Button type="primary" htmlType="submit" loading={saving} block>
                Save
              </Button>
            </Form.Item>
          </Form>
        )}
      </Modal>
    </div>
  )
}
