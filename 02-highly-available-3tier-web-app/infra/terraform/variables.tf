variable "aws_region" {
  description = "AWS region for the 3-tier deployment"
  type        = string
  default     = "eu-central-1"
}

variable "project_name" {
  description = "Prefix for resource naming"
  type        = string
  default     = "aws-lab-3tier-tf"
}

variable "enable_multi_az" {
  description = "Enable RDS Multi-AZ failover (false saves cost during study labs)"
  type        = bool
  default     = false
}

variable "single_nat_gateway" {
  description = "Use one shared NAT Gateway instead of one per AZ (saves ~50% NAT cost in labs)"
  type        = bool
  default     = true
}

variable "instance_type" {
  description = "EC2 instance type for app tier"
  type        = string
  default     = "t3.micro"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
}
