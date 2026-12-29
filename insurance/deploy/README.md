# 云服务器部署

`docker-compose.prod.yml` 一条命令拉起 backend + 中间件，**对外只暴露 80**，其余端口只绑 `127.0.0.1`。

服务按 profile / 环境变量分档：

| 档位 | 服务 | 内存 | 怎么起 |
|---|---|---|---|
| 默认（云上推荐） | postgres / redis / api / frontend | ≈ 0.7 G | `docker compose -f docker-compose.prod.yml up -d`；Milvus 用 **Zilliz Cloud 免费 Serverless**，embedding 用 DashScope API |
| `worker` | + rabbitmq / worker / beat（知识库增量更新） | 再加 ≈ 0.9 G | 追加 `--profile worker` |
| `local-milvus` | + etcd / minio / milvus（本地 Milvus，不填 `MILVUS_URI` 时用） | 再加 ≈ 1.5 G | 追加 `--profile local-milvus` |
| `ollama` | + ollama（本地向量化，不用 dashscope 时） | 再加 ≈ 1.2 G | 追加 `--profile ollama` |
| `tools` | + attu（Milvus 控制台，仅排错用） | 再加 ≈ 0.2 G | 追加 `--profile tools` |

**云上路线（Zilliz Cloud + DashScope，2 核 2 G 就能跑）：**

- 向量库：Zilliz Cloud 免费 Serverless 集群 → `MILVUS_URI` / `MILVUS_TOKEN`
- 向量化：DashScope `text-embedding-v4`（1024 维）→ `EMBEDDING_PROVIDER=dashscope`
- 重排：应用侧调 DashScope `gte-rerank-v2`（`RERANK_PROVIDER=auto` 时，填了 `MILVUS_URI` 就自动走 dashscope）
- 检索仍是 Milvus 的 dense + BM25 混合检索，引用卡片 / 条款高亮不受影响

## 机器要求

- Alibaba Cloud Linux 3 / CentOS / Rocky（`dnf`），或 Ubuntu 22.04 / 24.04（`apt` 安装 docker 同理）
- Docker Engine 24+ + compose 插件（`docker compose version`）
- 公网 IP + 带宽；安全组/防火墙放行 22、80（要 HTTPS 再加 443）
- **swap**：2 G 机器务必加 2–4 G（首次 `npm run build`、ingest 时兜底）

```bash
# 2G 机器建议加 4G swap
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
free -h
```

### 装 Docker（Alibaba Cloud Linux 3 / CentOS）

```bash
dnf install -y dnf-plugins-core
dnf config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
docker compose version
```

### 镜像源（国内机器）

写 `/etc/docker/daemon.json` 后 `systemctl restart docker`：

```json
{ "registry-mirrors": ["https://<你的加速地址>.mirror.aliyuncs.com"] }
```

阿里云容器镜像服务控制台有专属加速地址。默认档位只用 `postgres`、`redis`、自建镜像，都走 Docker Hub / 本机；
只有 `--profile local-milvus` 才需要 `quay.io/coreos/etcd`、`milvusdb/milvus`（不在 Docker Hub，需自己同步或改镜像地址）。

## 部署步骤

```bash
# 0. 拉代码
git clone https://github.com/LilSol9/Smart-Insurance-Mall.git
cd Smart-Insurance-Mall/insurance/deploy

# 1. compose 变量（数据库/中间件密码、对外端口）
cp .env.example .env
vim .env                      # 把 change-me-strong 换成自己的强密码

# 2. 后端配置（密钥都在这里，不要提交）
cp agent.env.example ../agent-service/.env
vim ../agent-service/.env
#   必填：DEEPSEEK_API_KEY、MINERU_TOKEN、AUTH_SECRET_KEY（openssl rand -hex 32）
#         DASHSCOPE_API_KEY（embedding + rerank 都用它）
#         MILVUS_URI、MILVUS_TOKEN（Zilliz Cloud 集群的 Public Endpoint 和 API Key）
#   DB_PASSWORD 要与 deploy/.env 的 POSTGRES_PASSWORD 一致
#   其余 host 值已是 compose 服务名（postgres / redis / rabbitmq / ollama）

# 3. build + 起默认档（首次 build 5-10 分钟，2C2G 上 npm build 会吃 swap，慢点等）
docker compose -f docker-compose.prod.yml up -d --build

# 4. 知识库全量入库（一次性任务；由 worker 镜像跑脚本，跑完容器退出）
docker compose --profile worker -f docker-compose.prod.yml run --rm --no-deps worker \
  python scripts/ingest_rag.py

# 5. 重置 demo 账号密码（初始化 SQL 里的 hash 是占位值）
docker compose --profile worker -f docker-compose.prod.yml run --rm --no-deps worker \
  python scripts/seed_demo_user.py --password '你的密码'

# 6.（可选）开知识库增量更新：rabbitmq + worker + beat 常驻
docker compose --profile worker -f docker-compose.prod.yml up -d
```

> 第 4/5 步的 `--no-deps`：worker 只是跑脚本的容器，不用把 rabbitmq / beat 都拉起来。
> 用 Zilliz Cloud 时不需要 `milvus/user.yaml`（那是本地 Milvus 服务端 rerank 的 key）；
> 只有 `--profile local-milvus` 才要 `cp milvus/user.yaml.example milvus/user.yaml` 再填 dashscope key。
> 换 embedding / rerank 后端（ollama ↔ dashscope）后 Milvus 里的向量作废，必须重跑一次 ingest。

## 验证

```bash
docker compose -f docker-compose.prod.yml ps            # 全部 Up（healthy）
docker compose -f docker-compose.prod.yml exec api python -c "import urllib.request as u;print(u.urlopen('http://127.0.0.1:8001/health').status)"
curl -sI http://127.0.0.1/ | head -1                     # HTTP/1.1 200 OK
curl -s http://127.0.0.1/api/v1/products | head -c 200   # 返回产品 JSON
docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}'   # 看真实内存占用
```

浏览器打开 `http://<服务器IP>/`：首页产品列表、登录弹窗、顾问页对话都应可用。

## 常用运维

```bash
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml restart api frontend
docker compose -f docker-compose.prod.yml down          # 停（数据卷保留）
docker compose -f docker-compose.prod.yml down -v       # 停并清库（谨慎）
```

中间件只在服务器本机可见，用 SSH 隧道访问：

```bash
ssh -L 15672:127.0.0.1:15672 -L 9001:127.0.0.1:9001 root@<服务器IP>
# RabbitMQ 管理台 http://localhost:15672、MinIO http://localhost:9001、Attu http://localhost:3000（需 --profile tools）
```

## 2 G 机器的注意点

- 默认档位（postgres/redis/api/frontend）约 0.7 G，2 G 内存 + 2–4 G swap 足够；首次 `npm run build` 会吃 swap，慢点等。
- 不要在 2 G 上同时开 `--profile worker` 和 ingest：先跑完 ingest 再开 worker 档。
- 确实要本地 Milvus（`--profile local-milvus`）时，它有 Go 堆软上限 `MILVUS_GOMEMLIMIT`（默认 1100MiB），
  2 G 上还是很勉强，只建议排错时临时开。
- 观察 `free -h` 与 `docker stats`：swap 使用持续 > 70% 就该考虑升级或拆服务。

## HTTPS（有域名后）

1. 域名 A 记录指向服务器 IP；
2. `docker-compose.prod.yml` 的 `frontend` 增加 `"443:443"`；
3. `frontend/nginx.conf` 增加 443 server 块（证书挂载进容器）；
4. certbot 申请 Let's Encrypt 证书（`certbot certonly --standalone` 需临时停 80，或改 webroot）。

## 和本机开发的差异

- `docker-compose.yml`（开发用）保留原样：端口全量映射、地址指向 `192.168.150.101`、含 ollama/rabbitmq/milvus。
- `docker-compose.prod.yml`：服务名寻址、端口只绑 127.0.0.1，profile 控制 worker/local-milvus/ollama/attu。
- 镜像内不含 `data/`（`.dockerignore` 排除），worker/ingest 通过 bind mount 读 PDF；换 PDF 后重跑一次 ingest。
- 换 embedding 后端（ollama ↔ dashscope）后旧向量作废，必须重跑 ingest。
