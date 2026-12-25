# Project 01: Secure Global Static Website Hosting (S3 + CloudFront + OAC)

A fast, secure, globally distributed static website with zero servers, full HTTPS encryption, a **completely private S3 Bucket** accessible only via **CloudFront OAC**, and a **CloudFront Function** that injects production-grade HTTP security headers.

- **Level:** Beginner → Intermediate
- **Estimated Cost:** Virtually free within the **AWS Free Tier** (CloudFront includes 1 TB of data transfer out/month Always Free!)
- **Services Used:** `Amazon S3`, `Amazon CloudFront`, `Origin Access Control (OAC)`, `CloudFront Functions`, `Route 53` & `ACM` (optional for a custom domain)

---

## 1. Architecture Diagram

![Project 01 Architecture Diagram](./architecture.png)

<details>
<summary>View Mermaid Diagram Source</summary>

```mermaid
flowchart LR
    User["User (Browser / Mobile)"] -->|"HTTPS (TLS)"| R53["Route 53 (Optional Custom Domain)"]
    R53 --> CF["Amazon CloudFront (Global Edge Locations)"]
    CF -->|"Viewer Response"| CFF["CloudFront Function (Security Headers)"]
    CF -->|"Signed Request (SigV4 via OAC)"| S3["Private Amazon S3 Bucket (Block Public Access ON)"]
    User -.->|"Direct S3 Access (BLOCKED 403)"| S3
```

</details>

### Why is this architecture better than standard "S3 Static Website Hosting"?
1. **Security:** S3 Static Website endpoints do not support **HTTPS** and require making the bucket **public**. Here, the bucket stays completely private (`Block all public access = ON`) and only accepts requests from the specific CloudFront Distribution via **OAC (Origin Access Control)**.
2. **OAC vs. OAI:** **OAC** is the modern replacement for legacy OAI—it supports **SigV4** signing, all AWS Regions, and **SSE-KMS** encryption on S3.
3. **Performance:** CloudFront caches assets across hundreds of global Edge Locations close to end users.
4. **Security Headers:** The **CloudFront Function** executes at ultra-low latency and negligible cost to add headers such as `Strict-Transport-Security` and `X-Frame-Options`.

---

## 2. Project Structure

```text
01-static-website-cdn/
├── README.md
├── architecture.png
├── site/
│   ├── index.html          # Responsive portfolio landing page
│   ├── error.html          # Custom 403/404 error page
│   └── styles.css          # Modern stylesheet
├── infra/
│   ├── cloudformation.yaml # Full deployment via AWS CloudFormation
│   └── terraform/
│       ├── main.tf         # Full deployment via Terraform
│       ├── variables.tf
│       └── outputs.tf
└── scripts/
    ├── deploy.sh           # Upload assets and create CloudFront invalidation
    └── cleanup.sh          # Empty the bucket and delete the stack
```

---

## 3. Manual Walkthrough (AWS Management Console)

### Step 1: Create a Private S3 Bucket
1. Open **S3** → **Create bucket**.
2. Choose a globally unique bucket name (e.g., `my-aws-lab-static-site-<yourname>`).
3. Ensure **Block all public access** is fully enabled (all **4 checkboxes** checked).
4. Under **Default encryption**, keep `SSE-S3` enabled.
5. Click **Create bucket**.
6. Open the bucket → **Upload**, and upload the files from `site/` (`index.html`, `error.html`, `styles.css`).

### Step 2: Create a CloudFront Function for Security Headers
1. Open **CloudFront** → in the left menu select **Functions** → **Create function**.
2. Name: `add-security-headers`, Runtime: `cloudfront-js-2.0`.
3. Paste the following code:
```javascript
function handler(event) {
  var response = event.response;
  var headers = response.headers;
  headers['strict-transport-security'] = { value: 'max-age=63072000; includeSubDomains; preload' };
  headers['x-content-type-options'] = { value: 'nosniff' };
  headers['x-frame-options'] = { value: 'DENY' };
  headers['referrer-policy'] = { value: 'strict-origin-when-cross-origin' };
  return response;
}
```
4. Click **Save changes**, then open the **Publish** tab and click **Publish function**.

### Step 3: Create a CloudFront Distribution with OAC
1. In **CloudFront** → **Distributions** → **Create distribution**.
2. **Origin domain:** Select the S3 bucket you created (use the REST endpoint, not the Website endpoint).
3. **Origin access:** Choose **Origin access control settings (recommended)** → click **Create control setting** → keep defaults (`Sign requests (recommended)`, `S3`) → **Create**.
4. **Viewer protocol policy:** Select **Redirect HTTP to HTTPS**.
5. **Cache policy:** Select `CachingOptimized`.
6. Under **Function associations** → **Viewer response**: choose `CloudFront Functions`, then `add-security-headers`.
7. **Default root object:** Enter `index.html`.
8. Click **Create distribution**.
9. Once created, click **Copy policy** on the banner → go to your S3 bucket → **Permissions** → **Bucket policy** → paste it and click **Save changes**.

### Step 4: Custom Error Responses (Optional & Recommended)
1. Inside the distribution → **Error pages** → **Create custom error response**.
2. Create two rules for `403` and `404`:
   - Customize error response: **Yes**
   - Response page path: `/error.html`
   - HTTP Response code: `404`

---

## 4. Deploy with Infrastructure as Code (IaC)

### Option A: AWS CloudFormation (Fastest Path)
```bash
cd 01-static-website-cdn

# 1) Create the stack
aws cloudformation deploy \
  --template-file infra/cloudformation.yaml \
  --stack-name aws-lab-static-site \
  --parameter-overrides ProjectPrefix=aws-lab-static

# 2) Upload site files and trigger CloudFront invalidation
./scripts/deploy.sh aws-lab-static-site
```

### Option B: Terraform
```bash
cd 01-static-website-cdn/infra/terraform
terraform init
terraform plan
terraform apply

# After applying Terraform, upload the site assets:
BUCKET=$(terraform output -raw bucket_name)
DIST_ID=$(terraform output -raw distribution_id)
aws s3 sync ../../site "s3://${BUCKET}" --delete
aws cloudfront create-invalidation --distribution-id "${DIST_ID}" --paths "/*"
```

---

## 5. Verification

Wait until the CloudFront distribution status shows **Deployed** (usually 3–8 minutes on initial creation):

```bash
# Retrieve the CloudFront URL and S3 bucket name
CF_URL=$(aws cloudformation describe-stacks --stack-name aws-lab-static-site \
  --query "Stacks[0].Outputs[?OutputKey=='CloudFrontURL'].OutputValue" --output text)
BUCKET=$(aws cloudformation describe-stacks --stack-name aws-lab-static-site \
  --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" --output text)

# 1) Verify site response, security headers, and edge caching
curl -I "${CF_URL}"
# First request:  x-cache: Miss from cloudfront
curl -I "${CF_URL}"
# Second request: x-cache: Hit from cloudfront
# Also confirms strict-transport-security and x-frame-options: DENY

# 2) Confirm direct S3 access is blocked (must return HTTP 403)
curl -I "https://${BUCKET}.s3.amazonaws.com/index.html"

# 3) Test custom error page
curl -i "${CF_URL}/non-existent-page"
```

---

## 6. Attach a Custom Domain (Route 53 + ACM) — Optional
1. Open **AWS Certificate Manager (ACM)** in **`us-east-1` only** (strictly required by CloudFront!).
2. Request a public TLS certificate for your domain and complete **DNS Validation**.
3. In your CloudFront distribution, add an **Alternate domain name (CNAME)** and attach the ACM certificate.
4. In **Route 53**, create an **A (Alias)** record pointing to the CloudFront distribution.

---

## 7. Cleanup

```bash
cd 01-static-website-cdn
./scripts/cleanup.sh aws-lab-static-site
```
Or, if you deployed with Terraform:
```bash
cd 01-static-website-cdn/infra/terraform
aws s3 rm "s3://$(terraform output -raw bucket_name)" --recursive
terraform destroy
```

---

## 8. AWS Solutions Architect Interview Questions (Project 01)

1. **What is the difference between OAC and OAI when pairing CloudFront with S3?**
   - *Answer:* **OAC** is the modern successor to OAI. It supports **SigV4** signing, all AWS Regions, write requests (PUT/POST), and **SSE-KMS** encrypted S3 buckets, making it the recommended standard.
2. **Why must an ACM certificate used by CloudFront be created in `us-east-1`?**
   - *Answer:* CloudFront is a global service whose control plane operates in `us-east-1`, so it only accepts ACM certificates issued in `us-east-1`.
3. **If you update `index.html` in S3 and visitors still see the old version, what should you do?**
   - *Answer:* Either run a **CloudFront Invalidation** for `/index.html` (or `/*`), or—better architecturally for CSS/JS—use **versioned filenames** (`styles.v2.css`) to avoid invalidation overhead.
4. **Why is a CloudFront Function better than Lambda@Edge for this use case?**
   - *Answer:* CloudFront Functions run directly at edge locations at a fraction of the cost with sub-millisecond latency, making them ideal for lightweight header injection and URL rewrites. Lambda@Edge is suited for heavier logic such as external network calls or inspecting request bodies.
5. **Why did we configure Custom Error Responses for both `403` and `404`?**
   - *Answer:* When a user requests a missing object in a private S3 bucket without `s3:ListBucket` permission, S3 returns **403 AccessDenied** instead of 404 (to prevent object enumeration). Mapping both 403 and 404 serves `/error.html` cleanly with an HTTP 404 status.
