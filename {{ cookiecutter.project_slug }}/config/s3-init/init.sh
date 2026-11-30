#!/bin/sh

set -e

ENDPOINT="http://$S3_SERVER_NAME:9000"

echo "🕒 Waiting for RustFS to be ready..."

until aws --endpoint-url "$ENDPOINT" s3api list-buckets > /dev/null 2>&1; do
    echo "⌛ RustFS not ready yet..."
    sleep 2
done

echo "✅ RustFS is reachable"

for BUCKET in $BUCKETS; do
    if ! aws --endpoint-url "$ENDPOINT" s3api head-bucket --bucket "$BUCKET" > /dev/null 2>&1; then
        echo "📁 Creating bucket: $BUCKET"
        aws --endpoint-url "$ENDPOINT" s3 mb "s3://$BUCKET"
    else
        echo "✔️ Bucket $BUCKET already exists"
    fi
done

echo "✅ All buckets initialized!"
