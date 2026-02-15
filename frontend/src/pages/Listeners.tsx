import { useEffect, useState, useCallback } from 'react'
import {
  Table, Button, Tag, Space, Modal, Form, Input, Select, InputNumber,
  message, Popconfirm, Card, Typography, Switch,
} from 'antd'
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ApiOutlined, SendOutlined,
} from '@ant-design/icons'
import dayjs from 'dayjs'
import { listenersApi, Listener, ListenerCreate } from '../api/listeners'
import { certificatesApi, Certificate } from '../api/certificates'

export default function Listeners() {
  const [loading, setLoading] = useState(false)
  const [listeners, setListeners] = useState<Listener[]>([])
  const [total, setTotal] = useState(0)
  const [certs, setCerts] = useState<Certificate[]>([])
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<Listener | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [form] = Form.useForm()
  const listenerType = Form.useWatch('listener_type', form)
  const authType = Form.useWatch('ssh_auth_type', form)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [listenersRes, certsRes] = await Promise.all([
        listenersApi.list({ limit: 100 }),
        certificatesApi.list({ limit: 100 }),
      ])
      setListeners(listenersRes.data.items)
      setTotal(listenersRes.data.total)
      setCerts(certsRes.data.items)
    } catch (e: unknown) {
      message.error((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const handleSubmit = async (values: ListenerCreate) => {
    setSubmitting(true)
    try {
      if (editing) {
        await listenersApi.update(editing.id, values)
        message.success('Updated')
      } else {
        await listenersApi.create(values)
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

  const handleEdit = (record: Listener) => {
    setEditing(record)
    form.setFieldsValue({
      name: record.name,
      certificate_id: record.certificate_id,
      listener_type: record.listener_type,
      ssh_host: record.ssh_host,
      ssh_port: record.ssh_port,
      ssh_user: record.ssh_user,
      ssh_auth_type: record.ssh_auth_type,
      remote_cert_path: record.remote_cert_path,
      remote_key_path: record.remote_key_path,
      remote_fullchain_path: record.remote_fullchain_path,
      post_deploy_command: record.post_deploy_command,
      webhook_url: record.webhook_url,
    })
    setModalOpen(true)
  }

  const handleDelete = async (id: number) => {
    try {
      await listenersApi.delete(id)
      message.success('Deleted')
      load()
    } catch (e: unknown) {
      message.error((e as Error).message)
    }
  }

  const handleTest = async (id: number) => {
    try {
      const res = await listenersApi.test(id)
      if (res.data.success) {
        message.success(res.data.message)
      } else {
        message.error(res.data.message)
      }
    } catch (e: unknown) {
      message.error((e as Error).message)
    }
  }

  const handlePush = async (id: number) => {
    try {
      const res = await listenersApi.push(id)
      if (res.data.success) {
        message.success(res.data.message)
      } else {
        message.error(res.data.message)
      }
      load()
    } catch (e: unknown) {
      message.error((e as Error).message)
    }
  }

  const handleToggleActive = async (record: Listener) => {
    try {
      await listenersApi.update(record.id, { is_active: record.is_active ? 0 : 1 })
      message.success('Updated')
      load()
    } catch (e: unknown) {
      message.error((e as Error).message)
    }
  }

  const certMap = new Map(certs.map((c) => [c.id, c]))

  const columns = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
      render: (text: string) => <Typography.Text strong>{text}</Typography.Text>,
    },
    {
      title: 'Type',
      dataIndex: 'listener_type',
      key: 'listener_type',
      width: 90,
      render: (val: string) => <Tag>{val.toUpperCase()}</Tag>,
    },
    {
      title: 'Certificate',
      dataIndex: 'certificate_id',
      key: 'certificate_id',
      width: 180,
      render: (id: number) => certMap.get(id)?.domain || `#${id}`,
    },
    {
      title: 'Active',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 80,
      render: (val: number, record: Listener) => (
        <Switch checked={!!val} size="small" onChange={() => handleToggleActive(record)} />
      ),
    },
    {
      title: 'Last Deploy',
      key: 'last_deploy',
      width: 180,
      render: (_: unknown, record: Listener) => {
        if (!record.last_deploy_at) return '-'
        return (
          <Space direction="vertical" size={0}>
            <Tag color={record.last_deploy_status === 'success' ? 'green' : 'red'}>
              {record.last_deploy_status?.toUpperCase()}
            </Tag>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              {dayjs(record.last_deploy_at).format('YYYY-MM-DD HH:mm')}
            </Typography.Text>
          </Space>
        )
      },
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 200,
      render: (_: unknown, record: Listener) => (
        <Space size="small">
          <Button type="text" size="small" icon={<ApiOutlined />} onClick={() => handleTest(record.id)}>
            Test
          </Button>
          <Button type="text" size="small" icon={<SendOutlined />} onClick={() => handlePush(record.id)}>
            Push
          </Button>
          <Button type="text" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)} />
          <Popconfirm title="Delete this listener?" onConfirm={() => handleDelete(record.id)}>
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
          <Typography.Title level={5} style={{ margin: 0 }}>Listeners</Typography.Title>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => { setEditing(null); form.resetFields(); setModalOpen(true) }}
          >
            Add Listener
          </Button>
        </div>

        <Table
          dataSource={listeners}
          columns={columns}
          rowKey="id"
          loading={loading}
          size="middle"
          pagination={total > 20 ? { pageSize: 20, total, showTotal: (t) => `Total ${t}` } : false}
        />
      </Card>

      <Modal
        title={editing ? 'Edit Listener' : 'Add Listener'}
        open={modalOpen}
        onCancel={() => { setModalOpen(false); setEditing(null); form.resetFields() }}
        footer={null}
        width={560}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          initialValues={{ listener_type: 'ssh', ssh_port: 22, ssh_auth_type: 'key' }}
        >
          <Form.Item name="name" label="Name" rules={[{ required: true }]}>
            <Input placeholder="My Server" />
          </Form.Item>
          <Form.Item name="certificate_id" label="Certificate" rules={[{ required: !editing }]}>
            <Select
              placeholder="Select certificate"
              disabled={!!editing}
              options={certs.map((c) => ({ label: `${c.domain} (${c.status})`, value: c.id }))}
            />
          </Form.Item>
          <Form.Item name="listener_type" label="Type" rules={[{ required: !editing }]}>
            <Select
              disabled={!!editing}
              options={[
                { label: 'SSH', value: 'ssh' },
                { label: 'Webhook', value: 'webhook' },
                { label: 'Local', value: 'local' },
              ]}
            />
          </Form.Item>

          {(listenerType === 'ssh' || (!listenerType && editing?.listener_type === 'ssh')) && (
            <>
              <Form.Item name="ssh_host" label="SSH Host" rules={[{ required: !editing }]}>
                <Input placeholder="192.168.1.100" />
              </Form.Item>
              <Form.Item name="ssh_port" label="SSH Port">
                <InputNumber min={1} max={65535} style={{ width: '100%' }} />
              </Form.Item>
              <Form.Item name="ssh_user" label="SSH User" rules={[{ required: !editing }]}>
                <Input placeholder="root" />
              </Form.Item>
              <Form.Item name="ssh_auth_type" label="Auth Type">
                <Select options={[
                  { label: 'Private Key', value: 'key' },
                  { label: 'Password', value: 'password' },
                ]} />
              </Form.Item>
              {authType === 'password' ? (
                <Form.Item name="ssh_password" label="SSH Password" rules={[{ required: !editing }]}>
                  <Input.Password placeholder={editing ? '(unchanged if empty)' : 'Password'} />
                </Form.Item>
              ) : (
                <Form.Item name="ssh_private_key" label="SSH Private Key" rules={[{ required: !editing }]}>
                  <Input.TextArea
                    rows={4}
                    placeholder={editing ? '(unchanged if empty)' : 'Paste private key here'}
                  />
                </Form.Item>
              )}
              <Form.Item name="remote_cert_path" label="Remote Certificate Path">
                <Input placeholder="/etc/ssl/certs/cert.pem" />
              </Form.Item>
              <Form.Item name="remote_key_path" label="Remote Key Path">
                <Input placeholder="/etc/ssl/private/key.pem" />
              </Form.Item>
              <Form.Item name="remote_fullchain_path" label="Remote Fullchain Path">
                <Input placeholder="/etc/ssl/certs/fullchain.pem" />
              </Form.Item>
              <Form.Item name="post_deploy_command" label="Post-Deploy Command">
                <Input placeholder="systemctl reload nginx" />
              </Form.Item>
            </>
          )}

          {listenerType === 'webhook' && (
            <>
              <Form.Item name="webhook_url" label="Webhook URL" rules={[{ required: true }]}>
                <Input placeholder="https://example.com/webhook" />
              </Form.Item>
              <Form.Item name="webhook_headers" label="Headers (JSON)">
                <Input.TextArea rows={3} placeholder='{"Authorization": "Bearer xxx"}' />
              </Form.Item>
            </>
          )}

          <Form.Item>
            <Button type="primary" htmlType="submit" loading={submitting} block>
              {editing ? 'Update' : 'Create'}
            </Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
