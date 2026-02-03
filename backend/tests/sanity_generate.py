#!/usr/bin/env python3
"""
Sanity script: generate a helm package using the generator directly.

Run from the repository root:
  python backend/tests/sanity_generate.py

This script constructs a valid sample payload, invokes `package_chart`, writes
the resulting `.tgz` to `backend/tests/output/` and prints the archive contents
including the generated `Chart.yaml` and `values.yaml`.
"""
from pathlib import Path
import tarfile

from backend.schemas import InputModel
from backend import generator

payload = {
    "appName": "xxxxx",
    "image": {"repository": "myregistry/xxxxx", "tag": "1.0.0"},
    "app": {"environment": "dev", "domain": "example.com", "type": "api"},
    "network": {"containerPort": 8080, "servicePort": 80},
    "ingress": {"enabled": True, "paths": ["/"], "auto": False},
    "base": {"replicaCount": 2, "healthcheck": {"enabled": True, "path": "/health"}},
    "environments": {
        "dev": {
            "autoscaling": False,
            "resources": {
                "limits": {"memory": "512Mi"},
                "requests": {"memory": "256Mi"}
            }
        },
        "prod": {
            "autoscaling": True,
            "minReplicas": 1,
            "maxReplicas": 3,
            "resources": {"limits": {"memory": "2Gi"}}
        }
    }
}


def main():
    model = InputModel(**payload)
    buf, filename = generator.package_chart(model)

    outdir = Path("backend/tests/output")
    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / filename
    with outpath.open("wb") as f:
        f.write(buf.getvalue())

    print(f"Wrote {outpath.resolve()}")

    # List and show key files from the archive
    with tarfile.open(outpath, "r:gz") as tar:
        print("\nPackage members:")
        for m in tar.getmembers():
            print(" -", m.name)

        chart_name = f"{model.appName}-1.0.0/Chart.yaml"
        values_name = f"{model.appName}-1.0.0/values.yaml"
        for name in (chart_name, values_name):
            try:
                member = tar.extractfile(name)
                if member:
                    print(f"\n---- {name} ----")
                    print(member.read().decode())
            except KeyError:
                print(f"{name} not found in archive")


if __name__ == "__main__":
    main()
