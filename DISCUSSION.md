# Discussion Questions

Answer the **Shared Questions** section plus the **one track section** specified in your email (Solutions Architect OR Data Engineer). 

Aim for 2-4 sentences per answer unless otherwise noted. We value clarity and depth over length.

---

## Shared Questions (everyone answers)

### 1. Troubleshooting

If you could not complete the assessment or got stuck at any point, what went wrong and what did you try to troubleshoot?

**Your answer:**

Once code was ready, there were some bug getting the pipeline working, I worked though the errors with Gemini to identify what was going wrong.
Time was a constraint, bug fixing and codiong took longer than expected


### 2. Proof of Completion

Paste the S3 URI to one of your result files (e.g., `s3://nmd-genai-<your-name>-documents/results/<document-id>.json`).

**Your answer:**

s3://nmd-genai-zach-beckett-documents/results/airworthiness-directive.json
s3://nmd-genai-zach-beckett-documents/results/financial-filing.json
s3://nmd-genai-zach-beckett-documents/results/drug-approval.json
s3://nmd-genai-zach-beckett-documents/results/cybersecurity-advisory.json

### 3. Prompt Engineering

How would you improve the classification prompt to handle ambiguous documents that could match multiple types? What techniques would you use to ensure consistent JSON output from the LLM?

**Your answer:**

We could ask the LLM to provide a confidence score for each document type, thus a document that contains two would have two scores significantly higher than others.

### 4. Error Handling

How would you handle Bedrock throttling (429 errors) in a production pipeline? What retry strategy would you implement, and how would it interact with Step Functions' built-in error handling?

**Your answer:**

If this is a token limit error, we may need to adjust the amount of tokens allowed per query. If we identify when the reset may occur we could wait (if there is time and low volume.) for the reset. Appropriate logging and token tracking would be useful to identfy if this occurs.

### 5. Enterprise Readiness

Assume a CTO prototyped this pipeline over a weekend using AI code assistants. It works for demos but needs to go to production for a Fortune 500 client.

Write a prioritized list of changes organized by:
1. **Must-fix before production** — what would block a launch?
2. **Should-fix in the first sprint** — what's important but not blocking?
3. **Nice-to-have for long-term maintainability** — what would you plan for later?

Consider security, error handling, observability, testing, CI/CD, and infrastructure hardening.

**Your answer:**

1. 
- Identify token use and identify a prompt that reduces the number of tokens used per task.
- Fix major bug leading to misclassifications

2. 
- Having the ability to scale with load would be a nice to have so the system is not bottlenecked
- More detailed logging

3. 
- Limited document scope, we should expand to cover the expected documents (more than the 4 listed)

### 4. Terraform — Adding a Pipeline Step

A new "validate" Lambda needs to be added to the pipeline between Extract and Aggregate. It will validate the extracted fields against a schema before writing results. List every file you'd need to change and what you'd add to each.

**Your answer:**

---

## Solutions Architect Track

*Answer this section only if your email specified Solutions Architect.*

### SA-1. Model Selection & Cost Architecture

This assessment restricts you to Claude Haiku. In a production system processing thousands of documents daily, how would you decide which model to use for classification vs. extraction? What factors (cost, latency, accuracy, token limits) would drive that decision? How would you implement cost attribution per client?

**Your answer:**

### SA-2. Security Review

A client wants to process PHI (protected health information) through this pipeline. What changes are needed to meet HIPAA requirements? Think about data at rest, data in transit, Bedrock's data handling policies, IAM scoping, and logging.

**Your answer:**

### SA-3. Multi-Tenancy

A client wants to offer this pipeline as a SaaS feature where each of their customers uploads documents. How would you isolate tenants? Consider S3 partitioning, IAM scoping, cost attribution, and noisy-neighbor protection.

**Your answer:**

### SA-4. Production Readiness Briefing

List the key points you'd convey to a client's VP of Engineering who approved this project but hasn't seen the implementation. What changes are needed before going to production, and how would you prioritize them?

**Your answer:**

---

## Data Engineer Track

*Answer this section only if your email specified Data Engineer.*

### DE-1. Data Quality & Validation

The pipeline trusts the LLM's JSON output without validation. How would you validate extracted fields against a schema? How would you handle extraction failures — retry, dead-letter queue, or flag for human review? What's your strategy?

**Your answer:**

You could have it attempt to validate the output and remove any additional unwanted text that the LLM may have added.
There could also be a self trained model to identify problematic responses.


### DE-2. Pipeline at Scale

This processes one document per Step Functions execution. Design a batch pipeline that handles 100,000 documents per day. What changes to the Step Functions architecture? Where would you parallelize, and where are the bottlenecks?

**Your answer:**
Each Lambda could be parallelized to allow for scaling.
We could also add a delay between scaling the first so that as the first ramps up, the subsequent will ramp up with it after a short delay.

### DE-3. Observability & Data Lineage

How would you monitor this pipeline in production? What metrics, alerts, and dashboards would you build? A downstream team also needs to know which model version and prompt version produced each extraction. How would you track that lineage?

**Your answer:**

Using the logging functions, we could log when a file enters, how long each stage took, and what erros if any were produced. storing them in a structured format will allow tracability and identification of problems of ineffecencies.

### DE-4. Caching & Deduplication

If the same document is uploaded twice, the pipeline currently processes it again at full cost. How would you implement caching or deduplication? Consider where in the pipeline to check, what to use as a cache key, and the tradeoffs of different storage options (DynamoDB, S3 metadata, Elasticache).

**Your answer:**

I would consider Hashing the files and comparing if the same hash has alredy been processed and proceed acordingly.
