"""Summarize local EMpath listener-study exports."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics
from typing import NamedTuple


MODES = ("captions", "text", "audio")
SCHEMA = "empath-listener-study"


class Trial(NamedTuple):
    mode: str
    answer: str
    expected: str
    confidence: int
    helpfulness: int | None
    response_ms: float


def identifier(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def rating(value):
    return type(value) is int and 1 <= value <= 5


def read_document(path, schema):
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(document, dict) or document.get("schema") != schema
            or type(document.get("schema_version")) is not int or document["schema_version"] != 1):
        raise ValueError(f"Expected {schema} schema version 1.")
    return document


def read_pack(path):
    pack = read_document(path, "empath-study-pack")
    pack_id, practice, trials = pack.get("pack_id"), pack.get("practice"), pack.get("trials")
    if not identifier(pack_id) or type(practice) is not bool or not isinstance(trials, list) or not trials:
        raise ValueError("Expected a pack ID, a practice flag, and a nonempty trials array.")
    answer_key = {}
    for index, trial in enumerate(trials, 1):
        if not isinstance(trial, dict):
            raise ValueError(f"Pack trial {index}: expected a trial object.")
        clip, expected, answers = trial.get("clip_id"), trial.get("expected_answer_id"), trial.get("answers")
        if not identifier(clip) or clip in answer_key or not identifier(expected):
            raise ValueError(f"Pack trial {index}: expected a unique clip ID and an expected answer ID.")
        if not isinstance(answers, list) or not all(
            isinstance(answer, dict) and identifier(answer.get("id")) for answer in answers
        ):
            raise ValueError(f"Pack trial {index}: expected an answers array with answer IDs.")
        answer_ids = {answer["id"] for answer in answers}
        if expected not in answer_ids or len(answer_ids) != len(answers):
            raise ValueError(f"Pack trial {index}: expected an answer key matching one of the unique answer IDs.")
        answer_key[clip] = (expected, answer_ids)
    return pack_id, practice, answer_key


def read_export(path):
    export = read_document(path, SCHEMA)
    participant, pack, rows = export.get("participant_id"), export.get("pack_id"), export.get("results")
    if not identifier(participant) or not identifier(pack) or not isinstance(rows, list):
        raise ValueError("Expected participant_id, pack_id, and a results array.")
    practice = export.get("practice")
    if "practice" in export and type(practice) is not bool:
        raise ValueError("The practice flag must be true or false when supplied.")
    results = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Result {index}: expected a trial object.")
        clip, answer, expected = (row.get(field) for field in ("clip_id", "answer_id", "expected_answer_id"))
        mode, confidence, response_ms = (row.get(field) for field in ("mode", "confidence", "response_ms"))
        helpfulness = row.get("clarification_helpfulness")
        if not all(identifier(value) for value in (clip, answer, expected)):
            raise ValueError(f"Result {index}: expected nonempty clip and answer identifiers.")
        if mode not in MODES or not rating(confidence):
            raise ValueError(f"Result {index}: expected mode captions, text, or audio and confidence 1–5.")
        if "clarification_helpfulness" not in row or (helpfulness is not None and not rating(helpfulness)):
            raise ValueError(f"Result {index}: clarification_helpfulness must be null or 1–5.")
        if type(response_ms) not in (int, float) or not math.isfinite(response_ms) or response_ms < 0:
            raise ValueError(f"Result {index}: response_ms must be a finite, nonnegative number.")
        results.append((clip, Trial(mode, answer, expected, confidence, helpfulness, response_ms)))
    return pack, participant, practice, results


def fraction(count, total):
    return round(count / total, 4) if total else None


def mode_summary(rows):
    trials = [trial for _, _, _, trial in rows]
    correct = sum(trial.answer == trial.expected for trial in trials)
    confident = [trial for trial in trials if trial.confidence >= 4]
    confident_errors = sum(trial.answer != trial.expected for trial in confident)
    response_times = [trial.response_ms for trial in trials]
    helpfulness = [trial.helpfulness for trial in trials if trial.helpfulness is not None]
    return {
        "trials": len(trials),
        "participants": len({participant for _, participant, _, _ in rows}),
        "clips": len({(pack, clip) for pack, _, clip, _ in rows}),
        "correct": correct,
        "accuracy": fraction(correct, len(trials)),
        "confident_responses": len(confident),
        "confident_errors": confident_errors,
        "confident_errors_per_trial": fraction(confident_errors, len(trials)),
        "error_rate_among_confident_responses": fraction(confident_errors, len(confident)),
        "median_response_ms": round(statistics.median(response_times), 1) if response_times else None,
        "helpfulness_ratings": len(helpfulness),
        "median_helpfulness": statistics.median(helpfulness) if helpfulness else None,
    }


def summarize(exports, pack_keys):
    exports_by_session = Counter()
    submissions = defaultdict(set)
    clips_by_pack = defaultdict(set)
    answer_keys = defaultdict(set)
    repeats = Counter()
    pack_mismatches = Counter()

    for pack, participant, rows in exports:
        exports_by_session[pack, participant] += 1
        for clip, trial in rows:
            clips_by_pack[pack].add(clip)
            if pack in pack_keys:
                expected, allowed = pack_keys[pack].get(clip, (None, ()))
                if trial.expected != expected or trial.answer not in allowed:
                    pack_mismatches[pack, participant, clip] += 1
                    continue
            key = pack, participant, clip
            if trial in submissions[key]:
                repeats[key] += 1
            submissions[key].add(trial)
            answer_keys[pack, clip].add(trial.expected)

    inconsistent_answer_keys = {key for key, labels in answer_keys.items() if len(labels) > 1}
    conflicting_trials = {key for key, versions in submissions.items() if len(versions) > 1}
    completed = defaultdict(set)
    rows_by_mode = defaultdict(list)
    for (pack, participant, clip), versions in submissions.items():
        if (pack, participant, clip) in conflicting_trials or (pack, clip) in inconsistent_answer_keys:
            continue
        trial = next(iter(versions))
        rows_by_mode[trial.mode].append((pack, participant, clip, trial))
        completed[pack, participant].add(clip)

    sessions = sorted(exports_by_session)
    covered_packs = sorted({pack for pack, _ in sessions})
    expected_clips = {pack: set(pack_keys[pack]) if pack in pack_keys else clips_by_pack[pack]
                      for pack in covered_packs}
    usable_clips = defaultdict(set)
    incomplete = []
    for pack, participant in sessions:
        observed = completed[pack, participant]
        usable_clips[pack].update(observed)
        missing = sorted(expected_clips[pack] - observed)
        if missing or not observed:
            incomplete.append({"pack_id": pack, "participant_id": participant, "usable_trials": len(observed),
                               "missing_or_excluded_clip_ids": missing})

    return {
        "input_exports": len(exports),
        "unique_participants": len({participant for _, participant in sessions}),
        "participant_pack_sessions": len(sessions),
        "unique_pack_clips_observed": sum(len(clips) for clips in clips_by_pack.values()),
        "trials_scored": sum(len(rows) for rows in rows_by_mode.values()),
        "modes": {mode: mode_summary(rows_by_mode[mode]) for mode in MODES},
        "coverage": {
            "note": "For packs without a manifest, coverage uses the union of observed clips."
                    " Clips absent from all their exports are unknown.",
            "packs": [
                {"pack_id": pack, "basis": "pack_manifest" if pack in pack_keys else "observed_union",
                 "expected_clips": len(expected_clips[pack]),
                 "clips_without_usable_results": sorted(expected_clips[pack] - usable_clips[pack])}
                for pack in covered_packs
            ],
            "incomplete_sessions": incomplete,
        },
        "duplicates": {
            "sessions_with_multiple_exports": [
                {"pack_id": pack, "participant_id": participant, "exports": exports_by_session[pack, participant]}
                for pack, participant in sessions if exports_by_session[pack, participant] > 1
            ],
            "repeated_identical_trials_ignored": sum(repeats.values()),
            "conflicting_trials_excluded": [
                {"pack_id": pack, "participant_id": participant, "clip_id": clip}
                for pack, participant, clip in sorted(conflicting_trials)
            ],
        },
        "clips_with_conflicting_answer_keys_excluded": [
            {"pack_id": pack, "clip_id": clip, "expected_answer_ids": sorted(answer_keys[pack, clip])}
            for pack, clip in sorted(inconsistent_answer_keys)
        ],
        "trials_mismatching_pack_excluded": [
            {"pack_id": pack, "participant_id": participant, "clip_id": clip,
             "excluded_trials": pack_mismatches[pack, participant, clip]}
            for pack, participant, clip in sorted(pack_mismatches)
        ],
        "interpretation": "Trial-weighted descriptive results. Differences may reflect the mix of clips and participants."
                          " Helpfulness uses the responses where a rating was supplied.",
    }


def read_input(reader, path):
    try:
        return reader(path)
    except (OSError, ValueError, OverflowError) as error:
        raise ValueError(f"{path}: {error}") from error


def study_report(export_paths, pack_paths, include_practice):
    pack_keys = {}
    practice_by_pack = {}
    for path in pack_paths:
        pack, practice, answer_key = read_input(read_pack, path)
        if pack in pack_keys:
            raise ValueError(f"Multiple manifests supplied for pack {pack}.")
        pack_keys[pack] = answer_key
        practice_by_pack[pack] = practice

    exports = []
    for path in export_paths:
        pack, participant, practice, rows = read_input(read_export, path)
        if practice is not None:
            if practice_by_pack.setdefault(pack, practice) != practice:
                raise ValueError(f"{path}: conflicting practice flag for pack {pack}.")
        exports.append((pack, participant, rows))

    grouped = defaultdict(list)
    for export in exports:
        grouped[practice_by_pack.get(export[0])].append(export)
    names = {False: "study", True: "practice", None: "unclassified"}
    return {
        "practice_exports_excluded": 0 if include_practice else len(grouped[True]),
        "manifests_without_exports": sorted(set(pack_keys) - {export[0] for export in exports}),
        "reports": {names[practice]: summarize(group, pack_keys) for practice, group in grouped.items()
                    if group and (include_practice or practice is not True)},
    }


def main():
    parser = argparse.ArgumentParser(
        description="Report accuracy, confident errors, response time, and helpfulness by listener-study mode.",
        epilog="Rates in JSON range from 0 to 1. Null indicates that no estimate is available."
               " Exports without a known practice flag are reported as unclassified.",
    )
    parser.add_argument("exports", type=Path, nargs="+", metavar="EXPORT.json")
    parser.add_argument("--pack", type=Path, action="append", default=[], metavar="PACK.json",
                        help="validate the answer key and check coverage against this pack (repeatable)")
    parser.add_argument("--include-practice", action="store_true", help="report practice exports separately")
    args = parser.parse_args()
    try:
        report = study_report(args.exports, args.pack, args.include_practice)
    except ValueError as error:
        parser.exit(1, f"Could not read listener-study exports: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
