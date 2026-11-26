"""S3-compatible object storage. Keys must be chosen and authorized by the caller."""
import os
from contextlib import closing

import boto3
from botocore.config import Config


def client():
    return boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"],
                        region_name=os.environ["S3_REGION"],
                        config=Config(s3={"addressing_style": "path"}))


def put(key: str, data: bytes, content_type: str = "application/octet-stream"):
    client().put_object(Bucket=os.environ["S3_BUCKET"], Key=key, Body=data, ContentType=content_type)


def get(key: str) -> bytes:
    with closing(client().get_object(Bucket=os.environ["S3_BUCKET"], Key=key)["Body"]) as body:
        return body.read()
