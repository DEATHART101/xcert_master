import { useEffect, useState } from 'react'
import { Card, Col, Row, Statistic, Table, Tag, Typography, Spin } from 'antd'
import {
  SafetyCertificateOutlined,
  WarningOutlined,
  CloudServerOutlined,
  SendOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import dayjs from 'dayjs'
import { certificatesApi, Certificate } from '../api/certificates'
import { dnsProvidersApi } from '../api/dnsProviders'
import { listenersApi } from '../api/listeners'

const statusColors: Record<string, string> = {
  active: 'green',
  pending: 'blue',
  processing: 'orange',
  expired: 'red',
  failed: 'red',
  revoked: 'volcano',
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [certs, setCerts] = useState<Certificate[]>([])
  const [totalCerts, setTotalCerts] = useState(0)
  const [expiringSoon, setExpiringSoon] = useState(0)
  const [totalProviders, setTotalProviders] = useState(0)
  const [totalListeners, setTotalListeners] = useState(0)

  useEffect(() => {
    const load = async () => {
      try {
        const [certsRes, providersRes, listenersRes] = await Promise.all([
          certificatesApi.list({ limit: 10 }),
          dnsProvidersApi.list({ limit: 1 }),
          listenersApi.list({ limit: 1 }),
        ])
        const items = certsRes.data.items
        setCerts(items)
        setTotalCerts(certsRes.data.total)
        setTotalProviders(providersRes.data.total)
        setTotalListeners(listenersRes.data.total)

        const soon = items.filter((c) => {
          if (!c.expire_at) return false
          const days = dayjs(c.expire_at).diff(dayjs(), 'day')
          return days >= 0 && days <= 30
        }).length
        setExpiringSoon(soon)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const columns = [
    {
      title: 'Domain',
      dataIndex: 'domain',
      key: 'domain',
      render: (text: string) => <Typography.Text strong>{text}</Typography.Text>,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Tag color={statusColors[status] || 'default'}>{status.toUpperCase()}</Tag>
      ),
    },
    {
      title: 'Expires',
      dataIndex: 'expire_at',
      key: 'expire_at',
      render: (val: string | null) => (val ? dayjs(val).format('YYYY-MM-DD') : '-'),
    },
    {
      title: 'Auto Renew',
      dataIndex: 'auto_renew',
      key: 'auto_renew',
      render: (val: boolean) => (val ? <Tag color="green">ON</Tag> : <Tag>OFF</Tag>),
    },
  ]

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: 100 }}>
        <Spin size="large" />
      </div>
    )
  }

  return (
    <div>
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card hoverable onClick={() => navigate('/certificates')}>
            <Statistic
              title="Total Certificates"
              value={totalCerts}
              prefix={<SafetyCertificateOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card hoverable onClick={() => navigate('/certificates')}>
            <Statistic
              title="Expiring Soon (30d)"
              value={expiringSoon}
              prefix={<WarningOutlined />}
              valueStyle={expiringSoon > 0 ? { color: '#faad14' } : undefined}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card hoverable onClick={() => navigate('/dns-providers')}>
            <Statistic
              title="DNS Providers"
              value={totalProviders}
              prefix={<CloudServerOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card hoverable onClick={() => navigate('/listeners')}>
            <Statistic
              title="Listeners"
              value={totalListeners}
              prefix={<SendOutlined />}
            />
          </Card>
        </Col>
      </Row>

      <Card title="Recent Certificates">
        <Table
          dataSource={certs}
          columns={columns}
          rowKey="id"
          pagination={false}
          size="middle"
        />
      </Card>
    </div>
  )
}
