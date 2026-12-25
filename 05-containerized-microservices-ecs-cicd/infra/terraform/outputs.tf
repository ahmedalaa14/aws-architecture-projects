output "alb_url" {
  description = "Public HTTP URL of the ALB"
  value       = "http://${aws_lb.app.dns_name}"
}

output "ecr_repository_uri" {
  description = "ECR repository URI"
  value       = aws_ecr_repository.service.repository_url
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "ecs_service_name" {
  description = "ECS service name"
  value       = aws_ecs_service.app.name
}
