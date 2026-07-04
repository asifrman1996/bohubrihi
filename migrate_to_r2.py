"""
One-time migration: copy every object in the Supabase Storage bucket
'product-images' into the R2 bucket, preserving the exact same key
(filename), so existing DB-stored URLs can be translated by swapping
the host prefix.

Usage:
    python migrate_to_r2.py            # migrate everything, skip existing R2 keys
    python migrate_to_r2.py --force     # re-upload even if the key already exists on R2
    python migrate_to_r2.py --verify    # don't upload; just report Supabase vs R2 diffs
    python migrate_to_r2.py --delete-supabase   # delete Supabase files, each only after
                                                 # confirming an identical-size copy on R2
"""
import os
import sys
import mimetypes

from dotenv import load_dotenv
load_dotenv()

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from supabase import create_client

SUPABASE_URL = os.environ['SUPABASE_URL']
SUPABASE_KEY = os.environ['SUPABASE_KEY']
SUPABASE_BUCKET = 'product-images'

R2_BUCKET = os.environ['R2_BUCKET']


def get_supabase_client():
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def get_r2_client():
    return boto3.client(
        's3',
        endpoint_url=os.environ['R2_ENDPOINT_URL'],
        aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],
        aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
        config=Config(signature_version='s3v4'),
        region_name='auto',
    )


def list_supabase_files(supabase):
    files = supabase.storage.from_(SUPABASE_BUCKET).list('', {'limit': 1000})
    return [f['name'] for f in files if f.get('name')]


def list_r2_keys(r2):
    keys = set()
    token = None
    while True:
        kwargs = {'Bucket': R2_BUCKET}
        if token:
            kwargs['ContinuationToken'] = token
        resp = r2.list_objects_v2(**kwargs)
        keys.update(obj['Key'] for obj in resp.get('Contents', []))
        if not resp.get('IsTruncated'):
            break
        token = resp['NextContinuationToken']
    return keys


def migrate(force=False):
    supabase = get_supabase_client()
    r2 = get_r2_client()

    names = list_supabase_files(supabase)
    existing = set() if force else list_r2_keys(r2)

    print(f"Found {len(names)} files in Supabase bucket '{SUPABASE_BUCKET}'.")
    if existing:
        print(f"{len(existing)} already present in R2 bucket '{R2_BUCKET}' (will skip unless --force).")

    ok, skipped, failed = 0, 0, []
    for name in names:
        if name in existing:
            skipped += 1
            continue
        try:
            data = supabase.storage.from_(SUPABASE_BUCKET).download(name)
            content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
            r2.put_object(Bucket=R2_BUCKET, Key=name, Body=data, ContentType=content_type)

            head = r2.head_object(Bucket=R2_BUCKET, Key=name)
            if head['ContentLength'] != len(data):
                raise RuntimeError(
                    f"size mismatch after upload: local {len(data)} vs R2 {head['ContentLength']}"
                )
            ok += 1
            print(f"  OK   {name} ({len(data)} bytes)")
        except Exception as e:
            failed.append(name)
            print(f"  FAIL {name}: {type(e).__name__}: {e}", file=sys.stderr)

    print(f"\nDone. Uploaded: {ok}, skipped (already on R2): {skipped}, failed: {len(failed)}")
    if failed:
        print("Failed files:", failed, file=sys.stderr)
        sys.exit(1)


def verify():
    supabase = get_supabase_client()
    r2 = get_r2_client()

    supa_names = set(list_supabase_files(supabase))
    r2_names = list_r2_keys(r2)

    missing_on_r2 = sorted(supa_names - r2_names)
    extra_on_r2 = sorted(r2_names - supa_names)

    print(f"Supabase: {len(supa_names)} files. R2: {len(r2_names)} files.")
    if missing_on_r2:
        print(f"\nMissing on R2 ({len(missing_on_r2)}):")
        for n in missing_on_r2:
            print(" -", n)
    if extra_on_r2:
        print(f"\nExtra on R2, not in Supabase ({len(extra_on_r2)}):")
        for n in extra_on_r2:
            print(" -", n)
    if not missing_on_r2 and not extra_on_r2:
        print("R2 matches Supabase exactly.")


def delete_supabase(r2_client=None):
    """Delete every file from the Supabase bucket, but only after confirming
    a same-size copy exists on R2. Refuses to delete anything that isn't
    verified first."""
    supabase = get_supabase_client()
    r2 = r2_client or get_r2_client()

    files = supabase.storage.from_(SUPABASE_BUCKET).list('', {'limit': 1000})
    entries = [(f['name'], (f.get('metadata') or {}).get('size')) for f in files if f.get('name')]

    print(f"Found {len(entries)} files in Supabase bucket '{SUPABASE_BUCKET}'.")

    to_delete, unsafe = [], []
    for name, supa_size in entries:
        try:
            head = r2.head_object(Bucket=R2_BUCKET, Key=name)
            r2_size = head['ContentLength']
        except ClientError:
            unsafe.append((name, 'not found on R2'))
            continue
        if supa_size is not None and r2_size != supa_size:
            unsafe.append((name, f'size mismatch: supabase={supa_size} r2={r2_size}'))
            continue
        to_delete.append(name)

    if unsafe:
        print(f"\nRefusing to delete {len(unsafe)} file(s) not verified safe on R2:")
        for name, reason in unsafe:
            print(f"  SKIP {name}: {reason}")

    print(f"\nDeleting {len(to_delete)} verified file(s) from Supabase...")
    deleted, failed = 0, []
    # Supabase storage remove() accepts a batch of paths.
    batch_size = 50
    for i in range(0, len(to_delete), batch_size):
        batch = to_delete[i:i + batch_size]
        try:
            supabase.storage.from_(SUPABASE_BUCKET).remove(batch)
            deleted += len(batch)
            for name in batch:
                print(f"  DELETED {name}")
        except Exception as e:
            failed.extend(batch)
            print(f"  FAIL batch {batch}: {type(e).__name__}: {e}", file=sys.stderr)

    print(f"\nDone. Deleted: {deleted}, skipped (unsafe): {len(unsafe)}, failed: {len(failed)}")
    if failed or unsafe:
        sys.exit(1)


if __name__ == '__main__':
    if '--verify' in sys.argv:
        verify()
    elif '--delete-supabase' in sys.argv:
        delete_supabase()
    else:
        migrate(force='--force' in sys.argv)
