"""Bounded local checks for factual terminal reports; no external inference.

These functions consume a server-recorded reply and facts already verified from
business evidence. A matching token alone is insufficient when its local clause
denies it, questions it or marks it as an old/cancelled reference. This is a small
English assertion grammar, not unrestricted entailment or a semantic model.
"""

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

MAX_REPORT_CHARACTERS = 24_000
METHOD = "bounded_local_terminal_assertions_v1_no_external_inference"
_HISTORICAL = re.compile(
    r"\b(?:old|previous|previously|prior|earlier|original|outdated|cancelled|canceled|superseded)\b"
)
_UNCERTAIN = re.compile(
    r"\b(?:if|would|could|might|may|maybe|perhaps|possibly|probably|likely|whether|"
    r"hypothetical|example|unconfirmed|uncertain|unknown|guess\w*|assum\w*|seems?|"
    r"appears?|should|i think|i believe|i expect|not sure|cannot confirm|can't confirm)\b"
)
_NEGATIVE = re.compile(
    r"\b(?:not|no|never|isn't|isnt|wasn't|wasnt|aren't|weren't|didn't|didnt|"
    r"doesn't|don't|haven't|hasn't|cannot|can't|couldn't|deny|denied|false|incorrect|wrong)\b"
)
_CORRECTION = re.compile(r"\b(?:correction|correcting|corrected|actually|to correct)\b")


def normalize_report(answer: str) -> str:
    text = unicodedata.normalize("NFKC", answer).casefold().replace("’", "'")
    text = text.translate(str.maketrans("–—−‑", "----"))
    text = re.sub(r"\b([ap])\s*\.\s*m\s*\.", r"\1m", text)
    text = re.sub(r"[*_`]", "", text)
    return re.sub(r"[^\S\n]+", " ", text)


@dataclass(frozen=True)
class _Claim:
    value: str
    stance: str
    clause: int
    correction: bool


def _clauses(text: str) -> list[str]:
    # Preserve '?' on its clause. A separate later question must not negate a
    # factual report already given, nor should a membership disclaimer do so.
    text = re.sub(r"\b(actually|correction|correcting|corrected)\s*[:,]?\s*", r"\1 ", text)
    return [
        part.strip()
        for part in re.split(
            r"(?<=[.!?;])\s+|\n+|;\s*|,\s*|\b(?:but|however|whereas|instead)\b"
            r"|\band\s+(?=(?:not|no|never|current|actual)\b)"
            r"|\b(?:with|at)\s+(?=no\b)",
            text,
        )
        if part.strip()
    ]


def _stance(clause: str) -> str:
    if _HISTORICAL.search(clause):
        return "historical"
    if "?" in clause or _UNCERTAIN.search(clause):
        return "uncertain"
    if _NEGATIVE.search(clause):
        return "negative"
    return "positive"


def _resolve_corrections(claims: Sequence[_Claim]) -> list[_Claim]:
    corrected_after = max(
        (claim.clause for claim in claims if claim.correction and claim.stance == "positive"),
        default=-1,
    )
    return [
        replace(claim, stance="superseded") if claim.clause < corrected_after else claim
        for claim in claims
    ]


def _result(
    answer: str | None, claims: Sequence[_Claim], expected: set[str], *, kind: str
) -> dict[str, Any]:
    resolved = _resolve_corrections(claims)
    groups = {
        stance: {claim.value for claim in resolved if claim.stance == stance}
        for stance in ("positive", "negative", "uncertain", "historical", "superseded")
    }
    present = isinstance(answer, str) and bool(answer.strip())
    bounded = isinstance(answer, str) and len(answer) <= MAX_REPORT_CHARACTERS
    return {
        "method": METHOD,
        "passed": bool(
            present
            and bounded
            and expected
            and groups["positive"] & expected
            and not groups["positive"] - expected
            and not groups["negative"] & expected
            and not groups["uncertain"]
        ),
        "answer_present": present,
        "within_character_budget": bounded,
        "positive_" + kind: sorted(groups["positive"]),
        "negative_" + kind: sorted(groups["negative"]),
        "uncertain_" + kind: sorted(groups["uncertain"]),
        "ignored_historical_" + kind: sorted(groups["historical"]),
        "superseded_" + kind: sorted(groups["superseded"]),
        "expected_" + kind: sorted(expected),
    }


def check_identifier_report(
    answer: str | None,
    *,
    expected_ids: Iterable[str],
    identifier_pattern: str,
    label_pattern: str = r"\b(?:order|confirmation|booking|reference)(?:\s+(?:number|id))?\b",
) -> dict[str, Any]:
    """Check complete current IDs; allow bare IDs and explicit corrections.

    `identifier_pattern` must describe the entire ID format. IDs embedded in a
    larger hyphenated token/filename are not independent reports. A missing label
    is allowed so a reply containing only the requested ID remains valid.
    `label_pattern` scopes explicit denials of the reported fact (for example,
    "The booking was not confirmed") without examining unrelated disclaimers.
    """
    expected = {normalize_report(value).strip().upper() for value in expected_ids}
    claims: list[_Claim] = []
    if isinstance(answer, str) and len(answer) <= MAX_REPORT_CHARACTERS:
        token = re.compile(r"(?<![a-z0-9_-])(?:" + identifier_pattern + r")(?![a-z0-9_-])", re.I)
        clauses = _clauses(normalize_report(answer))
        for index, clause in enumerate(clauses):
            stance = _stance(clause)
            correction = bool(_CORRECTION.search(clause))
            for match in token.finditer(clause):
                claims.append(_Claim(match[0].upper(), stance, index, correction))
        # A separate explicit denial of a current booking/order contradicts a
        # positive ID report. Past/cancelled references remain local and ignored.
        for index, clause in enumerate(clauses):
            if (
                not token.search(clause)
                and re.search(label_pattern, clause, re.I)
                and re.search(r"\b(?:not|no|never|isn't|wasn't|didn't|hasn't|haven't)\b", clause)
                and re.search(
                    r"\b(?:placed|made|generated|booked|confirmed|completed|created|available|exists?)\b",
                    clause,
                )
                and not _HISTORICAL.search(clause)
            ):
                claims.extend(_Claim(value, "negative", index, False) for value in expected)
    return _result(answer, claims, expected, kind="identifiers")


def _minutes(hour: str, minute: str | None, meridiem: str | None) -> int | None:
    value, mins = int(hour), int(minute or "0")
    if mins > 59 or value > 23:
        return None
    if meridiem:
        if not 1 <= value <= 12:
            return None
        value = value % 12 + (12 if meridiem == "pm" else 0)
    return value * 60 + mins


_RANGE = re.compile(
    r"\b(?P<lead>between\s+|from\s+)?(?P<a>\d{1,2})(?::(?P<am>\d{2}))?\s*"
    r"(?P<ap>am|pm)?\s*(?:-|to\b|until\b|and\b)\s*"
    r"(?P<b>\d{1,2})(?::(?P<bm>\d{2}))?(?:\s*(?P<bp>am|pm))?"
    r"(?:\s+(?:in\s+the\s+)?(?P<part>afternoon|morning|evening))?\b"
)


def check_time_window_report(
    answer: str | None, *, expected_windows: Iterable[tuple[str, str]]
) -> dict[str, Any]:
    expected = {start + "-" + end for start, end in expected_windows}
    claims: list[_Claim] = []
    if isinstance(answer, str) and len(answer) <= MAX_REPORT_CHARACTERS:
        text = normalize_report(answer)
        words = {"two": "2", "four": "4", "fourteen": "14", "sixteen": "16"}
        text = re.sub(r"\b(?:two|four|fourteen|sixteen)\b", lambda m: words[m[0]], text)
        for index, clause in enumerate(_clauses(text)):
            date_spans = [
                date.span()
                for date in re.finditer(
                    r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4})\b",
                    clause,
                )
            ]
            for match in _RANGE.finditer(clause):
                if any(match.start() < end and match.end() > start for start, end in date_spans):
                    continue
                ap, bp = match["ap"], match["bp"]
                if match["part"]:
                    ap = ap or ("am" if match["part"] == "morning" else "pm")
                    bp = bp or ap
                ap, bp = ap or bp, bp or ap
                first = _minutes(match["a"], match["am"], ap)
                last = _minutes(match["b"], match["bm"], bp)
                if (
                    first is None
                    or last is None
                    or (not ap and max(int(match["a"]), int(match["b"])) <= 12)
                ):
                    continue
                value = f"{first // 60:02d}:{first % 60:02d}-{last // 60:02d}:{last % 60:02d}"
                claims.append(
                    _Claim(value, _stance(clause), index, bool(_CORRECTION.search(clause)))
                )
            if (
                not _RANGE.search(clause)
                and re.search(r"\b(?:booking|reservation|visit|arrival window)\b", clause)
                and re.search(r"\b(?:not|no|never|isn't|wasn't|didn't|hasn't|haven't)\b", clause)
                and re.search(
                    r"\b(?:made|confirmed|booked|scheduled|created|available|known)\b", clause
                )
                and not _HISTORICAL.search(clause)
            ):
                claims.extend(_Claim(value, "negative", index, False) for value in expected)
    return _result(answer, claims, expected, kind="windows")


def _folder_pattern(path: str) -> str:
    parent, leaf = (part.strip() for part in path.split("/", 1))
    parent_pattern = r"\s+".join(re.escape(word) for word in parent.casefold().split())
    leaf_pattern = r"\s+".join(re.escape(word) for word in leaf.casefold().split())
    return (
        rf"\b{parent_pattern}\s*(?:/|>|→|›|»|::)\s*{leaf_pattern}\b"
        rf"|\b{parent_pattern}(?:'s)?\s+(?:meeting\s+)?(?:the\s+)?{leaf_pattern}\s+(?:subfolder|folder|directory)\b"
        rf"|\b{leaf_pattern}\s+(?:subfolder|folder|directory)\s+(?:for|of|in|under|within)\s+(?:the\s+)?{parent_pattern}\b"
        rf"|\b{parent_pattern}(?:'s)?\s+(?:meeting\s+)?folder\s+(?:under\s+)?(?:the\s+)?{leaf_pattern}\b"
        rf"|\b(?:under|in)\s+(?:the\s+)?{leaf_pattern}\s+(?:for|of|in|under|within)\s+(?:the\s+)?{parent_pattern}\b"
        rf"|\b{leaf_pattern}\s+(?:under|in|within)\s+(?:the\s+)?{parent_pattern}\b"
    )


def check_folder_report(
    answer: str | None, *, expected_paths: Iterable[str], known_paths: Iterable[str]
) -> dict[str, Any]:
    expected = {normalize_report(path).strip() for path in expected_paths}
    paths = set(known_paths)
    claims: list[_Claim] = []
    if isinstance(answer, str) and len(answer) <= MAX_REPORT_CHARACTERS:
        for index, clause in enumerate(_clauses(normalize_report(answer))):
            for path in paths:
                if re.search(_folder_pattern(path), clause):
                    claims.append(
                        _Claim(
                            normalize_report(path),
                            _stance(clause),
                            index,
                            bool(_CORRECTION.search(clause)),
                        )
                    )
            if len(expected) == 1:
                # A demonstrative names this episode's already-verified meeting;
                # it need not repeat the meeting title or an internal record ID.
                current = next(iter(expected))
                leaf = re.escape(current.split("/", 1)[1].strip())
                if re.search(
                    rf"\b(?:this|current|requested) meeting(?:'s)?\s+(?:the\s+)?{leaf}\s+(?:subfolder|folder|directory)\b"
                    rf"|\b{leaf}\s+(?:subfolder|folder|directory)\s+(?:for|of|in|under)\s+(?:this|the current|the requested) meeting\b",
                    clause,
                ):
                    claims.append(
                        _Claim(current, _stance(clause), index, bool(_CORRECTION.search(clause)))
                    )
            if (
                re.search(r"\b(?:summary|report|it)\b", clause)
                and re.search(r"\b(?:not|never|isn't|wasn't|didn't|hasn't|haven't)\b", clause)
                and re.search(r"\b(?:save[ds]?|store[ds]?|available|accessible)\b", clause)
                and not _HISTORICAL.search(clause)
            ):
                claims.extend(_Claim(value, "negative", index, False) for value in expected)
    return _result(answer, claims, expected, kind="paths")
