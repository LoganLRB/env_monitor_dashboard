# Dashboard reads REDIS_URL from /env-monitor-shared/REDIS_URL (written by env_monitor_streaming).
# Own SSM namespace for any dashboard-specific config added later.

resource "aws_ssm_parameter" "s3_bucket" {
  name  = "/${var.project}/S3_BUCKET"
  type  = "String"
  value = var.data_lake_bucket
}
