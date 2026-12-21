#!/usr/bin/env python3
"""Student report: CSV -> totals/grades -> API enrichment -> JSON file.

Usage:
    python student_report.py
    python student_report.py --csv students.csv --out report.json --offline
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import requests

API_URL = "https://jsonplaceholder.typicode.com/users"
SUBJECTS = ["math", "science", "english", "history"]

# ---------- 1. Read the CSV ----------
def read_students(csv_path):
    """Return a list of dicts, one per student, with numeric marks."""
    students = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            student = {"id": int(row["id"]), "name": row["name"].strip()}
            # Dictionary of subject -> score
            student["marks"] = {s: float(row[s]) for s in SUBJECTS}
            students.append(student)
    return students

# ---------- 2. Compute totals and grades ----------
def assign_grade(percentage):
    """Map a percentage to a letter grade."""
    if percentage >= 90:
        return "A+"
    if percentage >= 80:
        return "A"
    if percentage >= 70:
        return "B"
    if percentage >= 60:
        return "C"
    if percentage >= 50:
        return "D"
    return "F"

def compute_results(students):
    """Add total, average and grade to each student (returns a new list)."""
    results = []
    for s in students:
        scores = list(s["marks"].values())
        total = sum(scores)
        average = total / len(scores)
        results.append({
            **s,
            "total": total,
            "average": round(average, 2),
            "grade": assign_grade(average),
            "best_subject": max(s["marks"], key=s["marks"].get),
        })
    return results

# ---------- 3. Fetch supplementary data ----------
def fetch_extra_data(url=API_URL, fallback_file="sample_extra.json", offline=False):
    """Fetch JSON from the API; fall back to a local sample file on failure."""
    if not offline:
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()      # raises on 4xx/5xx
            print(f"Fetched data from API: {url}")
            return response.json()           # parse JSON -> list of dicts
        except (requests.RequestException, ValueError) as err:
            print(f"API unavailable ({err}); using {fallback_file}")
    with open(fallback_file, encoding="utf-8") as f:
        return json.load(f)

def index_by_id(records):
    """Turn a list of dicts into {id: record} for fast lookup."""
    return {r["id"]: r for r in records}

# ---------- 4. Combine ----------
def merge(results, extra_by_id):
    combined = []
    for s in results:
        extra = extra_by_id.get(s["id"], {})
        combined.append({
            **s,
            "email": extra.get("email"),
            "city": extra.get("address", {}).get("city"),
            "club": extra.get("company", {}).get("name"),
        })
    return combined

# ---------- 5. Summary stats ----------
def summarize(combined):
    grade_counts = {}
    for s in combined:
        grade_counts[s["grade"]] = grade_counts.get(s["grade"], 0) + 1
    topper = max(combined, key=lambda s: s["total"])
    return {
        "student_count": len(combined),
        "class_average": round(sum(s["average"] for s in combined) / len(combined), 2),
        "grade_distribution": grade_counts,
        "topper": topper["name"],
    }

# ---------- 6. Save ----------
def save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved {path}")

def main():
    parser = argparse.ArgumentParser(description="Build a student report.")
    parser.add_argument("--csv", default="students.csv")
    parser.add_argument("--out", default="report.json")
    parser.add_argument("--offline", action="store_true",
                        help="skip the API and use sample_extra.json")
    args = parser.parse_args()

    if not Path(args.csv).exists():
        sys.exit(f"CSV not found: {args.csv}")

    students = read_students(args.csv)
    results = compute_results(students)
    extra = index_by_id(fetch_extra_data(offline=args.offline))
    combined = merge(results, extra)

    report = {"summary": summarize(combined), "students": combined}
    save_json(report, args.out)

    print(f"\n{'Name':<15}{'Total':>7}{'Avg':>8}  Grade")
    for s in combined:
        print(f"{s['name']:<15}{s['total']:>7.0f}{s['average']:>8.2f}  {s['grade']}")

if __name__ == "__main__":
    main()