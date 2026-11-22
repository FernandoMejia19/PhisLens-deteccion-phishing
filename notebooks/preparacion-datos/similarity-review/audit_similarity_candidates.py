"""Audita candidatos de similitud de SpaPhish V5 y prepara revisión humana.

El script trata como inmutables el CSV original, el corpus procesado, sus
grupos, etiquetas y particiones. Solo escribe en ``notebooks/data/review``.
No adjudica pares automáticamente.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[3]
PREPARATION_SCRIPT = ROOT / "notebooks/preparacion-datos/prepare_spaphish_v5.py"
SOURCE = ROOT / "notebooks/data/spanish-dataset/SpanishDataset.csv"
PROCESSED_DIR = ROOT / "notebooks/data/processed/spaphish_v5"
CORPUS_PATH = PROCESSED_DIR / "spaphish_v5_corpus.csv"
MANIFEST_PATH = PROCESSED_DIR / "manifest.json"
CANDIDATES_PATH = PROCESSED_DIR / "near_duplicate_candidates.csv"
GROUP_REVIEW_PATH = PROCESSED_DIR / "group_review.csv"

OUTPUT_DIR = ROOT / "notebooks/data/review/spaphish_v5_similarity"
CRITICAL_REVIEW_PATH = OUTPUT_DIR / "critical_cross_split_pairs.csv"
AUDIT_SUMMARY_PATH = OUTPUT_DIR / "audit_summary.json"

EXPECTED_CORPUS_ROWS = 1_395
EXPECTED_ALL_CANDIDATES = 486
EXPECTED_PENDING = 325
EXPECTED_CRITICAL = 142
EXPECTED_NONCRITICAL = 183
ALLOWED_DECISIONS = {"group", "separate", "pending"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_lf_normalized(path: Path) -> str:
    """Hash canónico para archivos de texto materializados con CRLF por Git."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_preparation_module():
    spec = importlib.util.spec_from_file_location("prepare_spaphish_v5", PREPARATION_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("No se pudo cargar el script de preparación.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pair_key(left: str, right: str) -> tuple[str, str]:
    return tuple(sorted((str(left), str(right))))


def stable_pair_id(left: str, right: str) -> str:
    payload = "\n".join(pair_key(left, right)).encode("utf-8")
    return "spaphish-pair-" + hashlib.sha256(payload).hexdigest()[:16]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def similarity_distribution(frame: pd.DataFrame) -> dict[str, int]:
    similarity = frame["cosine_similarity"]
    return {
        "0.90_to_below_0.92": int(((similarity >= 0.90) & (similarity < 0.92)).sum()),
        "0.92_to_below_0.95": int(((similarity >= 0.92) & (similarity < 0.95)).sum()),
        "0.95_to_1.00": int((similarity >= 0.95).sum()),
    }


def preserve_human_decisions(new_review: pd.DataFrame) -> pd.DataFrame:
    """Conserva adjudicaciones existentes al regenerar el archivo de revisión."""
    if not CRITICAL_REVIEW_PATH.exists():
        return new_review

    existing = pd.read_csv(CRITICAL_REVIEW_PATH, keep_default_na=False)
    required = {"pair_id", "review_decision", "review_reason"}
    require(required.issubset(existing.columns), "El CSV de revisión existente no tiene el esquema esperado.")
    require(existing["pair_id"].is_unique, "El CSV de revisión existente contiene pair_id duplicados.")

    existing_ids = set(existing["pair_id"])
    new_ids = set(new_review["pair_id"])
    require(existing_ids == new_ids, "Cambió el conjunto de pares críticos; se requiere revisión manual.")

    decisions = existing.set_index("pair_id")[["review_decision", "review_reason"]]
    normalized_decisions = decisions["review_decision"].replace("", "pending")
    invalid = sorted(set(normalized_decisions) - ALLOWED_DECISIONS)
    require(not invalid, f"Decisiones humanas no permitidas: {invalid}")

    new_review = new_review.set_index("pair_id")
    new_review.loc[:, "review_decision"] = normalized_decisions.reindex(new_review.index)
    new_review.loc[:, "review_reason"] = decisions["review_reason"].reindex(new_review.index)
    return new_review.reset_index()


def audit_and_prepare() -> dict:
    preparation = load_preparation_module()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    corpus = pd.read_csv(CORPUS_PATH)
    candidates = pd.read_csv(CANDIDATES_PATH)
    group_review = pd.read_csv(GROUP_REVIEW_PATH)
    source = pd.read_csv(SOURCE)

    discrepancies = []

    # Integridad de archivos y configuración documentada. Los resultados se
    # generaron con LF, pero core.autocrlf puede materializarlos con CRLF.
    require(sha256(SOURCE) == manifest["dataset"]["source_sha256"], "Cambió el CSV fuente.")
    text_hash_checks = [
        ("corpus", CORPUS_PATH, manifest["outputs"]["corpus_sha256"]),
        ("candidates", CANDIDATES_PATH, manifest["outputs"]["near_candidates_sha256"]),
        ("group_review", GROUP_REVIEW_PATH, manifest["outputs"]["group_review_sha256"]),
        ("preparation_script", PREPARATION_SCRIPT, manifest["reproducibility"]["script_sha256"]),
    ]
    for name, path, expected_hash in text_hash_checks:
        raw_hash = sha256(path)
        canonical_hash = sha256_lf_normalized(path)
        require(
            raw_hash == expected_hash or canonical_hash == expected_hash,
            f"Cambió el contenido lógico de {name}.",
        )
        if raw_hash != expected_hash and canonical_hash == expected_hash:
            discrepancies.append(
                {
                    "type": "line_ending_hash_mismatch",
                    "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "detail": "El hash byte a byte difiere por CRLF; al normalizar a LF coincide con el manifiesto.",
                    "raw_sha256": raw_hash,
                    "lf_normalized_sha256": canonical_hash,
                    "manifest_sha256": expected_hash,
                }
            )
    require(preparation.CANDIDATE_THRESHOLD == 0.90, "Umbral candidato distinto de 0.90.")
    require(preparation.APPROX_GROUP_THRESHOLD == 0.95, "Umbral de agrupación distinto de 0.95.")

    require(len(corpus) == EXPECTED_CORPUS_ROWS, "Cantidad inesperada de registros en el corpus.")
    require(corpus["record_id"].is_unique, "record_id no es único en el corpus.")
    require(len(candidates) == EXPECTED_ALL_CANDIDATES, "Cantidad inesperada de pares candidatos.")

    corpus_by_id = corpus.set_index("record_id", drop=False)
    corpus_ids = set(corpus_by_id.index)
    require(candidates["left_record_id"].isin(corpus_ids).all(), "Hay record_id izquierdo inexistente.")
    require(candidates["right_record_id"].isin(corpus_ids).all(), "Hay record_id derecho inexistente.")
    require((candidates["left_record_id"] != candidates["right_record_id"]).all(), "Hay autopares.")

    unordered_keys = candidates.apply(
        lambda row: pair_key(row["left_record_id"], row["right_record_id"]), axis=1
    )
    require(not unordered_keys.duplicated().any(), "Hay pares duplicados sin considerar el orden.")

    left = corpus_by_id.loc[candidates["left_record_id"]].reset_index(drop=True)
    right = corpus_by_id.loc[candidates["right_record_id"]].reset_index(drop=True)
    require(
        (candidates["same_target"].to_numpy() == (left["target"] == right["target"]).to_numpy()).all(),
        "same_target no coincide con el corpus.",
    )
    require(
        (candidates["same_group"].to_numpy() == (left["group_id"] == right["group_id"]).to_numpy()).all(),
        "same_group no coincide con el corpus.",
    )
    require(
        (candidates["cross_split"].to_numpy() == (left["split"] != right["split"]).to_numpy()).all(),
        "cross_split no coincide con el corpus.",
    )

    source_record_ids = "spaphish:" + source["hash"].astype("string")
    source_by_id = source.assign(record_id=source_record_ids).set_index("record_id", drop=False)
    require(corpus_ids == set(source_by_id.index), "Los identificadores fuente y procesados no coinciden.")

    normalized_subject = source_by_id["subject"].fillna("").map(preparation.normalize_comparison)
    normalized_text = corpus_by_id["text"].map(preparation.normalize_comparison)
    normalized_template = normalized_text.map(preparation.template_comparison)
    calculated_same_subject = candidates.apply(
        lambda row: normalized_subject.loc[row["left_record_id"]]
        == normalized_subject.loc[row["right_record_id"]],
        axis=1,
    )
    require(
        (candidates["same_normalized_subject"].to_numpy() == calculated_same_subject.to_numpy()).all(),
        "same_normalized_subject no coincide con la normalización documentada.",
    )

    # Recalcular los 486 vecinos con la misma configuración TF-IDF/coseno.
    recalculated = preparation.build_similarity(corpus["text"].map(preparation.normalize_comparison))
    recalculated_by_key = {
        pair_key(corpus.loc[i, "record_id"], corpus.loc[j, "record_id"]): round(score, 6)
        for i, j, score in recalculated
    }
    documented_by_key = {
        pair_key(row.left_record_id, row.right_record_id): round(float(row.cosine_similarity), 6)
        for row in candidates.itertuples(index=False)
    }
    require(recalculated_by_key.keys() == documented_by_key.keys(), "Cambió el conjunto recalculado de pares.")
    max_similarity_difference = max(
        abs(recalculated_by_key[key] - documented_by_key[key]) for key in documented_by_key
    )
    require(max_similarity_difference <= 0.000001, "Las similitudes recalculadas no coinciden a 6 decimales.")

    pending = candidates.loc[~candidates["same_group"]].copy()
    critical = pending.loc[pending["cross_split"]].copy()
    noncritical = pending.loc[~pending["cross_split"]].copy()
    require(len(pending) == EXPECTED_PENDING, "La cantidad de pares pendientes no es 325.")
    require(len(critical) == EXPECTED_CRITICAL, "La cantidad de pares críticos no es 142.")
    require(len(noncritical) == EXPECTED_NONCRITICAL, "La cantidad no crítica no es 183.")
    require(
        manifest["duplicates_and_groups"]["pending_candidate_pairs"] == len(pending),
        "El manifiesto no coincide con los pares pendientes.",
    )
    require(
        manifest["duplicates_and_groups"]["pending_candidate_pairs_cross_split"] == len(critical),
        "El manifiesto no coincide con los pares críticos.",
    )

    source_positions = pd.Series(source.index, index=source_record_ids)
    critical_rows = []
    for row in critical.itertuples(index=False):
        record_a = corpus_by_id.loc[row.left_record_id]
        record_b = corpus_by_id.loc[row.right_record_id]
        critical_rows.append(
            {
                "pair_id": stable_pair_id(row.left_record_id, row.right_record_id),
                "record_id_a": row.left_record_id,
                "record_id_b": row.right_record_id,
                "target_a": int(record_a.target),
                "target_b": int(record_b.target),
                "split_a": record_a.split,
                "split_b": record_b.split,
                "group_id_a": record_a.group_id,
                "group_id_b": record_b.group_id,
                "similarity": round(float(row.cosine_similarity), 6),
                "same_normalized_subject": bool(row.same_normalized_subject),
                "same_normalized_template": bool(
                    normalized_template.loc[row.left_record_id]
                    == normalized_template.loc[row.right_record_id]
                ),
                "source_path": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
                "source_row_index_a": int(source_positions.loc[row.left_record_id]),
                "source_row_index_b": int(source_positions.loc[row.right_record_id]),
                "source_hash_a": row.left_record_id.removeprefix("spaphish:"),
                "source_hash_b": row.right_record_id.removeprefix("spaphish:"),
                "review_decision": "pending",
                "review_reason": "",
            }
        )

    review = pd.DataFrame(critical_rows).sort_values(
        ["similarity", "pair_id"], ascending=[False, True]
    )
    review = preserve_human_decisions(review)

    noncritical_same_template = noncritical.apply(
        lambda row: normalized_template.loc[row["left_record_id"]]
        == normalized_template.loc[row["right_record_id"]],
        axis=1,
    )
    critical_same_template = critical.apply(
        lambda row: normalized_template.loc[row["left_record_id"]]
        == normalized_template.loc[row["right_record_id"]],
        axis=1,
    )

    summary = {
        "inputs": {
            "source_sha256": sha256(SOURCE),
            "corpus_sha256": sha256(CORPUS_PATH),
            "corpus_lf_normalized_sha256": sha256_lf_normalized(CORPUS_PATH),
            "candidates_sha256": sha256(CANDIDATES_PATH),
            "candidates_lf_normalized_sha256": sha256_lf_normalized(CANDIDATES_PATH),
            "preparation_script_sha256": sha256(PREPARATION_SCRIPT),
            "preparation_script_lf_normalized_sha256": sha256_lf_normalized(PREPARATION_SCRIPT),
        },
        "configuration": {
            "vectorizer": "TfidfVectorizer analyzer=char_wb, ngram_range=(3,5), min_df=2, max_features=60000, sublinear_tf=True, dtype=float32",
            "metric": "cosine",
            "candidate_threshold": 0.90,
            "automatic_group_threshold": 0.95,
            "similarity_rounding_decimals": 6,
        },
        "verified_counts": {
            "corpus_records": int(len(corpus)),
            "all_candidate_pairs": int(len(candidates)),
            "already_grouped_pairs": int(candidates["same_group"].sum()),
            "pending_pairs": int(len(pending)),
            "critical_cross_split_pairs": int(len(critical)),
            "noncritical_same_split_pairs": int(len(noncritical)),
            "duplicate_unordered_pairs": int(unordered_keys.duplicated().sum()),
            "missing_record_references": 0,
            "max_recalculated_similarity_difference": max_similarity_difference,
        },
        "critical": {
            "similarity_distribution": similarity_distribution(critical),
            "same_normalized_subject": int(critical["same_normalized_subject"].sum()),
            "same_normalized_template": int(critical_same_template.sum()),
            "different_target": int((~critical["same_target"]).sum()),
            "unique_groups_involved": int(
                pd.concat([left.loc[critical.index, "group_id"], right.loc[critical.index, "group_id"]]).nunique()
            ),
        },
        "noncritical": {
            "pairs": int(len(noncritical)),
            "similarity_distribution": similarity_distribution(noncritical),
            "similarity_min": round(float(noncritical["cosine_similarity"].min()), 6),
            "similarity_median": round(float(noncritical["cosine_similarity"].median()), 6),
            "similarity_max": round(float(noncritical["cosine_similarity"].max()), 6),
            "same_normalized_subject": int(noncritical["same_normalized_subject"].sum()),
            "same_normalized_template": int(noncritical_same_template.sum()),
            "different_target": int((~noncritical["same_target"]).sum()),
            "unique_groups_involved": int(
                pd.concat([left.loc[noncritical.index, "group_id"], right.loc[noncritical.index, "group_id"]]).nunique()
            ),
            "unique_group_pairs": int(
                noncritical.apply(
                    lambda row: pair_key(
                        corpus_by_id.loc[row["left_record_id"], "group_id"],
                        corpus_by_id.loc[row["right_record_id"], "group_id"],
                    ),
                    axis=1,
                ).nunique()
            ),
        },
        "review_file": {
            "path": str(CRITICAL_REVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
            "rows": int(len(review)),
            "allowed_decisions": sorted(ALLOWED_DECISIONS),
            "pending": int((review["review_decision"] == "pending").sum()),
        },
        "integrity_result": "passed",
        "discrepancies": discrepancies,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    review.to_csv(CRITICAL_REVIEW_PATH, index=False, encoding="utf-8", lineterminator="\n")
    summary["review_file"]["sha256"] = sha256(CRITICAL_REVIEW_PATH)
    AUDIT_SUMMARY_PATH.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> None:
    summary = audit_and_prepare()
    print(json.dumps({"verified_counts": summary["verified_counts"], "integrity_result": summary["integrity_result"]}, indent=2))


if __name__ == "__main__":
    main()
