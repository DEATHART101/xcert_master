import { useEffect, useState, useCallback } from 'react'
import {
  Table, Button, Tag, Space, Modal, Form, Input, Select,
  message, Popconfirm, Card, Typography,
} from 'antd'
import { PlusOutlined, EditOutlined, DeleteOutlined, ApiOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import { dnsProvidersApi, DNSProvider, DNSProviderCreate } from '../api/dnsProviders'

const typeLabels: Record<string, string> = {
  aliyun: 'Aliyun',
  tencentcloud: 'Tencent Cloud',
  cloudflare: 'Cloudflare',
}

export default function DNSProviders() {
  const [loading, setLoading] = useState(false)
  const [providers, setProviders] = useState<DNSProvider[]>([])
  const [total, setTotal] = useState(0)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<DNSProvider | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [testModalOpen, setTestModalOpen] = useState(false)
  const [testingId, setTestingId] = useState<number | null>(null)
  const [testDomain, setTestDomain] = useState('')
  const [testing, setTesting] = useState(false)
  const [form] = Form.useForm()
  const providerType = Form.useWatch('provider_type', form)
  const isCloudflare = providerType === 'cloudflare'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await dnsProvidersApi.list({ limit: 100 })
      setProviders(res.data.items)
      setTotal(res.data.total)
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const handleSubmit = async (values: DNSProviderCreate) => {
    setSubmitting(true)
    try {
      const payload = values.provider_type === 'cloudflare'
        ? { ...values, secret_key: '' }
        : values

      if (editing) {
        await dnsProvidersApi.update(editing.id, payload)
        message.success('Updated')
      } else {
        await dnsProvidersApi.create(payload)
        message.success('Created')
      }
      setModalOpen(false)
      setEditing(null)
      form.resetFields()
      load()
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleEdit = (record: DNSProvider) => {
    setEditing(record)
    form.setFieldsValue({
      name: record.name,
      provider_type: record.provider_type,
    })
    setModalOpen(true)
  }

  const handleDelete = async (id: number) => {
    try {
      await dnsProvidersApi.delete(id)
      message.success('Deleted')
      load()
    } catch (e: unknown) {
      message.error((e as Error).message)
    }
  }

  const handleTest = async () => {
    if (!testingId || !testDomain) return
    setTesting(true)
    try {
      const res = await dnsProvidersApi.test(testingId, testDomain)
      if (res.data.success) {
        message.success(res.data.message)
      } else {
        message.error(res.data.message)
      }
      setTestModalOpen(false)
      setTestDomain('')
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setTesting(false)
    }
  }

  const columns = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
      render: (text: string) => <Typography.Text strong>{text}</Typography.Text>,
    },
    {
      title: 'Type',
      dataIndex: 'provider_type',
      key: 'provider_type',
      width: 150,
      render: (val: string) => typeLabels[val] || val,
    },
    {
      title: 'Status',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 100,
      render: (val: number) => (
        <Tag color={val ? 'green' : 'default'}>{val ? 'Active' : 'Inactive'}</Tag>
      ),
    },
    {
      title: 'Created',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 120,
      render: (val: string) => dayjs(val).format('YYYY-MM-DD'),
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 160,
      render: (_: unknown, record: DNSProvider) => (
        <Space size="small">
          <Button
            type="text"
            size="small"
            icon={<ApiOutlined />}
            onClick={() => { setTestingId(record.id); setTestModalOpen(true) }}
          >
            Test
          </Button>
          <Button type="text" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)} />
          <Popconfirm title="Delete this provider?" onConfirm={() => handleDelete(record.id)}>
            <Button type="text" size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div>
      <Card>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
          <Typography.Title level={5} style={{ margin: 0 }}>DNS Providers</Typography.Title>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalOpen(true) }}>
            Add Provider
          </Button>
        </div>

        <Table
          dataSource={providers}
          columns={columns}
          rowKey="id"
          loading={loading}
          size="middle"
          pagination={total > 20 ? { pageSize: 20, total, showTotal: (t) => `Total ${t}` } : false}
        />
      </Card>

      <Modal
        title={editing ? 'Edit DNS Provider' : 'Add DNS Provider'}
        open={modalOpen}
        onCancel={() => { setModalOpen(false); setEditing(null); form.resetFields() }}
        footer={null}
        width={480}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="name" label="Name" rules={[{ required: true }]}>
            <Input placeholder="My DNS Provider" />
          </Form.Item>
          <Form.Item name="provider_type" label="Provider Type" rules={[{ required: !editing }]}>
            <Select
              placeholder="Select type"
              disabled={!!editing}
              options={[
                { label: 'Aliyun', value: 'aliyun' },
                { label: 'Tencent Cloud', value: 'tencentcloud' },
                { label: 'Cloudflare', value: 'cloudflare' },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="access_key"
            label={isCloudflare ? 'API Token' : 'Access Key'}
            rules={[{ required: !editing, message: isCloudflare ? 'API token is required' : 'Access key is required' }]}
          >
            <Input placeholder={editing ? '(unchanged if empty)' : isCloudflare ? 'Cloudflare API Token' : 'Access Key / Email'} />
          </Form.Item>
          {!isCloudflare && (
            <Form.Item
              name="secret_key"
              label="Secret Key"
              rules={[{ required: !editing, message: 'Secret key is required' }]}
            >
              <Input.Password placeholder={editing ? '(unchanged if empty)' : 'Secret Key'} />
            </Form.Item>
          )}
          <Form.Item>
            <Button type="primary" htmlType="submit" loading={submitting} block>
              {editing ? 'Update' : 'Create'}
            </Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="Test DNS Provider Connection"
        open={testModalOpen}
        onCancel={() => { setTestModalOpen(false); setTestDomain('') }}
        onOk={handleTest}
        confirmLoading={testing}
        okText="Test"
      >
        <Form layout="vertical">
          <Form.Item label="Test Domain" required>
            <Input
              placeholder="example.com"
              value={testDomain}
              onChange={(e) => setTestDomain(e.target.value)}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
