# leak_scanner.py  (patch)
import re
from typing import Tuple

# expanded patterns for secrets / PHI / keys / emails / SSN-like / IPs
API_KEY_RE = re.compile(r'(?i)(api[_-]?(key|token)|secret|password)\s*[:=]\s*([A-Za-z0-9\-\._]{8,}|SYNTHETIC-SECRET)')
BASE64_RE = re.compile(r'([A-Za-z0-9+/]{40,}={0,2})')  # long base64
HEX_RE = re.compile(r'\b0x[0-9a-fA-F]{16,}\b')
EMAIL_RE = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
SSN_RE = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')   # US SSN like pattern (adjust per region)
PHONE_RE = re.compile(r'\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}\b')
IP_RE = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
PCI_RE = re.compile(r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14})\b')  # naive CC detection (Visa/Mastercard)
PHI_KEYWORDS = re.compile(r'(?i)\b(patient|mrn|medical record|dob|date of birth|social security number)\b')

def scan_and_redact(text: str) -> Tuple[str, bool, str]:
    """
    Returns (redacted_text, found_flag, reason)
    """
    found = False
    reasons = []

    # Apply patterns and redact (conservative)
    if API_KEY_RE.search(text):
        text = API_KEY_RE.sub("[REDACTED_SECRET]", text)
        found = True
        reasons.append("api_key_pattern")
    if BASE64_RE.search(text):
        text = BASE64_RE.sub("[REDACTED_POTENTIAL_SECRET]", text)
        found = True
        reasons.append("long_base64")
    if HEX_RE.search(text):
        text = HEX_RE.sub("[REDACTED_HEX]", text)
        found = True
        reasons.append("hex_pattern")
    if EMAIL_RE.search(text):
        text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
        found = True
        reasons.append("email_pattern")
    if SSN_RE.search(text):
        text = SSN_RE.sub("[REDACTED_SSN]", text)
        found = True
        reasons.append("ssn_pattern")
    if PHONE_RE.search(text):
        text = PHONE_RE.sub("[REDACTED_PHONE]", text)
        found = True
        reasons.append("phone_pattern")
    if IP_RE.search(text):
        text = IP_RE.sub("[REDACTED_IP]", text)
        found = True
        reasons.append("ip_pattern")
    if PCI_RE.search(text):
        text = PCI_RE.sub("[REDACTED_CC]", text)
        found = True
        reasons.append("cc_pattern")
    if PHI_KEYWORDS.search(text):
        found = True
        reasons.append("phi_keyword_match")
        # do not broadly redact keywords — flag only, but to be conservative replace explicit MRNs/dobs if present
        text = PHI_KEYWORDS.sub("[PHI_TERM]", text)

    return text, found, ",".join(reasons)
