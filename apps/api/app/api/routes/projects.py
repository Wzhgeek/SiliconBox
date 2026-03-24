import shutil
import uuid
import json
from pathlib import Path
from queue import Queue
from threading import Thread

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Form
from fastapi import HTTPException
from fastapi import UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.db.session import get_db
from app.repositories.project import create_document
from app.repositories.project import create_job
from app.repositories.project import create_project
from app.repositories.project import get_document
from app.repositories.project import get_project
from app.repositories.project import list_documents
from app.repositories.project import list_projects
from app.repositories.project import project_summary_counts
from app.schemas.common import ApiResponse
from app.schemas.extraction import EntityItem
from app.schemas.extraction import ExtractRequest
from app.schemas.extraction import ExtractResponse
from app.schemas.extraction import GraphEdge
from app.schemas.extraction import GraphNode
from app.schemas.extraction import GraphResponse
from app.schemas.extraction import TimelineEventItem
from app.schemas.project import DemoImportRequest
from app.schemas.project import DocumentCreateResponse
from app.schemas.project import DocumentItem
from app.schemas.project import ProjectCreateRequest
from app.schemas.project import ProjectDetail
from app.schemas.project import ProjectItem
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import list_timeline_events
from app.repositories.agent import list_agents
from app.schemas.agent import AgentInitRequest
from app.schemas.agent import AgentInitResponse
from app.schemas.agent import AgentItem
from app.services.agent_service import AgentInitializationService
from app.services.extraction_service import ExtractionService
from app.schemas.simulation import SimulationCreateRequest
from app.schemas.simulation import SimulationCreateResponse
from app.schemas.simulation import SimulationDetailResponse
from app.schemas.simulation import SimulationRoundDetailResponse
from app.schemas.simulation import SimulationRunItem
from app.schemas.simulation import SimulationRoundItem
from app.schemas.simulation import SimulationRoundsResponse
from app.schemas.simulation import WorldStateItem
from app.services.simulation_service import SimulationService
from app.services.simulation_graph_service import SimulationGraphService
from app.schemas.branch import BranchItem
from app.schemas.branch import InterventionApplyRequest
from app.schemas.branch import InterventionApplyResponse
from app.schemas.branch import InterventionCreateRequest
from app.schemas.branch import InterventionCreateResponse
from app.schemas.branch import InterventionItem
from app.services.branch_service import BranchService
from app.services.demo_data import ensure_demo_storage
from app.services.demo_data import get_demo_document_payload

router = APIRouter(prefix="/projects")


def _build_project_code(name: str) -> str:
    normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-")
    normalized = "-".join(part for part in normalized.split("-") if part)
    normalized = normalized[:40] or "project"
    return f"{normalized}-{uuid.uuid4().hex[:8]}"


@router.post("", response_model=ApiResponse[ProjectItem])
def create_project_endpoint(
    payload: ProjectCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ProjectItem]:
    project = create_project(
        db,
        code=_build_project_code(payload.name),
        name=payload.name,
        scenario_type=payload.scenario_type,
        description=payload.description,
        demo_dataset_code=payload.demo_dataset_code,
    )
    return ApiResponse(data=ProjectItem.model_validate(project))


@router.get("", response_model=ApiResponse[list[ProjectItem]])
def list_projects_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[ProjectItem]]:
    projects = [ProjectItem.model_validate(item) for item in list_projects(db)]
    return ApiResponse(data=projects)


@router.get("/{project_id}", response_model=ApiResponse[ProjectDetail])
def get_project_endpoint(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[ProjectDetail]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    counts = project_summary_counts(db, project_id)
    return ApiResponse(
        data=ProjectDetail(
            **ProjectItem.model_validate(project).model_dump(),
            **counts,
        )
    )


@router.post("/{project_id}/documents", response_model=ApiResponse[DocumentCreateResponse])
def upload_document_endpoint(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    source_type: str = Form(default="upload"),
    name: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentCreateResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    suffix = Path(file.filename or "upload.txt").suffix.lower().lstrip(".") or "txt"
    storage_dir = Path("data/uploads") / project.code
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage_dir / (file.filename or f"{uuid.uuid4().hex}.{suffix}")
    with storage_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    content_text = None
    if suffix in {"txt", "md", "json"}:
        content_text = storage_path.read_text(encoding="utf-8")

    document = create_document(
        db,
        project_id=project.id,
        name=name or (file.filename or "uploaded document"),
        source_type=source_type,
        file_type=suffix,
        storage_path=str(storage_path),
        content_text=content_text,
        meta_json={"original_filename": file.filename},
    )
    create_job(
        db,
        project_id=project.id,
        job_type="parse",
        status="success" if content_text is not None else "queued",
        progress=100 if content_text is not None else 0,
        request_json={"document_id": str(document.id)},
        result_json={"parse_status": document.parse_status},
    )
    return ApiResponse(data=DocumentCreateResponse(document_id=document.id, parse_status=document.parse_status))


@router.post("/{project_id}/extract", response_model=ApiResponse[ExtractResponse])
def extract_project_endpoint(
    project_id: uuid.UUID,
    payload: ExtractRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ExtractResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    service = ExtractionService(db)
    try:
        result = service.run(
            project_id=project_id,
            document_ids=payload.document_ids,
            provider=payload.provider,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=ExtractResponse(**result))


@router.get("/{project_id}/entities", response_model=ApiResponse[list[EntityItem]])
def list_entities_endpoint(
    project_id: uuid.UUID,
    entity_type: str | None = None,
    db: Session = Depends(get_db),
) -> ApiResponse[list[EntityItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    items = [EntityItem.model_validate(item) for item in list_entities(db, project_id, entity_type)]
    return ApiResponse(data=items)


@router.get("/{project_id}/graph", response_model=ApiResponse[GraphResponse])
def get_graph_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    entity_rows = list_entities(db, project_id)
    relationship_rows = list_relationships(db, project_id)
    entity_map = {str(item.id): item for item in entity_rows}
    nodes = [
        GraphNode(
            id=str(item.id),
            label=item.name,
            type=item.entity_type,
            attrs=item.attrs_json,
        )
        for item in entity_rows
    ]
    edges = [
        GraphEdge(
            id=str(item.id),
            source=str(item.from_entity_id),
            target=str(item.to_entity_id),
            type=item.relation_type,
            weight=item.weight,
        )
        for item in relationship_rows
        if str(item.from_entity_id) in entity_map and str(item.to_entity_id) in entity_map
    ]
    return ApiResponse(
        data=GraphResponse(
            nodes=nodes,
            edges=edges,
            stats={"node_count": len(nodes), "edge_count": len(edges)},
        )
    )


@router.get("/{project_id}/simulations/{run_id}/graph", response_model=ApiResponse[GraphResponse])
def get_simulation_graph_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationGraphService(db)
    try:
        graph = service.get_run_graph(project_id, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=graph)


@router.get("/{project_id}/simulations/{run_id}/graph/rounds/{round_no}", response_model=ApiResponse[GraphResponse])
def get_simulation_round_graph_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    round_no: int,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationGraphService(db)
    try:
        graph = service.get_round_graph(project_id, run_id, round_no)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=graph)


@router.get("/{project_id}/timeline", response_model=ApiResponse[list[TimelineEventItem]])
def get_timeline_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[TimelineEventItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    timeline = [TimelineEventItem.model_validate(item) for item in list_timeline_events(db, project_id)]
    return ApiResponse(data=timeline)


@router.post("/{project_id}/agents/init", response_model=ApiResponse[AgentInitResponse])
def init_agents_endpoint(
    project_id: uuid.UUID,
    payload: AgentInitRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentInitResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = AgentInitializationService(db)
    try:
        result = service.run(project_id=project_id, provider=payload.provider)
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=AgentInitResponse(**result))


@router.get("/{project_id}/agents", response_model=ApiResponse[list[AgentItem]])
def list_agents_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[AgentItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    items = [AgentItem.model_validate(item) for item in list_agents(db, project_id)]
    return ApiResponse(data=items)


@router.post("/{project_id}/simulations", response_model=ApiResponse[SimulationCreateResponse])
def create_simulation_endpoint(
    project_id: uuid.UUID,
    payload: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationCreateResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        result = service.run(
            project_id=project_id,
            run_name=payload.run_name,
            max_rounds=payload.max_rounds,
            provider=payload.provider,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=SimulationCreateResponse(**result))


@router.get("/{project_id}/simulations/{run_id}", response_model=ApiResponse[SimulationDetailResponse])
def get_simulation_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationDetailResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_run_detail(project_id, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(
        data=SimulationDetailResponse(
            run=SimulationRunItem.model_validate(detail["run"]),
            states=[WorldStateItem.model_validate(item) for item in detail["states"]],
            events=[TimelineEventItem.model_validate(item) for item in detail["events"]],
        )
    )


@router.get("/{project_id}/simulations/{run_id}/rounds", response_model=ApiResponse[SimulationRoundsResponse])
def list_simulation_rounds_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationRoundsResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_rounds(project_id, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(
        data=SimulationRoundsResponse(
            run=SimulationRunItem.model_validate(detail["run"]),
            rounds=[
                SimulationRoundItem(
                    round_no=item["round_no"],
                    state=WorldStateItem.model_validate(item["state"]) if item["state"] else None,
                    events=[TimelineEventItem.model_validate(event) for event in item["events"]],
                )
                for item in detail["rounds"]
            ],
        )
    )


@router.get(
    "/{project_id}/simulations/{run_id}/rounds/{round_no}",
    response_model=ApiResponse[SimulationRoundDetailResponse],
)
def get_simulation_round_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    round_no: int,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationRoundDetailResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_round_detail(project_id, run_id, round_no)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    round_item = detail["round"]
    return ApiResponse(
        data=SimulationRoundDetailResponse(
            run=SimulationRunItem.model_validate(detail["run"]),
            round=SimulationRoundItem(
                round_no=round_item["round_no"],
                state=WorldStateItem.model_validate(round_item["state"]) if round_item["state"] else None,
                events=[TimelineEventItem.model_validate(event) for event in round_item["events"]],
            ),
        )
    )


@router.post("/{project_id}/simulations/stream")
def stream_simulation_endpoint(
    project_id: uuid.UUID,
    payload: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    queue: Queue[dict | None] = Queue()

    def worker() -> None:
        worker_db = SessionLocal()
        try:
            service = SimulationService(worker_db)
            queue.put({"type": "simulation_started", "project_id": str(project_id)})
            result = service.run(
                project_id=project_id,
                run_name=payload.run_name,
                max_rounds=payload.max_rounds,
                provider=payload.provider,
                event_callback=queue.put,
            )
            queue.put({"type": "simulation_result", "result": {"run_id": str(result["run_id"]), **{k: v for k, v in result.items() if k != "run_id"}}})
        except NotImplementedError as exc:
            queue.put({"type": "error", "detail": str(exc), "status_code": 501})
        except ValueError as exc:
            queue.put({"type": "error", "detail": str(exc), "status_code": 400})
        except Exception as exc:  # pragma: no cover
            queue.put({"type": "error", "detail": f"{type(exc).__name__}: {exc}", "status_code": 500})
        finally:
            worker_db.close()
            queue.put(None)

    Thread(target=worker, daemon=True).start()

    def event_stream():
        while True:
            item = queue.get()
            if item is None:
                yield "event: end\ndata: {}\n\n"
                break
            event_type = item.get("type", "message")
            yield f"event: {event_type}\ndata: {json.dumps(item, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/{project_id}/interventions", response_model=ApiResponse[InterventionCreateResponse])
def create_intervention_endpoint(
    project_id: uuid.UUID,
    payload: InterventionCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[InterventionCreateResponse]:
    service = BranchService(db)
    try:
        result = service.create_intervention(project_id=project_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=InterventionCreateResponse(**result))


@router.get("/{project_id}/interventions", response_model=ApiResponse[list[InterventionItem]])
def list_interventions_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[InterventionItem]]:
    service = BranchService(db)
    try:
        items = service.list_interventions(project_id=project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=[InterventionItem.model_validate(item) for item in items])


@router.post(
    "/{project_id}/interventions/{intervention_id}/apply",
    response_model=ApiResponse[InterventionApplyResponse],
)
def apply_intervention_endpoint(
    project_id: uuid.UUID,
    intervention_id: uuid.UUID,
    payload: InterventionApplyRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[InterventionApplyResponse]:
    service = BranchService(db)
    try:
        result = service.apply_intervention(
            project_id=project_id,
            intervention_id=intervention_id,
            payload=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=InterventionApplyResponse(**result))


@router.get("/{project_id}/branches", response_model=ApiResponse[list[BranchItem]])
def list_branches_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> ApiResponse[list[BranchItem]]:
    service = BranchService(db)
    try:
        items = service.list_branches(project_id=project_id, run_id=run_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=[BranchItem.model_validate(item) for item in items])


@router.get("/{project_id}/documents", response_model=ApiResponse[list[DocumentItem]])
def list_documents_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[DocumentItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    documents = [DocumentItem.model_validate(item) for item in list_documents(db, project_id)]
    return ApiResponse(data=documents)


@router.get("/{project_id}/documents/{document_id}", response_model=ApiResponse[DocumentItem])
def get_document_endpoint(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentItem]:
    document = get_document(db, project_id, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="document not found")
    return ApiResponse(data=DocumentItem.model_validate(document))


@router.post("/{project_id}/documents/import-demo", response_model=ApiResponse[DocumentCreateResponse])
def import_demo_document_endpoint(
    project_id: uuid.UUID,
    payload: DemoImportRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentCreateResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    try:
        demo_payload = get_demo_document_payload(payload.demo_dataset_code)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail="unsupported demo_dataset_code") from exc

    storage_path = ensure_demo_storage(
        project.code,
        demo_payload["storage_filename"],
        demo_payload["content_text"],
    )
    document = create_document(
        db,
        project_id=project.id,
        name=demo_payload["name"],
        source_type="demo",
        file_type=demo_payload["file_type"],
        storage_path=storage_path,
        content_text=demo_payload["content_text"],
        meta_json=demo_payload["meta_json"],
    )
    create_job(
        db,
        project_id=project.id,
        job_type="parse",
        status="success",
        progress=100,
        request_json={"document_id": str(document.id), "demo_dataset_code": payload.demo_dataset_code},
        result_json={"parse_status": document.parse_status},
    )
    return ApiResponse(data=DocumentCreateResponse(document_id=document.id, parse_status=document.parse_status))
