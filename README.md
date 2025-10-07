# 🧬 Canvas Submission Cloner

A Python utility for **cloning LIFE student submissions** from a mixed Canvas assignment into a **LIFE-only assignment**, optionally replacing the originals with a notice file.

This script uses the Canvas REST API to:
- Identify LIFE students based on the **first 9 digits** of their University ID from the class roster (`class_list.html`).
- Download their existing submissions.
- Re-upload them to a **dedicated LIFE-only assignment**.
- Optionally **replace the old submission** with a “LIFE Notice” text file that directs markers to the correct assignment.

---

## 🧠 Features

- ✅ Reads **Canvas API token securely** from a local `.config` file  
- ✅ Supports **dry-run** mode (`--dry-run`) for safe testing  
- ✅ Supports **single-user testing** (`--test-user 201733269`)  
- ✅ Supports **replacement mode** (`--remove`) to insert a notice file in the old submission  
- ✅ Automatically installs any missing dependencies (`requests`, `pandas`, `lxml`)  
- ✅ Prevents file overwriting by prefixing downloaded filenames with the user ID  
- ✅ Provides a detailed summary report at the end of each run  

---

## 🗂️ File Overview

| File | Purpose |
|------|----------|
| `clone_submissions.py` | The main Python script. |
| `.config` | Stores your Canvas API token (securely, excluded from version control). |
| `.config.sample` | Example config file to copy and edit. |
| `class_list.html` | Downloaded class roster HTML file from the TULIP (Canvas) module. |
| `requirements.txt` | Dependency list for creating a virtual environment. |
| `downloads/` | Directory where student files are saved during cloning. (Auto-created.) |

---

## 🔐 Configuration

### 1. Create `.config` file

Copy the sample file:

```bash
cp .config.sample .config
```

Then edit `.config` to include your **Canvas API token**:

```
API_TOKEN=YOUR_CANVAS_API_TOKEN_HERE
```

---

## 🧾 Preparing the Class List (`class_list.html`)

This file should come directly from the **Canvas (TULIP) class roster** for the module:

1. Save the file as `class_list.html` in the same directory as the script.  

The script parses the `<table>` inside `class_list.html` to extract student IDs.

---

## 🐍 Environment Setup

It’s best to run this script inside a **Python virtual environment**.

### 1. Create the environment

```bash
python -m venv venv
```

### 2. Activate it

**Windows (PowerShell):**
```bash
venv\Scripts\Activate
```

**macOS / Linux:**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Example `requirements.txt`:
```
requests
pandas
lxml
```

---

## 🚀 Running the Script

### 1. Dry-run (safe test mode)

```bash
python clone_submissions.py --dry-run
```

### 2. Test for a single student

```bash
python clone_submissions.py --test-user 201733269 --dry-run
```

### 3. Full production run (clone submissions only)

```bash
python clone_submissions.py
```

### 4. Replace old submissions with a LIFE Notice

```bash
python clone_submissions.py --remove
```

---

## 🧩 Optional Arguments

| Flag | Description | Example |
|------|--------------|----------|
| `--dry-run` | Simulate all actions without uploading/downloading. | `--dry-run` |
| `--test-user` | Process only one student (9-digit ID). | `--test-user 201733269` |
| `--remove` | Replace old submissions with LIFE notice files. | `--remove` |

You can combine flags, e.g.:

```bash
python clone_submissions.py --test-user 201733269 --dry-run --remove
```

---

## 🧹 Output

```
📊 SUMMARY
Matched LIFE students: 27
Total files uploaded: 28
----------------------------------
✅ Complete.
```

Downloaded files appear in the `downloads/` folder, prefixed by student ID.

---

## 🔒 Security Notes

- Never commit `.config` or your real API token to GitHub or shared drives.  
- You can safely share `.config.sample` and `requirements.txt`.  
- If your token is leaked or compromised, revoke it via Canvas → *Account → Settings → Approved Integrations*.

---

## 🧱 Directory Structure Example

```
canvas_clone_submissions/
│
├── clone_submissions.py
├── .config
├── .config.sample
├── class_list.html
├── requirements.txt
├── downloads/
│   ├── 123456789_report.pdf
│   └── ...
└── README.md
```

---

## 🧩 Credits

**Developed by:**  
Dr. Robert Treharne  
School of Biosciences, University of Liverpool  

**Purpose:**  
Simplify and safeguard the re-submission of LIFE student work within Canvas LMS while preventing marking duplication in mixed assignments.
