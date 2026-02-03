from typing import Dict, Any
from io import BytesIO
import tarfile
import os
from pathlib import Path
import yaml
import tempfile
import shutil
from backend.schemas import InputModel, EnvironmentConfig
from backend.config import STATIC_CHART_PATH


def build_base_values(data: InputModel) -> Dict[str, Any]:
    base = {}
    # base config may be omitted; apply sensible defaults
    replica_count = getattr(data, 'base', None).replicaCount if getattr(data, 'base', None) else 1
    base['replicaCount'] = replica_count
    base['image'] = {
        'repository': data.image.repository,
        'tag': data.image.tag,
        'pullPolicy': 'IfNotPresent'
    }
    base['pod'] = {
        'containerPort': data.network.containerPort,
        'healthcheck': {
            'enabled': (getattr(data, 'base', None) and getattr(data.base, 'healthcheck', None) and data.base.healthcheck.enabled) or False,
            'path': (getattr(data, 'base', None) and getattr(data.base, 'healthcheck', None) and data.base.healthcheck.path) or '/health'
        }
    }
    base['service'] = {
        'type': 'ClusterIP',
        'port': data.network.servicePort
    }
    ingress = getattr(data, 'ingress', None)
    base['ingress'] = {
        'enabled': bool(getattr(ingress, 'enabled', False)),
        'auto': bool(getattr(ingress, 'auto', False)),
        'className': getattr(ingress, 'className', None),
        'annotations': getattr(ingress, 'annotations', {}) or {},
        'hosts': []
    }
    if ingress and getattr(ingress, 'enabled', False):
        host = f"{data.app.environment}.{data.app.domain}"
        paths = []
        for p in getattr(ingress, 'paths', []) or []:
            paths.append({'path': p, 'pathType': 'Prefix'})
        base['ingress']['hosts'].append({'host': host, 'paths': paths})
    base['app'] = {
        'environment': data.app.environment,
        'domain': data.app.domain,
        'type': data.app.type
    }
    base['serviceAccount'] = {
        'create': True
    }
    return base


def build_env_override(env_name: str, env: EnvironmentConfig) -> Dict[str, Any]:
    """Build a minimal override dict for the given environment model.

    Only include fields that are explicitly set on the model (no duplication of base values).
    """
    out: Dict[str, Any] = {}

    # autoscaling
    if getattr(env, 'autoscaling', None) is not None:
        out['autoscaling'] = {'enabled': bool(env.autoscaling)}
        if getattr(env, 'minReplicas', None) is not None:
            out['autoscaling']['minReplicas'] = env.minReplicas
        if getattr(env, 'maxReplicas', None) is not None:
            out['autoscaling']['maxReplicas'] = env.maxReplicas

    # resources
    resources = getattr(env, 'resources', None)
    if resources is not None:
        res_out: Dict[str, Any] = {}
        if getattr(resources, 'limits', None) is not None:
            # convert ResourceSpec model to dict with only set fields
            res_out['limits'] = resources.limits.dict(exclude_unset=True)
        if getattr(resources, 'requests', None) is not None:
            res_out['requests'] = resources.requests.dict(exclude_unset=True)
        if res_out:
            out['resources'] = res_out

    return out


# STATIC_CHART_PATH is provided by backend.config and validated at import time.


def package_chart(data: InputModel) -> (BytesIO, str):
    chart_yaml = {
        'apiVersion': 'v2',
        'name': data.appName,
        'version': '1.0.0',
        'appVersion': data.image.tag
    }
    base_values = build_base_values(data)
    env_files = {}
    for env_name, env_val in data.environments.items():
        out = build_env_override(env_name, env_val)
        if out:
            env_files[env_name] = out

    base_dir = STATIC_CHART_PATH

    # Create a temporary workspace and copy the static chart there to avoid
    # mutating the source and to ensure permissions/copy semantics are
    # consistent across platforms (Windows/Linux).
    temp_root = Path(tempfile.mkdtemp(prefix="helm_chart_"))
    try:
        temp_chart_dir = temp_root / 'api-app'
        shutil.copytree(
            base_dir,
            temp_chart_dir,
            dirs_exist_ok=True,
            copy_function=shutil.copy2
        )

        walk_dir = temp_chart_dir

        chart_root_name = f"{data.appName}-{chart_yaml['version']}"
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz') as tar:
            chart_yaml_bytes = yaml.safe_dump(chart_yaml, sort_keys=False).encode('utf-8')
            ti = tarfile.TarInfo(name=f"{chart_root_name}/Chart.yaml")
            ti.size = len(chart_yaml_bytes)
            tar.addfile(ti, BytesIO(chart_yaml_bytes))

            base_yaml_bytes = yaml.safe_dump(base_values, sort_keys=False).encode('utf-8')
            ti = tarfile.TarInfo(name=f"{chart_root_name}/values.yaml")
            ti.size = len(base_yaml_bytes)
            tar.addfile(ti, BytesIO(base_yaml_bytes))

            for env_name, content in env_files.items():
                bytesy = yaml.safe_dump(content, sort_keys=False).encode('utf-8')
                ti = tarfile.TarInfo(name=f"{chart_root_name}/values-{env_name}.yaml")
                ti.size = len(bytesy)
                tar.addfile(ti, BytesIO(bytesy))

            for root, dirs, files in os.walk(walk_dir):
                root_path = Path(root)
                rel = root_path.relative_to(walk_dir)
                for f in files:
                    if f in ('Chart.yaml', 'values.yaml'):
                        continue
                    file_path = root_path / f
                    arcname = f"{chart_root_name}/{rel}/{f}" if str(rel) != '.' else f"{chart_root_name}/{f}"
                    tar.add(str(file_path), arcname=arcname)
    finally:
        try:
            shutil.rmtree(temp_root)
        except Exception:
            pass
    buf.seek(0)
    filename = f"{data.appName}-{chart_yaml['version']}.tgz"
    return buf, filename
