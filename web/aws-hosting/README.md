# AWS Static Hosting Blueprint (`web/dist`)

This directory contains a **parameterized, un-deployed** CloudFormation template for hosting the Bug Time Machine static documentation portal (`web/dist/`) using:

- Private, versioned, SSE-S3 bucket (`BlockPublicAccess` enabled, TLS-only bucket policy)
- CloudFront **Origin Access Control (OAC)** with SigV4 (no public S3 bucket!)
- CloudFront **Function** (`cloudfront-js-2.0`) rewriting extensionless SPA routes (`/docs/...`, `/library`, `/gates`, `/about`) to `/index.html` while keeping `/assets/*` and `/doc-content/*.json` intact
- Managed `CachingOptimized` policy, HTTP/2 + HTTP/3, gzip/brotli, `redirect-to-https`, and strict security headers (`HSTS`, `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)
- Optional custom domain + ACM certificate ARN (`us-east-1`)

> **Important:** Do **not** mix this static docs stack with the backend API stack (`template.yaml` in the repo root). Keep a dedicated stack name (e.g., `btm-docs-site`).

## Prerequisites You Provide When Ready to Deploy

1. **AWS CLI profile** with CloudFormation, S3, CloudFront, and IAM permissions (scoped to the target account).
2. **AWS region** for the stack and S3 bucket (e.g., `ap-south-1`).
3. **Stack name** (e.g., `btm-docs-site`).
4. **Optional custom domain** (e.g., `docs.example.com`) + **ACM certificate ARN issued in `us-east-1`** + DNS permission to point a `CNAME` / Route 53 `ALIAS` record to the CloudFront output domain.
5. Explicit go-ahead confirming whether to **keep** the site live or **tear it down** after verification.

## Build & Deploy Commands

```bash
# 1. Generate docs index and compile static bundle to web/dist/
cd web
npm ci
npm run build

# 2. Deploy CloudFormation stack (default CloudFront HTTPS domain)
aws cloudformation deploy \
  --profile <YOUR_PROFILE> \
  --region <YOUR_REGION> \
  --stack-name <YOUR_STACK_NAME> \
  --template-file aws-hosting/template.yaml \
  --parameter-overrides SiteName=btm-docs PriceClass=PriceClass_100

# Optional custom domain override:
# --parameter-overrides SiteName=btm-docs DomainName=<docs.example.com> AcmCertificateArn=<arn:aws:acm:us-east-1:...>

# 3. Read outputs
BUCKET=$(aws cloudformation describe-stacks \
  --profile <YOUR_PROFILE> --region <YOUR_REGION> --stack-name <YOUR_STACK_NAME> \
  --query "Stacks[0].Outputs[?OutputKey=='SiteBucketName'].OutputValue" --output text)
DIST_ID=$(aws cloudformation describe-stacks \
  --profile <YOUR_PROFILE> --region <YOUR_REGION> --stack-name <YOUR_STACK_NAME> \
  --query "Stacks[0].Outputs[?OutputKey=='DistributionId'].OutputValue" --output text)

# 4. Upload immutable hashed assets with long cache, HTML/JSON with short revalidate cache
aws s3 sync dist/assets "s3://${BUCKET}/assets" \
  --profile <YOUR_PROFILE> --region <YOUR_REGION> --delete \
  --cache-control "public,max-age=31536000,immutable"

aws s3 sync dist "s3://${BUCKET}" \
  --profile <YOUR_PROFILE> --region <YOUR_REGION> --delete \
  --exclude "assets/*" \
  --cache-control "public,max-age=300,must-revalidate"

# 5. Invalidate CloudFront edge cache
aws cloudfront create-invalidation \
  --profile <YOUR_PROFILE> \
  --distribution-id "${DIST_ID}" \
  --paths "/*"
```

## Teardown

Because `SiteBucket` uses `DeletionPolicy: Retain` and versioning, empty all object versions and delete markers before deleting the bucket manually, then delete the stack:

```bash
aws cloudformation delete-stack \
  --profile <YOUR_PROFILE> --region <YOUR_REGION> --stack-name <YOUR_STACK_NAME>
```

## Notes

- **CSP and Google Fonts:** `SecurityHeadersPolicy` allows `https://fonts.googleapis.com` and `https://fonts.gstatic.com` solely for `Inter` and `JetBrains Mono`. If you later self-host those fonts under `web/public/`, remove both origins from the CSP header.
- **No secrets or backend state:** `web/dist/` only contains compiled HTML/CSS/JS and sanitized Markdown documents read from the repository.
