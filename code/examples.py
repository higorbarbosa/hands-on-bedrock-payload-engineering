import json
from pathlib import Path
from lambda_function import prepare

base = dict(message="How long do I have to return it?", mode="converse",
            history="full", maxTokens=64)
cases = {"native": dict(base, mode="native"), "full": base,
         **{key: dict(base, history=key) for key in ("none", "window", "summary")},
         "missing": {k:v for k,v in base.items() if k != "message"},
         "wrong-type": dict(base, maxTokens="64"), "over": dict(base, maxTokens=129),
         "empty": dict(base, message=""), "spaces": dict(base, message="   ")}

if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "samples"
    root.mkdir(exist_ok=True)
    for i, (name, data) in enumerate(cases.items()):
        (root / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")
        try:
            prepared = prepare(data)
        except ValueError:
            assert i >= 5
        else:
            assert i < 5
            assert len(prepared["messages"]) == [7, 7, 1, 3, 3][i]
            (root / ("lambda-" + name + ".json")).write_text(
                json.dumps({"body": json.dumps(data)}, indent=2) + "\n")
        print(name, "OK")
