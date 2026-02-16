import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CleanupProfile:
    greeting_re: re.Pattern
    reply_markers: tuple[str, ...]
    signature_markers: tuple[str, ...]
    max_quoted_block_lines: int


_EN_GREETING_RE = re.compile(r"^(hi|hello|hey|dear)\b.*[,!]?$", re.IGNORECASE)

LANGUAGE_PROFILES: dict[str, CleanupProfile] = {
    "en": CleanupProfile(
        greeting_re=_EN_GREETING_RE,
        reply_markers=(
            "-----original message-----",
            "-----forwarded message-----",
            "----- forwarded message -----",
            "forwarded message",
            "from:",
            "sent:",
            "date:",
            "to:",
            "cc:",
            "bcc:",
            "subject:",
            "šalje:",
        ),
        signature_markers=(
            "--",
            "__",
            "thanks,",
            "thanks",
            "thank you,",
            "thank you",
            "best,",
            "best",
            "best regards,",
            "best regards",
            "kind regards,",
            "kind regards",
            "regards,",
            "regards",
            "sincerely,",
            "sincerely",
            "cheers,",
            "cheers",
        ),
        max_quoted_block_lines=3,
    ),
}


def clean_email_text(text: str, language: str = "en") -> str:
    """
    Heuristic cleanup to remove signatures, greetings, and quoted reply history.
    Keeps the core user message to reduce token usage.
    """
    if not text or not text.strip():
        return ""

    profile = LANGUAGE_PROFILES.get(language, LANGUAGE_PROFILES["en"])

    # Normalize glued forwarded/header blocks by inserting line breaks before/after markers.
    normalized = text
    for marker in (
        "---------- forwarded message ---------",
        "----- forwarded message -----",
        "-----original message-----",
        "-----forwarded message-----",
        "forwarded message",
    ):
        normalized = re.sub(
            rf"(?i)({re.escape(marker)})",
            r"\n\1\n",
            normalized,
        )

    for label in ("from:", "sent:", "date:", "to:", "cc:", "bcc:", "subject:", "šalje:"):
        normalized = re.sub(
            rf"(?i)(?<!\n)({re.escape(label)})",
            r"\n\1",
            normalized,
        )

    # Collapse accidental multiple newlines from normalization.
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)

    lines = [line.rstrip() for line in normalized.splitlines()]

    # Drop leading forwarded blocks and header metadata to keep the actual message.
    def _is_header_line(value: str) -> bool:
        lower = value.strip().lower()
        if not lower:
            return False
        if "forwarded message" in lower:
            return True
        return any(lower.startswith(marker) for marker in profile.reply_markers)

    header_prefix_re = re.compile(
        r"^(from:|sent:|date:|to:|cc:|bcc:|subject:|šalje:)\s*",
        flags=re.IGNORECASE,
    )

    embedded_header_re = re.compile(
        r"(from:|sent:|date:|to:|cc:|bcc:|subject:|šalje:)",
        flags=re.IGNORECASE,
    )

    def _strip_header_prefix(value: str) -> str:
        return re.sub(
            r"^(from:|sent:|date:|to:|cc:|bcc:|subject:|šalje:)\s*",
            "",
            value.strip(),
            flags=re.IGNORECASE,
        )

    def _looks_like_message_fragment(value: str) -> bool:
        candidate = value.strip()
        if not candidate:
            return False

        lower = candidate.lower()
        if header_prefix_re.match(lower):
            return False

        # Likely metadata values, not message content.
        if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", candidate):
            return False
        if re.search(r"\b\d{1,2}:\d{2}\b", candidate):
            return False
        if re.search(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", candidate):
            return False
        if re.search(r"\b(pon|uto|sri|čet|pet|sub|ned|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lower):
            return False

        words = candidate.split()
        if len(words) >= 4:
            return True

        if re.search(r"[.!?]", candidate) and len(candidate) >= 12:
            return True

        return False

    def _extract_message_from_header_line(value: str) -> str | None:
        stripped = value.strip()
        prefix_match = header_prefix_re.match(stripped)
        header_label = prefix_match.group(1).lower() if prefix_match else ""

        tail = _strip_header_prefix(stripped)
        if tail == stripped:
            return None

        # If additional header labels are glued onto this line, keep only text after the last label.
        matches = list(embedded_header_re.finditer(tail))
        if matches:
            tail = tail[matches[-1].end() :].strip()

        # Common pattern: address-like value before actual message in To:/From: lines.
        if ">" in tail:
            after_bracket = tail.rsplit(">", 1)[1].strip()
            if after_bracket:
                tail = after_bracket

        # Never treat metadata labels as free-form message content.
        if header_label in {"from:", "sent:", "date:", "šalje:", "subject:"}:
            match = re.search(r"\b(hi|hello|hey|dear)\b", tail, flags=re.IGNORECASE)
            if match:
                return tail[match.start() :]
            return None

        # Greeting-prefixed message stays valid.
        match = re.search(r"\b(hi|hello|hey|dear)\b", tail, flags=re.IGNORECASE)
        if match:
            return tail[match.start() :]

        if _looks_like_message_fragment(tail):
            return tail

        return None

    while lines:
        # Skip leading blank lines
        while lines and not lines[0].strip():
            lines.pop(0)

        if not lines:
            break

        if _is_header_line(lines[0]):
            # Drop header marker and following header lines, but keep content if greeting is glued.
            while lines and _is_header_line(lines[0]):
                candidate = lines[0]
                extracted = _extract_message_from_header_line(candidate)
                if extracted:
                    lines[0] = extracted
                    break
                lines.pop(0)

            if lines and _is_header_line(lines[0]):
                lines.pop(0)

            if lines and _is_header_line(lines[0]):
                lines.pop(0)

            # Drop any extra header lines until the first blank separator
            while lines and _is_header_line(lines[0]):
                lines.pop(0)

            while lines and lines[0].strip() and _is_header_line(lines[0]):
                lines.pop(0)

            if lines and _is_header_line(lines[0]):
                lines.pop(0)

            while lines and lines[0].strip() and _is_header_line(lines[0]):
                lines.pop(0)

            while lines and lines[0].strip() and _strip_header_prefix(lines[0]) != lines[0] and not re.search(r"\b(hi|hello|hey|dear)\b", lines[0], flags=re.IGNORECASE):
                lines.pop(0)

            while lines and not lines[0].strip():
                lines.pop(0)
            continue

        break

    # Drop separator-only lines and forwarded markers anywhere (e.g., forwarded separators)
    lines = [
        line
        for line in lines
        if not re.fullmatch(r"[-_]{2,}\s*", line.strip())
        and "forwarded message" not in line.strip().lower()
    ]

    # Drop metadata header lines globally; preserve only message text if glued after a header label.
    header_cleaned: list[str] = []
    for line in lines:
        lower = line.strip().lower()
        if any(lower.startswith(marker) for marker in profile.reply_markers if marker.endswith(":")):
            maybe_message = _extract_message_from_header_line(line)
            if maybe_message:
                header_cleaned.append(maybe_message)
            continue
        header_cleaned.append(line)
    lines = header_cleaned

    # Drop leading blank lines
    while lines and not lines[0].strip():
        lines.pop(0)

    # Remove a simple greeting line at the top if followed by more content
    if lines:
        first_non_empty = next((i for i, line in enumerate(lines) if line.strip()), None)
        if first_non_empty is not None:
            line = lines[first_non_empty].strip()
            if profile.greeting_re.match(line):
                remaining = [l for l in lines[first_non_empty + 1 :] if l.strip()]
                if remaining:
                    lines.pop(first_non_empty)

    # Remove greeting prefix when it's on the same line as the message
    if lines:
        first_non_empty = next((i for i, line in enumerate(lines) if line.strip()), None)
        if first_non_empty is not None:
            line = lines[first_non_empty]
            trimmed = line.lstrip()
            cleaned = re.sub(r"^(hi|hello|hey|dear)\b[\s,!:;-]*", "", trimmed, flags=re.IGNORECASE)
            if cleaned != trimmed:
                if cleaned.strip() or any(l.strip() for l in lines[first_non_empty + 1 :]):
                    lines[first_non_empty] = cleaned.lstrip()

    # Remove quoted reply history
    reply_index = None
    for i, line in enumerate(lines):
        lower = line.strip().lower()
        if "forwarded message" in lower:
            reply_index = i
            break
        if any(lower.startswith(marker) for marker in profile.reply_markers):
            reply_index = i
            break
        if re.search(r"^on .+ wrote:$", lower):
            reply_index = i
            break

    if reply_index is None:
        quoted_start = None
        quoted_count = 0
        for i, line in enumerate(lines):
            if line.lstrip().startswith(">"):
                quoted_count += 1
                if quoted_start is None:
                    quoted_start = i
            elif quoted_start is not None:
                break
        if quoted_start is not None and quoted_count >= profile.max_quoted_block_lines:
            reply_index = quoted_start

    if reply_index is not None and reply_index > 0:
        lines = lines[:reply_index]

    # Remove signature block near the end
    signature_index = None
    for i in range(len(lines) - 1, -1, -1):
        lower = lines[i].strip().lower()
        if not lower:
            continue
        if lower in ("--", "__"):
            signature_index = i
            break
        if any(lower.startswith(marker) for marker in profile.signature_markers):
            signature_index = i
            break
        if i >= len(lines) - 3:
            for marker in profile.signature_markers:
                idx = lower.find(marker)
                if idx > 0:
                    lines[i] = lines[i][:idx].rstrip()
                    signature_index = i + 1
                    break
            if signature_index is not None:
                break
            # Handle inline closings without commas (e.g., "... .Best")
            match = re.search(
                r"[\s.!?](best\s*regards|kind\s*regards|regards|thanks|thank\s*you|best|sincerely|cheers)(?:\b|(?=[A-Z]))\s*[,:-]*\s*(.*)$",
                lines[i],
                flags=re.IGNORECASE,
            )
            if match:
                suffix = match.group(2)
                # Treat as signature if suffix is empty or looks like a name/title
                if not suffix.strip() or len(suffix.strip().split()) <= 4:
                    lines[i] = lines[i][: match.start()].rstrip()
                    signature_index = i + 1
                    break
        # Heuristic: short closing line near the end
        if i >= len(lines) - 3 and len(lower.split()) <= 3 and lower.endswith(","):
            signature_index = i
            break

    if signature_index is not None and signature_index > 0:
        lines = lines[:signature_index]

    # Collapse multiple blank lines
    cleaned = []
    blank_run = 0
    for line in lines:
        if not line.strip():
            blank_run += 1
            if blank_run <= 1:
                cleaned.append("")
            continue
        blank_run = 0
        cleaned.append(line)

    result = "\n".join(cleaned).strip()
    # If only dash separators remain, treat as empty.
    if result and re.fullmatch(r"[-_\s]+", result):
        return ""
    return result
