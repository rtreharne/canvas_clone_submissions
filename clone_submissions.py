#!/usr/bin/env python3
"""
Clone LIFE student submissions from a mixed assignment to a LIFE-only assignment in Canvas.

Features:
- Reads Canvas API token securely from a .config file.
- Matches students using the first 9 digits of the 'ID' field from the roster HTML file.
- Supports a --dry-run mode to preview actions without downloading or uploading any files.
- Supports a --test-user flag to process only one user for testing.
- Supports a --remove flag to replace the old submission with a LIFE notice file.
- Prevents filename collisions by prefixing downloaded files with user_id.
- Automatically installs missing Python packages (requests, pandas, lxml).
- Provides a final summary log with total students matched and total files processed.
"""

import sys
import subprocess
import os
import argparse
import requests
import pandas as pd

# ===== AUTO-INSTALL DEPENDENCIES =====
required_packages = ["requests", "pandas", "lxml"]
for pkg in required_packages:
    try:
        __import__(pkg)
    except ImportError:
        print(f"📦 Installing missing package: {pkg}")
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])


# ===== CONFIGURATION =====
API_URL = "https://canvas.liverpool.ac.uk/api/v1"
COURSE_ID = 81811
OLD_ASSIGNMENT_ID = 308815
NEW_ASSIGNMENT_ID = 325567
NEW_ASSIGNMENT_URL = f"https://canvas.liverpool.ac.uk/courses/{COURSE_ID}/assignments/{NEW_ASSIGNMENT_ID}"
CLASS_LIST_FILE = "class_list.html"
OUTPUT_DIR = "downloads"
CONFIG_FILE = ".config"


# ===== READ CONFIG FILE =====
def read_config_value(key, config_path=CONFIG_FILE):
    """Read a key=value pair from the .config file."""
    if not os.path.exists(config_path):
        print(f"❌ Missing {config_path} file. Please create it with your API token, e.g.:\nAPI_TOKEN=your_token_here")
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return v.strip()

    print(f"❌ Key '{key}' not found in {config_path}.")
    sys.exit(1)


# ===== AUTH =====
API_TOKEN = read_config_value("API_TOKEN")
headers = {"Authorization": f"Bearer {API_TOKEN}"}


# ===== STEP 1: Parse LIFE class list =====
def parse_life_class_list(path):
    tables = pd.read_html(path)
    if not tables:
        raise ValueError("❌ No <table> element found in HTML file.")
    df = tables[0]
    if all(isinstance(col, (int, float)) for col in df.columns):
        df.columns = df.iloc[0]
        df = df[1:].reset_index(drop=True)
    if "ID" not in df.columns:
        raise ValueError(f"❌ Couldn't find 'ID' column. Found: {list(df.columns)}")

    life_ids = (
        df["ID"].astype(str).str.strip().str.extract(r"(\d{9})")[0].dropna().unique().tolist()
    )
    print(f"✅ Extracted {len(life_ids)} LIFE student IDs from roster.")
    return set(life_ids)


# ===== STEP 2: Get submissions =====
def get_submissions(course_id, assignment_id):
    url = f"{API_URL}/courses/{course_id}/assignments/{assignment_id}/submissions"
    params = {"per_page": 100, "include[]": ["user", "submission_history"]}
    submissions = []
    while url:
        r = requests.get(url, headers=headers, params=params)
        r.raise_for_status()
        submissions.extend(r.json())
        url = r.links.get("next", {}).get("url")
        params = None
    return submissions


# ===== STEP 3: Download file =====
def download_file(file_url, filename, dry_run=False, user_id=None):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    safe_filename = f"{user_id}_{filename}" if user_id else filename
    path = os.path.join(OUTPUT_DIR, safe_filename)
    if dry_run:
        print(f"   [DRY-RUN] Would download: {safe_filename}")
        return path
    r = requests.get(file_url, headers=headers)
    r.raise_for_status()
    with open(path, "wb") as f:
        f.write(r.content)
    return path


# ===== STEP 4: Upload to new assignment =====
def upload_submission(course_id, assignment_id, user_id, file_paths, dry_run=False):
    if not isinstance(file_paths, list):
        file_paths = [file_paths]
    uploaded_file_ids = []

    for path in file_paths:
        filename = os.path.basename(path)

        if dry_run:
            print(f"   [DRY-RUN] Would upload '{filename}' for user {user_id}")
            uploaded_file_ids.append(f"FAKE_{filename}")
            continue

        if not os.path.exists(path):
            print(f"❌ File not found: {path}")
            continue

        size = os.path.getsize(path)
        content_type = "application/octet-stream"
        print(f"   ⏫ Uploading {filename} for user {user_id}...")

        init_url = f"{API_URL}/courses/{course_id}/assignments/{assignment_id}/submissions/{user_id}/files"
        init_data = {"name": filename, "size": size, "content_type": content_type}
        r = requests.post(init_url, headers=headers, data=init_data)
        if not r.ok:
            print(f"❌ Failed to init upload: {r.status_code} {r.text}")
            continue

        upload_info = r.json()
        upload_url = upload_info.get("upload_url")
        upload_params = upload_info.get("upload_params", {})

        with open(path, "rb") as f:
            upload_resp = requests.post(upload_url, data=upload_params, files={"file": f})

        if upload_resp.status_code not in (201, 301, 302):
            print(f"❌ Upload failed: {upload_resp.status_code}")
            continue

        redirect_url = upload_resp.headers.get("Location")
        if not redirect_url or "/files/" not in redirect_url:
            print(f"❌ No valid file redirect for {filename}")
            continue

        file_id = redirect_url.split("/files/")[1].split("?")[0]
        uploaded_file_ids.append(file_id)
        print(f"   ✅ Uploaded (file_id={file_id})")

    if dry_run:
        print(f"   [DRY-RUN] Would now submit for user {user_id}")
        return

    if not uploaded_file_ids:
        print(f"⚠️  No files uploaded for user {user_id}")
        return

    submit_url = f"{API_URL}/courses/{course_id}/assignments/{assignment_id}/submissions"
    submit_data = {"submission[user_id]": user_id, "submission[submission_type]": "online_upload"}
    for fid in uploaded_file_ids:
        submit_data.setdefault("submission[file_ids][]", []).append(fid)

    submit_resp = requests.post(submit_url, headers=headers, data=submit_data)
    if submit_resp.ok:
        print(f"✅ Submission complete for user {user_id}")
    else:
        print(f"❌ Submission failed: {submit_resp.status_code} {submit_resp.text[:300]}")


# ===== STEP 5: Replace old submission =====
def replace_with_notice(course_id, assignment_id, user_id, student_name=None, dry_run=False):
    notice_filename = f"life_notice_{user_id}.txt"
    notice_message = (
        "⚠️  LIFE Student Submission Notice ⚠️\n"
        "--------------------------------------\n\n"
        f"This submission belongs to a LIFE student ({student_name or user_id}).\n"
        "It has been re-submitted by an administrator to the dedicated LIFE-only assessment.\n\n"
        "Please DO NOT MARK this submission.\n\n"
        f"The correct submission can be found at:\n{NEW_ASSIGNMENT_URL}\n\n"
        "If you are a marker, please assess the student's work in the linked LIFE assignment above."
    )

    if dry_run:
        print(f"   [DRY-RUN] Would replace submission with notice file for user {user_id}")
        return

    with open(notice_filename, "w", encoding="utf-8") as f:
        f.write(notice_message)

    size = os.path.getsize(notice_filename)
    init_url = f"{API_URL}/courses/{course_id}/assignments/{assignment_id}/submissions/{user_id}/files"
    init_data = {"name": notice_filename, "size": size, "content_type": "text/plain"}
    r = requests.post(init_url, headers=headers, data=init_data)
    r.raise_for_status()
    upload_info = r.json()
    upload_url = upload_info["upload_url"]
    upload_params = upload_info["upload_params"]

    with open(notice_filename, "rb") as f:
        upload_resp = requests.post(upload_url, data=upload_params, files={"file": f})
    upload_resp.raise_for_status()

    redirect = upload_resp.headers.get("Location")
    file_id = redirect.split("/files/")[1].split("?")[0]

    submit_url = f"{API_URL}/courses/{course_id}/assignments/{assignment_id}/submissions"
    submit_data = {
        "submission[user_id]": user_id,
        "submission[submission_type]": "online_upload",
        "submission[file_ids][]": file_id,
        "comment[text_comment]": f"LIFE student submission replaced. Correct version: {NEW_ASSIGNMENT_URL}",
    }
    submit_resp = requests.post(submit_url, headers=headers, data=submit_data)
    if submit_resp.ok:
        print(f"✅ Old submission replaced with LIFE notice for user {user_id}")
    else:
        print(f"❌ Failed to replace submission: {submit_resp.status_code} {submit_resp.text[:400]}")


# ===== MAIN =====
def main(dry_run=False, test_user=None, remove=False):
    print("=== LIFE399 Submission Cloner ===")
    print(f"Dry-run mode: {'ON' if dry_run else 'OFF'}")
    print(f"Remove mode: {'ON' if remove else 'OFF'}")
    if test_user:
        print(f"Test user: {test_user}")
    print("----------------------------------")

    life_ids = parse_life_class_list(CLASS_LIST_FILE)
    submissions = get_submissions(COURSE_ID, OLD_ASSIGNMENT_ID)
    print(f"Found {len(submissions)} submissions.\n")

    matched_students = total_files = 0
    for sub in submissions:
        user = sub.get("user", {})
        sis_id = str(user.get("sis_user_id", "")).strip()
        name = user.get("name", "")
        user_id = user.get("id")
        attachments = sub.get("attachments", [])

        if not sis_id or not attachments:
            continue
        student_key = sis_id[:9]
        if test_user and student_key != test_user:
            continue
        if student_key in life_ids:
            matched_students += 1
            print(f"➡️  Matched LIFE student: {name} ({sis_id})")
            for att in attachments:
                file_url, filename = att["url"], att["filename"]
                total_files += 1
                path = download_file(file_url, filename, dry_run=dry_run, user_id=user_id)
                upload_submission(COURSE_ID, NEW_ASSIGNMENT_ID, user_id, path, dry_run=dry_run)
            if remove:
                replace_with_notice(COURSE_ID, OLD_ASSIGNMENT_ID, user_id, student_name=name, dry_run=dry_run)

    print("\n📊 SUMMARY")
    print(f"Matched LIFE students: {matched_students}")
    print(f"Total files {'to upload' if dry_run else 'uploaded'}: {total_files}")
    print("----------------------------------")
    print("✅ Complete.")


# ===== ENTRY =====
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clone LIFE submissions and optionally replace originals.")
    parser.add_argument("--dry-run", action="store_true", help="Run without downloading or uploading.")
    parser.add_argument("--test-user", type=str, help="Process a single 9-digit user ID.")
    parser.add_argument("--remove", action="store_true", help="Replace original submission with LIFE notice.")
    args = parser.parse_args()
    main(dry_run=args.dry_run, test_user=args.test_user, remove=args.remove)
