terraform {
  backend "s3" {
    bucket         = "env-monitor-terraform-state"
    key            = "env-monitor-dashboard/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "env-monitor-terraform-locks"
    encrypt        = true
  }
}
