import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.llm import LLMModelCatalog
from app.models.llm import LLMModel
from app.models.llm import LLMProvider
from app.models.llm import LLMRoutingCandidate
from app.models.llm import LLMRoutingPolicy


def list_llm_providers(db: Session) -> list[LLMProvider]:
    return list(db.scalars(select(LLMProvider).order_by(LLMProvider.provider_code.asc())).all())


def get_llm_provider(db: Session, provider_id: uuid.UUID) -> LLMProvider | None:
    return db.get(LLMProvider, provider_id)


def get_llm_provider_by_code(db: Session, provider_code: str) -> LLMProvider | None:
    return db.scalar(select(LLMProvider).where(LLMProvider.provider_code == provider_code))


def create_llm_provider(db: Session, item: LLMProvider) -> LLMProvider:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_llm_provider(db: Session, item: LLMProvider) -> LLMProvider:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_llm_provider(db: Session, item: LLMProvider) -> None:
    db.delete(item)
    db.commit()


def list_llm_models(db: Session) -> list[LLMModel]:
    return list(db.scalars(select(LLMModel).order_by(LLMModel.display_name.asc(), LLMModel.model_code.asc())).all())


def list_llm_models_by_provider_id(db: Session, provider_id: uuid.UUID) -> list[LLMModel]:
    return list(
        db.scalars(
            select(LLMModel)
            .where(LLMModel.provider_id == provider_id)
            .order_by(LLMModel.model_code.asc())
        ).all()
    )


def get_llm_model(db: Session, model_id: uuid.UUID) -> LLMModel | None:
    return db.get(LLMModel, model_id)


def get_llm_model_by_code(db: Session, model_code: str) -> LLMModel | None:
    return db.scalar(select(LLMModel).where(LLMModel.model_code == model_code))


def create_llm_model(db: Session, item: LLMModel) -> LLMModel:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_llm_model(db: Session, item: LLMModel) -> LLMModel:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_llm_model(db: Session, item: LLMModel) -> None:
    db.delete(item)
    db.commit()


def list_llm_model_catalog(db: Session, *, provider_id: uuid.UUID | None = None) -> list[LLMModelCatalog]:
    stmt = select(LLMModelCatalog)
    if provider_id is not None:
        stmt = stmt.where(LLMModelCatalog.provider_id == provider_id)
    stmt = stmt.order_by(LLMModelCatalog.display_name.asc(), LLMModelCatalog.model_code.asc())
    return list(db.scalars(stmt).all())


def get_llm_model_catalog(db: Session, catalog_id: uuid.UUID) -> LLMModelCatalog | None:
    return db.get(LLMModelCatalog, catalog_id)


def get_llm_model_catalog_by_provider_and_code(db: Session, *, provider_id: uuid.UUID, model_code: str) -> LLMModelCatalog | None:
    return db.scalar(
        select(LLMModelCatalog).where(
            LLMModelCatalog.provider_id == provider_id,
            LLMModelCatalog.model_code == model_code,
        )
    )


def create_llm_model_catalog(db: Session, item: LLMModelCatalog) -> LLMModelCatalog:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_llm_model_catalog(db: Session, item: LLMModelCatalog) -> LLMModelCatalog:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_llm_model_catalog(db: Session, item: LLMModelCatalog) -> None:
    db.delete(item)
    db.commit()


def list_llm_routing_policies(db: Session) -> list[LLMRoutingPolicy]:
    stmt = select(LLMRoutingPolicy).order_by(
        LLMRoutingPolicy.project_id.is_not(None).desc(),
        LLMRoutingPolicy.priority.asc(),
        LLMRoutingPolicy.policy_code.asc(),
    )
    return list(db.scalars(stmt).all())


def get_llm_routing_policy(db: Session, policy_id: uuid.UUID) -> LLMRoutingPolicy | None:
    return db.get(LLMRoutingPolicy, policy_id)


def get_llm_routing_policy_by_code(db: Session, policy_code: str) -> LLMRoutingPolicy | None:
    return db.scalar(select(LLMRoutingPolicy).where(LLMRoutingPolicy.policy_code == policy_code))


def create_llm_routing_policy(db: Session, item: LLMRoutingPolicy) -> LLMRoutingPolicy:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_llm_routing_policy(db: Session, item: LLMRoutingPolicy) -> LLMRoutingPolicy:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_llm_routing_policy(db: Session, item: LLMRoutingPolicy) -> None:
    db.delete(item)
    db.commit()


def list_llm_routing_candidates(db: Session, *, policy_id: uuid.UUID | None = None) -> list[LLMRoutingCandidate]:
    stmt = select(LLMRoutingCandidate)
    if policy_id is not None:
        stmt = stmt.where(LLMRoutingCandidate.policy_id == policy_id)
    stmt = stmt.order_by(LLMRoutingCandidate.order_no.asc(), LLMRoutingCandidate.created_at.asc())
    return list(db.scalars(stmt).all())


def get_llm_routing_candidate(db: Session, candidate_id: uuid.UUID) -> LLMRoutingCandidate | None:
    return db.get(LLMRoutingCandidate, candidate_id)


def create_llm_routing_candidate(db: Session, item: LLMRoutingCandidate) -> LLMRoutingCandidate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_llm_routing_candidate(db: Session, item: LLMRoutingCandidate) -> LLMRoutingCandidate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_llm_routing_candidate(db: Session, item: LLMRoutingCandidate) -> None:
    db.delete(item)
    db.commit()
