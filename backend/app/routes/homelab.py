from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import HomelabIntegration, HomelabService
from app.services.homelab import (
    HomelabError,
    check_services,
    encrypt_secret,
    fetch_proxmox_snapshot,
    test_proxmox_connection,
)


router = APIRouter(prefix="/homelab", tags=["homelab"], dependencies=[Depends(require_auth)])
DbSession = Annotated[Session, Depends(get_db)]


class ProxmoxConnectRequest(BaseModel):
    label: str = Field(default="Proxmox", min_length=1, max_length=100)
    base_url: str = Field(min_length=4, max_length=500)
    token_id: str = Field(min_length=3, max_length=320)
    token_secret: str = Field(min_length=8, max_length=500)
    verify_ssl: bool = False


class HomelabServiceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=4, max_length=1000)
    kind: str = Field(default="service", max_length=30)
    enabled: bool = True
    timeout_seconds: int = Field(default=4, ge=1, le=20)
    allow_insecure_tls: bool = False


def _integration_read(row: HomelabIntegration | None):
    if row is None:
        return None
    return {
        "id": row.id,
        "provider": row.provider,
        "label": row.label,
        "base_url": row.base_url,
        "token_id": row.token_id,
        "verify_ssl": row.verify_ssl,
        "enabled": row.enabled,
        "last_success_at": row.last_success_at,
        "last_error": row.last_error,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _service_read(row: HomelabService):
    return {
        "id": row.id,
        "name": row.name,
        "url": row.url,
        "kind": row.kind,
        "enabled": row.enabled,
        "timeout_seconds": row.timeout_seconds,
        "allow_insecure_tls": row.allow_insecure_tls,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


@router.get("/config")
def config(db: DbSession):
    integration = db.scalar(
        select(HomelabIntegration)
        .where(HomelabIntegration.provider == "proxmox")
        .order_by(HomelabIntegration.id)
        .limit(1)
    )
    services = list(db.scalars(select(HomelabService).order_by(HomelabService.name)).all())
    return {
        "proxmox": _integration_read(integration),
        "services": [_service_read(row) for row in services],
    }


@router.post("/proxmox/connect")
def connect_proxmox(payload: ProxmoxConnectRequest, db: DbSession):
    try:
        info = test_proxmox_connection(
            base_url=payload.base_url,
            token_id=payload.token_id,
            token_secret=payload.token_secret,
            verify_ssl=payload.verify_ssl,
        )
    except HomelabError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    row = db.scalar(
        select(HomelabIntegration)
        .where(HomelabIntegration.provider == "proxmox")
        .order_by(HomelabIntegration.id)
        .limit(1)
    )
    if row is None:
        row = HomelabIntegration(provider="proxmox")
        db.add(row)

    row.label = payload.label.strip()
    row.base_url = payload.base_url.strip().rstrip("/")
    row.token_id = payload.token_id.strip()
    row.secret_encrypted = encrypt_secret(payload.token_secret)
    row.verify_ssl = payload.verify_ssl
    row.enabled = True
    row.last_success_at = datetime.now(timezone.utc)
    row.last_error = None
    db.commit()
    db.refresh(row)
    return {"integration": _integration_read(row), "test": info}


@router.delete("/proxmox", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_proxmox(db: DbSession):
    row = db.scalar(
        select(HomelabIntegration)
        .where(HomelabIntegration.provider == "proxmox")
        .order_by(HomelabIntegration.id)
        .limit(1)
    )
    if row is not None:
        db.delete(row)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/overview")
def overview(db: DbSession):
    integration = db.scalar(
        select(HomelabIntegration)
        .where(HomelabIntegration.provider == "proxmox", HomelabIntegration.enabled.is_(True))
        .order_by(HomelabIntegration.id)
        .limit(1)
    )

    proxmox = {
        "connected": integration is not None,
        "version": None,
        "nodes": [],
        "guests": [],
        "storages": [],
        "error": None,
        "last_success_at": integration.last_success_at if integration else None,
    }
    if integration is not None:
        try:
            snapshot = fetch_proxmox_snapshot(integration)
            proxmox.update({
                "version": snapshot.version,
                "nodes": snapshot.nodes,
                "guests": snapshot.guests,
                "storages": snapshot.storages,
                "last_success_at": datetime.now(timezone.utc),
            })
            integration.last_success_at = datetime.now(timezone.utc)
            integration.last_error = None
        except HomelabError as exc:
            proxmox["error"] = str(exc)
            integration.last_error = str(exc)
        db.commit()

    service_rows = list(
        db.scalars(
            select(HomelabService)
            .where(HomelabService.enabled.is_(True))
            .order_by(HomelabService.name)
        ).all()
    )
    services = check_services(service_rows)

    return {
        "proxmox": proxmox,
        "services": services,
        "generated_at": datetime.now(timezone.utc),
    }


@router.post("/services")
def create_service(payload: HomelabServiceRequest, db: DbSession):
    row = HomelabService(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return _service_read(row)


@router.patch("/services/{service_id}")
def update_service(service_id: int, payload: HomelabServiceRequest, db: DbSession):
    row = db.get(HomelabService, service_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Service not found")
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return _service_read(row)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(service_id: int, db: DbSession):
    row = db.get(HomelabService, service_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Service not found")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
