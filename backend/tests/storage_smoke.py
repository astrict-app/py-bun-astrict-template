"""Run through `astrict run` against a dedicated Development project."""
import os
from uuid import uuid4

from app.infrastructure.database import session
from app.infrastructure.storage import client, get, put

with session() as db:
    assert db.execute('SELECT 1 AS value').fetchone()['value'] == 1
print('PostgreSQL connection verified')

key = f'template-smoke/{uuid4()}.txt'
try:
    put(key, b'astrict template smoke test', 'text/plain')
    assert get(key) == b'astrict template smoke test'
    print('Object storage write and read verified')
finally:
    client().delete_object(Bucket=os.environ['S3_BUCKET'], Key=key)
