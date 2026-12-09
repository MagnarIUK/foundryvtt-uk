#!/usr/bin/env python3
import argparse
import json
import re

CYRILLIC = re.compile(r"[\u0400-\u04FF]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        else:
            out[key] = v
    return out


def rebuild(en_node, flat_map, prefix=""):
    out = {}
    for k, v in en_node.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out[k] = rebuild(v, flat_map, key)
        else:
            out[k] = flat_map.get(key, v)
    return out


def placeholders(text):
    return set(re.findall(r"\{[^}]+\}", text or ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old-en", required=True)
    ap.add_argument("--build", default="")
    args = ap.parse_args()

    with open(args.old_en, encoding="utf-8") as f:
        old_en = flatten(json.load(f))
    with open("lang/en.json", encoding="utf-8") as f:
        new_en_doc = json.load(f)
    with open("lang/uk.json", encoding="utf-8") as f:
        uk_doc = json.load(f)

    new_en = flatten(new_en_doc)
    uk_flat = flatten(uk_doc)

    removed = sorted(set(old_en) - set(new_en))
    added = sorted(set(new_en) - set(old_en))
    changed = sorted(
        k for k in set(old_en) & set(new_en)
        if isinstance(old_en[k], str) and isinstance(new_en[k], str) and old_en[k] != new_en[k]
    )

    for k in removed:
        uk_flat.pop(k, None)

    bad_ph = [
        k for k in new_en
        if isinstance(new_en[k], str) and isinstance(uk_flat.get(k), str)
        and placeholders(new_en[k]) != placeholders(uk_flat[k])
    ]
    if bad_ph:
        print(f"PLACEHOLDER MISMATCHES ({len(bad_ph)}): {bad_ph[:10]}")
        raise SystemExit(1)

    uk_out = rebuild(new_en_doc, uk_flat)
    with open("lang/uk.json", "w", encoding="utf-8") as f:
        json.dump(uk_out, f, ensure_ascii=False, indent=2)
        f.write("\n")

    missing = sorted(set(new_en) - set(uk_flat))
    english_only = sorted(
        k for k in set(new_en) & set(uk_flat)
        if isinstance(uk_flat[k], str)
        and not CYRILLIC.search(uk_flat[k]) and LATIN_WORD.search(uk_flat[k])
    )
    extra = sorted(set(uk_flat) - set(new_en))
    worklist = {"missing_keys": missing, "english_only_keys": english_only, "extra_keys_in_uk": extra}
    with open("helpers/worklist.json", "w", encoding="utf-8") as f:
        json.dump(worklist, f, ensure_ascii=False, indent=2)
        f.write("\n")

    if args.build:
        with open("module.json", encoding="utf-8") as f:
            module = json.load(f)
        module["version"] = args.build
        module["compatibility"]["verified"] = args.build
        module["compatibility"]["maximum"] = args.build.split(".")[0]
        with open("module.json", "w", encoding="utf-8") as f:
            json.dump(module, f, ensure_ascii=False, indent=2)
            f.write("\n")

    print(f"baseline updated" + (f" to {args.build}" if args.build else ""))
    print(f"en keys: old {len(old_en)} -> new {len(new_en)}")
    print(f"removed keys pruned from uk.json: {len(removed)}")
    print(f"added keys (new worklist): {len(added)}")
    print(f"changed english texts: {len(changed)}")
    print(f"missing_keys: {len(missing)}  english_only_keys: {len(english_only)}  extra_keys_in_uk: {len(extra)}")


if __name__ == "__main__":
    main()
