# Silicon Sandbox API

## 本地启动

1. 在仓库根目录复制环境变量文件：

```bash
cp .env.example .env
```

2. 启动 PostgreSQL 和 Neo4j：

```bash
docker compose up -d
```

3. 激活 Python 环境并安装依赖：

```bash
conda activate ss
pip install -r apps/api/requirements.txt
```

4. 启动 API：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

建议在 `apps/api` 目录执行第 4 步。

## 健康检查

```bash
curl http://127.0.0.1:8000/api/v1/health
```

成功时会返回 PostgreSQL 和 Neo4j 的连通状态。
