# Resource Cleanup Checklist (Zero Surprise Bill Checklist)

Run through this checklist **after every study session or lab** to make sure no billable resources are left behind in your account.

> Replace `AWS_REGION` with the region you worked in (for example, `eu-central-1` or `us-east-1`).

---

## 1. Quick Audit with AWS CLI (Top 7 Commands)

```bash
export AWS_REGION=eu-central-1

# 1) Check active CloudFormation stacks
aws cloudformation list-stacks \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE ROLLBACK_COMPLETE \
  --query "StackSummaries[].{Name:StackName,Status:StackStatus}" --output table

# 2) Check running, pending, or stopped EC2 instances
aws ec2 describe-instances \
  --filters "Name=instance-state-name,Values=running,pending,stopped" \
  --query "Reservations[].Instances[].{ID:InstanceId,Type:InstanceType,State:State.Name}" --output table

# 3) Check NAT Gateways (the #1 source of surprise lab charges!)
aws ec2 describe-nat-gateways \
  --filter "Name=state,Values=available,pending" \
  --query "NatGateways[].{ID:NatGatewayId,State:State,VPC:VpcId}" --output table

# 4) Check Elastic IPs (public IPv4)
aws ec2 describe-addresses \
  --query "Addresses[].{PublicIp:PublicIp,AllocId:AllocationId,AssocId:AssociationId}" --output table

# 5) Check Load Balancers (ALB / NLB)
aws elbv2 describe-load-balancers \
  --query "LoadBalancers[].{Name:LoadBalancerName,DNS:DNSName,State:State.Code}" --output table

# 6) Check RDS Databases
aws rds describe-db-instances \
  --query "DBInstances[].{ID:DBInstanceIdentifier,Class:DBInstanceClass,MultiAZ:MultiAZ,Status:DBInstanceStatus}" --output table

# 7) Check ECS Clusters & Services
aws ecs list-clusters --output table
```

---

## 2. Check Low-Cost Supporting Resources (Full Cleanup)

```bash
# Check S3 Buckets (must be emptied before deletion)
aws s3 ls

# Check CloudFront Distributions
aws cloudfront list-distributions \
  --query "DistributionList.Items[].{ID:Id,Domain:DomainName,Enabled:Enabled,Status:Status}" --output table

# Check ECR Repositories
aws ecr describe-repositories \
  --query "repositories[].{Name:repositoryName,URI:repositoryUri}" --output table

# Check Secrets Manager
aws secretsmanager list-secrets \
  --query "SecretList[].{Name:Name}" --output table
```

---

## 3. Manual Verification in the AWS Console

- [ ] **CloudFormation:** All lab stacks are deleted (`DELETE_COMPLETE`).
- [ ] **EC2:** No `running` instances, no active **Auto Scaling Groups**, and no active **Load Balancers**.
- [ ] **VPC:** No `available` **NAT Gateways** and no unused **Elastic IPs** (including ones detached from a deleted NAT Gateway).
- [ ] **RDS:** No `available` databases (and confirm no large **Automated Backups** or **Snapshots** remain if you no longer need them).
- [ ] **ECS:** Services are deleted or set to `Desired Count = 0`, and the cluster is deleted.
- [ ] **ECR:** Unused images or the entire repository are deleted.
- [ ] **S3 & CloudFront:** Test buckets are emptied and deleted; unused distributions are disabled and deleted.
- [ ] **Secrets Manager:** Test secrets are scheduled for deletion or force-deleted with a short recovery window.
- [ ] **Billing Dashboard:** Check **Cost Explorer** or **Bills** every few days to confirm projected charges stay within budget.

> **Troubleshooting Note:** If deleting a `VPC` fails with `DependencyViolation`, it is almost always one of three causes:
> 1. A **NAT Gateway** is still deleting (wait a minute and retry).
> 2. A **Load Balancer** or **Network Interface (ENI)** is still attached to a subnet.
> 3. An **RDS Subnet Group** or **VPC-attached Lambda function** is still referencing the subnet.
