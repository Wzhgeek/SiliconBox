import asyncio
import logging
import shutil
import uuid
import json
from datetime import datetime
from datetime import timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Form
from fastapi import HTTPException
from fastapi import Query
from fastapi import UploadFile
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from fastapi.responses import PlainTextResponse
from fastapi.responses import Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.session import get_db
from app.db.neo4j import neo4j_clear_project_graph
from app.repositories.project import create_document
from app.repositories.project import create_job
from app.repositories.project import create_project
from app.repositories.project import delete_document
from app.repositories.project import delete_project
from app.repositories.project import get_document
from app.repositories.project import get_project
from app.repositories.project import list_documents
from app.repositories.project import list_projects
from app.repositories.project import list_running_jobs
from app.repositories.project import project_summary_counts
from app.repositories.project import update_job_status
from app.repositories.project import update_project
from app.repositories.simulation import get_running_simulation_run
from app.repositories.simulation import update_simulation_run_status
from app.schemas.common import ApiResponse
from app.schemas.extraction import EntityItem
from app.schemas.extraction import ExtractRequest
from app.schemas.extraction import ExtractResponse
from app.schemas.extraction import GraphEdge
from app.schemas.extraction import GraphEdgeCreateRequest
from app.schemas.extraction import GraphEdgeUpdateRequest
from app.schemas.extraction import GraphNode
from app.schemas.extraction import GraphNodeCreateRequest
from app.schemas.extraction import GraphNodeUpdateRequest
from app.schemas.extraction import GraphResponse
from app.schemas.extraction import TimelineEventItem
from app.schemas.project import CancelOperationResponse
from app.schemas.project import DocumentCreateResponse
from app.schemas.project import DocumentItem
from app.schemas.project import ProjectDashboard
from app.schemas.project import ProjectCreateRequest
from app.schemas.project import ProjectDetail
from app.schemas.project import ProjectItem
from app.schemas.project import ProjectUpdateRequest
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import list_timeline_events
from app.repositories.agent import create_agent
from app.repositories.agent import delete_agent
from app.repositories.agent import get_agent
from app.repositories.agent import list_agents
from app.repositories.agent import update_agent
from app.repositories.simulation import get_simulation_run
from app.models.agent import Agent
from app.schemas.agent import AgentCreateRequest
from app.schemas.agent import AgentDetailResponse
from app.schemas.agent import AgentInitRequest
from app.schemas.agent import AgentInitResponse
from app.schemas.agent import AgentInteractionsResponse
from app.schemas.agent import AgentItem
from app.schemas.agent import AgentMemoryResponse
from app.schemas.agent import AgentSessionsResponse
from app.schemas.agent import AgentUpdateRequest
from app.services.agent_service import AgentInitializationService
from app.services.extraction_service import ExtractionService
from app.services.graph_service import GraphService
from app.schemas.simulation import SimulationCreateRequest
from app.schemas.simulation import SimulationCreateResponse
from app.schemas.simulation import SimulationDetailResponse
from app.schemas.simulation import SimulationRoundDetailResponse
from app.schemas.simulation import SimulationRunItem
from app.schemas.simulation import SimulationRunUpdateRequest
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
from app.services.cancellation import is_cancelled
from app.services.cancellation import make_is_cancelled_cb
from app.services.cancellation import register_operation
from app.services.cancellation import request_cancellation
from app.services.cancellation import unregister_operation
from app.services.demo_data import ensure_demo_storage
from app.services.demo_data import get_demo_document_payload
from app.schemas.report import ReportChatRequest
from app.schemas.report import ReportChatResponse
from app.schemas.report import ReportCreateRequest
from app.schemas.report import ReportCreateResponse
from app.schemas.report import ReportItem
from app.services.document_parse_service import DocumentParseService
from app.services.report_service import ReportService
from app.services.scenario_registry_service import ScenarioRegistryService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects")
_SUPPORTED_UPLOAD_FILE_TYPES = frozenset({"pdf", "docx", "txt", "md", "json", "csv"})
_TEXT_PREVIEW_FILE_TYPES = frozenset({"txt", "md", "json", "csv"})


def _build_project_code(name: str) -> str:
    normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-")
    normalized = "-".join(part for part in normalized.split("-") if part)
    normalized = normalized[:40] or "project"
    return f"{normalized}-{uuid.uuid4().hex[:8]}"


def _validated_rounds(max_rounds: int) -> int:
    if max_rounds < 1:
        raise ValueError("max_rounds must be >= 1")
    if max_rounds > settings.sim_max_rounds:
        raise ValueError(f"max_rounds exceeds configured upper bound ({settings.sim_max_rounds})")
    return max_rounds


def _project_storage_dir(project_code: str) -> Path:
    return Path("data/uploads") / project_code / "documents"


def _resolve_document_content_type(file_type: str) -> str:
    normalized = file_type.lower()
    return {
        "txt": "text/plain; charset=utf-8",
        "md": "text/markdown; charset=utf-8",
        "json": "application/json",
        "csv": "text/csv; charset=utf-8",
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }.get(normalized, "application/octet-stream")


def _content_disposition(disposition: str, filename: str) -> str:
    ascii_fallback = "".join(ch if ord(ch) < 128 else "_" for ch in filename) or "download"
    encoded = quote(filename)
    return f"{disposition}; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded}"


@router.post("", response_model=ApiResponse[ProjectItem])
async def create_project_endpoint(
    payload: ProjectCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ProjectItem]:
    scenario_type = str(payload.scenario_type or "").strip().lower()
    scenario = ScenarioRegistryService(db).get_by_type(scenario_type)
    if scenario is None:
        raise HTTPException(status_code=400, detail=f"scenario_type not found: {scenario_type}")
    if not scenario.enabled:
        raise HTTPException(status_code=400, detail=f"scenario_type disabled: {scenario_type}")
    project = create_project(
        db,
        code=_build_project_code(payload.name),
        name=payload.name,
        scenario_type=scenario_type,
        description=payload.description,
        demo_dataset_code=None,
    )
    return ApiResponse(data=ProjectItem.model_validate(project))


@router.get("", response_model=ApiResponse[list[ProjectItem]])
async def list_projects_endpoint(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ApiResponse[list[ProjectItem]]:
    items, _has_more, _next_cursor = list_projects(db, cursor=cursor, limit=limit)
    projects = [ProjectItem.model_validate(item) for item in items]
    return ApiResponse(data=projects)


@router.get("/{project_id}", response_model=ApiResponse[ProjectDetail])
async def get_project_endpoint(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[ProjectDetail]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    counts = project_summary_counts(db, project_id)
    dashboard = SimulationService(db).get_project_dashboard(project_id)
    return ApiResponse(
        data=ProjectDetail(
            **ProjectItem.model_validate(project).model_dump(),
            **counts,
            latest_run_summary=dashboard["latest_round_summary"],
            latest_report_summary=dashboard["latest_report"],
        )
    )


@router.get("/{project_id}/dashboard", response_model=ApiResponse[ProjectDashboard])
async def get_project_dashboard_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[ProjectDashboard]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    dashboard = SimulationService(db).get_project_dashboard(project_id)
    return ApiResponse(
        data=ProjectDashboard(
            project=ProjectItem.model_validate(project),
            counts=dashboard["counts"],
            graph_stats=dashboard["graph_stats"],
            latest_run=dashboard["latest_run"],
            latest_round_summary=dashboard["latest_round_summary"],
            latest_report_summary=dashboard["latest_report"],
            scenario_template=dashboard["scenario_template"],
            scenario_meta=dashboard.get("scenario_meta"),
        )
    )


@router.patch("/{project_id}", response_model=ApiResponse[ProjectItem])
async def update_project_endpoint(
    project_id: uuid.UUID,
    payload: ProjectUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ProjectItem]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    updated = update_project(
        db,
        project,
        name=payload.name,
        description=payload.description,
        status=payload.status,
        demo_dataset_code=None,
    )
    return ApiResponse(data=ProjectItem.model_validate(updated))


@router.delete("/{project_id}", response_model=ApiResponse[dict[str, str]])
async def delete_project_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    storage_dir = Path("data/uploads") / project.code
    try:
        neo4j_clear_project_graph(str(project_id))
    except Exception:
        logger.warning("Failed to clear Neo4j graph for project_id=%s", project_id)
    delete_project(db, project)
    if storage_dir.exists():
        shutil.rmtree(storage_dir, ignore_errors=True)
    return ApiResponse(data={"project_id": str(project_id), "status": "deleted"})


@router.post("/{project_id}/cancel", response_model=ApiResponse[CancelOperationResponse])
async def cancel_operations_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[CancelOperationResponse]:
    """Cancel any running operation for a project (simulation, extraction, agent init).

    Uses in-memory threading.Event for real-time signalling and also
    updates DB records for persistence / front-end visibility.
    """
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    pid = str(project_id)
    cancelled_simulations = 0
    cancelled_jobs = 0
    now = datetime.now(timezone.utc)

    # Cancel running simulation runs
    running_run = get_running_simulation_run(db, project_id)
    if running_run:
        update_simulation_run_status(
            db,
            run_id=running_run.id,
            status="cancelled",
            stop_reason="user_cancelled",
            finished_at=now,
        )
        cancelled_simulations += 1

    # Cancel running jobs
    running_jobs = list_running_jobs(db, project_id)
    for job in running_jobs:
        update_job_status(
            db,
            job_id=job.id,
            status="cancelled",
            finished_at=now,
        )
        cancelled_jobs += 1

    # Signal in-memory cancellation
    request_cancellation(pid)

    return ApiResponse(
        data=CancelOperationResponse(
            project_id=project_id,
            status="cancelled",
            cancelled_simulations=cancelled_simulations,
            cancelled_jobs=cancelled_jobs,
        )
    )


@router.post("/{project_id}/documents", response_model=ApiResponse[DocumentCreateResponse])
async def upload_document_endpoint(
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
    if suffix not in _SUPPORTED_UPLOAD_FILE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported file type: {suffix}; supported={','.join(sorted(_SUPPORTED_UPLOAD_FILE_TYPES))}",
        )
    storage_dir = _project_storage_dir(project.code)
    storage_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or f"{uuid.uuid4().hex}.{suffix}").name
    storage_path = storage_dir / f"{uuid.uuid4().hex}_{safe_name}"
    with storage_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    parse_result = DocumentParseService().parse_file(storage_path, suffix)
    parse_parser = parse_result.parser or "unknown"

    document = create_document(
        db,
        project_id=project.id,
        name=name or (file.filename or "uploaded document"),
        source_type=source_type,
        file_type=suffix,
        storage_path=str(storage_path),
        content_text=parse_result.content_text,
        parse_status=parse_result.parse_status,
        parse_error=parse_result.parse_error,
        meta_json={
            "original_filename": file.filename,
            "parse_parser": parse_parser,
            "parse_error": parse_result.parse_error,
        },
    )
    if document.parse_status == "success":
        parse_job_status = "success"
        parse_job_progress = 100
    elif document.parse_status == "failed":
        parse_job_status = "failed"
        parse_job_progress = 100
    else:
        parse_job_status = "queued"
        parse_job_progress = 0
    create_job(
        db,
        project_id=project.id,
        job_type="parse",
        status=parse_job_status,
        progress=parse_job_progress,
        request_json={"document_id": str(document.id)},
        result_json={
            "parse_status": document.parse_status,
            "parse_parser": parse_parser,
            "parse_error": document.parse_error,
        },
        error_message=document.parse_error if parse_job_status == "failed" else None,
    )
    return ApiResponse(data=DocumentCreateResponse(document_id=document.id, parse_status=document.parse_status))


@router.get("/{project_id}/documents/{document_id}/download")
async def download_document_endpoint(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    document = get_document(db, project_id, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="document not found")
    path = Path(document.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="stored file not found")
    filename = (
        document.meta_json.get("original_filename")
        or document.meta_json.get("storage_filename")
        or document.name
        or path.name
    )
    return FileResponse(
        path=path,
        media_type=_resolve_document_content_type(document.file_type),
        filename=filename,
        headers={"Content-Disposition": _content_disposition("attachment", filename)},
    )


@router.get("/{project_id}/documents/{document_id}/preview")
async def preview_document_endpoint(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    mode: str = Query(default="inline"),
    db: Session = Depends(get_db),
):
    document = get_document(db, project_id, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="document not found")
    path = Path(document.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="stored file not found")
    content_type = _resolve_document_content_type(document.file_type)
    if document.file_type.lower() in _TEXT_PREVIEW_FILE_TYPES:
        content = document.content_text if document.content_text is not None else path.read_text(encoding="utf-8")
        return PlainTextResponse(content=content, media_type=content_type)
    disposition = "inline" if mode != "download" else "attachment"
    return FileResponse(
        path=path,
        media_type=content_type,
        filename=path.name,
        headers={"Content-Disposition": _content_disposition(disposition, path.name)},
    )


@router.delete("/{project_id}/documents/{document_id}", response_model=ApiResponse[dict[str, str]])
async def delete_document_endpoint(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    document = get_document(db, project_id, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="document not found")
    path = Path(document.storage_path)
    delete_document(db, document)
    try:
        if path.exists():
            path.unlink(missing_ok=True)
    except Exception:
        logger.warning("Failed to unlink document file for document_id=%s path=%s", document_id, path)
    return ApiResponse(data={"document_id": str(document_id), "status": "deleted"})


@router.post("/{project_id}/extract", response_model=ApiResponse[ExtractResponse])
async def extract_project_endpoint(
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
            mode=payload.mode,
            max_entities=payload.max_entities,
            max_relationships=payload.max_relationships,
            max_timeline_events=payload.max_timeline_events,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=ExtractResponse(**result))


@router.post("/{project_id}/extract/stream")
async def extract_project_stream_endpoint(
    project_id: uuid.UUID,
    payload: ExtractRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """SSE：按 LLM 批次推送当前合并图谱，结束后写库并发送 done。"""

    async def event_source():
        pid = str(project_id)
        register_operation(pid)
        service = ExtractionService(db)
        try:
            for chunk in service.iter_extract_stream(
                project_id=project_id,
                document_ids=payload.document_ids,
                provider=payload.provider,
                mode=payload.mode,
                max_entities=payload.max_entities,
                max_relationships=payload.max_relationships,
                max_timeline_events=payload.max_timeline_events,
                is_cancelled_cb=make_is_cancelled_cb(pid),
            ):
                yield f"data: {json.dumps(chunk, ensure_ascii=False, default=str)}\n\n"
        except NotImplementedError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)}, ensure_ascii=False)}\n\n"
        except ValueError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)}, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': f'{type(exc).__name__}: {exc}'}, ensure_ascii=False)}\n\n"
        finally:
            unregister_operation(pid)

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{project_id}/entities", response_model=ApiResponse[list[EntityItem]])
async def list_entities_endpoint(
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
async def get_graph_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphResponse]:
    service = GraphService(db)
    try:
        graph = service.get_graph(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=graph)


@router.post("/{project_id}/graph/sync", response_model=ApiResponse[GraphResponse])
async def sync_graph_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphResponse]:
    service = GraphService(db)
    try:
        graph = service.sync_project_graph(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=graph)


@router.post("/{project_id}/graph/nodes", response_model=ApiResponse[GraphNode])
async def create_graph_node_endpoint(
    project_id: uuid.UUID,
    payload: GraphNodeCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphNode]:
    service = GraphService(db)
    try:
        node = service.create_node(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=node)


@router.patch("/{project_id}/graph/nodes/{node_id}", response_model=ApiResponse[GraphNode])
async def update_graph_node_endpoint(
    project_id: uuid.UUID,
    node_id: str,
    payload: GraphNodeUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphNode]:
    service = GraphService(db)
    try:
        node = service.update_node(project_id, node_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=node)


@router.delete("/{project_id}/graph/nodes/{node_id}", response_model=ApiResponse[dict[str, str]])
async def delete_graph_node_endpoint(
    project_id: uuid.UUID,
    node_id: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = GraphService(db)
    try:
        service.delete_node(project_id, node_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data={"node_id": node_id, "status": "deleted"})


@router.post("/{project_id}/graph/edges", response_model=ApiResponse[GraphEdge])
async def create_graph_edge_endpoint(
    project_id: uuid.UUID,
    payload: GraphEdgeCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphEdge]:
    service = GraphService(db)
    try:
        edge = service.create_edge(project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=edge)


@router.patch("/{project_id}/graph/edges/{edge_id}", response_model=ApiResponse[GraphEdge])
async def update_graph_edge_endpoint(
    project_id: uuid.UUID,
    edge_id: str,
    payload: GraphEdgeUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[GraphEdge]:
    service = GraphService(db)
    try:
        edge = service.update_edge(project_id, edge_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=edge)


@router.delete("/{project_id}/graph/edges/{edge_id}", response_model=ApiResponse[dict[str, str]])
async def delete_graph_edge_endpoint(
    project_id: uuid.UUID,
    edge_id: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = GraphService(db)
    try:
        service.delete_edge(project_id, edge_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data={"edge_id": edge_id, "status": "deleted"})


@router.get("/{project_id}/simulations/{run_id}/graph", response_model=ApiResponse[GraphResponse])
async def get_simulation_graph_endpoint(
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
async def get_simulation_round_graph_endpoint(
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


@router.get("/{project_id}/simulations/{run_id}/graph/diff", response_model=ApiResponse[dict])
async def get_simulation_graph_diff_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    from_round: int = Query(ge=0),
    to_round: int = Query(ge=0),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    if from_round >= to_round:
        raise HTTPException(status_code=400, detail="from_round must be less than to_round")
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    run = get_simulation_run(db, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="simulation run not found")
    service = SimulationGraphService(db)
    try:
        diff = service.get_graph_diff(project_id, run_id, from_round, to_round)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=diff)


@router.get("/{project_id}/timeline", response_model=ApiResponse[list[TimelineEventItem]])
async def get_timeline_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[TimelineEventItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    timeline = [TimelineEventItem.model_validate(item) for item in list_timeline_events(db, project_id)]
    return ApiResponse(data=timeline)


@router.post("/{project_id}/agents/init", response_model=ApiResponse[AgentInitResponse])
async def init_agents_endpoint(
    project_id: uuid.UUID,
    payload: AgentInitRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentInitResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = AgentInitializationService(db)
    try:
        result = service.run(
            project_id=project_id,
            provider=payload.provider,
            mode=payload.mode,
            max_agents=payload.max_agents,
            is_cancelled_cb=make_is_cancelled_cb(str(project_id)),
        )
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if result.get("cancelled"):
        return ApiResponse(data=AgentInitResponse(agent_count=0, provider="llm", roles=[]))
    return ApiResponse(data=AgentInitResponse(**result))


@router.get("/{project_id}/agents", response_model=ApiResponse[list[AgentItem]])
async def list_agents_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[AgentItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    items = [AgentItem.model_validate(item) for item in list_agents(db, project_id)]
    return ApiResponse(data=items)


@router.get("/{project_id}/agents/{agent_id}", response_model=ApiResponse[AgentDetailResponse])
async def get_agent_detail_endpoint(
    project_id: uuid.UUID,
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentDetailResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_agent_detail(project_id, agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(
        data=AgentDetailResponse(
            agent=AgentItem.model_validate(detail["agent"]),
            entity_name=detail["entity_name"],
            latest_state=detail["latest_state"],
            memory_view=detail["memory_view"],
            beliefs_view=detail["beliefs_view"],
            trajectory=detail["trajectory"],
        )
    )


@router.get("/{project_id}/agents/{agent_id}/memory", response_model=ApiResponse[AgentMemoryResponse])
async def get_agent_memory_endpoint(
    project_id: uuid.UUID,
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentMemoryResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_agent_memory(project_id, agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=AgentMemoryResponse(**detail))


@router.get("/{project_id}/agents/{agent_id}/sessions", response_model=ApiResponse[AgentSessionsResponse])
async def get_agent_sessions_endpoint(
    project_id: uuid.UUID,
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentSessionsResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_agent_sessions(project_id, agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=AgentSessionsResponse(**detail))


@router.post("/{project_id}/graph/nodes/{node_id}/promote-to-agent", response_model=ApiResponse[AgentItem])
async def promote_graph_node_to_agent_endpoint(
    project_id: uuid.UUID,
    node_id: str,
    payload: AgentCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentItem]:
    service = GraphService(db)
    try:
        agent = service.promote_node_to_agent(project_id, node_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=AgentItem.model_validate(agent))


@router.post("/{project_id}/agents", response_model=ApiResponse[AgentItem])
async def create_agent_endpoint(
    project_id: uuid.UUID,
    payload: AgentCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentItem]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    agent = Agent(
        id=uuid.uuid4(),
        project_id=project_id,
        entity_id=payload.entity_id,
        role_type=payload.role_type,
        status=payload.status,
        goals_json=payload.goals_json,
        beliefs_json=payload.beliefs_json,
        traits_json=payload.traits_json,
        knowledge_scope_json=payload.knowledge_scope_json,
        relations_json=payload.relations_json,
        action_space_json=payload.action_space_json,
        persona_json=payload.persona_json,
        init_source=payload.init_source,
    )
    created = create_agent(db, agent)
    return ApiResponse(data=AgentItem.model_validate(created))


@router.patch("/{project_id}/agents/{agent_id}", response_model=ApiResponse[AgentItem])
async def update_agent_endpoint(
    project_id: uuid.UUID,
    agent_id: uuid.UUID,
    payload: AgentUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentItem]:
    agent = get_agent(db, project_id, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="agent not found")
    for field in (
        "role_type",
        "status",
        "goals_json",
        "beliefs_json",
        "traits_json",
        "knowledge_scope_json",
        "relations_json",
        "action_space_json",
        "persona_json",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(agent, field, value)
    updated = update_agent(db, agent)
    return ApiResponse(data=AgentItem.model_validate(updated))


@router.delete("/{project_id}/agents/{agent_id}", response_model=ApiResponse[dict[str, str]])
async def delete_agent_endpoint(
    project_id: uuid.UUID,
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    agent = get_agent(db, project_id, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="agent not found")
    delete_agent(db, agent)
    return ApiResponse(data={"agent_id": str(agent_id), "status": "deleted"})


@router.post("/{project_id}/simulations", response_model=ApiResponse[SimulationCreateResponse])
async def create_simulation_endpoint(
    project_id: uuid.UUID,
    payload: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationCreateResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        validated_rounds = _validated_rounds(payload.max_rounds)
        result = service.run(
            project_id=project_id,
            run_name=payload.run_name,
            max_rounds=validated_rounds,
            provider=payload.provider,
            mode=payload.mode,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
    return ApiResponse(data=SimulationCreateResponse(**result))


@router.get("/{project_id}/simulations", response_model=ApiResponse[list[SimulationRunItem]])
async def list_simulations_endpoint(
    project_id: uuid.UUID,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ApiResponse[list[SimulationRunItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    runs, _has_more, _next_cursor = service.list_runs(project_id, cursor=cursor, limit=limit)
    return ApiResponse(data=[SimulationRunItem.model_validate(r) for r in runs])


@router.patch("/{project_id}/simulations/{run_id}", response_model=ApiResponse[SimulationRunItem])
async def update_simulation_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    payload: SimulationRunUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulationRunItem]:
    service = SimulationService(db)
    try:
        run = service.update_run(project_id, run_id, run_name=payload.run_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=SimulationRunItem.model_validate(run))


@router.delete("/{project_id}/simulations/{run_id}", response_model=ApiResponse[dict[str, str]])
async def delete_simulation_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = SimulationService(db)
    try:
        service.delete_run(project_id, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data={"run_id": str(run_id), "status": "deleted"})


@router.get("/{project_id}/simulations/{run_id}", response_model=ApiResponse[SimulationDetailResponse])
async def get_simulation_endpoint(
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
            scenario=detail.get("scenario"),
            round_summaries=list((detail["run"].summary_json or {}).get("round_summaries", [])),
        )
    )


@router.get("/{project_id}/simulations/{run_id}/rounds", response_model=ApiResponse[SimulationRoundsResponse])
async def list_simulation_rounds_endpoint(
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
            round_summaries=list((detail["run"].summary_json or {}).get("round_summaries", [])),
        )
    )


@router.get(
    "/{project_id}/simulations/{run_id}/rounds/{round_no}",
    response_model=ApiResponse[SimulationRoundDetailResponse],
)
async def get_simulation_round_endpoint(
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
            summary=next(
                (
                    item
                    for item in (detail["run"].summary_json or {}).get("round_summaries", [])
                    if item.get("round_no") == round_no
                ),
                None,
            ),
        )
    )


@router.get("/{project_id}/simulations/{run_id}/agent-interactions", response_model=ApiResponse[AgentInteractionsResponse])
async def get_agent_interactions_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[AgentInteractionsResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    service = SimulationService(db)
    try:
        detail = service.get_agent_interactions(project_id, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=AgentInteractionsResponse(**detail))


@router.post("/{project_id}/simulations/stream")
async def stream_simulation_endpoint(
    project_id: uuid.UUID,
    payload: SimulationCreateRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    import queue as queue_mod
    import threading

    result_queue: queue_mod.Queue = queue_mod.Queue()

    def _worker() -> None:
        worker_db = SessionLocal()
        pid = str(project_id)
        register_operation(pid)
        try:
            service = SimulationService(worker_db)
            validated_rounds = _validated_rounds(payload.max_rounds)
            result_queue.put({"type": "simulation_started", "project_id": str(project_id)})
            result = service.run(
                project_id=project_id,
                run_name=payload.run_name,
                max_rounds=validated_rounds,
                provider=payload.provider,
                mode=payload.mode,
                event_callback=lambda msg: result_queue.put(msg),
                is_cancelled_cb=make_is_cancelled_cb(pid),
            )
            if result.get("cancelled"):
                cancelled = {
                    "type": "simulation_cancelled",
                    "project_id": str(project_id),
                    "partial_run_id": str(result.get("run_id", "")),
                    "partial_rounds": result.get("current_round", 0),
                }
                result_queue.put(cancelled)
                result_queue.put(
                    {
                        "type": "simulation_result",
                        "result": {
                            "run_id": str(result["run_id"]),
                            **{k: v for k, v in result.items() if k != "run_id"},
                        },
                    }
                )
            else:
                result_queue.put(
                    {
                        "type": "simulation_result",
                        "result": {
                            "run_id": str(result["run_id"]),
                            **{k: v for k, v in result.items() if k != "run_id"},
                        },
                    }
                )
        except NotImplementedError as exc:
            result_queue.put({"type": "error", "detail": str(exc), "status_code": 501})
        except ValueError as exc:
            result_queue.put({"type": "error", "detail": str(exc), "status_code": 400})
        except Exception as exc:  # pragma: no cover
            result_queue.put(
                {"type": "error", "detail": f"{type(exc).__name__}: {exc}", "status_code": 500}
            )
        finally:
            unregister_operation(pid)
            worker_db.close()
            result_queue.put(None)

    loop = asyncio.get_running_loop()
    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()

    async def event_stream():
        while True:
            item = await loop.run_in_executor(None, result_queue.get)
            if item is None:
                yield "event: end\ndata: {}\n\n"
                break
            event_type = item.get("type", "message")
            yield f"event: {event_type}\ndata: {json.dumps(item, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/{project_id}/interventions", response_model=ApiResponse[InterventionCreateResponse])
async def create_intervention_endpoint(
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
async def list_interventions_endpoint(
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
async def apply_intervention_endpoint(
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
async def list_branches_endpoint(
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
async def list_documents_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[DocumentItem]]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    documents = [DocumentItem.model_validate(item) for item in list_documents(db, project_id)]
    return ApiResponse(data=documents)


@router.get("/{project_id}/documents/{document_id}", response_model=ApiResponse[DocumentItem])
async def get_document_endpoint(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentItem]:
    document = get_document(db, project_id, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="document not found")
    return ApiResponse(data=DocumentItem.model_validate(document))


@router.post("/{project_id}/documents/import-demo", response_model=ApiResponse[DocumentCreateResponse])
async def import_demo_document_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentCreateResponse]:
    project = get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    if project.scenario_type != "case_reasoning":
        raise HTTPException(status_code=400, detail="demo documents are only available for case_reasoning")

    try:
        demo_payload = get_demo_document_payload("case_demo_001")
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
        request_json={"document_id": str(document.id), "demo_dataset_code": "case_demo_001"},
        result_json={"parse_status": document.parse_status},
    )
    return ApiResponse(data=DocumentCreateResponse(document_id=document.id, parse_status=document.parse_status))


@router.post("/{project_id}/reports", response_model=ApiResponse[ReportCreateResponse])
async def create_report_endpoint(
    project_id: uuid.UUID,
    payload: ReportCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ReportCreateResponse]:
    service = ReportService(db)
    try:
        result = service.create(project_id=project_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return ApiResponse(data=ReportCreateResponse(**result))


@router.get("/{project_id}/reports", response_model=ApiResponse[list[ReportItem]])
async def list_reports_endpoint(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[ReportItem]]:
    service = ReportService(db)
    try:
        items = service.list(project_id=project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=[ReportItem.model_validate(item) for item in items])


@router.get("/{project_id}/reports/{report_id}", response_model=ApiResponse[ReportItem])
async def get_report_endpoint(
    project_id: uuid.UUID,
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[ReportItem]:
    service = ReportService(db)
    try:
        item = service.get(project_id=project_id, report_id=report_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=ReportItem.model_validate(item))


@router.get("/{project_id}/reports/{report_id}/download")
async def download_report_endpoint(
    project_id: uuid.UUID,
    report_id: uuid.UUID,
    format: str = Query(default="md"),
    db: Session = Depends(get_db),
):
    service = ReportService(db)
    try:
        item = service.get(project_id=project_id, report_id=report_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    safe_title = item.title.replace("/", "-").replace("\\", "-").strip() or "report"
    if format == "json":
        filename = f"{safe_title}.json"
        return JSONResponse(
            content=item.report_json,
            headers={"Content-Disposition": _content_disposition("attachment", filename)},
        )
    if format == "pdf":
        pdf_bytes = ReportService(db).render_pdf(item.report_json, item.markdown_content or "")
        filename = f"{safe_title}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": _content_disposition("attachment", filename)},
        )
    filename = f"{safe_title}.md"
    return PlainTextResponse(
        content=item.markdown_content or "",
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": _content_disposition("attachment", filename)},
    )


@router.post("/{project_id}/reports/{report_id}/chat", response_model=ApiResponse[ReportChatResponse])
async def chat_report_endpoint(
    project_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportChatRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ReportChatResponse]:
    service = ReportService(db)
    try:
        result = service.chat(project_id=project_id, report_id=report_id, message=payload.message, mode=payload.mode)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=ReportChatResponse(**result))


@router.post("/{project_id}/reports/{report_id}/chat/stream")
async def chat_report_stream_endpoint(
    project_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportChatRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """SSE：`token` 增量输出回答文本，`done` 携带 citations（与同步 chat 对齐）。"""

    async def event_source():
        service = ReportService(db)
        try:
            for chunk in service.iter_chat_stream(
                project_id=project_id,
                report_id=report_id,
                message=payload.message,
                mode=payload.mode,
            ):
                yield f"data: {json.dumps(chunk, ensure_ascii=False, default=str)}\n\n"
        except ValueError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)}, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': f'{type(exc).__name__}: {exc}'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
