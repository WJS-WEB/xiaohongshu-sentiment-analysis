from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base


class Task(Base):
    __tablename__ = 'tasks'
    __table_args__ = (Index('idx_tasks_status_created_at', 'status', 'created_at'),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_type: Mapped[str] = mapped_column(String, nullable=False)
    source_name: Mapped[str] = mapped_column(String, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    requested_comment_count: Mapped[int | None] = mapped_column(Integer)
    actual_comment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_code: Mapped[str | None] = mapped_column(String)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)
    comments: Mapped[list['Comment']] = relationship(cascade='all, delete-orphan')
    analysis_result: Mapped['AnalysisResult | None'] = relationship(cascade='all, delete-orphan')
    artifacts: Mapped[list['Artifact']] = relationship(cascade='all, delete-orphan')
    events: Mapped[list['TaskEvent']] = relationship(cascade='all, delete-orphan')


class Comment(Base):
    __tablename__ = 'comments'
    __table_args__ = (
        Index('idx_comments_task_id', 'task_id'),
        Index('idx_comments_task_sentiment', 'task_id', 'sentiment'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False)
    username: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    published_at_text: Mapped[str] = mapped_column(String, nullable=False, default='')
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sentiment: Mapped[str] = mapped_column(String, nullable=False)
    scraped_at: Mapped[str | None] = mapped_column(String)


class AnalysisResult(Base):
    __tablename__ = 'analysis_results'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False, unique=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    engine_version: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Artifact(Base):
    __tablename__ = 'artifacts'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class TaskEvent(Base):
    __tablename__ = 'task_events'
    __table_args__ = (Index('idx_events_task_created_at', 'task_id', 'created_at'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False)
    stage: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
