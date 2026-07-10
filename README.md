# env_monitor_dashboard

Read API for the Smart City Wildfire & Environmental Monitoring system. Serves real-time sensor state and alerts from Redis (populated by [env_monitor_streaming](https://github.com/LoganLRB/env_monitor_streaming)) and historical zone-level data from the S3 Gold mart (populated by [env_monitor_batch](https://github.com/LoganLRB/env_monitor_batch)).

## Endpoints

```
GET /health                          Health check
GET /v1/sensors                      Current state for all active sensors (from Redis)
GET /v1/sensors/stream               SSE live feed via Redis pub/sub (sensor.live channel)
GET /v1/sensors/{sensor_id}/history  15-minute rolling history for a single sensor
GET /v1/zones                        Zone summaries aggregated from current sensor state
GET /v1/zones/{zone_id}/history      Daily Gold mart data for a zone (last 30 days)
```

### SSE event format

```
event: sensor_reading
data: {"sensor_id":"SNS-001","zone_id":"zone-a","timestamp":"...","temperature_f":82.4,...}
```

Events are published by `env_monitor_streaming`'s state consumer to the `sensor.live` Redis channel and re-emitted here. One event fires per sensor reading as it arrives.

## Architecture

```
env_monitor_streaming
  Redis pub/sub: sensor.live
  Redis keys:   sensor:current:{id}   (10-min TTL)
                sensor:history:{id}   (15-min sorted set)
        |
        v  env_monitor_dashboard (FastAPI, port 8001)
        |
        +-- GET /v1/sensors             <- Redis mget all current keys
        +-- GET /v1/sensors/stream      <- Redis pub/sub subscribe
        +-- GET /v1/sensors/{id}/history <- Redis zrangebyscore
        +-- GET /v1/zones               <- Aggregated from Redis current state
        +-- GET /v1/zones/{id}/history  <- S3 Gold mart (pyarrow + s3fs)
                                              env_monitor_batch
                                              s3://<bucket>/sensor-data/gold/wildfire_risk/
```

In production, `REDIS_URL` is shared via SSM at `/env-monitor-shared/REDIS_URL` (written by `env_monitor_streaming`). The dashboard reads from both `/env-monitor-dashboard/*` and `/env-monitor-shared/*` at startup.

## Infrastructure (Terraform)

The dashboard deploys into the same VPC as `env_monitor_streaming`. Pass the streaming VPC and subnet IDs as variables.

```bash
# One-time: create the Terraform state bucket and DynamoDB lock table manually
# (shared with env_monitor_streaming if already created)
aws s3 mb s3://env-monitor-terraform-state
aws dynamodb create-table \
  --table-name env-monitor-terraform-locks \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

cd terraform
terraform init
terraform apply \
  -var="vpc_id=<streaming-vpc-id>" \
  -var='private_subnet_ids=["subnet-xxx","subnet-yyy"]' \
  -var='public_subnet_ids=["subnet-aaa","subnet-bbb"]' \
  -var="data_lake_bucket=<env-monitor-batch-data-lake-bucket>"
```

Resources created:

| Resource | Purpose |
|---|---|
| ECS Fargate service | Runs the dashboard container on port 8001 |
| ECR repository | Docker image storage |
| ALB (public port 80) | Public HTTP entry point; forwards to ECS on port 8001 |
| IAM task role | S3 read on the Gold mart bucket + SSM read on `/env-monitor-dashboard/*` and `/env-monitor-shared/*` |
| SSM parameter `/{project}/S3_BUCKET` | Dashboard-specific config namespace |

## Local Development

The dashboard depends on two upstream services. Start them in this order:

### 1. Start env_monitor_api (required)

The API is the source of all sensor data. Start it first.

```bash
cd ../env_monitor_api
source env_monitor_api/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --env-file .env --reload
```

Verify: `curl http://localhost:8000/health`

### 2. Start env_monitor_streaming (required for live view)

The streaming pipeline writes live sensor state to Redis and publishes on the `sensor.live` pub/sub channel. The dashboard live view and SSE endpoint depend on this Redis data.

```bash
cd ../env_monitor_streaming
docker compose up --build -d
```

This starts Kafka, Redis (port 6379), and the streaming service. Verify data is flowing:

```bash
docker compose logs streaming -f
# You should see: "Connected. Kafka: sensor.readings  Redis: sensor.live"
```

Spot-check that Redis is being written to:

```bash
docker exec env_monitor_streaming-redis-1 redis-cli keys "sensor:*"
```

### 3. Start the dashboard

```bash
cd ../env_monitor_dashboard
cp .env.example .env
python -m venv env_monitor_dashboard
source env_monitor_dashboard/bin/activate     # Windows: env_monitor_dashboard\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --env-file .env --reload
```

Open **http://localhost:8001** in a browser. The live dashboard shows zone cards (click any card to expand daily history) and a sensor table that updates in real time via SSE. A pulsing green dot in the top-right indicates the SSE connection is active. Interactive API docs are at http://localhost:8001/docs.

### 4. Populate historical batch data (optional)

The zone history panel pulls daily records from the Gold mart in S3. Without batch data the panel shows an empty state message. To populate it, run the batch pipeline.

**Start env_monitor_batch:**

```bash
cd ../env_monitor_batch
cp .env.example .env
docker compose up --build -d
```

This starts Airflow (port 8080), Postgres, and LocalStack S3 (port 4566). Wait about 60 seconds for Airflow to initialize, then trigger DAG runs for the dates you want to see:

```bash
# Trigger for today
docker compose exec airflow-scheduler \
  airflow dags trigger sensor_batch_pipeline

# Trigger for a specific past date
docker compose exec airflow-scheduler \
  airflow dags trigger sensor_batch_pipeline \
  -e 2026-07-01T00:00:00+00:00
```

Or use the Airflow UI at http://localhost:8080 (admin / admin) to trigger runs and watch the task grid. Each run takes about 30-60 seconds locally.

Verify the Gold mart was written before opening the history panel:

```bash
docker compose exec localstack \
  awslocal s3 ls s3://env-monitor-local/sensor-data/gold/wildfire_risk/ --recursive
```

### Verify API endpoints

```bash
# Current sensor state
curl http://localhost:8001/v1/sensors | python3 -m json.tool

# Zone summaries
curl http://localhost:8001/v1/zones | python3 -m json.tool

# 15-min rolling history for a single sensor
curl http://localhost:8001/v1/sensors/SNS-001/history | python3 -m json.tool

# Zone daily history from Gold mart (empty daily_records until batch has run)
curl http://localhost:8001/v1/zones/zone-a/history | python3 -m json.tool

# SSE live stream (Ctrl-C to stop)
curl -N http://localhost:8001/v1/sensors/stream
```

## Running with Docker

```bash
docker compose up --build
```

The dashboard container reads `REDIS_URL` from the `.env` file. For it to reach the streaming Redis container, either put them on a shared Docker network or use `host.docker.internal`.

## Tests

```bash
python -m venv env_monitor_dashboard
source env_monitor_dashboard/bin/activate
pip install -r requirements.txt
python -m unittest discover tests -v
```

Tests use `fakeredis` for Redis mocking and `moto[s3]` for S3. No running Redis, LocalStack, or AWS credentials required.

## Configuration

All settings are managed via `app/config.py` (pydantic-settings). In production, values are loaded from AWS SSM at startup (`/env-monitor-dashboard/*` and `/env-monitor-shared/*`); in local dev they are read from `.env`.

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `local` | Set to anything other than `local` to enable SSM loading |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL; in prod read from `/env-monitor-shared/REDIS_URL` |
| `S3_BUCKET` | `env-monitor-data-lake` | S3 bucket containing the Gold mart data (use `env-monitor-local` for LocalStack) |
| `S3_PREFIX` | `sensor-data` | Key prefix within the bucket; Gold mart lives at `{S3_PREFIX}/gold/` |
| `LOCALSTACK_ENDPOINT` | `http://localhost:4566` | LocalStack endpoint; only used when `ENVIRONMENT=local` |

## CI/CD (GitHub Actions)

| Workflow | Trigger | What it does |
|---|---|---|
| `plan.yml` | PR to `main` | `terraform init` + `plan`; posts collapsible output as a PR comment; blocks merge if plan fails |
| `deploy.yml` | Manual (`workflow_dispatch`) | Runs tests, `terraform apply`, builds and pushes Docker image to ECR, forces ECS redeployment |

**Required GitHub Actions variables** (Settings > Secrets and variables > Actions > Variables):

- `AWS_ROLE_DEV`: OIDC role ARN for the dev environment
- `VPC_ID`: VPC ID from the `env_monitor_streaming` Terraform output
- `PRIVATE_SUBNET_IDS`: JSON array of private subnet IDs, e.g. `["subnet-xxx","subnet-yyy"]`
- `PUBLIC_SUBNET_IDS`: JSON array of public subnet IDs for the ALB
- `DATA_LAKE_BUCKET`: S3 bucket name from the `env_monitor_batch` deployment

## Project Structure

```
env_monitor_dashboard/
├── app/
│   ├── config.py                    # Pydantic Settings + SSM loader (reads shared + own prefix)
│   ├── models.py                    # SensorReading, SensorHistory, ZoneSummary, ZoneHistory
│   ├── main.py                      # FastAPI app: startup wires RedisService + S3Service globals
│   ├── routers/
│   │   ├── sensors.py               # /v1/sensors, /v1/sensors/stream (SSE), /v1/sensors/{id}/history
│   │   └── zones.py                 # /v1/zones, /v1/zones/{id}/history
│   └── services/
│       ├── redis_service.py         # get_all_current(), get_zone_summaries(), subscribe_live()
│       └── s3_service.py            # get_zone_history() via pyarrow + s3fs; missing partitions skipped
├── terraform/
│   ├── providers.tf / backend.tf / variables.tf / outputs.tf
│   ├── alb.tf                       # ALB + target group + listener (port 80 -> port 8001)
│   ├── ecr.tf                       # ECR repository
│   ├── ecs.tf                       # ECS cluster + Fargate task + service (512 CPU, 1024 MB)
│   ├── iam.tf                       # Task role: S3 read on Gold mart + SSM read on both prefixes
│   └── ssm.tf                       # Dashboard-specific SSM namespace
├── .github/workflows/
│   ├── plan.yml                     # Terraform plan on PR, output posted as comment
│   └── deploy.yml                   # Manual dispatch: test + terraform apply + ECR push + ECS redeploy
├── tests/
│   ├── test_sensors.py              # Sensor endpoints (fakeredis)
│   └── test_zones.py                # Zone endpoints (fakeredis + moto[s3])
├── requirements.txt
├── Dockerfile
└── docker-compose.yml               # Local dev container (reads .env for Redis + S3 config)
```
