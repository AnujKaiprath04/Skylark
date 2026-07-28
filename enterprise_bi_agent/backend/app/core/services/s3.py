import os
import boto3
from botocore.exceptions import NoCredentialsError

# S3 Configuration
S3_BUCKET = os.getenv("AWS_S3_BUCKET", "enterprise-bi-datasets")
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

def get_s3_client():
    if not AWS_ACCESS_KEY or not AWS_SECRET_KEY:
        return None
    return boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION
    )

def upload_file_to_s3(local_path: str, s3_key: str) -> bool:
    """Uploads a dataset to AWS S3. Falls back to local storage if no keys are found."""
    s3 = get_s3_client()
    if s3 is None:
        return False # Fall back silently to local storage
    
    try:
        s3.upload_file(local_path, S3_BUCKET, s3_key)
        return True
    except NoCredentialsError:
        return False
    except Exception:
        return False

def download_file_from_s3(s3_key: str, dest_local_path: str) -> bool:
    """Downloads a dataset from S3 to local storage for processing."""
    s3 = get_s3_client()
    if s3 is None:
        return False
    
    try:
        s3.download_file(S3_BUCKET, s3_key, dest_local_path)
        return True
    except Exception:
        return False
