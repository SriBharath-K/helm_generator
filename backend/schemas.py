from pydantic import BaseModel, Field, model_validator, validator
from typing import Dict, Optional, List
import re
from backend.utils import ValidationError, parse_memory_to_mi, parse_cpu_to_mcpu


class ImageConfig(BaseModel):
    repository: str = Field(..., example="xxxxx.azurecr.io/my-app")
    tag: str = Field(..., example="202512301410")

    @model_validator(mode='after')
    def check_repo_and_tag(cls, model):
        repo = model.repository
        tag = model.tag
        if not repo or '/' not in repo:
            raise ValidationError(
                "Container image repository is invalid. Example: myregistry/app-name.",
                "image.repository",
                "Provide a registry and repository, e.g. myregistry/app-name"
            )
        if not tag:
            raise ValidationError(
                "Image version (tag) cannot be empty.",
                "image.tag",
                "Specify an image tag like '202512301410' or '1.2.3'"
            )
        return model


class AppMeta(BaseModel):
    environment: str = Field(..., example="xxxx-dev")
    domain: str = Field(..., example="xxxx.io")
    type: str = Field("api", example="api")

    @validator('environment')
    def env_lowercase(cls, v):
        if v != v.lower():
            raise ValidationError(
                "Environment name must be lowercase (example: dev, qa, prod).",
                "app.environment",
                "Use lowercase names like 'dev' or 'prod'"
            )
        return v


class NetworkConfig(BaseModel):
    containerPort: int = Field(..., ge=1, le=65535, example=8080)
    servicePort: int = Field(..., ge=1, le=65535, example=80)

    @model_validator(mode='after')
    def check_ports(cls, model):
        # Field constraints already validate range, this provides friendly message
        for field in ('containerPort', 'servicePort'):
            val = getattr(model, field)
            if not (1 <= val <= 65535):
                raise ValidationError(
                    "Service port must be between 1 and 65535.",
                    f"network.{field}",
                    "Use a port like 80 or 8080"
                )
        return model


class HealthCheck(BaseModel):
    enabled: bool = False
    path: str = Field('/health')


class BaseConfig(BaseModel):
    replicaCount: int = Field(1, ge=1)
    healthcheck: Optional[HealthCheck] = None


class ResourceSpec(BaseModel):
    cpu: Optional[str] = Field(None, example="100m")
    memory: Optional[str] = Field(None, example="512Mi")


class Resources(BaseModel):
    limits: Optional[ResourceSpec] = None
    requests: Optional[ResourceSpec] = None


class EnvironmentConfig(BaseModel):
    autoscaling: Optional[bool] = Field(False)
    minReplicas: Optional[int] = Field(None, ge=1)
    maxReplicas: Optional[int] = Field(None, ge=1)
    resources: Optional[Resources] = None

    class Config:
        extra = "forbid"

    @model_validator(mode='after')
    def validate_env(cls, model):
        # `model` is the validated EnvironmentConfig instance (mode='after')
        autoscaling = getattr(model, 'autoscaling', None)
        minr = getattr(model, 'minReplicas', None)
        maxr = getattr(model, 'maxReplicas', None)
        if autoscaling:
            if minr is None or maxr is None:
                raise ValidationError(
                    "Autoscaling enabled but minReplicas/maxReplicas missing.",
                    "environments.<env>.autoscaling",
                    "Provide both minReplicas and maxReplicas"
                )
            if minr > maxr:
                raise ValidationError(
                    "Minimum replicas cannot be greater than maximum replicas.",
                    "environments.<env>.minReplicas",
                    "Set minReplicas <= maxReplicas"
                )
            # ensure limits exist
            if not getattr(model, 'resources', None) or not getattr(model.resources, 'limits', None):
                raise ValidationError(
                    "Autoscaling is enabled but no resource limits were provided for this environment.",
                    "environments.<env>.resources.limits",
                    "Provide memory and/or cpu limits, e.g. memory: 1Gi"
                )
        # resources validation
        res = getattr(model, 'resources', None)
        if res:
            limits = getattr(res, 'limits', None)
            requests = getattr(res, 'requests', None)
            mem_lim = getattr(limits, 'memory', None) if limits else None
            mem_req = getattr(requests, 'memory', None) if requests else None
            if mem_lim:
                if parse_memory_to_mi(mem_lim) is None:
                    raise ValidationError(
                        f"Memory value {mem_lim} is invalid. Use Mi or Gi.",
                        "environments.<env>.resources.limits.memory",
                        "Use values like 512Mi or 2Gi"
                    )
            if mem_req:
                if parse_memory_to_mi(mem_req) is None:
                    raise ValidationError(
                        f"Memory value {mem_req} is invalid. Use Mi or Gi.",
                        "environments.<env>.resources.requests.memory",
                        "Use values like 512Mi or 2Gi"
                    )
            if mem_lim and mem_req:
                if parse_memory_to_mi(mem_lim) < parse_memory_to_mi(mem_req):
                    raise ValidationError(
                        "Resource limits must be greater than or equal to requests.",
                        "environments.<env>.resources",
                        "Set limits >= requests for memory"
                    )
            cpu_lim = getattr(limits, 'cpu', None) if limits else None
            cpu_req = getattr(requests, 'cpu', None) if requests else None
            if cpu_lim:
                if parse_cpu_to_mcpu(cpu_lim) is None:
                    raise ValidationError(
                        f"CPU value {cpu_lim} is invalid.",
                        "environments.<env>.resources.limits.cpu",
                        "Use numeric CPU like '500m' or '1'"
                    )
            if cpu_req:
                if parse_cpu_to_mcpu(cpu_req) is None:
                    raise ValidationError(
                        f"CPU value {cpu_req} is invalid.",
                        "environments.<env>.resources.requests.cpu",
                        "Use numeric CPU like '500m' or '1'"
                    )
            if cpu_lim and cpu_req:
                if parse_cpu_to_mcpu(cpu_lim) < parse_cpu_to_mcpu(cpu_req):
                    raise ValidationError(
                        "Resource limits must be greater than or equal to requests.",
                        "environments.<env>.resources",
                        "Set limits >= requests for cpu"
                    )
        return model


class IngressConfig(BaseModel):
    enabled: bool = Field(False)
    paths: Optional[List[str]] = Field(default_factory=list)
    auto: Optional[bool] = None
    className: Optional[str] = None
    annotations: Optional[Dict[str, str]] = None

    @model_validator(mode='after')
    def check_paths_when_enabled(cls, model):
        if model.enabled:
            if not model.paths or len(model.paths) == 0:
                raise ValidationError(
                    "Ingress is enabled but no URL paths were provided.",
                    "ingress.paths",
                    "Add at least one path like /agents"
                )
            seen = set()
            for p in model.paths:
                if not p.startswith('/'):
                    raise ValidationError(
                        "Ingress path must start with /.",
                        "ingress.paths",
                        "Use paths like /agents"
                    )
                if p in seen:
                    raise ValidationError(
                        "Duplicate ingress paths are not allowed.",
                        "ingress.paths",
                        f"Remove duplicate path {p}"
                    )
                seen.add(p)
        return model


class HelmGenerateRequest(BaseModel):
    appName: str = Field(..., example="xxxxx-service")
    image: ImageConfig
    app: AppMeta
    network: NetworkConfig
    ingress: Optional[IngressConfig] = None
    base: Optional[BaseConfig] = None

    environments: Dict[str, EnvironmentConfig] = Field(
        ...,
        example={
            "dev": {
                "autoscaling": False,
                "resources": {
                    "limits": {"memory": "512Mi"}
                }
            },
            "prod": {
                "autoscaling": True,
                "minReplicas": 1,
                "maxReplicas": 3,
                "resources": {"limits": {"memory": "2Gi"}}
            }
        }
    )

    @model_validator(mode='after')
    def check_appname_and_envs(cls, model):
        name = model.appName
        if not re.match(r'^[a-z0-9-]{1,63}$', name or ''):
            raise ValidationError(
                "Application name must contain only lowercase letters, numbers, and hyphens (max 63 characters).",
                "appName",
                "Use e.g. aava-core-api"
            )
        # env keys lowercase
        for env_name in (model.environments or {}).keys():
            if env_name != env_name.lower():
                raise ValidationError(
                    "Environment name must be lowercase (example: dev, qa, prod).",
                    f"environments.{env_name}",
                    "Use lowercase names like 'dev'"
                )
        return model


# Backwards-compatible alias for older code expecting `InputModel`
InputModel = HelmGenerateRequest
