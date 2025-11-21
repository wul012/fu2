# FinLab 部署指南

## 目录
1. [环境要求](#环境要求)
2. [开发环境部署](#开发环境部署)
3. [生产环境部署](#生产环境部署)
4. [Docker部署](#docker部署)
5. [监控与维护](#监控与维护)

---

## 1. 环境要求

### 1.1 硬件要求

**最低配置**:
- CPU: 2核
- 内存: 4GB
- 硬盘: 20GB

**推荐配置**:
- CPU: 4核+
- 内存: 8GB+
- 硬盘: 50GB+ SSD

### 1.2 软件要求

**后端**:
- Python: 3.9+
- MySQL: 8.0+
- pip: 最新版本

**前端**:
- Node.js: 16+
- npm: 8+ 或 pnpm: 7+

**可选**:
- Redis: 6.0+ (缓存)
- Nginx: 1.20+ (生产部署)

---

## 2. 开发环境部署

### 2.1 克隆项目

```bash
git clone https://github.com/yourname/finlab.git
cd finlab
```

### 2.2 后端部署

#### 步骤1: 创建虚拟环境

```bash
cd DjangoProject
python -m venv venv

# Windows激活
venv\Scripts\activate

# Linux/Mac激活
source venv/bin/activate
```

#### 步骤2: 安装依赖

```bash
pip install -r requirements.txt
```

**requirements.txt内容**:
```
Django==4.2.7
djangorestframework==3.14.0
mysqlclient==2.2.0
pandas==2.1.3
numpy==1.26.2
scikit-learn==1.3.2
yfinance==0.2.32
reportlab==4.0.7
matplotlib==3.8.2
APScheduler==3.10.4
django-cors-headers==4.3.0
```

#### 步骤3: 配置数据库

创建MySQL数据库:
```sql
CREATE DATABASE finlab_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'finlab_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON finlab_db.* TO 'finlab_user'@'localhost';
FLUSH PRIVILEGES;
```

修改`DjangoProject/settings.py`:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'finlab_db',
        'USER': 'finlab_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '3306',
    }
}
```

#### 步骤4: 数据库迁移

```bash
python manage.py makemigrations
python manage.py migrate
```

#### 步骤5: 创建超级用户

```bash
python manage.py createsuperuser
```

#### 步骤6: 初始化数据

```bash
python manage.py shell
```

```python
from api.models import Symbol

# 创建货币对
symbols_data = [
    {'symbol': 'USDCNY=X', 'name': '美元/人民币', 'asset_type': 'forex'},
    {'symbol': 'GC=F', 'name': '黄金期货', 'asset_type': 'commodity'},
    {'symbol': 'DX-Y.NYB', 'name': '美元指数', 'asset_type': 'index'},
    {'symbol': 'CL=F', 'name': '原油期货', 'asset_type': 'commodity'},
    {'symbol': 'EURUSD=X', 'name': '欧元/美元', 'asset_type': 'forex'},
    {'symbol': 'GBPUSD=X', 'name': '英镑/美元', 'asset_type': 'forex'},
]

for data in symbols_data:
    Symbol.objects.get_or_create(**data)
```

#### 步骤7: 启动后端服务

```bash
python manage.py runserver 8000
```

访问: http://localhost:8000/admin

### 2.3 前端部署

#### 步骤1: 安装依赖

```bash
cd vue
npm install
# 或使用pnpm
pnpm install
```

#### 步骤2: 配置API地址

修改`vue/src/api/index.js`:
```javascript
const API_BASE = 'http://127.0.0.1:8000/api'
```

#### 步骤3: 启动开发服务器

```bash
npm run dev
```

访问: http://localhost:5173

---

## 3. 生产环境部署

### 3.1 后端生产部署

#### 步骤1: 安装Gunicorn

```bash
pip install gunicorn
```

#### 步骤2: 配置Django生产设置

修改`settings.py`:
```python
DEBUG = False
ALLOWED_HOSTS = ['your-domain.com', 'your-ip']

STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATIC_URL = '/static/'

# 安全设置
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

#### 步骤3: 收集静态文件

```bash
python manage.py collectstatic
```

#### 步骤4: 启动Gunicorn

```bash
gunicorn DjangoProject.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers 4 \
  --timeout 120 \
  --access-logfile access.log \
  --error-logfile error.log
```

#### 步骤5: 使用Supervisor管理进程

安装Supervisor:
```bash
sudo apt install supervisor
```

创建配置`/etc/supervisor/conf.d/finlab.conf`:
```ini
[program:finlab]
command=/path/to/venv/bin/gunicorn DjangoProject.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers 4
directory=/path/to/DjangoProject
user=www-data
autostart=true
autorestart=true
stdout_logfile=/var/log/finlab/gunicorn.log
stderr_logfile=/var/log/finlab/gunicorn_error.log
```

启动服务:
```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start finlab
```

### 3.2 前端生产部署

#### 步骤1: 构建生产版本

```bash
cd vue
npm run build
```

生成的文件在`vue/dist`目录

#### 步骤2: 配置Nginx

创建配置`/etc/nginx/sites-available/finlab`:
```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    # 前端静态文件
    location / {
        root /path/to/vue/dist;
        try_files $uri $uri/ /index.html;
    }
    
    # API代理
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # Django静态文件
    location /static/ {
        alias /path/to/DjangoProject/staticfiles/;
    }
    
    # 上传文件大小限制
    client_max_body_size 20M;
}
```

启用配置:
```bash
sudo ln -s /etc/nginx/sites-available/finlab /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 3.3 SSL证书配置

使用Let's Encrypt:
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

Nginx自动更新为HTTPS配置:
```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    
    # ... 其他配置
}

server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

---

## 4. Docker部署

### 4.1 Dockerfile (后端)

创建`DjangoProject/Dockerfile`:
```dockerfile
FROM python:3.9-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 收集静态文件
RUN python manage.py collectstatic --noinput

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["gunicorn", "DjangoProject.wsgi:application", "--bind", "0.0.0.0:8000"]
```

### 4.2 Dockerfile (前端)

创建`vue/Dockerfile`:
```dockerfile
FROM node:16-alpine as build

WORKDIR /app

# 安装依赖
COPY package*.json ./
RUN npm install

# 构建项目
COPY . .
RUN npm run build

# 生产环境
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### 4.3 Docker Compose

创建`docker-compose.yml`:
```yaml
version: '3.8'

services:
  db:
    image: mysql:8.0
    environment:
      MYSQL_DATABASE: finlab_db
      MYSQL_USER: finlab_user
      MYSQL_PASSWORD: finlab_pass
      MYSQL_ROOT_PASSWORD: root_pass
    volumes:
      - mysql_data:/var/lib/mysql
    ports:
      - "3306:3306"

  backend:
    build: ./DjangoProject
    command: gunicorn DjangoProject.wsgi:application --bind 0.0.0.0:8000
    volumes:
      - ./DjangoProject:/app
      - static_volume:/app/staticfiles
    ports:
      - "8000:8000"
    depends_on:
      - db
    environment:
      - DATABASE_HOST=db
      - DATABASE_PORT=3306

  frontend:
    build: ./vue
    ports:
      - "80:80"
    depends_on:
      - backend

volumes:
  mysql_data:
  static_volume:
```

启动服务:
```bash
docker-compose up -d
```

---

## 5. 监控与维护

### 5.1 日志管理

**后端日志配置** (`settings.py`):
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/finlab.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
```

### 5.2 性能监控

使用Django Debug Toolbar (开发环境):
```bash
pip install django-debug-toolbar
```

生产环境使用New Relic或Sentry:
```bash
pip install sentry-sdk
```

### 5.3 定时任务

使用APScheduler配置定时数据采集:
```python
from apscheduler.schedulers.background import BackgroundScheduler

def start_scheduler():
    scheduler = BackgroundScheduler()
    
    # 每天早上8点采集数据
    scheduler.add_job(
        fetch_daily_data,
        'cron',
        hour=8,
        minute=0
    )
    
    scheduler.start()
```

### 5.4 数据库备份

创建备份脚本`backup.sh`:
```bash
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/path/to/backups"
mysqldump -u finlab_user -p finlab_db > "$BACKUP_DIR/backup_$DATE.sql"
gzip "$BACKUP_DIR/backup_$DATE.sql"

# 保留最近7天的备份
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +7 -delete
```

添加到crontab:
```bash
crontab -e
# 每天凌晨2点备份
0 2 * * * /path/to/backup.sh
```

### 5.5 系统监控

**监控指标**:
- CPU使用率
- 内存使用率
- 磁盘使用率
- 数据库连接数
- API响应时间

**监控工具**:
- Prometheus + Grafana
- Datadog
- AWS CloudWatch

---

## 常见问题

### Q1: 数据库连接失败
**A**: 检查MySQL服务是否启动，防火墙规则，用户权限配置

### Q2: 前端API调用404
**A**: 检查Nginx代理配置，后端服务是否启动

### Q3: 模型训练内存不足
**A**: 减少特征数量，增加服务器内存，或使用分批训练

### Q4: 静态文件404
**A**: 运行`python manage.py collectstatic`，检查Nginx静态文件路径

---

**文档版本**: v1.0  
**最后更新**: 2024-11-20
