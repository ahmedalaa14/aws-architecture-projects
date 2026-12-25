output "alb_url" {
  description = "Public HTTP URL of the Application Load Balancer"
  value       = "http://${aws_lb.app.dns_name}"
}

output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "rds_endpoint" {
  description = "Private RDS MySQL endpoint"
  value       = aws_db_instance.mysql.address
}

output "db_secret_arn" {
  description = "Secrets Manager ARN for database credentials"
  value       = aws_secretsmanager_secret.db.arn
}
