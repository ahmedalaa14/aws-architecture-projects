output "bucket_name" {
  description = "Private S3 bucket name"
  value       = aws_s3_bucket.site.id
}

output "distribution_id" {
  description = "CloudFront distribution ID"
  value       = aws_cloudfront_distribution.site.id
}

output "cloudfront_url" {
  description = "Public HTTPS CloudFront URL"
  value       = "https://${aws_cloudfront_distribution.site.domain_name}"
}
