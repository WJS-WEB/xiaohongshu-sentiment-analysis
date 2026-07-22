import csv
import json
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import delete, select, update

from api.database import create_database_engine, create_session_factory, default_database_url
from api.models import AnalysisResult, Artifact, Comment, Task, TaskEvent
from api.service import SENTIMENT_TO_API, generate_report, utc_now
from safety import safe_csv_cell
from sentiment_analyzer import SentimentAnalyzer
from xhs_scraper import XHSCommentScraper


class DatabaseWorker:
    def __init__(self, session_factory, storage_root, scraper_factory=None):
        self.session_factory = session_factory
        self.storage_root = Path(storage_root)
        profile_dir = self.storage_root / 'browser-profile'
        self.scraper_factory = scraper_factory or (lambda: XHSCommentScraper(headless=False, profile_dir=profile_dir))

    def run_once(self):
        task_id = self._claim_task()
        if task_id is None:
            return False
        self._process(task_id)
        return True

    def run_forever(self, poll_interval=2):
        poll_interval = max(0.5, min(float(poll_interval), 60.0))
        self.recover_interrupted_tasks()
        while True:
            if not self.run_once():
                time.sleep(poll_interval)

    def recover_interrupted_tasks(self):
        interrupted_statuses = {'waiting_login', 'scraping', 'analyzing', 'reporting'}
        with self.session_factory() as session:
            tasks = session.scalars(select(Task).where(Task.status.in_(interrupted_statuses))).all()
            now = utc_now()
            for task in tasks:
                previous_status = task.status
                task.status = 'pending'
                task.progress = 0
                task.error_code = None
                task.error_message = None
                task.updated_at = now
                session.add(TaskEvent(
                    task_id=task.id,
                    stage='pending',
                    message=f'检测到 Worker 中断，已从 {previous_status} 阶段恢复任务',
                    progress=0,
                    created_at=now,
                ))
            session.commit()
            return len(tasks)

    def _claim_task(self):
        with self.session_factory() as session:
            task_id = session.scalar(select(Task.id).where(Task.status == 'pending').order_by(Task.created_at).limit(1))
            if task_id is None:
                return None
            now = utc_now()
            claimed = session.execute(
                update(Task)
                .where(Task.id == task_id, Task.status == 'pending')
                .values(status='waiting_login', progress=5, updated_at=now)
            )
            if claimed.rowcount != 1:
                session.rollback()
                return None
            session.add(TaskEvent(task_id=task_id, stage='waiting_login', message='Worker 已领取任务，请在浏览器中完成登录', progress=5, created_at=now))
            session.commit()
            return task_id

    def _process(self, task_id):
        scraper = None
        try:
            with self.session_factory() as session:
                task = session.get(Task, task_id)
                if task is None or task.status == 'cancelled':
                    return
                scraper = self.scraper_factory()
                self._set_stage(session, task, 'scraping', 15, '开始采集小红书评论')
                comments = scraper.scrape_comments(task.source_url, max_comments=task.requested_comment_count or 100)
                session.refresh(task)
                if task.status == 'cancelled':
                    return
                comments = list(comments or [])[:task.requested_comment_count or 100]
                if not comments:
                    raise ValueError('未采集到有效评论')
                self._set_stage(session, task, 'analyzing', 65, f'已采集 {len(comments)} 条评论，开始分析')
                dataframe = pd.DataFrame(comments)
                analyzer = SentimentAnalyzer(dataframe=dataframe)
                result = analyzer.run_full_analysis()
                if result is None:
                    raise ValueError(analyzer.last_error or '评论分析失败')
                session.refresh(task)
                if task.status == 'cancelled':
                    return
                self._replace_results(session, task, analyzer, result)
                generate_report(session, self.storage_root, task.id)
        except Exception as exc:
            with self.session_factory() as session:
                task = session.get(Task, task_id)
                if task is not None and task.status != 'cancelled':
                    now = utc_now()
                    task.status = 'failed'
                    task.error_code = 'WORKER_FAILED'
                    task.error_message = self._public_error_message(exc)
                    task.updated_at = now
                    session.add(TaskEvent(task_id=task.id, stage='failed', message=task.error_message, progress=task.progress, created_at=now))
                    session.commit()
        finally:
            if scraper is not None:
                try:
                    scraper.close()
                except Exception:
                    pass

    def _public_error_message(self, exc):
        if isinstance(exc, ValueError):
            message = str(exc).strip()
            if message in {'未采集到有效评论', '评论分析失败'} or message.startswith('CSV '):
                return message[:200]
        return '采集任务执行失败，请检查链接、登录状态或稍后重试'

    def _set_stage(self, session, task, status, progress, message):
        now = utc_now()
        task.status = status
        task.progress = progress
        task.updated_at = now
        session.add(TaskEvent(task_id=task.id, stage=status, message=message, progress=progress, created_at=now))
        session.commit()

    def _replace_results(self, session, task, analyzer, result):
        task_dir = self.storage_root / 'tasks' / task.id
        task_dir.mkdir(parents=True, exist_ok=True)
        source_path = task_dir / 'source.csv'
        analyzer.df.map(safe_csv_cell).to_csv(
            source_path,
            index=False,
            encoding='utf-8-sig',
            quoting=csv.QUOTE_MINIMAL,
        )
        session.execute(delete(Comment).where(Comment.task_id == task.id))
        session.execute(delete(AnalysisResult).where(AnalysisResult.task_id == task.id))
        for _, row in analyzer.df.iterrows():
            session.add(Comment(
                task_id=task.id,
                username=str(row['用户名'] or '匿名用户'),
                content=str(row['评论内容']),
                published_at_text=str(row['发布时间']),
                like_count=analyzer._parse_likes(row['点赞数']),
                sentiment=SENTIMENT_TO_API[row['情感倾向']],
                scraped_at=str(row.get('爬取时间', '')) or None,
            ))
        now = utc_now()
        session.add(AnalysisResult(task_id=task.id, result_json=json.dumps(result, ensure_ascii=False), engine_version='rules-v1', created_at=now))
        artifact = session.scalar(select(Artifact).where(Artifact.task_id == task.id, Artifact.artifact_type == 'source_csv'))
        if artifact is None:
            artifact = Artifact(task_id=task.id, artifact_type='source_csv', file_path=str(source_path), file_size=0, created_at=now)
            session.add(artifact)
        artifact.file_path = str(source_path)
        artifact.file_size = source_path.stat().st_size
        artifact.created_at = now
        task.actual_comment_count = len(analyzer.df)
        task.updated_at = now
        session.commit()


def main():
    database_url = default_database_url()
    engine = create_database_engine(database_url)
    worker = DatabaseWorker(create_session_factory(engine), Path(__file__).resolve().parents[1] / 'storage')
    try:
        worker.run_forever()
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
