variable "aws_region" {
  description = "AWS region to deploy the S3 bucket into"
  type        = string
  default     = "eu-central-1"
}

variable "project_prefix" {
  description = "Lowercase prefix for resource naming"
  type        = string
  default     = "aws-lab-static-tf"
}
