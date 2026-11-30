import os

if os.getenv(key="ENV", default="dev") == "dev":
    from dotenv import load_dotenv
    load_dotenv(dotenv_path="dev.env")

STORAGE_OPTIONS = {
    "AWS_ACCESS_KEY_ID": os.getenv("S3_ACCESS_KEY"),
    "AWS_SECRET_ACCESS_KEY": os.getenv("S3_SECRET_KEY"),
    "AWS_REGION": "us-east-1",
    "AWS_ENDPOINT_URL": f"http://{os.getenv("S3_SERVER_NAME")}:9000",
    'AWS_ALLOW_HTTP': 'true',
    'aws_conditional_put': 'etag'
}