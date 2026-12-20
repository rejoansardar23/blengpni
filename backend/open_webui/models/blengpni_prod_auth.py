"""SQLAlchemy 2.0 persistence models for centralized Blengpni production auth & immutable usage ledger."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class BlengpniProdBase(DeclarativeBase):
    """Dedicated declarative base for Blengpni production tables."""


class BlengpniProdApiKey(BlengpniProdBase):
    """Database-backed SHA-256 hashed API keys scoped to a tenant and actor."""

    __tablename__ = 'blengpni_prod_api_keys'
    __table_args__ = (
        UniqueConstraint('lookup_hash', name='uq_blengpni_prod_api_keys_lookup_hash'),
        Index('ix_blengpni_prod_api_keys_tenant_actor', 'tenant_id', 'actor_id'),
    )

    id = Column(String(64), primary_key=True)
    tenant_id = Column(String(128), nullable=False, index=True)
    actor_id = Column(String(128), nullable=False)
    lookup_hash = Column(String(64), nullable=False)
    roles_json = Column(Text, nullable=False, default='["member"]')
    revoked = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class BlengpniProdMembership(BlengpniProdBase):
    """Database-backed tenant membership & RBAC roles for session/Bearer actors."""

    __tablename__ = 'blengpni_prod_memberships'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'actor_id', name='uq_blengpni_prod_membership_tenant_actor'),
        Index('ix_blengpni_prod_membership_actor', 'actor_id'),
    )

    id = Column(String(64), primary_key=True)
    tenant_id = Column(String(128), nullable=False, index=True)
    actor_id = Column(String(128), nullable=False)
    roles_json = Column(Text, nullable=False, default='["member"]')
    active = Column(Boolean, nullable=False, default=True)
    version = Column(Integer, nullable=False, default=1)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class BlengpniProdUsageLedger(BlengpniProdBase):
    """Append-only immutable token/quota usage ledger (DELETE never refunds consumed units)."""

    __tablename__ = 'blengpni_prod_usage_ledger'
    __table_args__ = (
        Index('ix_blengpni_prod_usage_ledger_tenant_feature', 'tenant_id', 'feature_id'),
        Index('ix_blengpni_prod_usage_ledger_tenant_created', 'tenant_id', 'created_at'),
    )

    id = Column(String(64), primary_key=True)
    tenant_id = Column(String(128), nullable=False, index=True)
    actor_id = Column(String(128), nullable=False)
    feature_id = Column(String(32), nullable=False)
    operation = Column(String(64), nullable=False)
    units_consumed = Column(Integer, nullable=False, default=1)
    resource_id = Column(String(128), nullable=True)
    audit_checksum = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
