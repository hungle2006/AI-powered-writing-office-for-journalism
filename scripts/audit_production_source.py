"""Compare recovered branch to the Vercel source inventory; emit only paths and hashes."""
import pathlib,hashlib,json
root=pathlib.Path(__file__).resolve().parents[1]
baseline=json.loads((root/"docs/hybrid/production-baseline.json").read_text())
same=[];missing=[];different=[]
for item in baseline["source_tree"]:
    path=root/item["path"]
    if not path.is_file():missing.append(item["path"])
    elif hashlib.sha1(path.read_bytes()).hexdigest()==item["sha1"]:same.append(item["path"])
    else:different.append(item["path"])
print(json.dumps({"identical":same,"missing":missing,"different":different},indent=2))
print("Source parity remains a separate release gate; no production promotion.")
