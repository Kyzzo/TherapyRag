"""
Saves and loads original uploaded files in object storage (RustFS locally, S3 in the cloud).
The database only keeps the file's "key" (its path), not the file itself.

Owner: Backend Engineer
"""

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app import config

s3 = boto3.client(
    "s3",
    endpoint_url=config.S3_ENDPOINT,
    aws_access_key_id=config.S3_ACCESS_KEY,
    aws_secret_access_key=config.S3_SECRET_KEY,
    region_name=config.S3_REGION,
    # "path" (RustFS) or "virtual" (some hosted buckets, e.g. Railway); "auto" lets boto3 choose
    config=Config(s3={"addressing_style": config.S3_ADDRESSING_STYLE}),
)


def ensure_bucket() -> None:
    """Creates the storage bucket (like a top-level folder) if it doesn't exist yet."""
    try:
        s3.head_bucket(Bucket=config.S3_BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=config.S3_BUCKET)


def save_file(key: str, data: bytes) -> None:
    s3.put_object(Bucket=config.S3_BUCKET, Key=key, Body=data)


def load_file(key: str) -> bytes:
    return s3.get_object(Bucket=config.S3_BUCKET, Key=key)["Body"].read()


def delete_file(key: str) -> None:
    """Deleting a file that's already gone is not an error."""
    s3.delete_object(Bucket=config.S3_BUCKET, Key=key)


def delete_patient_files(patient_id: int) -> None:
    prefix = f"patients/{patient_id}/"
    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=config.S3_BUCKET, Prefix=prefix):
        for item in page.get("Contents", []):
            s3.delete_object(Bucket=config.S3_BUCKET, Key=item["Key"])
