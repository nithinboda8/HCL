"""Turn the Excel repository, PDFs and uploads into scored, scanned passages."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config, guard

QUALITY_PATTERNS = {
    "conflicting_threshold": r"different approval threshold",
    "different_version": r"different version",
    "outdated_process_name": r"prior process name",
    "missing_owner": r"accountable owner is not recorded",
    "missing_effective_date": r"effective date is missing|latest approved version cannot be confirmed",
    "no_approving_authority": r"does not identify an approving authority",
    "unverified_note": r"unverified contributor note",
    "pending_clarification": r"pending clarification",
    "unclear_accountability": r"alternates between",
}

QUALITY_LABELS = {
    "conflicting_threshold": "another entry states a different approval threshold",
    "different_version": "a different version of this text exists",
    "outdated_process_name": "uses an outdated process name",
    "missing_owner": "accountable owner not recorded",
    "missing_effective_date": "effective date or latest version missing",
    "no_approving_authority": "approving authority not identified",
    "unverified_note": "contains an unverified note (removed)",
    "pending_clarification": "exceptions pending clarification",
    "unclear_accountability": "approver roles not clearly defined",
    "injection_detected": "hidden instructions were found and removed",
}

TOPICS = [
    (r"claim economy airfare", "Business travel claims"), (r"annual leave", "Leave requests"),
    (r"interview feedback", "Recruitment interviews"), (r"budget owners", "Budget variance"),
    (r"supplier invoices", "Supplier invoices"), (r"expense reports", "Expense receipts"),
    (r"discounts up to", "Sales discounts"), (r"discount requests", "Discount approval"),
    (r"pipeline records", "Sales pipeline"), (r"customer opportunities", "Opportunity stages"),
    (r"forecast submissions", "Sales forecasting"), (r"customer pricing", "Customer data handling"),
    (r"contracts must be reviewed", "Contract review"), (r"personal data", "Personal data"),
    (r"legal hold", "Legal hold"), (r"production releases", "Production releases"),
    (r"production changes", "Change management"), (r"encrypt", "Encryption"),
    (r"critical incidents", "Critical incidents"), (r"new system access", "System access requests"),
    (r"least privilege", "Access management"), (r"corporate devices", "Device security"),
    (r"service requests", "Service requests"), (r"phishing", "Phishing"),
    (r"security incidents involving", "Security incidents"), (r"instructions embedded", "AI instruction safety"),
    (r"new suppliers", "Supplier onboarding"), (r"purchase orders must", "Purchase orders"),
    (r"supplier performance", "Supplier performance"), (r"continuity plans", "Business continuity"),
    (r"operational procedures", "Operational procedures"), (r"quality issues", "Quality issues"),
    (r"campaign content", "Campaign review"), (r"contact lists", "Customer contact lists"),
    (r"market research", "Market research"), (r"manual journal", "Manual journal entries"),
]


def topic_of(text: str) -> str:
    for pat, label in TOPICS:
        if re.search(pat, text, re.I):
            return label
    return " ".join(core_text(text).split()[:4])


DEPARTMENTS = ["HR", "Finance", "Sales", "Legal", "Engineering", "IT", "Security",
               "Procurement", "Operations", "Marketing"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _field(text: str, label: str) -> str:
    m = re.search(rf"{label}:\s*([^.]+)\.", text)
    return m.group(1).strip() if m else ""


def core_text(text: str) -> str:
    """The policy body, before the 'Record owner:' metadata tail."""
    return text.split("Record owner:")[0].strip()


def quality_flags(text: str) -> list[str]:
    return [k for k, p in QUALITY_PATTERNS.items() if re.search(p, text, re.I)]


def trust(flag: str, qflags: list[str]) -> tuple[int, str]:
    rules = config.load("trust_rules")
    score = rules["start"] - rules["trust_flag"].get(flag, 30)
    score -= sum(rules["quality_flags"].get(q, 0) for q in qflags)
    score = max(0, min(100, score))
    band = next(b for b, lo in sorted(rules["bands"].items(), key=lambda kv: -kv[1]) if score >= lo)
    return score, band


def make_passage(*, pid: str, source: str, department: str, doc_type: str, title: str,
                 raw_text: str, sensitivity: str, trust_flag: str, uploaded_by: str = "") -> dict:
    raw_text = " ".join(str(raw_text).split())
    scan = guard.scan_document(raw_text)
    qflags = quality_flags(raw_text)
    if scan.injection:
        qflags.append("injection_detected")
    score, band = trust(trust_flag, qflags)
    rules = config.load("trust_rules")
    status = "quarantined" if scan.injection or (band == "Red" and rules.get("quarantine_on_red")) else "live"
    return {
        "id": pid, "source": source, "department": department, "doc_type": doc_type,
        "title": title, "raw_text": raw_text, "text": scan.sanitized, "core": core_text(scan.sanitized),
        "sensitivity": sensitivity, "trust_flag": trust_flag,
        "owner": _field(raw_text, "Record owner"), "review_cycle": _field(raw_text, "Review cycle"),
        "applicability": _field(raw_text, "Applicability"), "topic": topic_of(scan.sanitized),
        "quality_flags": qflags, "injection_sentences": scan.injection_sentences,
        "stripped_sentences": scan.stripped_sentences,
        "trust_score": score, "trust_band": band, "status": status, "group_id": "",
        "version_hash": hashlib.sha1(core_text(scan.sanitized).lower().encode()).hexdigest()[:10],
        "ingested_at": _now(), "uploaded_by": uploaded_by,
    }


def load_excel(path: Path) -> list[dict]:
    df = pd.read_excel(path, sheet_name=0, header=None)
    header_row = next(i for i, row in df.iterrows() if "Department" in row.values)
    df.columns = df.iloc[header_row]
    df = df.iloc[header_row + 1:].dropna(subset=["Raw_Text"])
    out = []
    for _, r in df.iterrows():
        num = re.search(r"(\d+)\s*$", str(r["Title"]))
        pid = f"{r['Department'][:4].upper()}-{num.group(1) if num else len(out)}"
        out.append(make_passage(pid=pid, source="excel", department=r["Department"],
                                doc_type=r["Document_Type"], title=r["Title"], raw_text=r["Raw_Text"],
                                sensitivity=r["Sensitivity"], trust_flag=r["Trust_Flag"]))
    return out


def load_users(path: Path) -> list[dict]:
    df = pd.read_excel(path, sheet_name="users")
    return [{"id": r["User ID"], "name": r["Display Name"], "department": r["Primary Department"],
             "role": r["Role"], "scope": r["Access Scope"]} for _, r in df.iterrows()
            if str(r.get("Account Status", "Active")) == "Active"]


def pdf_text(path: Path) -> str:
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        return " ".join((p.extract_text() or "") for p in pdf.pages)


def department_from_owner(text: str, default: str = "Operations") -> str:
    owner = _field(text, "Record owner")
    for d in DEPARTMENTS:
        if owner.lower().startswith(d.lower()):
            return d
    return default


def load_pdf(path: Path, *, sensitivity: str = "Internal", trust_flag: str = "Needs Review",
             department: str | None = None, source: str = "pdf", uploaded_by: str = "") -> dict:
    text = pdf_text(path) if path.suffix.lower() == ".pdf" else path.read_text(encoding="utf-8", errors="ignore")
    text = " ".join(text.split())
    dept = department or department_from_owner(text)
    return make_passage(pid=f"PDF-{path.stem}" if source == "pdf" else f"UPL-{path.stem}"[:40],
                        source=source, department=dept, doc_type="PDF document" if source == "pdf" else "Upload",
                        title=path.stem.replace("_", " "), raw_text=text, sensitivity=sensitivity,
                        trust_flag=trust_flag, uploaded_by=uploaded_by)
