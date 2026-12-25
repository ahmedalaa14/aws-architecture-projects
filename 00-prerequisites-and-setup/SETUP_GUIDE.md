# AWS Prerequisites & Environment Setup Guide

Complete these one-time steps before starting the five projects to secure your AWS account, prevent unexpected bills, and prepare your local workstation.

---

## 1. Secure Your AWS Account (The Most Important Step in Cloud!)

1. **Enable MFA on the Root User:**
   - Sign in to the AWS Console as the Root user.
   - Click your account name in the top-right corner → **Security credentials**.
   - Under **Multi-factor authentication (MFA)**, click **Assign MFA device**.
   - Pair it with an authenticator app such as Google Authenticator, Authy, or Microsoft Authenticator.
   - **Golden Rule:** Never use the Root user for daily work or create Access Keys for it!

2. **Create a Daily Admin Account (IAM User or IAM Identity Center):**
   - Navigate to **IAM** → **Users** → **Create user**.
   - Choose a username such as `cloud-learner-admin`.
   - Check **Provide user access to the AWS Management Console**.
   - Under permissions, select **Attach policies directly** and attach `AdministratorAccess` (for a personal learning account only).
   - After creation, enable **MFA** for this user as well.
   - Sign out of Root, sign back in with the new IAM User, and bookmark your **Sign-in URL**.

3. **Enable IAM Access to Billing Information (Optional):**
   - From the Root account only: click your account name → **Account** → scroll to **IAM user and role access to Billing information** → **Edit** → **Activate IAM access**.

---

## 2. Configure Budget Alerts (AWS Budgets) — Required Before Any Lab!

To avoid surprise charges while learning:
1. Open **Billing and Cost Management** → in the left menu select **Budgets** → **Create budget**.
2. Choose **Use a template (simplified)** → **Zero spend budget** (sends an email the moment you incur even $0.01).
   - Enter your address under **Email recipients**.
3. Create a second budget using **Monthly cost budget**:
   - Amount: **$5** (or **$10**, based on your comfort level).
   - Alert thresholds: 50%, 80%, and 100% of actual or **Forecasted** spend.
4. **Enable a CloudWatch Billing Alarm:**
   - **Important:** Switch your region to **`us-east-1` (N. Virginia)** because billing metrics are published only in that region.
   - Under **Billing Preferences**, enable **Receive CloudWatch billing alerts**.
   - Open **CloudWatch** → **Alarms** → **Billing** → create an alarm when `EstimatedCharges >= $5`.

---

## 3. Pick a Consistent Learning Region

Stick to a single AWS Region for all projects so it is easier to track and clean up resources:
- `eu-central-1` (Frankfurt) — low latency for Europe and MENA.
- Or `us-east-1` (N. Virginia) — slightly lower pricing and first to receive new AWS features.

---

## 4. Install Local Tools (Linux / macOS / WSL2)

### A. AWS CLI v2
```bash
# Linux x86_64
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install
aws --version
```

After installation, configure it with your IAM User:
1. Go to IAM → Users → `cloud-learner-admin` → **Security credentials** → **Create access key** → choose **Command Line Interface (CLI)**.
2. Run in your terminal:
```bash
aws configure
# AWS Access Key ID: <your-access-key-id>
# AWS Secret Access Key: <your-secret-access-key>
# Default region name: eu-central-1
# Default output format: json

# Verify connectivity
aws sts get-caller-identity
```
> **Security:** Never commit `~/.aws/credentials` or any Access Key to GitHub!

### B. Python 3.12+ (Required for Projects 02–05 and unit tests)
```bash
python3 --version
pip3 --version
```

### C. AWS SAM CLI (Required for Serverless Projects 03 and 04)
```bash
# Verify if installed
sam --version
```
(Install via the official AWS guide: `https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html`.)

### D. Terraform (Optional, widely used in industry — Projects 01, 02, and 05)
```bash
# Verify installation
terraform version
```
(Official HashiCorp guide: `https://developer.hashicorp.com/terraform/install`.)

### E. Docker (Required for Project 05 — ECS Fargate)
```bash
docker --version
docker info
```

---

## 5. Free Tier vs. Hourly-Billed Services

### Very Free-Tier-Friendly Services (Near-$0 in Labs):
- **IAM**, **VPC** (the network itself), **Subnets**, **Route Tables**, **Security Groups**, **IGW**
- **S3** (5 GB first year — cents thereafter)
- **CloudFront** (1 TB data transfer out/month Always Free!)
- **Lambda** (1 million requests/month Always Free!)
- **DynamoDB** (25 GB storage Always Free!)
- **SQS** (1 million requests/month Always Free!)
- **SNS** (1 million publishes/month Always Free!)
- **Cognito** (up to 50,000 MAU free!)
- **EventBridge** (most AWS service events are free)

### **Hourly-Billed Services** (Delete Immediately After Each Lab!):
| Service | Approximate Hourly Cost | Important Note |
|---|---|---|
| **NAT Gateway** | ~$0.045/hour + data transfer | A single NAT Gateway ≈ **$32/month**! Project 02 includes a `Single NAT` mode to cut that cost |
| **Application Load Balancer (ALB)** | ~$0.0225/hour + LCU | ≈ **$16+/month** if left running |
| **Elastic IP (unattached)** | ~$0.005/hour | AWS charges for all public IPv4 addresses (including those attached to EC2)! |
| **RDS Instance (Multi-AZ)** | 2× Single-AZ price | Use `Single-AZ` while learning and delete the DB afterward |
| **ECS Fargate Tasks** | Per vCPU & RAM/second | 2 Tasks × (0.25 vCPU, 0.5 GB) ≈ **$18/month** if left running 24/7 |
| **EC2 Instances (non-t2/t3.micro)** | Varies by instance type | Stop or terminate the ASG after finishing the lab |
| **Secrets Manager** | $0.40/secret/month | Low cost, but delete along with the stack |

---

## Next Step
Once everything above is ready, jump straight into [Project 01: Secure Global Static Website Hosting](../01-static-website-cdn/README.md)!
