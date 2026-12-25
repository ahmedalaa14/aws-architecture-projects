variable "aws_region" {
  description = "AWS region for the ECS Fargate deployment"
  type        = string
  default     = "eu-central-1"
}

variable "project_name" {
  description = "Lowercase project prefix"
  type        = string
  default     = "aws-lab-ecs-tf"
}

variable "container_image" {
  description = "Container image URI to run on ECS"
  type        = string
  default     = "public.ecr.aws/docker/library/python:3.12-slim"
}

variable "container_port" {
  description = "Port exposed by the container"
  type        = number
  default     = 8000
}

variable "desired_count" {
  description = "Initial desired number of Fargate tasks"
  type        = number
  default     = 2
}
