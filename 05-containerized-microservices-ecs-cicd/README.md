# Project 05: Containerized Microservice on ECS Fargate + CI/CD (OIDC)

An advanced project bridging **Cloud Architecture** and **DevOps**: a Python microservice packaged in a hardened, non-root **Docker container**, built automatically in **GitHub Actions** using **AWS IAM OIDC** (zero long-lived access keys!), pushed to **Amazon ECR** (with Scan on Push + Lifecycle Policy), and deployed to **Amazon ECS Fargate** behind an **ALB** with **Auto Scaling** and a **Deployment Circuit Breaker** for automatic rollback on failed releases.

> ⚠️ **Cost Warning:**  
> This project runs an **ALB** and **2 Fargate tasks** (0.25 vCPU / 512 MiB — the smallest cost-effective sizing) across **2 Public Subnets** (omitting a NAT Gateway to save **~$32/month** in lab mode). Always delete the stack immediately after your session!

---

## 1. Architecture Diagram (Runtime + CI/CD Pipeline)

![Project 05 Architecture Diagram](./architecture.png)

<details>
<summary>View Mermaid Diagram Source</summary>

```mermaid
flowchart TB
    subgraph CICD["CI/CD Pipeline (Zero Static AWS Keys!)"]
        Dev["Developer git push main"] --> GHA["GitHub Actions Runner"]
        GHA -->|"OIDC AssumeRoleWithWebIdentity"| IAM["IAM Deploy Role (OIDC Trust)"]
        GHA -->|"Build & Push (tag: git sha)"| ECR["Amazon ECR (ScanOnPush + Lifecycle: keep 5)"]
        GHA -->|"Render & Deploy TaskDef"| ECS_Svc["ECS Fargate Service (Circuit Breaker + Rollback)"]
    end

    subgraph Runtime["AWS VPC (2 AZs — No NAT Cost in Lab Mode)"]
        Users["Internet Users"] --> ALB["Application Load Balancer (HTTP 80)"]
        ALB -->|"Port 8000 (ECS-SG allows only ALB-SG)"| T1["Fargate Task 1 (AZ-a, non-root)"]
        ALB -->|"Port 8000 (ECS-SG allows only ALB-SG)"| T2["Fargate Task 2 (AZ-b, non-root)"]
        T1 -.->|"Task Execution Role"| ECR
        T1 -.->|"Logs"| CW["CloudWatch Logs (14d) + Container Insights"]
        T2 -.->|"Logs"| CW
    end

    ECS_Svc --> T1
    ECS_Svc --> T2
```

</details>

### Key Interview Distinction: **Task Execution Role** vs. **Task Role**
| Role | Used By | Typical Permissions |
|---|---|---|
| **Task Execution Role** | **ECS Agent** (infrastructure layer) | Pull images from `ECR`, send logs to `CloudWatch`, fetch startup secrets from `Secrets Manager` |
| **Task Role** | **Application code** inside the container | Read/write `S3`, `DynamoDB`, `SQS` — scoped with least privilege |

---

## 2. Project Structure

```text
05-containerized-microservices-ecs-cicd/
├── README.md
├── architecture.png
├── app/
│   ├── main.py                    # Flask microservice (/, /health, /api/v1/info)
│   ├── requirements.txt
│   ├── Dockerfile                 # python:3.12-slim non-root + HEALTHCHECK
│   └── .dockerignore
├── infra/
│   ├── cloudformation.yaml        # VPC + ECR + ECS Fargate + ALB + Auto Scaling + Circuit Breaker
│   └── terraform/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── cicd/
│   └── github-actions-deploy.yml  # OIDC + ECR + ECS deploy workflow
└── scripts/
    └── local_build_and_push.sh    # Test Docker locally and push to ECR
```

---

## 3. Test the Container Locally (Free Before AWS!)

```bash
cd 05-containerized-microservices-ecs-cicd/app
docker build -t aws-ecs-microservice:local .
docker run --rm -p 8000:8000 -e APP_VERSION=v1.0.0 -e ENVIRONMENT=local aws-ecs-microservice:local

# In another terminal:
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/info
```

---

## 4. Deploy to AWS (CloudFormation or Terraform)

### Option A: AWS CloudFormation
Deploy the infrastructure first with `DesiredCount=0` so the ECS service does not fail ALB health checks before your first application image is pushed to ECR.
```bash
cd 05-containerized-microservices-ecs-cicd

# 1) Create the base infrastructure with DesiredCount=0 until your first image is in ECR
aws cloudformation deploy \
  --template-file infra/cloudformation.yaml \
  --stack-name aws-lab-ecs \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides \
    ProjectName=aws-lab-ecs \
    DesiredCount=0

# 2) Build your image, push it to ECR, and update the Task Definition:
./scripts/local_build_and_push.sh aws-lab-ecs

# 3) Scale up to 2 Fargate tasks running the new image:
aws ecs update-service \
  --cluster aws-lab-ecs-cluster \
  --service aws-lab-ecs-service \
  --desired-count 2
```
> **Note:** Bootstrapping with `DesiredCount=0` ensures the `/health` check passes immediately on the first launch without relying on a placeholder image.

### Option B: Terraform
```bash
cd 05-containerized-microservices-ecs-cicd/infra/terraform
terraform init
terraform apply -var="project_name=aws-lab-ecs-tf"
```

---

## 5. Configure GitHub Actions with AWS OIDC (No Access Keys!)

Instead of storing static `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` values in GitHub Secrets, configure **OIDC Federation**:

1. **Create an OIDC Identity Provider in IAM:**
   - Provider URL: `https://token.actions.githubusercontent.com`
   - Audience: `sts.amazonaws.com`
2. **Create an IAM Deploy Role** with a trust policy restricted to your repository and branch:
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Effect": "Allow",
       "Principal": { "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com" },
       "Action": "sts:AssumeRoleWithWebIdentity",
       "Condition": {
         "StringEquals": { "token.actions.githubusercontent.com:aud": "sts.amazonaws.com" },
         "StringLike": { "token.actions.githubusercontent.com:sub": "repo:<YOUR_USER>/<YOUR_REPO>:ref:refs/heads/main" }
       }
     }]
   }
   ```
   - Permissions: push to the target `ECR` repository + `ecs:RegisterTaskDefinition` + `ecs:UpdateService` + `ecs:DescribeServices` + `iam:PassRole` on `TaskExecutionRole` and `TaskRole`.
3. Copy `cicd/github-actions-deploy.yml` to `.github/workflows/deploy.yml` in your repository and configure your GitHub Variables/Secrets (`AWS_ROLE_TO_ASSUME`, `AWS_REGION`, `ECR_REPOSITORY`, `ECS_CLUSTER`, `ECS_SERVICE`, `ECS_TASK_FAMILY`).

---

## 6. Verification

```bash
ALB_URL=$(aws cloudformation describe-stacks --stack-name aws-lab-ecs \
  --query "Stacks[0].Outputs[?OutputKey=='AlbURL'].OutputValue" --output text)

# Verify responses alternate between 2 distinct containers (different hostnames)
for i in {1..6}; do
  curl -sS "${ALB_URL}/api/v1/info"
  echo ""
done
```

---

## 7. Cleanup

```bash
# Force-delete the ECR repository (and images) first if needed
REPO=$(aws cloudformation describe-stacks --stack-name aws-lab-ecs \
  --query "Stacks[0].Outputs[?OutputKey=='EcrRepositoryName'].OutputValue" --output text 2>/dev/null || true)
if [[ -n "${REPO}" && "${REPO}" != "None" ]]; then
  aws ecr delete-repository --repository-name "${REPO}" --force || true
fi

aws cloudformation delete-stack --stack-name aws-lab-ecs
aws cloudformation wait stack-delete-complete --stack-name aws-lab-ecs
```

---

## 8. AWS Solutions Architect Interview Questions (Project 05)

1. **What is the difference between an ECS Task Execution Role and an ECS Task Role?**
   - *Answer:* The **Execution Role** is used by the ECS Agent to pull container images from ECR, ship logs to CloudWatch, and inject secrets. The **Task Role** is assumed by the application code running inside the container to interact with other AWS services.
2. **When is Fargate preferred over the EC2 launch type?**
   - *Answer:* Fargate provides **serverless containers**—AWS manages the host fleet, OS patching, and task isolation, and you pay only for requested vCPU and memory. The EC2 launch type is better suited for very large steady workloads or specialized hardware (e.g., GPUs or custom kernels).
3. **Why enable `DeploymentCircuitBreaker` with `Rollback: true` on an ECS Service?**
   - *Answer:* If a new release crashes or fails health checks repeatedly, the circuit breaker halts the rollout and **automatically rolls back** to the last healthy deployment instead of leaving the service degraded.
4. **Why is GitHub Actions OIDC safer than storing AWS Access Keys in GitHub Secrets?**
   - *Answer:* OIDC exchanges a signed token for **short-lived temporary credentials** scoped strictly to a repository/branch, eliminating long-lived keys that can leak or be forgotten during rotation.
5. **What do ECR `ImageScanningConfiguration` and `LifecyclePolicy` accomplish?**
   - *Answer:* **ScanOnPush** automatically checks pushed images for security vulnerabilities (CVEs). A **LifecyclePolicy** automatically expires old images (e.g., keeping only the 5 most recent tags) to control storage costs.
