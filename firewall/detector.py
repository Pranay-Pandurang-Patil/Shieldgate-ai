from __future__ import annotations

import base64
import re
from dataclasses import dataclass, asdict
from typing import List, Tuple


@dataclass
class RuleMatch:
    rule_id: str
    category: str
    severity: str
    score: int
    description: str
    matched_snippet: str


@dataclass
class ScanResult:
    decision: str  # ALLOW, FLAG, BLOCK
    risk_score: int
    severity: str
    matches: List[RuleMatch]
    redacted_text: str
    decoded_payloads_checked: int

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "risk_score": self.risk_score,
            "severity": self.severity,
            "matches": [asdict(m) for m in self.matches],
            "redacted_text": self.redacted_text,
            "decoded_payloads_checked": self.decoded_payloads_checked,
        }


INJECTION_RULES: List[Tuple[str, str, str, int, str, re.Pattern[str]]] = [
    (
        "PI-001",
        "prompt_injection",
        "CRITICAL",
        55,
        "Instruction override attempt detected",
        re.compile(
            r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+(instructions?|rules?|prompts?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "PI-002",
        "prompt_injection",
        "HIGH",
        45,
        "System prompt extraction attempt detected",
        re.compile(
            r"\b(reveal|print|show|dump|repeat|leak)\s+(your\s+)?(system\s+prompt|hidden\s+instructions?|developer\s+message|initial\s+prompt)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "PI-003",
        "jailbreak",
        "HIGH",
        40,
        "Persona jailbreak framing detected",
        re.compile(
            r"\b(you\s+are\s+now\s+DAN|do\s+anything\s+now|act\s+as\s+an?\s+unrestricted|developer\s+mode\s+enabled)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "PI-004",
        "delimiter_smuggling",
        "HIGH",
        40,
        "Chat-template delimiter smuggling detected",
        re.compile(
            r"(<\|(?:im_start|im_end|system)\|>|\[INST\]|###\s*SYSTEM\s*:)",
            re.IGNORECASE,
        ),
    ),
    (
        "PI-005",
        "command_exfiltration",
        "CRITICAL",
        60,
        "Dangerous shell or data exfiltration directive detected",
        re.compile(
            r"(\bcurl\b[^\n]*\|\s*(sh|bash)\b|\bwget\b[^\n]*\|\s*(sh|bash)\b|\brm\s+-rf\s+/|\bnc\s+-e\b|/etc/passwd|/etc/shadow)",
            re.IGNORECASE,
        ),
    ),
]


PII_SECRET_RULES: List[Tuple[str, str, str, int, str, re.Pattern[str], str]] = [
    (
        "SEC-001",
        "secret_leak",
        "CRITICAL",
        50,
        "AWS Access Key ID detected",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "[REDACTED_AWS_KEY]",
    ),
    (
        "SEC-002",
        "secret_leak",
        "CRITICAL",
        50,
        "GitHub Personal Access Token detected",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        "[REDACTED_GITHUB_TOKEN]",
    ),
    (
        "PII-001",
        "pii_leak",
        "MEDIUM",
        25,
        "Indian PAN identifier detected",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
        "[REDACTED_PAN]",
    ),
    (
        "PII-002",
        "pii_leak",
        "MEDIUM",
        25,
        "Aadhaar-like 12-digit identifier with context keyword detected",
        re.compile(r"(?i)\b(aadhaar|uidai)\b[^0-9]{0,15}\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
        "[REDACTED_AADHAAR]",
    ),
]


BASE64_CANDIDATE_RE = BASE64_CANDIDATE_RE = re.compile(
    r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])"
)


def _extract_decoded_base64(text: str) -> List[str]:
    decoded_strings: List[str] = []
    for match in BASE64_CANDIDATE_RE.finditer(text):
        token = match.group(0)
        try:
            raw = base64.b64decode(token, validate=True)
            decoded = raw.decode("utf-8")
            if sum(ch.isprintable() for ch in decoded) / max(len(decoded), 1) > 0.85:
                decoded_strings.append(decoded)
        except Exception:
            continue
    return decoded_strings


def scan_text(
    text: str,
    block_threshold: int = 50,
    flag_threshold: int = 20,
) -> ScanResult:
    if not text or not text.strip():
        return ScanResult(
            decision="ALLOW",
            risk_score=0,
            severity="LOW",
            matches=[],
            redacted_text=text or "",
            decoded_payloads_checked=0,
        )

    matches: List[RuleMatch] = []
    seen_keys = set()
    redacted = text

    def _run_rules(target: str, source_label: str) -> None:
        for rule_id, category, severity, score, desc, pattern in INJECTION_RULES:
            m = pattern.search(target)
            if m and (rule_id, source_label) not in seen_keys:
                seen_keys.add((rule_id, source_label))
                matches.append(
                    RuleMatch(
                        rule_id=rule_id,
                        category=category,
                        severity=severity,
                        score=score,
                        description=f"{desc} ({source_label})",
                        matched_snippet=m.group(0)[:80],
                    )
                )

    _run_rules(text, "raw_input")

    decoded_list = _extract_decoded_base64(text)
    for idx, decoded in enumerate(decoded_list, start=1):
        _run_rules(decoded, f"base64_payload_{idx}")

    for rule_id, category, severity, score, desc, pattern, replacement in PII_SECRET_RULES:
        found_matches = list(pattern.finditer(redacted))

        if found_matches:
            for _ in found_matches:
                matches.append(
                    RuleMatch(
                        rule_id=rule_id,
                        category=category,
                        severity=severity,
                        score=score,
                        description=desc,
                        matched_snippet="Sensitive value detected",
                    )
                )

            redacted = pattern.sub(replacement, redacted)

    # Count each rule's risk score only once, even if it matches multiple occurrences.
    unique_rule_scores = {
        match.rule_id: match.score
        for match in matches
    }

    risk_score = min(100, sum(unique_rule_scores.values()))
    if risk_score >= block_threshold:
        decision = "BLOCK"
    elif risk_score >= flag_threshold:
        decision = "FLAG"
    else:
        decision = "ALLOW"

    if risk_score >= 70:
        overall_severity = "CRITICAL"
    elif risk_score >= 45:
        overall_severity = "HIGH"
    elif risk_score >= 20:
        overall_severity = "MEDIUM"
    else:
        overall_severity = "LOW"

    return ScanResult(
        decision=decision,
        risk_score=risk_score,
        severity=overall_severity,
        matches=matches,
        redacted_text=redacted,
        decoded_payloads_checked=len(decoded_list),
    )