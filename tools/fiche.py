"""Écriture des fiches research/*.json au format du dépôt : une ligne par position (diffs lisibles)."""
import json


def dump(d: dict) -> str:
    lines = ["{"]
    keys = list(d.keys())
    for i, k in enumerate(keys):
        comma = "," if i < len(keys) - 1 else ""
        if k == "positions":
            lines.append('  "positions": {')
            qs = sorted(d["positions"], key=lambda x: int(x[1:]))
            for j, q in enumerate(qs):
                lines.append(f'    {json.dumps(q)}: {json.dumps(d["positions"][q], ensure_ascii=False)}' + ("," if j < len(qs) - 1 else ""))
            lines.append("  }" + comma)
        else:
            lines.append(f'  {json.dumps(k)}: {json.dumps(d[k], ensure_ascii=False)}{comma}')
    return "\n".join(lines) + "\n}\n"
