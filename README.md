# XCert - 自动化证书管理系统

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green.svg)](https://fastapi.tiangolo.com/)

一个功能强大的自动化SSL证书管理系统，支持通配符证书申请、自动续期和SSH推送部署。

## 🌟 核心功能

- **自动化证书申请** - 支持Let's Encrypt通配符证书（如 `*.example.com`）
- **DNS-01验证** - 集成阿里云、腾讯云、Cloudflare DNS API
- **自动续期** - 到期前自动续期（默认提前5天）
- **SSH自动推送** - 证书自动部署到多个远程服务器
- **RESTful API** - 完整的API供程序调用
- **Web管理界面** - Vue 3 + Element Plus可视化管理（规划中）
- **Docker部署** - 一键容器化部署

## 📋 技术栈

- **后端**: Python 3.11 + FastAPI + SQLAlchemy
- **数据库**: SQLite (支持PostgreSQL)
- **ACME客户端**: certbot核心库
- **DNS**: 阿里云/腾讯云/Cloudflare SDK
- **SSH**: paramiko
- **任务调度**: APScheduler
- **加密**: Fernet对称加密

## 🚀 快速开始

### 前置要求

- Python 3.11+
- Docker & Docker Compose (可选)
- DNS提供商API密钥

### 方式一：Docker部署（推荐）

1. **克隆仓库**
```bash
git clone <repository-url>
cd xcert_master
```

2. **配置环境变量**
```bash
cp .env.example .env
# 编辑.env文件，填写必要的配置
```

生成密钥：
```python
# SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"

# ENCRYPTION_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# API_TOKEN
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

3. **启动服务**
```bash
docker-compose up -d
```

4. **初始化数据库**
```bash
docker-compose exec backend python scripts/init_db.py
```

5. **访问服务**
- API文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

### 方式二：本地开发

1. **创建虚拟环境**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **配置环境变量**
```bash
cp ../.env.example ../.env
# 编辑.env文件
```

4. **初始化数据库**
```bash
python ../scripts/init_db.py
```

5. **启动应用**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 📖 使用指南

### 1. 配置DNS提供商

**支持的DNS提供商**:
- 阿里云 (aliyun)
- 腾讯云 (tencentcloud)
- Cloudflare (cloudflare)

**示例：添加阿里云DNS**
```bash
curl -X POST http://localhost:8000/api/v1/dns-providers \
  -H "Content-Type: application/json" \
  -H "X-API-Token: your-api-token" \
  -d '{
    "name": "阿里云DNS",
    "provider_type": "aliyun",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key"
  }'
```

### 2. 申请证书

**申请通配符证书**:
```bash
curl -X POST http://localhost:8000/api/v1/certificates \
  -H "Content-Type: application/json" \
  -H "X-API-Token: your-api-token" \
  -d '{
    "domain": "*.example.com",
    "san_domains": ["example.com"],
    "dns_provider_id": 1,
    "auto_renew": true,
    "renew_days": 5,
    "key_size": 2048
  }'
```

### 3. 配置监听者（SSH推送）

**添加SSH监听者**:
```bash
curl -X POST http://localhost:8000/api/v1/listeners \
  -H "Content-Type: application/json" \
  -H "X-API-Token: your-api-token" \
  -d '{
    "certificate_id": 1,
    "name": "Web服务器",
    "listener_type": "ssh",
    "ssh_host": "192.168.1.100",
    "ssh_port": 22,
    "ssh_user": "root",
    "ssh_auth_type": "password",
    "ssh_password": "your-password",
    "remote_cert_path": "/etc/nginx/ssl/cert.pem",
    "remote_key_path": "/etc/nginx/ssl/key.pem",
    "remote_fullchain_path": "/etc/nginx/ssl/fullchain.pem",
    "post_deploy_command": "systemctl reload nginx"
  }'
```

### 4. 手动推送证书

```bash
# 推送到所有监听者
curl -X POST http://localhost:8000/api/v1/certificates/1/push \
  -H "X-API-Token: your-api-token"

# 推送到特定监听者
curl -X POST http://localhost:8000/api/v1/listeners/1/push \
  -H "X-API-Token: your-api-token"
```

### 5. 手动续期

```bash
curl -X POST http://localhost:8000/api/v1/certificates/1/renew \
  -H "X-API-Token: your-api-token"
```

### 6. 下载证书

```bash
curl -O http://localhost:8000/api/v1/certificates/1/download \
  -H "X-API-Token: your-api-token"
```

## 📚 API文档

完整的API文档可通过以下方式访问：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### 主要API端点

#### 证书管理
- `GET /api/v1/certificates` - 列出所有证书
- `POST /api/v1/certificates` - 申请新证书
- `GET /api/v1/certificates/{id}` - 获取证书详情
- `PUT /api/v1/certificates/{id}` - 更新证书配置
- `DELETE /api/v1/certificates/{id}` - 删除证书
- `POST /api/v1/certificates/{id}/renew` - 手动续期
- `GET /api/v1/certificates/{id}/download` - 下载证书
- `POST /api/v1/certificates/{id}/push` - 推送到所有监听者

#### DNS提供商
- `GET /api/v1/dns-providers` - 列出DNS提供商
- `POST /api/v1/dns-providers` - 添加DNS提供商
- `GET /api/v1/dns-providers/{id}` - 获取详情
- `PUT /api/v1/dns-providers/{id}` - 更新配置
- `DELETE /api/v1/dns-providers/{id}` - 删除
- `POST /api/v1/dns-providers/{id}/test` - 测试连接

#### 监听者
- `GET /api/v1/listeners` - 列出监听者
- `POST /api/v1/listeners` - 添加监听者
- `GET /api/v1/listeners/{id}` - 获取详情
- `PUT /api/v1/listeners/{id}` - 更新配置
- `DELETE /api/v1/listeners/{id}` - 删除
- `POST /api/v1/listeners/{id}/test` - 测试SSH连接
- `POST /api/v1/listeners/{id}/push` - 手动推送

## 🔐 安全措施

- **加密存储** - 敏感数据（API密钥、SSH密码）使用Fernet加密
- **JWT认证** - Web用户使用JWT Token认证
- **API Token** - 程序调用使用API Token认证
- **HTTPS强制** - 生产环境建议配置HTTPS
- **文件权限** - 私钥文件自动设置600权限
- **输入验证** - 使用Pydantic严格验证所有输入

## ⚙️ 配置说明

### 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| SECRET_KEY | JWT密钥 | - |
| ENCRYPTION_KEY | Fernet加密密钥 | - |
| API_TOKEN | API访问令牌 | - |
| DATABASE_URL | 数据库URL | sqlite:///./data/db/xcert.db |
| ACME_DIRECTORY_URL | ACME服务器URL | https://acme-v02.api.letsencrypt.org/directory |
| ACME_EMAIL | ACME账户邮箱 | - |
| DEBUG | 调试模式 | False |
| SCHEDULER_ENABLED | 启用调度器 | True |
| RENEW_CHECK_INTERVAL_HOURS | 续期检查间隔(小时) | 1 |
| DNS_PROPAGATION_WAIT | DNS传播等待时间(秒) | 60 |

### 自动续期

系统会自动检查需要续期的证书：
- **检查频率**: 每小时一次（可配置）
- **续期时机**: 到期前N天（默认5天）
- **失败重试**: 6小时后重试
- **失败告警**: 连续失败5次后记录critical日志

### 证书文件存储

```
data/certs/
└── {certificate_id}/
    ├── cert.pem       # 证书
    ├── privkey.pem    # 私钥 (600权限)
    ├── fullchain.pem  # 完整链
    └── csr.pem        # CSR
```

## 🔧 故障排查

### 证书申请失败

1. **DNS验证失败**
   - 检查DNS提供商API密钥是否正确
   - 测试DNS提供商连接: `POST /api/v1/dns-providers/{id}/test`
   - 增加DNS_PROPAGATION_WAIT时间

2. **ACME速率限制**
   - Let's Encrypt有速率限制
   - 测试阶段使用staging环境
   - 查看日志: `docker-compose logs backend`

### SSH推送失败

1. **连接失败**
   - 测试SSH连接: `POST /api/v1/listeners/{id}/test`
   - 检查防火墙设置
   - 验证SSH凭据

2. **权限问题**
   - 确保远程目录有写权限
   - 检查SSH用户权限

### 查看日志

```bash
# Docker环境
docker-compose logs -f backend

# 本地环境
tail -f data/logs/xcert.log
```

## 📊 系统架构

```
┌─────────────────────────────────────────┐
│  API Layer (FastAPI)                    │
│  - JWT/API Token认证                    │
│  - 请求验证 (Pydantic)                  │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│  Business Logic Layer                   │
│  ┌────────────┬──────────┬────────────┐ │
│  │证书管理    │DNS服务   │监听者服务  │ │
│  │ACME服务    │SSH推送   │定时任务    │ │
│  └────────────┴──────────┴────────────┘ │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│  Data Layer (SQLAlchemy + SQLite)       │
│  + 文件系统（证书存储）                  │
└─────────────────────────────────────────┘
```

## 🛣️ Roadmap

- [x] 核心证书管理功能
- [x] DNS-01验证（阿里云/腾讯云/Cloudflare）
- [x] SSH自动推送
- [x] 自动续期调度
- [x] RESTful API
- [x] Docker部署
- [ ] Vue 3前端界面
- [ ] Webhook通知支持
- [ ] 邮件告警
- [ ] 多ACME CA支持
- [ ] 证书导入功能
- [ ] 证书吊销列表检查

## 📝 许可证

MIT License - 详见 [LICENSE](LICENSE) 文件

## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📧 联系方式

- 问题反馈: [GitHub Issues](https://github.com/yourusername/xcert/issues)
- 文档: [Wiki](https://github.com/yourusername/xcert/wiki)

## 🙏 致谢

- [Let's Encrypt](https://letsencrypt.org/) - 免费SSL证书
- [certbot](https://certbot.eff.org/) - ACME客户端
- [FastAPI](https://fastapi.tiangolo.com/) - 现代Python Web框架
- [Vue.js](https://vuejs.org/) - 渐进式JavaScript框架
- [Element Plus](https://element-plus.org/) - Vue 3组件库
