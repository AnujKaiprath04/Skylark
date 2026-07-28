variable "aws_region" {
  type        = string
  description = "Target AWS Region"
  default     = "us-east-1"
}

variable "s3_bucket_name" {
  type        = string
  description = "Unique S3 bucket name for dataset storage"
  default     = "enterprise-bi-datasets-prod-001"
}

variable "db_username" {
  type        = string
  description = "Username for the RDS PostgreSQL DB"
  default     = "dbadmin"
}

variable "db_password" {
  type        = string
  description = "Password for the RDS PostgreSQL DB"
  sensitive   = true
}
