# Hands-On AWS Architecture Projects (From Fundamentals to Solutions Architect)

Welcome to a practical portfolio and learning path for **AWS Cloud Architecture**.  
This repository contains **5 complete, production-inspired projects** ordered progressively from beginner to advanced. Every project is designed to be built in two ways:
1. **Manually via the AWS Management Console** — to understand every screen, setting, and service integration firsthand.
2. **Automatically via Infrastructure as Code (CloudFormation / SAM / Terraform)** — to practice repeatable, automated deployments ready for a cloud engineering portfolio.

---

## Project Roadmap

| # | Project | Architecture Pattern | Core AWS Services | SAA-C03 Exam Domains | Estimated Lab Cost | Path |
|---|---|---|---|---|---|---|
| **01** | **Secure Global Static Website Hosting** | Edge Caching + Private Origin (OAC) | `S3`, `CloudFront`, `CloudFront Functions`, `Route 53` (optional), `ACM` (optional) | Design Secure & High-Performing Architectures | Free within **Free Tier** (a few cents beyond) | [01-static-website-cdn](./01-static-website-cdn/README.md) |
| **02** | **Highly Available 3-Tier Web App** | Multi-AZ VPC + Auto Scaling + Secrets | `VPC`, `Subnets`, `IGW`, `NAT GW`, `ALB`, `EC2`, `ASG`, `RDS`, `Secrets Manager`, `IAM`, `SSM` | Resilient, Secure & High-Performing Architectures | **Includes billable resources** (`NAT Gateway`, `ALB`, `RDS`) — destroy after the lab! | [02-highly-available-3tier-web-app](./02-highly-available-3tier-web-app/README.md) |
| **03** | **Serverless REST API & Async Notifications** | Serverless API + Stream Events | `Cognito`, `API Gateway HTTP API`, `Lambda`, `DynamoDB` + `Streams`, `SNS`, `CloudWatch`, `X-Ray` | High-Performing, Secure & Cost-Optimized | Virtually free (within **Always Free** for light usage) | [03-serverless-crud-api](./03-serverless-crud-api/README.md) |
| **04** | **Event-Driven Media Processing Pipeline** | Decoupled Async + DLQ + Idempotency | `S3`, `EventBridge`, `SQS`, `DLQ`, `Lambda`, `DynamoDB`, `CloudWatch Alarms`, `SNS` | Resilient & High-Performing Architectures | Virtually free (within **Free Tier**) | [04-event-driven-image-pipeline](./04-event-driven-image-pipeline/README.md) |
| **05** | **Containerized Microservice on ECS Fargate + CI/CD** | Serverless Containers + OIDC CI/CD | `ECR`, `ECS Fargate`, `ALB`, `VPC`, `IAM OIDC`, `CloudWatch Logs`, `Auto Scaling`, `GitHub Actions` | Secure, Resilient, High-Performing & Cost-Optimized | **Includes billable resources** (`ALB`, `Fargate Tasks`) — destroy after the lab! | [05-containerized-microservices-ecs-cicd](./05-containerized-microservices-ecs-cicd/README.md) |

---

## AWS Well-Architected Framework Coverage

| Pillar | Project 01 | Project 02 | Project 03 | Project 04 | Project 05 |
|---|:---:|:---:|:---:|:---:|:---:|
| **Operational Excellence** | IaC + Invalidation Scripts | SSM + UserData + IaC | SAM + Unit Tests + X-Ray | Alarms + DLQ + Unit Tests | GitHub Actions CI/CD + Container Insights |
| **Security** | Private S3 + OAC + Security Headers | 3-Tier SGs + Secrets Manager + IMDSv2 | Cognito JWT + Least Privilege IAM | Least Privilege + EventBridge Policy | OIDC (No Keys!) + Non-Root Container + ECR Scan |
| **Reliability** | CloudFront Edge Redundancy | Multi-AZ + ASG + RDS Multi-AZ | Serverless Managed HA | SQS + Retries + DLQ + Idempotency | Multi-AZ Tasks + Deployment Circuit Breaker |
| **Performance Efficiency** | Global CDN Caching | ALB + Horizontal Auto Scaling | On-Demand DynamoDB + HTTP API | Async Decoupling + Batching | Fargate Auto Scaling + Lightweight Image |
| **Cost Optimization** | No Servers (S3 + CDN) | Single-AZ/Single-NAT Lab Mode | Pay-Per-Request (Scale to Zero) | Event-Driven (Zero Idle Cost) | Fargate 0.25 vCPU + ECR Lifecycle Policy |
| **Sustainability** | Edge Caching reduces origin load | Right-sized Instances + ASG | Serverless (No idle compute) | Zero polling, pure events | Slim container image + auto-scaling |

---

## Getting Started (Recommended Study Loop)

Before starting any project, work through these prerequisite guides in order:
1. [SETUP_GUIDE.md](./00-prerequisites-and-setup/SETUP_GUIDE.md) — Secure your AWS account, configure **AWS Budgets**, and install local tools (`aws`, `sam`, `terraform`, `docker`, `python3`).
2. [cleanup-checklist.md](./00-prerequisites-and-setup/cleanup-checklist.md) — A quick verification checklist to run after every lab session to avoid surprise charges.

### Study Loop for Each Project:
1. **Read the Architecture:** Open the project `README.md`, trace the Mermaid diagram step by step, and understand *why* each service was chosen.
2. **Build in the Console:** Complete the manual Console walkthrough once to get comfortable with the settings and naming.
3. **Verify & Break Things:** Run the verification commands and tests (and intentionally trigger failures, like the `.corrupt` file in Project 04).
4. **Clean Up Manual Resources:** Delete every manually created resource.
5. **Rebuild with IaC:** Deploy the exact same architecture using CloudFormation, SAM, or Terraform to experience repeatable automation.
6. **Review Interview Questions:** Each project `README.md` ends with 5 solved AWS Solutions Architect interview questions.
7. **Destroy the Stack:** Never leave billable resources running idle!

---

## Repository Structure

```text
aws-architecture-projects/
├── README.md                                  # This file (roadmap & overview)
├── 00-prerequisites-and-setup/
│   ├── SETUP_GUIDE.md                         # Account hardening, Budgets, and CLI tools
│   └── cleanup-checklist.md                   # Verification commands to prevent surprise bills
├── 01-static-website-cdn/                     # S3 + CloudFront + OAC + Functions
├── 02-highly-available-3tier-web-app/         # VPC + ALB + EC2 ASG + RDS + SSM
├── 03-serverless-crud-api/                    # Cognito + HTTP API + Lambda + DynamoDB + SNS
├── 04-event-driven-image-pipeline/            # S3 + EventBridge + SQS/DLQ + Lambda + Alarms
└── 05-containerized-microservices-ecs-cicd/   # Docker + ECR + ECS Fargate + GitHub Actions OIDC
```

