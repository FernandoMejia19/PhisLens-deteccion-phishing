"""Screen corpus variants and historical partitions without running either model."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path

import pandas as pd

from validation_lib.audit import MASTER_PATH, PROJECT_ROOT, sha256
from validation_lib.preprocessing import related_text
from validation_lib.schema import IMAGE_CAPTURE_TYPES, validate_external_corpus


SPLITS = PROJECT_ROOT / "notebooks/modelado-experimental/splits/binary"
GROUPS = ["exact_group_id", "related_group_id"]
THRESHOLD = 0.85
MIN_CHARACTERS = 32
SHINGLE_SIZE = 5
HIT_COLUMNS = ["record_id", "variant", "match_id", "match_variant", "scope", "jaccard"]
PARTITIONS = ("train", "validation", "test")


def audit_partitions(master: pd.DataFrame, partitions: dict[str, pd.DataFrame]) -> dict:
    split_ids = {name: set(frame["id"]) for name, frame in partitions.items()}
    master_ids = set(master["id"])
    all_ids = set().union(*split_ids.values())
    master_groups = master.set_index("id")[GROUPS]
    overlaps = []
    for left, right in combinations(partitions, 2):
        overlap = {
            column: len(set(partitions[left][column]) & set(partitions[right][column]))
            for column in ["id", *GROUPS]
        }
        overlaps.append({"left": left, "right": right, **overlap})
    mismatches = {}
    for name, frame in partitions.items():
        shared = frame.loc[frame["id"].isin(master_ids)]
        expected = master_groups.loc[shared["id"]].to_numpy()
        mismatches[name] = int((shared[GROUPS].to_numpy() != expected).any(axis=1).sum())
    return {
        "records": {name: len(frame) for name, frame in partitions.items()},
        "missing_from_partitions": len(master_ids - all_ids),
        "not_in_master": len(all_ids - master_ids),
        "duplicates_within_partition": {name: len(frame) - len(split_ids[name]) for name, frame in partitions.items()},
        "group_mismatches_with_master": mismatches,
        "overlaps": overlaps,
    }


def shingles(subject: str, message: str) -> set[str]:
    text = related_text(subject, message)
    if len(text) < MIN_CHARACTERS:
        return set()
    return {text[index:index + SHINGLE_SIZE] for index in range(len(text) - SHINGLE_SIZE + 1)}


def approx_matches(frame: pd.DataFrame, master: pd.DataFrame, membership: dict[str, str]) -> tuple[pd.DataFrame, int]:
    postings: dict[str, list[int]] = defaultdict(list)
    references: list[tuple[str, str, str, int]] = []
    hits: list[dict] = []
    short_variants = 0

    def index(record_id: str, variant: str, scope: str, grams: set[str]) -> None:
        if grams:
            position = len(references)
            references.append((record_id, variant, scope, len(grams)))
            for gram in grams:
                postings[gram].append(position)

    for row in master.itertuples(index=False):
        index(row.id, "original", membership.get(row.id, "master_only"), shingles(row.subject, row.message))

    for row in frame.itertuples(index=False):
        image = row.capture_type.strip().casefold() in IMAGE_CAPTURE_TYPES
        variants = [
            ("reference_transcription", row.subject_original, row.reference_transcription)
            if image else ("original", row.subject_original, row.text_original)
        ]
        if row.passed_ocr:
            variants.append(("ocr", row.subject_ocr, row.text_ocr))
        for variant, subject, message in variants:
            grams = shingles(subject, message)
            if not grams:
                short_variants += 1
                continue
            shared = Counter(position for gram in grams for position in postings.get(gram, ()))
            for position, intersection in sorted(shared.items()):
                match_id, match_variant, scope, size = references[position]
                if scope == "external" and match_id == row.record_id:
                    continue
                score = intersection / (len(grams) + size - intersection)
                if score >= THRESHOLD:
                    hits.append(dict(zip(HIT_COLUMNS, (row.record_id, variant, match_id, match_variant, scope, score))))
            index(row.record_id, variant, "external", grams)
    return pd.DataFrame(hits, columns=HIT_COLUMNS), short_variants


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="CSV externo conforme al esquema")
    parser.add_argument("--output", type=Path, required=True, help="Directorio privado fuera del repositorio")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(PROJECT_ROOT):
        parser.error("--output debe estar fuera del repositorio")

    external = pd.read_csv(args.input, dtype=str, keep_default_na=False)
    validated = validate_external_corpus(external)
    if validated.status == "invalid":
        parser.error("El CSV no supera el esquema. Revise primero audit_external.py")

    output.mkdir(parents=True, exist_ok=True)
    master_columns = ["id", *GROUPS]
    if not external.empty:
        master_columns.extend(["subject", "message"])
    master = pd.read_csv(MASTER_PATH, usecols=master_columns, dtype=str, keep_default_na=False)
    paths = {name: SPLITS / f"{name}.csv" for name in PARTITIONS}
    partitions = {
        name: pd.read_csv(path, usecols=["id", *GROUPS], dtype=str, keep_default_na=False)
        for name, path in paths.items()
    }
    development = audit_partitions(master, partitions)
    if validated.status == "pending":
        matches, short_variants = pd.DataFrame(columns=HIT_COLUMNS), 0
    else:
        memberships: dict[str, list[str]] = defaultdict(list)
        for name, frame in partitions.items():
            for record_id in frame["id"].unique():
                memberships[record_id].append(name)
        scopes = {record_id: "|".join(names) for record_id, names in memberships.items()}
        matches, short_variants = approx_matches(validated.normalized, master, scopes)
    matches.to_csv(output / "similitud_candidatos.csv", index=False, encoding="utf-8")
    report = {
        "status": "pending" if validated.status == "pending" else "review_required",
        "external_records": len(external),
        "candidate_pairs": None if validated.status == "pending" else len(matches),
        "short_external_variants": short_variants,
        "minimum_characters": MIN_CHARACTERS,
        "shingle_size": SHINGLE_SIZE,
        "jaccard_threshold": THRESHOLD,
        "development": development,
        "development_sha256": {"master": sha256(MASTER_PATH), **{name: sha256(path) for name, path in paths.items()}},
    }
    summary = json.dumps(report, ensure_ascii=False, indent=2)
    (output / "STATUS_INDEPENDENCIA.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
