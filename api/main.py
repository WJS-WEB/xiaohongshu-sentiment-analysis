import atexit
import os
import shutil
from pathlib import Path

from fastapi import Depends, FastAPI, File, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from api.database import Base, create_database_engine, create_session_factory, default_database_url
from api.service import MAX_UPLOAD_SIZE, ServiceError, build_export, cancel_task, create_scrape_task, generate_report, get_analysis, get_report_path, import_task, list_comments, list_tasks, retry_task, task_detail, task_to_dict


class CreateScrapeTaskRequest(BaseModel):
    noteUrl: str = Field(min_length=1, max_length=2048)
    maxComments: int = Field(ge=1, le=1000)


def create_app(database_url=None, storage_root=None):
    app = FastAPI(title='小红书舆情分析 API', version='0.1.0')
    resolved_database_url = database_url or os.getenv('DATABASE_URL') or default_database_url()
    resolved_storage_root = Path(storage_root or os.getenv('STORAGE_ROOT') or Path(__file__).resolve().parents[1] / 'storage')
    resolved_storage_root.mkdir(parents=True, exist_ok=True)
    engine = create_database_engine(resolved_database_url)
    atexit.register(engine.dispose)
    session_factory = create_session_factory(engine)
    Base.metadata.create_all(engine)
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.storage_root = resolved_storage_root

    def get_session():
        with session_factory() as session:
            yield session

    @app.exception_handler(ServiceError)
    async def handle_service_error(request, exc):
        payload = {'code': exc.code, 'message': exc.message}
        if exc.details is not None:
            payload['details'] = exc.details
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request, exc):
        return JSONResponse(status_code=422, content={'code': 'VALIDATION_ERROR', 'message': '请求参数无效', 'details': exc.errors()})

    @app.post('/api/v1/tasks/import', status_code=201)
    async def upload_csv(file: UploadFile = File(...), session=Depends(get_session)):
        try:
            content = await file.read(MAX_UPLOAD_SIZE + 1)
            task = import_task(session, app.state.storage_root, file.filename, file.content_type, content)
            return task_to_dict(task)
        finally:
            await file.close()

    @app.post('/api/v1/tasks/scrape', status_code=201)
    def create_scrape(payload: CreateScrapeTaskRequest, session=Depends(get_session)):
        return task_to_dict(create_scrape_task(session, payload.noteUrl, payload.maxComments))

    @app.get('/api/v1/tasks')
    def tasks(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, alias='pageSize', ge=1, le=100),
        status: str | None = None,
        source_type: str | None = Query(None, alias='sourceType'),
        keyword: str | None = Query(None, max_length=100),
        session=Depends(get_session),
    ):
        return list_tasks(session, page, page_size, status, source_type, keyword)

    @app.get('/api/v1/tasks/{task_id}')
    def task(task_id: str, session=Depends(get_session)):
        return task_detail(session, task_id)

    @app.post('/api/v1/tasks/{task_id}/cancel')
    def cancel(task_id: str, session=Depends(get_session)):
        return task_to_dict(cancel_task(session, task_id))

    @app.post('/api/v1/tasks/{task_id}/retry')
    def retry(task_id: str, session=Depends(get_session)):
        return task_to_dict(retry_task(session, task_id))

    @app.get('/api/v1/tasks/{task_id}/analysis')
    def analysis(task_id: str, session=Depends(get_session)):
        return get_analysis(session, task_id)

    @app.get('/api/v1/tasks/{task_id}/comments')
    def comments(
        task_id: str,
        page: int = Query(1, ge=1),
        page_size: int = Query(20, alias='pageSize', ge=1, le=100),
        sentiment: str | None = Query(None, pattern='^(positive|negative|neutral)$'),
        keyword: str | None = Query(None, max_length=100),
        sort: str = Query('id_desc', pattern='^(id_desc|likes_desc)$'),
        session=Depends(get_session),
    ):
        return list_comments(session, task_id, page, page_size, sentiment, keyword, sort)

    @app.get('/api/v1/tasks/{task_id}/export.csv')
    def export_csv(task_id: str, session=Depends(get_session)):
        task, content = build_export(session, task_id)
        filename = f'{task.id}-comments.csv'
        return Response(
            content=content,
            media_type='text/csv; charset=utf-8',
            headers={'Content-Disposition': f'attachment; filename="{filename}"'},
        )

    @app.post('/api/v1/tasks/{task_id}/report')
    def create_report(task_id: str, session=Depends(get_session)):
        task, report_path = generate_report(session, app.state.storage_root, task_id)
        result = task_to_dict(task)
        result['reportSize'] = report_path.stat().st_size
        return result

    @app.get('/api/v1/tasks/{task_id}/report.pdf')
    def report_pdf(task_id: str, session=Depends(get_session)):
        report_path = get_report_path(session, task_id)
        return FileResponse(report_path, media_type='application/pdf', filename=f'{task_id}-report.pdf')

    @app.get('/api/v1/browser/status')
    def browser_status():
        candidates = [
            shutil.which('chrome'),
            shutil.which('google-chrome'),
            shutil.which('chromium'),
            Path(os.getenv('PROGRAMFILES', '')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.getenv('PROGRAMFILES(X86)', '')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.getenv('LOCALAPPDATA', '')) / 'Google/Chrome/Application/chrome.exe',
        ]
        browser_path = next((str(path) for path in candidates if path and Path(path).is_file()), None)
        return {
            'available': browser_path is not None,
            'browser': 'chrome' if browser_path else None,
            'message': 'Chrome 浏览器已就绪' if browser_path else '未检测到 Chrome 浏览器',
        }

    return app


app = create_app()
