# Static policy test only. No provider, credentials or deployment.
resource "aws_s3_bucket" "archive" {
  bucket = "synthetic-archive-example"
  versioning {
    enabled = true
  }
}

resource "aws_s3_bucket" "ledger" {
  bucket = "synthetic-ledger-example"
  versioning {
    enabled = false
  }
}
