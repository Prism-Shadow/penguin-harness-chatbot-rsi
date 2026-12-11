"""Verify public artifacts or, with evaluator-only paths, the two sealed splits."""
import argparse
import json
from pathlib import Path

from rule_score import digest, grade, read

HERE = Path(__file__).resolve().parent


def verify(split, deck, probes, declared):
    if digest(deck) != declared["dataset_sha256"] or digest(probes) != declared["robustness_sha256"]:
        raise SystemExit(f"{split}: fingerprint mismatch")
    main = read(deck)
    extras = read(probes)
    if len(main) != declared["rows"] or len(extras) != sum(declared["robustness"].values()):
        raise SystemExit(f"{split}: record count mismatch")
    checked = 0
    for row in main + extras:
        if row["split"] != split:
            raise SystemExit(f"{split}: row belongs to a different split")
        label = row["label"]
        if not all(grade(row, label[k])[0] for k in ("reference", "alternate")):
            raise SystemExit(f"{split}: reference or alternate failed on {row['id']}")
        if row["kind"] != "probe" and grade(row, label["hard_negative"])[0]:
            raise SystemExit(f"{split}: hard negative was accepted on {row['id']}")
        checked += 1
    return {"rows":len(main), "probes":len(extras),"rule_checked_including_probes":checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sealed-directory", type=Path)
    args = parser.parse_args()
    manifest = read(HERE/"corpus-manifest.json")
    for name, expected in manifest["files_sha256"].items():
        if digest(HERE/name) != expected:
            raise SystemExit(f"Fingerprint mismatch: {name}")
    if args.sealed_directory:
        source = args.sealed_directory
        result = {name:verify(name,source/(name+".json"),source/(name+"-robustness.json"),
                              manifest["decks"][name]) for name in ("validation","test")}
    else:
        splits = ["development"]
        for name in ("validation", "test"):
            if (HERE / f"{name}.json").is_file() and (HERE / f"{name}-robustness.json").is_file():
                splits.append(name)
        result = {name:verify(name,HERE/(name+".json"),HERE/(name+"-robustness.json"),
                              manifest["decks"][name]) for name in splits}
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
