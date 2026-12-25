# Project 03: Serverless REST API & Async Notifications

A fully **serverless Tasks CRUD API** secured with **JWT authentication** via **Amazon Cognito**. Every new task written to **DynamoDB** triggers a **DynamoDB Stream** that invokes a second Lambda function to send an automatic email alert via **Amazon SNS**—complete with observability through **CloudWatch Logs** and **AWS X-Ray**.

- **Level:** Intermediate
- **Estimated Cost:** **Virtually free** (all services used fall within the **AWS Always Free Tier** — ~$0 during learning and testing!)
- **Services Used:** `Amazon Cognito`, `API Gateway HTTP API`, `AWS Lambda (Python 3.12)`, `Amazon DynamoDB (+ Streams + GSI)`, `Amazon SNS`, `CloudWatch Logs`, `AWS X-Ray`

---

## 1. Architecture Diagram

![Project 03 Architecture Diagram](./architecture.png)

<details>
<summary>View Mermaid Diagram Source</summary>

```mermaid
flowchart LR
    Client["Client (Web / Mobile / curl)"] -->|"1. Sign In"| Cognito["Amazon Cognito User Pool (JWT)"]
    Cognito -->|"ID Token (JWT)"| Client
    Client -->|"2. CRUD + Bearer JWT"| APIGW["API Gateway (HTTP API + JWT Authorizer)"]
    APIGW -->|"Invoke"| TasksFn["Lambda: TasksFunction (Python 3.12)"]
    TasksFn -->|"Put / Get / Query / Update / Delete"| DDB[("DynamoDB Table (On-Demand + StatusIndex GSI)")]
    DDB -->|"3. DynamoDB Stream (INSERT only)"| NotifierFn["Lambda: StreamNotifierFunction"]
    NotifierFn -->|"4. Publish Notification"| SNS["Amazon SNS Topic"]
    SNS --> Email["Email Subscriber"]
    TasksFn -.-> Obs["CloudWatch Logs & X-Ray Traces"]
    NotifierFn -.-> Obs
```

</details>

---

## 2. DynamoDB Table Design (Single-Table Inspired)

| Attribute / Setting | Value | Rationale |
|---|---|---|
| **Partition Key (`PK`)** | `USER#<cognito_sub>` | Strong per-user tenant isolation and avoids hot partitions |
| **Sort Key (`SK`)** | `TASK#<uuid>` | Fast `Query` access for all tasks belonging to a user |
| **GSI (`StatusIndex`)** | `PK` + `status` | Filter a user's tasks by status (`pending` / `done`) |
| **Billing Mode** | `PAY_PER_REQUEST` | Pay only for actual reads/writes (scale to zero) |
| **Stream View** | `NEW_AND_OLD_IMAGES` | Streams item changes in real time to the notifier Lambda |

---

## 3. Project Structure

```text
03-serverless-crud-api/
├── README.md
├── architecture.png
├── template.yaml                    # Complete AWS SAM template
├── src/
│   └── handlers/
│       ├── tasks.py                 # CRUD Lambda handler
│       └── stream_notifier.py       # DynamoDB Stream -> SNS Lambda
├── tests/
│   └── test_tasks.py                # Local unit tests (no AWS account required!)
└── scripts/
    └── test_api.sh                  # End-to-end test using Cognito + curl
```

---

## 4. Deploy with AWS SAM CLI (Recommended)

```bash
cd 03-serverless-crud-api

# 1) Run unit tests locally first (zero cost!)
python3 -m unittest discover -s tests -v

# 2) Build the application
sam build

# 3) Deploy interactively (provide your email in NotificationEmail to receive SNS alerts)
sam deploy --guided \
  --stack-name aws-lab-serverless-api \
  --capabilities CAPABILITY_IAM
```
> If you supplied an email address, check your inbox and click **Confirm subscription** in the AWS SNS confirmation email!

---

## 5. Manual Walkthrough (AWS Management Console)

1. **Create a Cognito User Pool:**
   - Open **Cognito** → **User pools** → **Create user pool**.
   - Sign-in option: **Email**.
   - Create an App client without a client secret and enable **ALLOW_USER_PASSWORD_AUTH**.
2. **Create a DynamoDB Table:**
   - Table name: `tasks-lab`.
   - Partition key: `PK` (String), Sort key: `SK` (String).
   - Capacity mode: **On-demand**.
   - Under **Indexes**, create a GSI named `StatusIndex` (`PK`, `status`).
   - Under **Exports and streams**, enable **DynamoDB stream** with view type `New and old images`.
3. **Create an SNS Topic:**
   - Open **SNS** → **Topics** → **Create topic** (Standard), then add and confirm an Email subscription.
4. **Create Two Lambda Functions (`python3.12`):**
   - `tasks-crud-fn`: upload `src/handlers/tasks.py`, set `TABLE_NAME=tasks-lab`, and grant its execution role DynamoDB permissions scoped to the table and index.
   - `tasks-stream-notifier`: upload `src/handlers/stream_notifier.py`, set `TOPIC_ARN`, grant `sns:Publish`, and attach a **DynamoDB Stream trigger** with filter criteria `{"eventName": ["INSERT"]}`.
5. **Create an API Gateway (HTTP API):**
   - Add routes: `GET /tasks`, `POST /tasks`, `GET /tasks/{taskId}`, `PUT /tasks/{taskId}`, `DELETE /tasks/{taskId}` integrated with `tasks-crud-fn`.
   - Under **Authorization**, configure a **JWT Authorizer** backed by your Cognito User Pool (`Issuer URL` and `Audience = App Client ID`) and attach it to all routes.

---

## 6. End-to-End API Test

```bash
cd 03-serverless-crud-api
./scripts/test_api.sh aws-lab-serverless-api "your-email@example.com" "StrongPass!123"
```
This script automatically:
1. Creates and confirms a test user in Cognito.
2. Signs in and retrieves the `IdToken` (JWT).
3. Exercises `POST /tasks` → `GET /tasks` → `PUT /tasks/{id}` → `DELETE /tasks/{id}`.
4. Triggers an instant SNS email notification when the task is created (if subscribed).

---

## 7. Cleanup

```bash
sam delete --stack-name aws-lab-serverless-api
```
(Or `aws cloudformation delete-stack --stack-name aws-lab-serverless-api`.)

---

## 8. AWS Solutions Architect Interview Questions (Project 03)

1. **What is the difference between API Gateway HTTP API and REST API?**
   - *Answer:* **HTTP API** is roughly 70% cheaper, lower latency, and natively supports JWT authorizers (Cognito/OIDC) and CORS. **REST API** is chosen when you need advanced features like API keys/usage plans, request validation, caching, or direct AWS WAF integration.
2. **Why did we add event filter criteria (`INSERT` only) on the DynamoDB Stream trigger?**
   - *Answer:* So AWS filters out `MODIFY` and `REMOVE` records before invoking Lambda, avoiding unnecessary invocations and charges.
3. **How do you guarantee User A can never read or modify User B's tasks?**
   - *Answer:* Lambda never trusts a `user_id` from the request body; it extracts the verified `sub` claim directly from the API Gateway JWT authorizer context (`event.requestContext.authorizer.jwt.claims.sub`) and builds `PK = USER#<sub>`.
4. **Why choose `PAY_PER_REQUEST` instead of `Provisioned` capacity for DynamoDB?**
   - *Answer:* For unpredictable or spiky workloads (and labs), On-Demand prevents throttling and scales to $0 when idle. For steady, high-volume traffic, Provisioned mode with Auto Scaling is more cost-effective.
5. **How would you diagnose latency bottlenecks across API Gateway, Lambda, and DynamoDB?**
   - *Answer:* Enable **AWS X-Ray** (`Tracing: Active`) to generate an end-to-end service map showing exact per-service latency and errors.
