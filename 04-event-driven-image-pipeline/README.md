# Project 04: Event-Driven Media Processing Pipeline (S3 + EventBridge + SQS/DLQ + Lambda)

A hands-on blueprint for **resilient, decoupled, event-driven architecture** on AWS. Every file uploaded to **S3** emits an event to **EventBridge** → buffers inside an **SQS Queue** → gets processed by an **idempotent Lambda Worker** (with **partial batch failure reporting**) → writes outputs to a **Processed S3 Bucket** and metadata to **DynamoDB**. If a poison-pill file fails 3 times, it routes automatically to a **Dead-Letter Queue (DLQ)** and triggers a **CloudWatch Alarm** that notifies **SNS**.

- **Level:** Intermediate → Advanced
- **Estimated Cost:** **Virtually free** within the **AWS Free Tier** (event-driven = zero idle cost!)
- **Services Used:** `Amazon S3`, `Amazon EventBridge`, `Amazon SQS`, `DLQ`, `AWS Lambda (Python 3.12)`, `Amazon DynamoDB`, `CloudWatch Alarms`, `Amazon SNS`

---

## 1. Architecture Diagram

![Project 04 Architecture Diagram](./architecture.png)

<details>
<summary>View Mermaid Diagram Source</summary>

```mermaid
flowchart LR
    User["Uploader / App"] -->|"PutObject"| RawS3["Raw S3 Bucket (EventBridge Enabled)"]
    RawS3 -->|"Object Created Event"| EB["Amazon EventBridge Rule"]
    EB -->|"Enqueue"| SQS["SQS Processing Queue (VisibilityTimeout: 180s)"]
    SQS -->|"Batch Size: 5 (ReportBatchItemFailures)"| Worker["Lambda Worker (Timeout: 30s, Idempotent)"]
    Worker -->|"Write Artifact (metadata/thumb)"| OutS3["Processed S3 Bucket"]
    Worker -->|"Conditional Put (attribute_not_exists)"| DDB[("DynamoDB Jobs Table")]
    SQS -.->|"After 3 Failed Receives (RedrivePolicy)"| DLQ["Dead-Letter Queue (DLQ)"]
    DLQ -->|"MessagesVisible >= 1"| Alarm["CloudWatch Alarm"]
    Alarm -->|"Notify"| SNS["SNS Alert Topic (Email)"]
```

</details>

### 4 Golden Rules of Event-Driven Systems
1. **Visibility Timeout >= 6 × Lambda Timeout:**  
   With a `30s` Lambda timeout, the SQS `VisibilityTimeout` is set to **`180s`**. If it were lower, another worker could pick up the same message while it is still being processed.
2. **Partial Batch Failure Reporting (`ReportBatchItemFailures`):**  
   If SQS delivers a batch of 5 messages and only 1 fails, Lambda returns `{"batchItemFailures": [{"itemIdentifier": "<msgId>"}]}` so the 4 healthy messages are deleted and only the failing message is retried.
3. **Idempotency (Safe Duplicate Handling):**  
   Standard SQS provides **at-least-once delivery** (duplicates can occur). We prevent double processing with a **DynamoDB conditional write**: `attribute_not_exists(object_key)`.
4. **DLQ + Alarm = Observability:**  
   Never drop failed messages silently. Pair a **RedrivePolicy (`maxReceiveCount: 3`)** with a **CloudWatch Alarm** monitoring `ApproximateNumberOfMessagesVisible >= 1`.

---

## 2. Project Structure

```text
04-event-driven-image-pipeline/
├── README.md
├── architecture.png
├── template.yaml                  # Complete AWS SAM template
├── src/
│   └── worker/
│       ├── processor.py           # Idempotent SQS Lambda worker
│       └── requirements.txt       # Optional (works out of the box with Python stdlib!)
├── tests/
│   └── test_processor.py          # Unit tests (success, duplicate skip, partial batch failure)
└── scripts/
    └── simulate_uploads.sh        # Uploads a valid file + a .corrupt file to test the DLQ
```

---

## 3. Deploy with AWS SAM CLI (Recommended)

```bash
cd 04-event-driven-image-pipeline

# 1) Run unit tests locally first
python3 -m unittest discover -s tests -v

# 2) Build and deploy
sam build
sam deploy --guided \
  --stack-name aws-lab-event-pipeline \
  --capabilities CAPABILITY_IAM
```
> Enter your email address for `AlertEmail` to receive CloudWatch Alarm notifications when a message lands in the DLQ (and remember to confirm the SNS subscription email).

---

## 4. Manual Walkthrough (AWS Management Console)

1. **Create 2 S3 Buckets:** `raw-media-bucket` and `processed-media-bucket`.
   - On `raw-media-bucket` → **Properties** → **Amazon EventBridge** → enable **Send notifications to Amazon EventBridge**.
2. **Create the SQS DLQ and Main Queue:**
   - First create `media-processing-dlq` (Standard).
   - Then create `media-processing-queue` (Standard) with **Visibility timeout = 180 seconds**.
   - Enable **Dead-letter queue**, select `media-processing-dlq`, and set **Maximum receives = 3**.
   - Update the **Access policy** so `events.amazonaws.com` can call `sqs:SendMessage` conditioned on your EventBridge rule's `aws:SourceArn`.
3. **Create an EventBridge Rule:**
   - Event pattern: Source = `aws.s3`, Detail type = `Object Created`, Bucket name = `raw-media-bucket`.
   - Target: `media-processing-queue`.
4. **Create a DynamoDB Table:** Name `media-jobs`, Partition Key = `object_key` (String), On-demand.
5. **Create the Lambda Worker (`python3.12`, Timeout: `30s`):**
   - Upload `src/worker/processor.py`.
   - Environment variables: `PROCESSED_BUCKET`, `JOBS_TABLE`.
   - Permissions: `s3:GetObject` on Raw, `s3:PutObject` on Processed, `dynamodb:PutItem` on `media-jobs`, and SQS read/delete.
   - Add an **SQS Trigger** (`Batch size = 5`, enable **Report batch item failures**).
6. **Create an SNS Topic + CloudWatch Alarm:**
   - Alarm on the DLQ's `ApproximateNumberOfMessagesVisible` metric when `>= 1`.

---

## 5. Happy-Path & Failure-Injection Testing

```bash
cd 04-event-driven-image-pipeline
./scripts/simulate_uploads.sh aws-lab-event-pipeline
```
What happens:
1. The script uploads a valid file `sample-ok.txt` (and a small `sample.ppm` image).
   - EventBridge → SQS → Lambda → writes `.summary.json` to `ProcessedBucket` and logs the job in `DynamoDB`.
2. The script uploads a poison-pill file `bad-file.corrupt`.
   - The worker rejects it and returns its message ID in `batchItemFailures`.
   - SQS retries **3 times** (each after the Visibility Timeout expires).
   - After the 3rd failed receive, it moves to the **DLQ**, firing the **CloudWatch Alarm** and emailing you via **SNS**.

---

## 6. Cleanup

Empty both S3 buckets first, then delete the stack:
```bash
RAW=$(aws cloudformation describe-stacks --stack-name aws-lab-event-pipeline \
  --query "Stacks[0].Outputs[?OutputKey=='RawBucketName'].OutputValue" --output text)
PROC=$(aws cloudformation describe-stacks --stack-name aws-lab-event-pipeline \
  --query "Stacks[0].Outputs[?OutputKey=='ProcessedBucketName'].OutputValue" --output text)

aws s3 rm "s3://${RAW}" --recursive || true
aws s3 rm "s3://${PROC}" --recursive || true
sam delete --stack-name aws-lab-event-pipeline
```

---

## 7. AWS Solutions Architect Interview Questions (Project 04)

1. **Why place EventBridge and SQS between S3 and Lambda instead of connecting S3 directly to Lambda?**
   - *Answer:*
     - **EventBridge** enables **fan-out** to multiple consumers and rich event filtering without modifying S3 notification rules.
     - **SQS** provides **buffering and throttling protection** during upload bursts (e.g., 10,000 files/second), plus guaranteed **retries and DLQ handling**.
2. **Why set SQS Visibility Timeout to 180s when Lambda Timeout is 30s?**
   - *Answer:* It follows AWS's recommended **6× function timeout** rule so Lambda has ample time to finish execution and internal retries before SQS treats the message as stuck and redelivers it.
3. **What happens if you forget `ReportBatchItemFailures` and a poison pill lands in a batch of 5?**
   - *Answer:* Lambda throws an exception and fails **all 5 messages**, forcing the 4 valid messages to be reprocessed repeatedly (wasted compute and cost) until the bad message reaches the DLQ.
4. **How do you prevent duplicate processing if SQS delivers the same message twice?**
   - *Answer:* Enforce **idempotency** with `dynamodb.put_item` using `ConditionExpression="attribute_not_exists(object_key)"`. If the key already exists, the worker safely skips reprocessing.
5. **How can you extend the worker to generate real 128×128 image thumbnails?**
   - *Answer:* `processor.py` already supports it—add `Pillow` to `requirements.txt` and build with `sam build --use-container` to produce thumbnails alongside each `.summary.json` summary.
