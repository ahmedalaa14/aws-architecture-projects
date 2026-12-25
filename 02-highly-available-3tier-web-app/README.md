# Project 02: Highly Available 3-Tier Web App (VPC + ALB + ASG + RDS)

The classic flagship AWS architecture and a cornerstone of the **Solutions Architect Associate (SAA-C03)** exam: a web application spread across **2 Availability Zones** with **3 isolated network tiers** (Public, Private App, Private DB), **Auto Scaling**, database credential management via **Secrets Manager**, and secure shell access via **SSM Session Manager**—with no open SSH port and no Bastion Host!

> ⚠️ **Important Cost Warning:**  
> This project provisions **hourly-billed resources** (**NAT Gateway**, **ALB**, **RDS**).  
> To minimize costs while learning, both the CloudFormation and Terraform templates include lab-friendly parameters:
> - `EnableMultiAZ=false` (runs RDS in a single AZ during labs)
> - `EnableSecondNatGateway=false` / `single_nat_gateway=true` (uses one NAT Gateway instead of two, cutting NAT Gateway cost by 50%!)  
> **Always destroy the stack immediately after finishing the lab!**

---

## 1. Architecture Diagram

![Project 02 Architecture Diagram](./architecture.png)

<details>
<summary>View Mermaid Diagram Source</summary>

```mermaid
flowchart TB
    Internet["Internet Users"] --> IGW["Internet Gateway (IGW)"]

    subgraph VPC["VPC (10.0.0.0/16)"]
        subgraph AZ1["Availability Zone A"]
            PubA["Public Subnet A (10.0.1.0/24)"]
            AppA["Private App Subnet A (10.0.11.0/24)"]
            DbA["Private DB Subnet A (10.0.21.0/24)"]
            NatA["NAT Gateway A"]
            Ec2A["EC2 App Instance A (SSM + IMDSv2)"]
            RdsPrimary["RDS MySQL (Primary)"]
        end

        subgraph AZ2["Availability Zone B"]
            PubB["Public Subnet B (10.0.2.0/24)"]
            AppB["Private App Subnet B (10.0.12.0/24)"]
            DbB["Private DB Subnet B (10.0.22.0/24)"]
            NatB["NAT Gateway B (Optional in Lab)"]
            Ec2B["EC2 App Instance B (SSM + IMDSv2)"]
            RdsStandby["RDS MySQL (Standby if Multi-AZ)"]
        end

        ALB["Application Load Balancer (ALB)"]
        SM["AWS Secrets Manager (DB Credentials)"]
    end

    IGW --> ALB
    ALB -->|"HTTP 8080 (App-SG allows only ALB-SG)"| Ec2A
    ALB -->|"HTTP 8080 (App-SG allows only ALB-SG)"| Ec2B
    Ec2A -->|"Outbound Updates"| NatA --> IGW
    Ec2B -->|"Outbound Updates"| NatB --> IGW
    Ec2A -->|"MySQL 3306 (DB-SG allows only App-SG)"| RdsPrimary
    Ec2B -->|"MySQL 3306 (DB-SG allows only App-SG)"| RdsPrimary
    Ec2A -.->|"IAM Role"| SM
    Ec2B -.->|"IAM Role"| SM
    RdsPrimary -.->|"Sync Replication (Multi-AZ)"| RdsStandby
```

</details>

---

## 2. VPC CIDR & Subnetting Table

| Tier | Subnet Name | Availability Zone | CIDR | Internet Route | Access Scope |
|---|---|---|---|---|---|
| Public | `public-subnet-a` | AZ-a | `10.0.1.0/24` | `0.0.0.0/0 → IGW` | ALB + NAT GW |
| Public | `public-subnet-b` | AZ-b | `10.0.2.0/24` | `0.0.0.0/0 → IGW` | ALB + NAT GW (optional) |
| Private App | `app-subnet-a` | AZ-a | `10.0.11.0/24` | `0.0.0.0/0 → NAT GW A` | EC2 ASG only |
| Private App | `app-subnet-b` | AZ-b | `10.0.12.0/24` | `0.0.0.0/0 → NAT GW B/A` | EC2 ASG only |
| Private DB | `db-subnet-a` | AZ-a | `10.0.21.0/24` | **No internet route** (local only) | RDS Primary |
| Private DB | `db-subnet-b` | AZ-b | `10.0.22.0/24` | **No internet route** (local only) | RDS Standby |

---

## 3. Security Group Chaining

Instead of opening ports to broad IP ranges, we use **Security Group references** (an AWS security best practice):

| Security Group | Inbound Rule | Source | Purpose |
|---|---|---|---|
| **ALB-SG** | `TCP 80` (and `443` with ACM) | `0.0.0.0/0` | Accept public user traffic |
| **App-SG** | `TCP 8080` | **ALB-SG** only | Only the ALB can reach EC2 instances |
| **DB-SG** | `TCP 3306` | **App-SG** only | Only the application tier can reach RDS |

### Why SSM Session Manager over a Bastion Host + SSH?
- **No port 22 (SSH)** open in any Security Group.
- **No `.pem` key pairs** to distribute or rotate.
- **Fully audited sessions** governed by IAM (`AmazonSSMManagedInstanceCore`).
- **No extra Bastion instance** to pay for or patch!

---

## 4. Project Structure

```text
02-highly-available-3tier-web-app/
├── README.md
├── architecture.png
├── app/
│   ├── app.py              # Flask app (IMDSv2 + Secrets Manager + SQLite fallback)
│   ├── requirements.txt    # Python dependencies
│   └── user_data.sh        # Bootstrap script to install & run the app as a systemd service
├── infra/
│   ├── cloudformation.yaml # VPC + ALB + ASG + RDS + Secrets Manager + IAM
│   └── terraform/
│       ├── main.tf         # Equivalent architecture in Terraform
│       ├── variables.tf
│       └── outputs.tf
└── scripts/
    └── load_test.sh        # Test AZ load distribution and simulate load
```

---

## 5. Manual Walkthrough (AWS Management Console)

1. **Create VPC, Subnets, and Route Tables:**
   - Open **VPC** → **Create VPC** → choose **VPC and more** (great visual builder).
   - CIDR: `10.0.0.0/16`, **2 AZs**, **2 Public subnets**, **4 Private subnets** (2 for App, 2 for DB).
   - **NAT gateways:** Choose `1 per AZ` (or `In 1 AZ` to save money during labs).
2. **Create the 3 Security Groups** in the exact chain order (`ALB-SG` → `App-SG` → `DB-SG`).
3. **Create a Secret in Secrets Manager:**
   - Choose **Other type of secret** and store `username`, `password`, `dbname`, `host`, and `port`.
4. **Create RDS MySQL:**
   - **DB Subnet Group:** Include `db-subnet-a` and `db-subnet-b`.
   - **Public access:** **No** (must remain private!).
   - **VPC security group:** `DB-SG`.
   - **Multi-AZ:** Use Single-AZ while learning, or Multi-AZ to test real automatic failover.
5. **Create an IAM Role for EC2:**
   - Trusted entity: **EC2**.
   - Policies: `AmazonSSMManagedInstanceCore` + scoped `secretsmanager:GetSecretValue` permission on the DB secret only.
6. **Create a Launch Template:**
   - AMI: **Amazon Linux 2023**.
   - Instance type: `t3.micro`.
   - Security Group: `App-SG`.
   - Advanced details → **IAM instance profile** = the new role, **Metadata version** = **V2 only (token required)**.
   - Paste `app/user_data.sh` (updating environment variables) into **User data**.
7. **Create the ALB & Target Group:**
   - **Target Group:** Type `Instances`, Protocol `HTTP`, Port `8080`, Health check path `/health`.
   - **ALB:** Internet-facing in `public-subnet-a` and `public-subnet-b`, Security Group `ALB-SG`.
8. **Create an Auto Scaling Group (ASG):**
   - Attach the Launch Template and select `app-subnet-a`, `app-subnet-b`.
   - **Desired = 2, Min = 2, Max = 4**.
   - Attach the Target Group.
   - Add a **Target tracking scaling policy** targeting `Average CPU utilization = 50%`.

---

## 6. Deploy with Infrastructure as Code (IaC)

### Option A: AWS CloudFormation (Recommended for Quick Deployment)
```bash
cd 02-highly-available-3tier-web-app

# Cost-optimized lab mode (Single NAT + Single-AZ RDS):
aws cloudformation deploy \
  --template-file infra/cloudformation.yaml \
  --stack-name aws-lab-3tier \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides \
    EnableMultiAZ=false \
    EnableSecondNatGateway=false \
    InstanceType=t3.micro \
    DBInstanceClass=db.t3.micro

# Production mode (Full Multi-AZ High Availability):
# EnableMultiAZ=true EnableSecondNatGateway=true
```
(Stack creation takes ~10–15 minutes due to RDS and NAT Gateway provisioning.)

### Option B: Terraform
```bash
cd 02-highly-available-3tier-web-app/infra/terraform
terraform init
terraform plan -var="enable_multi_az=false" -var="single_nat_gateway=true"
terraform apply -var="enable_multi_az=false" -var="single_nat_gateway=true"
```

---

## 7. Run Locally (Zero AWS Cost!)

When `DB_SECRET_ARN` is unset, the app automatically falls back to local **SQLite**:
```bash
cd 02-highly-available-3tier-web-app/app
python3 -m pip install -r requirements.txt
python3 app.py
# Open in your browser: http://localhost:8080
```

---

## 8. Verification & Failover Testing

```bash
# Retrieve the ALB URL
ALB_URL=$(aws cloudformation describe-stacks --stack-name aws-lab-3tier \
  --query "Stacks[0].Outputs[?OutputKey=='AlbURL'].OutputValue" --output text)

# 1) Verify load balancing across Availability Zones
./scripts/load_test.sh "${ALB_URL}" 12

# 2) Test database writes and reads
curl -X POST "${ALB_URL}/api/items" \
  -H "Content-Type: application/json" \
  -d '{"name":"Hello from 3-Tier AWS Lab"}'

curl "${ALB_URL}/api/items"

# 3) Test SSH-less access via SSM:
# Open AWS Console → Systems Manager → Session Manager → Start session → pick an EC2 instance!

# 4) Test Auto Scaling (optional):
# Generate load via load_test.sh or trigger:
# curl "${ALB_URL}/cpu-stress?seconds=30"
```

---

## 9. Cleanup — Critical to Avoid Charges!

```bash
aws cloudformation delete-stack --stack-name aws-lab-3tier
aws cloudformation wait stack-delete-complete --stack-name aws-lab-3tier
```
Or with Terraform:
```bash
cd 02-highly-available-3tier-web-app/infra/terraform
terraform destroy
```
Then run through [cleanup-checklist.md](../00-prerequisites-and-setup/cleanup-checklist.md) and confirm **NAT Gateway = 0**, **ALB = 0**, and **RDS = 0**!

---

## 10. AWS Solutions Architect Interview Questions (Project 02)

1. **With RDS Multi-AZ enabled, can you use the Standby Replica to scale read traffic?**
   - *Answer:* **No.** The Multi-AZ Standby is strictly for **high availability and automatic failover** and does not accept direct read queries. Use **RDS Read Replicas** for horizontal read scaling.
2. **What is the difference between a Security Group and a Network ACL (NACL)?**
   - *Answer:* A **Security Group** operates at the ENI/instance level, is **stateful**, and supports Allow rules only. A **NACL** operates at the subnet level, is **stateless**, and supports both Allow and Deny rules evaluated in numeric order.
3. **Why should you enforce IMDSv2 (`HttpTokens: required`) on EC2 instances?**
   - *Answer:* To protect instance metadata (including temporary IAM role credentials) against **SSRF** attacks. IMDSv2 requires callers to first obtain a session token via an HTTP `PUT` request.
4. **How does NAT Gateway pricing work, and how can you reduce it for S3 and DynamoDB traffic?**
   - *Answer:* NAT Gateway is billed hourly plus per GB processed (~$0.045/GB). For S3 and DynamoDB traffic, use **VPC Gateway Endpoints**, which are **completely free** and keep traffic off the NAT Gateway.
5. **How do private EC2 instances securely retrieve database credentials without hardcoding passwords?**
   - *Answer:* Via an attached **IAM Instance Profile** granting `secretsmanager:GetSecretValue` strictly on the required secret ARN, allowing the app to fetch credentials dynamically at runtime from **AWS Secrets Manager**.
