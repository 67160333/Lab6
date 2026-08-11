"""
อัปโหลดไฟล์ทั้งหมดในโฟลเดอร์นี้ขึ้น GitHub ผ่าน REST API
ใช้แทน git push สำหรับเครื่องที่ยังไม่ได้ติดตั้ง Git

วิธีใช้
    1. สร้าง Personal Access Token ที่ https://github.com/settings/tokens?type=beta
       - Repository access -> Only select repositories -> เลือก Lab6
       - Permissions -> Repository permissions -> Contents -> Read and write
       - กด Generate token แล้วคัดลอกไว้ (ขึ้นต้นด้วย github_pat_...)

    2. รันคำสั่งนี้ในโฟลเดอร์ Lab6
       & "C:\\Users\\Prame\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe" push_to_github.py

    3. วาง token ตอนที่โปรแกรมถาม (หน้าจอจะไม่แสดงตัวอักษร ปกติของ getpass)

หมายเหตุ: token ถูกอ่านด้วย getpass และใช้เฉพาะในหน่วยความจำ ไม่ถูกบันทึกลงไฟล์ใด ๆ
"""

import base64
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

REPO = "67160333/Lab6"
BRANCH = "main"
API = "https://api.github.com"

# ไฟล์/โฟลเดอร์ที่ไม่ต้องอัปโหลด
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", ".idea", ".vscode"}
SKIP_FILES = {"push_to_github.py", ".DS_Store"}
SKIP_EXT = {".pyc"}

ROOT = os.path.dirname(os.path.abspath(__file__))


def request(method, url, token, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "lab6-uploader")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, {"message": body}


def collect_files():
    """เดินหาไฟล์ทั้งหมดในโฟลเดอร์ แล้วคืน path แบบ relative ที่ใช้กับ GitHub"""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            if fn in SKIP_FILES or os.path.splitext(fn)[1] in SKIP_EXT:
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            found.append((full, rel))
    return sorted(found, key=lambda x: x[1])


def main():
    files = collect_files()
    if not files:
        sys.exit("ไม่พบไฟล์ที่จะอัปโหลด")

    print(f"เตรียมอัปโหลดขึ้น {REPO} (branch {BRANCH})")
    print(f"พบ {len(files)} ไฟล์:")
    for _, rel in files:
        print("   ", rel)
    print()

    token = getpass.getpass("วาง GitHub token แล้วกด Enter (หน้าจอจะไม่แสดงตัวอักษร): ").strip()
    if not token:
        sys.exit("ไม่ได้ใส่ token")

    # ตรวจสิทธิ์ก่อนเริ่ม จะได้ไม่อัปครึ่ง ๆ กลาง ๆ
    status, info = request("GET", f"{API}/repos/{REPO}", token)
    if status != 200:
        sys.exit(f"เข้าถึง repo ไม่ได้ ({status}): {info.get('message')}")
    if not info.get("permissions", {}).get("push"):
        sys.exit("token นี้ไม่มีสิทธิ์เขียน (ต้องให้สิทธิ์ Contents: Read and write)")
    print(f"เชื่อมต่อ {info['full_name']} สำเร็จ\n")

    ok = failed = 0
    for full, rel in files:
        with open(full, "rb") as f:
            content = base64.b64encode(f.read()).decode()

        # ถ้ามีไฟล์นี้อยู่แล้วต้องส่ง sha เดิมไปด้วย ไม่งั้น API จะปฏิเสธ
        url = f"{API}/repos/{REPO}/contents/{urllib.parse.quote(rel)}"
        status, existing = request("GET", f"{url}?ref={BRANCH}", token)
        sha = existing.get("sha") if status == 200 else None

        payload = {
            "message": f"Add {rel}" if sha is None else f"Update {rel}",
            "content": content,
            "branch": BRANCH,
        }
        if sha:
            payload["sha"] = sha

        status, result = request("PUT", url, token, payload)
        if status in (200, 201):
            print(f"  [{'updated' if sha else 'added':>7}] {rel}")
            ok += 1
        else:
            print(f"  [ FAILED] {rel} -> {status}: {result.get('message')}")
            failed += 1

    print(f"\nเสร็จแล้ว: สำเร็จ {ok} ไฟล์, ล้มเหลว {failed} ไฟล์")
    print(f"เปิดดูได้ที่ https://github.com/{REPO}")


if __name__ == "__main__":
    main()
