"""Resolve stable release without turning API failures into a clean scan."""
import json
import re
import subprocess
import sys

def resolve(repo, run=subprocess.run):
    result=run(["gh","api",f"repos/ferrynl/{repo}/releases/latest","--include"],capture_output=True,text=True)
    if result.returncode==0:
        body=result.stdout.replace("\r\n","\n").split("\n\n",1)[1]
        tag=json.loads(body)["tag_name"]
        if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",tag):
            raise ValueError("Unexpected stable tag")
        return tag
    if not re.search(r"^HTTP/\S+ 404(?:\s|$)",result.stdout,re.M):
        raise RuntimeError("Stable release lookup failed")
    access=run(["gh","api",f"repos/ferrynl/{repo}","--jq",".full_name"],capture_output=True,text=True)
    if access.returncode or access.stdout.strip().lower()!=f"ferrynl/{repo}".lower():
        raise RuntimeError("Repository access could not be verified")
    return None

if __name__=="__main__":
    tag=resolve(sys.argv[1])
    print(tag if tag else "NOT_RELEASED")
