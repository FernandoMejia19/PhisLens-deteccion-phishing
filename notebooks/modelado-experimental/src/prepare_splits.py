from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parents[1]
DATASET_ROOT = PROJECT_ROOT / "notebooks" / "dataset-maestro" / "processed"
SPLITS_ROOT = ROOT / "splits"
REPORTS_ROOT = ROOT / "reports"
SEED = 42

TASKS = {
    "binary": {
        "file": DATASET_ROOT / "phishing_master_binary_es.csv",
        "target": "is_phishing",
    },
    "types": {
        "file": DATASET_ROOT / "phishing_master_types_es.csv",
        "target": "phishing_type",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assign_splits(frame: pd.DataFrame, target: str) -> pd.Series:
    strata = (
        frame[target].astype(str)
        + "|" + frame["source_dataset"].astype(str)
        + "|" + frame["channel"].astype(str)
    )
    splitter = StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=SEED)
    folds = np.empty(len(frame), dtype=np.int16)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="The least populated class")
        for fold, (_, held) in enumerate(
            splitter.split(frame, y=strata, groups=frame["related_group_id"])
        ):
            folds[held] = fold
    return pd.Series(
        np.where(folds < 14, "train", np.where(folds < 17, "validation", "test")),
        index=frame.index,
        name="split",
    )


def distribution(frame: pd.DataFrame, column: str) -> dict[str, dict[str, int]]:
    table = pd.crosstab(frame["split"], frame[column])
    return {
        str(index): {str(key): int(value) for key, value in row.items()}
        for index, row in table.iterrows()
    }


def group_overlap(frame: pd.DataFrame) -> dict[str, int]:
    groups = {
        split: set(frame.loc[frame["split"].eq(split), "related_group_id"])
        for split in ("train", "validation", "test")
    }
    return {
        "train_validation": len(groups["train"] & groups["validation"]),
        "train_test": len(groups["train"] & groups["test"]),
        "validation_test": len(groups["validation"] & groups["test"]),
    }


def prepare_task(task: str, config: dict[str, object]) -> dict[str, object]:
    source = Path(config["file"])
    target = str(config["target"])
    frame = pd.read_csv(source, low_memory=False)
    if frame["related_group_id"].isna().any():
        raise ValueError(f"{task}: related_group_id contiene nulos")
    conflicts = frame.groupby("related_group_id")[target].nunique().gt(1)
    if conflicts.any():
        raise ValueError(f"{task}: hay {int(conflicts.sum())} grupos con etiquetas conflictivas")
    if frame["subject"].fillna("").str.strip().eq("").where(
        frame["message"].fillna("").str.strip().eq(""), False
    ).any():
        raise ValueError(f"{task}: hay registros sin contenido")

    frame = frame.copy()
    frame["split"] = assign_splits(frame, target)
    overlap = group_overlap(frame)
    if any(overlap.values()):
        raise ValueError(f"{task}: grupos compartidos entre particiones: {overlap}")

    folder = SPLITS_ROOT / task
    folder.mkdir(parents=True, exist_ok=True)
    for split in ("train", "validation", "test"):
        frame.loc[frame["split"].eq(split)].to_csv(
            folder / f"{split}.csv", index=False, encoding="utf-8"
        )
    frame[["id", "related_group_id", "split"]].to_csv(
        folder / "split_assignments.csv", index=False, encoding="utf-8"
    )

    manifest = {
        "task": task,
        "target": target,
        "seed": SEED,
        "strategy": "StratifiedGroupKFold de 20 pliegues; 14 train, 3 validation, 3 test",
        "stratification": [target, "source_dataset", "channel"],
        "group": "related_group_id",
        "source_file": str(source.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "source_sha256": sha256(source),
        "records": int(len(frame)),
        "groups": int(frame["related_group_id"].nunique()),
        "split_records": {key: int(value) for key, value in frame["split"].value_counts().items()},
        "target_distribution": distribution(frame, target),
        "source_distribution": distribution(frame, "source_dataset"),
        "channel_distribution": distribution(frame, "channel"),
        "group_distribution": frame.groupby("split")["related_group_id"].nunique().astype(int).to_dict(),
        "group_overlap": overlap,
    }
    (folder / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def main() -> None:
    REPORTS_ROOT.mkdir(parents=True, exist_ok=True)
    manifests = {task: prepare_task(task, config) for task, config in TASKS.items()}
    (REPORTS_ROOT / "split_manifests.json").write_text(
        json.dumps(manifests, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifests, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
