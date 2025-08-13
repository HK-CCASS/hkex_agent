# HKEX智能分析系统部署指南

## 🚀 部署概述

本指南提供HKEX智能分析系统的完整部署方案，包括开发环境、测试环境和生产环境的部署步骤。系统采用容器化部署，支持单机和集群模式。

## 📋 部署前准备

### 硬件要求

#### 最低配置
- **CPU**: 4核心
- **内存**: 8GB RAM
- **存储**: 50GB可用空间
- **网络**: 稳定的互联网连接

#### 推荐配置
- **CPU**: 8核心或更多
- **内存**: 16GB RAM或更多
- **存储**: 100GB SSD存储
- **网络**: 带宽 ≥ 100Mbps

#### 生产环境配置
- **CPU**: 16核心或更多
- **内存**: 32GB RAM或更多
- **存储**: 500GB SSD + 1TB数据存储
- **网络**: 千兆网络，负载均衡

### 软件要求

#### 必需软件
```bash
# 操作系统
Ubuntu 20.04+ / CentOS 8+ / Windows 10+ / macOS 11+

# 容器运行时
Docker 20.0+
Docker Compose 2.0+

# Python环境
Python 3.8+
pip 21.0+

# 网络工具
curl
git
```

#### 可选软件
```bash
# 开发工具
Visual Studio Code / PyCharm
Postman / Insomnia (API测试)

# 监控工具
Docker Desktop (图形界面)
Portainer (容器管理)

# 数据库客户端
DBeaver (ClickHouse客户端)
Attu (Milvus管理界面)
Redis Desktop Manager
```

## 🐳 Docker环境部署

### 1. 获取项目代码

```bash
# 克隆项目仓库
git clone <repository_url>
cd hkex_agent

# 检查项目结构
ls -la
```

### 2. 环境配置

```bash
# 复制环境变量模板
cp env_template.txt .env

# 编辑环境变量文件
vim .env
```

**关键环境变量配置**：
```env
# SiliconFlow API配置 (必须配置)
SILICONFLOW_API_KEY=your_api_key_here
SILICONFLOW_API_BASE=https://api.siliconflow.cn/v1

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=8168
LOG_LEVEL=INFO

# 数据库配置 (Docker内部网络)
CLICKHOUSE_HOST=clickhouse
CLICKHOUSE_PORT=9000
CLICKHOUSE_HTTP_PORT=8123

MILVUS_HOST=milvus-standalone
MILVUS_PORT=19530

REDIS_HOST=redis
REDIS_PORT=6379

# 数据路径配置
DATA_PATH=./data
LOGS_PATH=./logs
```

### 3. 基础设施部署

#### 3.1 部署Milvus向量数据库

```bash
# 启动Milvus服务
docker-compose -f docker-compose.milvus.yml up -d

# 检查服务状态
docker-compose -f docker-compose.milvus.yml ps

# 查看服务日志
docker-compose -f docker-compose.milvus.yml logs -f milvus-standalone
```

**Milvus服务验证**：
```bash
# 检查Milvus连接
curl -X GET "http://localhost:19530/health"

# 访问Attu管理界面
# 浏览器打开: http://localhost:3000
# Milvus地址: milvus-standalone:19530
```

#### 3.2 部署ClickHouse数据库

```bash
# 启动ClickHouse服务
docker-compose -f docker-compose.clickhouse.yml up -d

# 检查服务状态
docker-compose -f docker-compose.clickhouse.yml ps

# 查看服务日志
docker-compose -f docker-compose.clickhouse.yml logs -f clickhouse-server
```

**ClickHouse服务验证**：
```bash
# 检查ClickHouse连接
curl "http://localhost:8124/ping"

# 执行测试查询
curl "http://localhost:8124/" -d "SELECT version()"
```

#### 3.3 部署Redis缓存

```bash
# 启动Redis服务 (如果使用独立配置)
docker run -d --name redis \
  -p 6379:6379 \
  -v $(pwd)/data/redis:/data \
  redis:alpine redis-server --appendonly yes

# 检查Redis连接
docker exec -it redis redis-cli ping
```

### 4. 应用部署

#### 4.1 Python环境准备

```bash
# 创建Python虚拟环境
python -m venv venv

# 激活虚拟环境
# Linux/macOS:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 安装依赖
pip install --upgrade pip
pip install -r requirements.txt
```

#### 4.2 数据库初始化

```bash
# 初始化ClickHouse表结构
python scripts/init_clickhouse.py

# 初始化Milvus集合
python scripts/init_milvus.py

# 验证数据库初始化
python scripts/verify_databases.py
```

#### 4.3 数据导入 (可选)

```bash
# 处理PDF文档 (如果有数据)
python scripts/process_documents.py --input-dir ./hkexannpdf

# 加载CSV事件数据 (如果有数据)
python scripts/load_csv_data.py --input-dir ./event_csv

# 检查数据导入状态
python scripts/check_data_status.py
```

#### 4.4 启动应用服务

```bash
# 开发模式启动
uvicorn main:app --host 0.0.0.0 --port 8168 --reload

# 生产模式启动
uvicorn main:app --host 0.0.0.0 --port 8168 --workers 4

# 后台运行
nohup uvicorn main:app --host 0.0.0.0 --port 8168 --workers 4 > logs/app.log 2>&1 &
```

### 5. 服务验证

#### 5.1 健康检查

```bash
# 系统健康检查
curl http://localhost:8168/health

# 详细系统状态
curl http://localhost:8168/api/v1/system/status

# Agent状态查询
curl http://localhost:8168/api/v1/system/agents
```

#### 5.2 功能测试

```bash
# 基础分析测试
curl -X POST "http://localhost:8168/api/v1/analyze/corporate-action" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700",
    "company_name": "腾讯控股"
  }'

# 知识增强分析测试
curl -X POST "http://localhost:8168/api/v1/analyze/knowledge-enhanced" \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "rights_issue",
    "stock_code": "00700"
  }'
```

#### 5.3 API文档访问

```bash
# 访问Swagger UI
# 浏览器打开: http://localhost:8168/docs

# 访问ReDoc
# 浏览器打开: http://localhost:8168/redoc
```

## 🏭 生产环境部署

### 1. 容器化应用部署

#### 1.1 构建应用镜像

创建 `Dockerfile`:
```dockerfile
FROM python:3.9-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建非root用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# 暴露端口
EXPOSE 8168

# 启动命令
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8168", "--workers", "4"]
```

```bash
# 构建镜像
docker build -t hkex-agent:latest .

# 推送到镜像仓库 (可选)
docker tag hkex-agent:latest your-registry/hkex-agent:latest
docker push your-registry/hkex-agent:latest
```

#### 1.2 完整Docker Compose部署

创建 `docker-compose.prod.yml`:
```yaml
version: '3.8'

services:
  # 应用服务
  hkex-api:
    image: hkex-agent:latest
    container_name: hkex-api
    restart: unless-stopped
    ports:
      - "8168:8168"
    environment:
      - CLICKHOUSE_HOST=clickhouse
      - MILVUS_HOST=milvus-standalone
      - REDIS_HOST=redis
      - SILICONFLOW_API_KEY=${SILICONFLOW_API_KEY}
    depends_on:
      - clickhouse
      - milvus-standalone
      - redis
    volumes:
      - ./logs:/app/logs
      - ./data:/app/data
    networks:
      - hkex-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8168/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  # ClickHouse数据库
  clickhouse:
    image: clickhouse/clickhouse-server:latest
    container_name: hkex-clickhouse
    restart: unless-stopped
    ports:
      - "8124:8123"
      - "9010:9000"
    environment:
      - CLICKHOUSE_DB=hkex_analysis
      - CLICKHOUSE_USER=default
      - CLICKHOUSE_PASSWORD=
    volumes:
      - ./data/clickhouse:/var/lib/clickhouse
      - ./sql/clickhouse:/docker-entrypoint-initdb.d
    networks:
      - hkex-network
    ulimits:
      nofile:
        soft: 262144
        hard: 262144

  # Milvus向量数据库
  etcd:
    container_name: milvus-etcd
    image: quay.io/coreos/etcd:v3.5.5
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
      - ETCD_SNAPSHOT_COUNT=50000
    volumes:
      - ./data/etcd:/etcd
    command: etcd -advertise-client-urls=http://127.0.0.1:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd
    networks:
      - hkex-network

  minio:
    container_name: milvus-minio
    image: minio/minio:RELEASE.2023-03-20T20-16-18Z
    environment:
      MINIO_ACCESS_KEY: minioadmin
      MINIO_SECRET_KEY: minioadmin
    ports:
      - "9001:9001"
      - "9000:9000"
    volumes:
      - ./data/minio:/minio_data
    command: minio server /minio_data --console-address ":9001"
    networks:
      - hkex-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 30s
      timeout: 20s
      retries: 3

  milvus-standalone:
    container_name: milvus-standalone
    image: milvusdb/milvus:v2.3.2
    command: ["milvus", "run", "standalone"]
    environment:
      ETCD_ENDPOINTS: etcd:2379
      MINIO_ADDRESS: minio:9000
    volumes:
      - ./data/milvus:/var/lib/milvus
    ports:
      - "19530:19530"
      - "9091:9091"
    depends_on:
      - "etcd"
      - "minio"
    networks:
      - hkex-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"]
      interval: 30s
      start_period: 90s
      timeout: 20s
      retries: 3

  # Redis缓存
  redis:
    image: redis:alpine
    container_name: hkex-redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - ./data/redis:/data
    command: redis-server --appendonly yes --maxmemory 1gb --maxmemory-policy allkeys-lru
    networks:
      - hkex-network
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 30s
      timeout: 10s
      retries: 3

  # Attu管理界面
  attu:
    container_name: milvus-attu
    image: zilliz/attu:v2.3.2
    environment:
      MILVUS_URL: http://milvus-standalone:19530
    ports:
      - "3000:3000"
    depends_on:
      - "milvus-standalone"
    networks:
      - hkex-network

  # Nginx反向代理 (可选)
  nginx:
    image: nginx:alpine
    container_name: hkex-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/ssl:/etc/nginx/ssl
    depends_on:
      - hkex-api
    networks:
      - hkex-network

networks:
  hkex-network:
    driver: bridge

volumes:
  clickhouse-data:
  milvus-data:
  redis-data:
  etcd-data:
  minio-data:
```

#### 1.3 Nginx配置

创建 `nginx/nginx.conf`:
```nginx
events {
    worker_connections 1024;
}

http {
    upstream hkex_backend {
        server hkex-api:8168;
    }

    # 限流配置
    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;

    server {
        listen 80;
        server_name localhost;

        # API请求
        location /api/ {
            limit_req zone=api_limit burst=20 nodelay;
            
            proxy_pass http://hkex_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            
            # 超时设置
            proxy_connect_timeout 30s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;
        }

        # 健康检查
        location /health {
            proxy_pass http://hkex_backend;
            access_log off;
        }

        # API文档
        location /docs {
            proxy_pass http://hkex_backend;
        }

        # 静态文件 (如果有)
        location /static/ {
            alias /var/www/static/;
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }

    # HTTPS配置 (生产环境推荐)
    server {
        listen 443 ssl http2;
        server_name your-domain.com;

        ssl_certificate /etc/nginx/ssl/cert.pem;
        ssl_certificate_key /etc/nginx/ssl/key.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;

        location / {
            proxy_pass http://hkex_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

#### 1.4 生产部署执行

```bash
# 启动完整生产环境
docker-compose -f docker-compose.prod.yml up -d

# 检查所有服务状态
docker-compose -f docker-compose.prod.yml ps

# 查看服务日志
docker-compose -f docker-compose.prod.yml logs -f hkex-api

# 执行健康检查
curl http://localhost/health
```

### 2. Kubernetes部署

#### 2.1 Kubernetes配置文件

创建 `k8s/namespace.yaml`:
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: hkex-system
```

创建 `k8s/configmap.yaml`:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hkex-config
  namespace: hkex-system
data:
  CLICKHOUSE_HOST: "clickhouse-service"
  MILVUS_HOST: "milvus-service"
  REDIS_HOST: "redis-service"
  LOG_LEVEL: "INFO"
```

创建 `k8s/secret.yaml`:
```yaml
apiVersion: v1
kind: Secret
metadata:
  name: hkex-secret
  namespace: hkex-system
type: Opaque
data:
  SILICONFLOW_API_KEY: <base64-encoded-api-key>
```

创建 `k8s/deployment.yaml`:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hkex-api
  namespace: hkex-system
spec:
  replicas: 3
  selector:
    matchLabels:
      app: hkex-api
  template:
    metadata:
      labels:
        app: hkex-api
    spec:
      containers:
      - name: api
        image: hkex-agent:latest
        ports:
        - containerPort: 8168
        envFrom:
        - configMapRef:
            name: hkex-config
        - secretRef:
            name: hkex-secret
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8168
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8168
          initialDelaySeconds: 5
          periodSeconds: 5
```

创建 `k8s/service.yaml`:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: hkex-api-service
  namespace: hkex-system
spec:
  selector:
    app: hkex-api
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8168
  type: LoadBalancer
```

#### 2.2 Kubernetes部署执行

```bash
# 应用所有配置
kubectl apply -f k8s/

# 检查部署状态
kubectl get pods -n hkex-system
kubectl get services -n hkex-system

# 查看服务日志
kubectl logs -f deployment/hkex-api -n hkex-system

# 获取外部访问地址
kubectl get service hkex-api-service -n hkex-system
```

### 3. 监控和日志

#### 3.1 日志聚合配置

创建 `logging/filebeat.yml`:
```yaml
filebeat.inputs:
- type: log
  enabled: true
  paths:
    - /app/logs/*.log
  fields:
    service: hkex-agent
    environment: production

output.elasticsearch:
  hosts: ["elasticsearch:9200"]

processors:
- add_docker_metadata:
    host: "unix:///var/run/docker.sock"
```

#### 3.2 监控配置

创建 `monitoring/prometheus.yml`:
```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'hkex-api'
    static_configs:
      - targets: ['hkex-api:8168']
    metrics_path: '/metrics'
    scrape_interval: 15s

  - job_name: 'clickhouse'
    static_configs:
      - targets: ['clickhouse:8123']

  - job_name: 'milvus'
    static_configs:
      - targets: ['milvus-standalone:9091']
```

## 🔧 运维管理

### 1. 服务管理脚本

创建 `scripts/deploy.sh`:
```bash
#!/bin/bash

set -e

echo "🚀 开始部署HKEX智能分析系统..."

# 检查依赖
echo "📋 检查部署依赖..."
command -v docker >/dev/null 2>&1 || { echo "❌ Docker未安装"; exit 1; }
command -v docker-compose >/dev/null 2>&1 || { echo "❌ Docker Compose未安装"; exit 1; }

# 创建必要目录
echo "📁 创建数据目录..."
mkdir -p data/{clickhouse,milvus,redis,etcd,minio}
mkdir -p logs

# 检查环境变量
if [ ! -f ".env" ]; then
    echo "❌ 环境变量文件.env不存在，请先配置"
    exit 1
fi

# 启动基础设施
echo "🏗️ 启动基础设施服务..."
docker-compose -f docker-compose.milvus.yml up -d
docker-compose -f docker-compose.clickhouse.yml up -d

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 30

# 初始化数据库
echo "🗄️ 初始化数据库..."
python scripts/init_clickhouse.py
python scripts/init_milvus.py

# 启动应用
echo "🚀 启动应用服务..."
docker-compose -f docker-compose.prod.yml up -d hkex-api

# 健康检查
echo "🔍 执行健康检查..."
for i in {1..10}; do
    if curl -f http://localhost:8168/health > /dev/null 2>&1; then
        echo "✅ 服务部署成功！"
        echo "📡 API文档: http://localhost:8168/docs"
        exit 0
    fi
    echo "⏳ 等待服务启动... ($i/10)"
    sleep 10
done

echo "❌ 服务启动失败，请检查日志"
exit 1
```

创建 `scripts/backup.sh`:
```bash
#!/bin/bash

BACKUP_DIR="backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p $BACKUP_DIR

echo "📦 开始备份数据..."

# 备份ClickHouse数据
echo "📊 备份ClickHouse数据..."
docker exec hkex-clickhouse clickhouse-client --query "BACKUP DATABASE hkex_analysis TO Disk('default', '$BACKUP_DIR/clickhouse_backup')"

# 备份Milvus数据
echo "🔍 备份Milvus数据..."
cp -r data/milvus $BACKUP_DIR/

# 备份Redis数据
echo "💾 备份Redis数据..."
docker exec hkex-redis redis-cli BGSAVE
cp data/redis/dump.rdb $BACKUP_DIR/

# 备份配置文件
echo "⚙️ 备份配置文件..."
cp .env $BACKUP_DIR/
cp -r sql/ $BACKUP_DIR/

echo "✅ 备份完成: $BACKUP_DIR"
```

### 2. 监控脚本

创建 `scripts/monitor.sh`:
```bash
#!/bin/bash

echo "📊 HKEX系统监控报告 - $(date)"
echo "================================"

# 检查容器状态
echo "🐳 容器状态:"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo ""

# 检查服务健康
echo "❤️ 服务健康状态:"
services=("http://localhost:8168/health" "http://localhost:8124/ping" "http://localhost:19530/health")
for service in "${services[@]}"; do
    if curl -f $service > /dev/null 2>&1; then
        echo "✅ $service"
    else
        echo "❌ $service"
    fi
done

echo ""

# 检查资源使用
echo "💻 资源使用情况:"
docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"

echo ""

# 检查磁盘空间
echo "💾 磁盘使用情况:"
df -h data/

echo ""

# 检查日志错误
echo "🚨 最近错误日志:"
if [ -f "logs/app.log" ]; then
    tail -n 20 logs/app.log | grep -i error || echo "无错误日志"
else
    echo "日志文件不存在"
fi
```

### 3. 更新脚本

创建 `scripts/update.sh`:
```bash
#!/bin/bash

set -e

echo "🔄 开始更新HKEX智能分析系统..."

# 备份当前版本
echo "📦 备份当前版本..."
./scripts/backup.sh

# 拉取最新代码
echo "📥 拉取最新代码..."
git pull origin main

# 重建镜像
echo "🏗️ 重建应用镜像..."
docker build -t hkex-agent:latest .

# 滚动更新
echo "🔄 执行滚动更新..."
docker-compose -f docker-compose.prod.yml up -d --no-deps hkex-api

# 健康检查
echo "🔍 执行健康检查..."
for i in {1..10}; do
    if curl -f http://localhost:8168/health > /dev/null 2>&1; then
        echo "✅ 更新成功！"
        exit 0
    fi
    echo "⏳ 等待服务启动... ($i/10)"
    sleep 10
done

echo "❌ 更新失败，请检查日志"
exit 1
```

## 🔍 故障排查

### 常见问题及解决方案

#### 1. 服务启动失败

**问题**: 容器无法启动
```bash
# 检查容器日志
docker-compose logs hkex-api

# 检查端口占用
netstat -tulpn | grep :8168

# 检查磁盘空间
df -h

# 检查内存使用
free -h
```

**解决方案**:
- 检查端口冲突
- 确保有足够的磁盘空间和内存
- 检查环境变量配置
- 验证Docker网络配置

#### 2. 数据库连接失败

**问题**: 无法连接ClickHouse或Milvus
```bash
# 测试ClickHouse连接
curl "http://localhost:8124/ping"

# 测试Milvus连接
curl "http://localhost:19530/health"

# 检查容器网络
docker network ls
docker network inspect hkex_default
```

**解决方案**:
- 确保数据库容器正在运行
- 检查网络配置和端口映射
- 验证防火墙设置
- 查看数据库容器日志

#### 3. API响应缓慢

**问题**: API响应时间过长
```bash
# 检查系统资源
docker stats

# 检查数据库性能
curl "http://localhost:8124/" -d "SELECT count() FROM system.processes"

# 检查Milvus集合状态
curl -X GET "http://localhost:19530/v1/collection/stats" -H "Content-Type: application/json"
```

**解决方案**:
- 增加系统资源 (CPU/内存)
- 优化数据库查询
- 调整并发处理数量
- 检查网络延迟

#### 4. 内存不足

**问题**: 系统内存耗尽
```bash
# 检查内存使用
free -h
docker stats --no-stream

# 清理未使用的镜像和容器
docker system prune -a

# 重启服务
docker-compose restart
```

**解决方案**:
- 增加系统内存
- 调整容器内存限制
- 优化应用内存使用
- 实施内存监控和告警

### 日志分析

#### 应用日志
```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
grep "ERROR" logs/app.log | tail -20

# 查看API访问日志
grep "POST\|GET" logs/app.log | tail -20
```

#### 容器日志
```bash
# 查看所有容器日志
docker-compose logs

# 查看特定服务日志
docker-compose logs -f hkex-api
docker-compose logs -f clickhouse
docker-compose logs -f milvus-standalone
```

#### 系统日志
```bash
# 查看系统日志
journalctl -u docker
dmesg | tail -20

# 查看磁盘使用
du -sh data/*
du -sh logs/*
```

## 📊 性能优化

### 1. 应用层优化

```python
# 调整Uvicorn配置
uvicorn main:app \
  --host 0.0.0.0 \
  --port 8168 \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --max-requests 1000 \
  --max-requests-jitter 100
```

### 2. 数据库优化

#### ClickHouse优化
```sql
-- 优化表设置
ALTER TABLE hkex_analysis.rights_issue 
MODIFY SETTING index_granularity = 8192;

-- 创建物化视图
CREATE MATERIALIZED VIEW rights_issue_summary
ENGINE = SummingMergeTree()
ORDER BY (stock_code, toYYYYMM(announcement_date))
AS SELECT 
    stock_code,
    toYYYYMM(announcement_date) as month,
    count() as event_count,
    avg(subscription_price) as avg_price
FROM hkex_analysis.rights_issue
GROUP BY stock_code, month;
```

#### Milvus优化
```python
# 优化索引参数
index_params = {
    "metric_type": "COSINE",
    "index_type": "IVF_SQ8",
    "params": {
        "nlist": 2048,
        "m": 8,
        "nbits": 8
    }
}

# 优化搜索参数
search_params = {
    "metric_type": "COSINE",
    "params": {
        "nprobe": 16
    }
}
```

### 3. 缓存优化

```python
# Redis缓存配置优化
redis_config = {
    "maxmemory": "2gb",
    "maxmemory-policy": "allkeys-lru",
    "save": "900 1 300 10 60 10000",
    "tcp-keepalive": 300
}
```

## 🔒 安全加固

### 1. 网络安全

```bash
# 配置防火墙
ufw enable
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw deny 8168/tcp   # 禁止直接访问应用端口
```

### 2. 容器安全

```dockerfile
# 使用非root用户
RUN useradd -m -u 1000 appuser
USER appuser

# 只读根文件系统
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8168"]
```

### 3. 数据安全

```yaml
# 数据加密卷
volumes:
  clickhouse-data:
    driver: local
    driver_opts:
      type: none
      o: bind,encryption=aes256
      device: /encrypted/clickhouse
```

---

**🚀 HKEX智能分析系统部署指南 - 从开发到生产的完整部署方案** 🎯
