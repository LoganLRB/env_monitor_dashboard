variable "project" {
  description = "Project name, used as a prefix for all resources"
  type        = string
  default     = "env-monitor-dashboard"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "vpc_id" {
  description = "VPC ID to deploy the dashboard ECS service into (use env_monitor_streaming VPC)"
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnet IDs for the ECS tasks"
  type        = list(string)
}

variable "public_subnet_ids" {
  description = "Public subnet IDs for the ALB"
  type        = list(string)
}

variable "data_lake_bucket" {
  description = "S3 bucket name for the env_monitor_batch Gold mart data"
  type        = string
}
