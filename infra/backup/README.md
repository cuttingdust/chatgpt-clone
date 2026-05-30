# Phase 6.4 — Backup & restore

Postgres 逻辑备份（含 pgvector）与 MinIO 对象镜像备份。

## 手动备份

```bash
make backup-pg          # → backups/chatgpt-YYYYMMDD-HHMMSS.sql.gz
make backup-minio       # → backups/minio/chatgpt-files-YYYYMMDD-HHMMSS/
make backup-all         # 两者一起
```

依赖：`docker compose` 中 `postgres` + `minio` 已启动（`make up-deps`）。

## 验收

```bash
make backup-smoke       # Postgres dump + gzip 校验
make backup-all-smoke   # Postgres + MinIO
make backup-s3-smoke    # 上述 + 上传到 S3 兼容存储（dev 默认 MinIO offsite bucket）
make backup-prod-smoke  # S3 + Pushgateway 指标 + Prometheus 告警规则
make backup-helm-smoke  # Helm CronJob 模板渲染
```

## 定时备份（compose）

默认每天 **03:00** 执行 `backup-all.sh`：

```bash
make up-backup-cron
# 或自定义 cron：BACKUP_CRON='0 */6 * * *' make up-backup-cron
docker compose --profile backup logs -f backup-cron
```

日志：`/var/log/backup-cron.log`（容器内）。

## 定时备份（Helm / K8s）

`values.yaml` 默认 `backup.enabled: false`。启用示例：

```bash
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  --set backup.enabled=true \
  --set backup.pvc.storageClassName=standard
```

| CronJob | 默认 schedule | 说明 |
|---------|---------------|------|
| `*-pg-backup` | `0 3 * * *` | `pg_dump` → PVC `/backup` |
| `*-minio-backup` | `0 4 * * *` | `mc mirror` bucket → PVC |

保留天数：`backup.retentionDays`（默认 7）。

## Postgres 恢复（仅 dev）

```bash
bash infra/backup/pg-restore.sh backups/chatgpt-YYYYMMDD-HHMMSS.sql.gz
```

恢复后建议 `make migrate && make seed`。

## MinIO 恢复

将镜像目录拷回 bucket（dev，经 host 端口）：

```bash
docker run --rm --add-host host.docker.internal:host-gateway \
  -v "$PWD/backups/minio/chatgpt-files-YYYYMMDD-HHMMSS:/src:ro" \
  --entrypoint /bin/sh minio/mc:latest -c \
  'mc alias set local http://host.docker.internal:9000 minioadmin minioadmin && mc mirror --overwrite /src local/chatgpt-files'
```

K8s 集群内 CronJob 使用 `backup.minio.endpoint`（默认 `http://minio:9000`）。

## 告警

Prometheus 规则见 `infra/prometheus/alert_rules.yml`（含 `BackupStale` / `BackupComponentFailed`）；Alertmanager UI：`http://localhost:9093`。

备份成功后 Pushgateway 写入：

- `backup_last_success_timestamp{job="chatgpt_backup"}`
- `backup_last_run_success{component="postgres|minio|s3"}`

`make up-obs` 启动 Pushgateway（`:9091`）。Job 失败时检查 CronJob / compose 日志。

## S3 离站备份

`.env` 启用：

```bash
BACKUP_S3_ENABLED=true
BACKUP_S3_ENDPOINT=https://s3.amazonaws.com   # 或 MinIO / OSS
BACKUP_S3_BUCKET=your-offsite-bucket
BACKUP_S3_ACCESS_KEY=...
BACKUP_S3_SECRET_KEY=...
BACKUP_S3_PREFIX=chatgpt-clone
```

`backup-all.sh` 在本地 Postgres + MinIO 镜像完成后，将最新 dump 与对象目录上传到 `s3://$BUCKET/$PREFIX/$STAMP/`。

## 生产化（后续）

- Velero 卷级快照
- Alertmanager → email（Slack / PagerDuty 已支持）
