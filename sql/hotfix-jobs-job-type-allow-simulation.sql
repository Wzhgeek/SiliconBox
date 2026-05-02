-- ===================================================================
-- 热修复：允许 jobs.job_type = 'simulation'
-- ===================================================================
-- 问题：远程后端在 simulation 流程中写入 jobs.job_type='simulation'，
--       但仓库 sql 初始化脚本中 CHECK 约束只允许 'simulate'，导致
--       psycopg.errors.CheckViolation: jobs_job_type_check
--
-- 修复：替换 jobs_job_type_check 约束，向 IN 列表添加 'simulation'
--       （保留 'simulate' 以兼容其他代码路径），不改任何业务代码
--
-- 在远程 Postgres 上执行：
--   psql -h <REMOTE_HOST> -U <USER> -d silicon_sandbox \
--     -f hotfix-jobs-job-type-allow-simulation.sql
--
-- 或在 docker-compose 本地：
--   docker exec -i silicon-sandbox-postgres \
--     psql -U silicon -d silicon_sandbox \
--     < sql/hotfix-jobs-job-type-allow-simulation.sql
-- ===================================================================

BEGIN;

-- 1. 旧约束存在则先删除（PostgreSQL 不支持 IF EXISTS 在所有版本一致，做法兜底）
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_job_type_check;

-- 2. 重新添加约束，IN 列表加入 'simulation'
ALTER TABLE jobs
  ADD CONSTRAINT jobs_job_type_check
  CHECK (job_type IN (
    'parse',
    'extract',
    'graph_sync',
    'agent_init',
    'simulate',
    'simulation',
    'report'
  ));

-- 3. 验证：列出当前约束
DO $$
DECLARE
  cnt INT;
BEGIN
  SELECT COUNT(*) INTO cnt
    FROM information_schema.check_constraints
   WHERE constraint_name = 'jobs_job_type_check';
  RAISE NOTICE 'jobs_job_type_check rebuilt, row count = %', cnt;
END $$;

COMMIT;
