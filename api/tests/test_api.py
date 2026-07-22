import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select

from api.main import create_app
from api.models import Artifact, Task
from api.worker import DatabaseWorker
from report_generator import ReportGenerator
from sentiment_analyzer import SentimentAnalyzer


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        app = create_app(f"sqlite:///{(root / 'test.db').as_posix()}", root / 'storage')
        self.engine = app.state.engine
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def import_csv(self):
        content = (
            '\ufeff序号,用户名,评论内容,发布时间,点赞数,爬取时间\n'
            '1,小王,很好用推荐,1小时前,1.2万,2026-01-01 10:00:00\n'
            '2,小李,太差了很失望,昨天,2k,2026-01-01 10:01:00\n'
            '3,=危险,普通评论,刚刚,赞,2026-01-01 10:02:00\n'
        ).encode('utf-8')
        return self.client.post('/api/v1/tasks/import', files={'file': ('comments.csv', io.BytesIO(content), 'text/csv')})

    def test_import_list_detail_analysis_comments_and_export(self):
        response = self.import_csv()
        self.assertEqual(response.status_code, 201)
        task = response.json()
        self.assertEqual(task['status'], 'completed')
        self.assertEqual(task['commentCount'], 3)

        listed = self.client.get('/api/v1/tasks', params={'pageSize': 1}).json()
        self.assertEqual(listed['total'], 1)
        self.assertEqual(listed['items'][0]['id'], task['id'])

        detail = self.client.get(f"/api/v1/tasks/{task['id']}").json()
        self.assertEqual(detail['events'][0]['progress'], 100)

        analysis = self.client.get(f"/api/v1/tasks/{task['id']}/analysis").json()
        self.assertEqual(analysis['statistics']['totalLikes'], 14000)
        self.assertEqual(analysis['sentiment']['positiveCount'], 1)
        self.assertEqual(analysis['sentiment']['negativeCount'], 1)

        comments = self.client.get(
            f"/api/v1/tasks/{task['id']}/comments",
            params={'sentiment': 'negative', 'sort': 'likes_desc'},
        ).json()
        self.assertEqual(comments['total'], 1)
        self.assertEqual(comments['items'][0]['likeCount'], 2000)

        exported = self.client.get(f"/api/v1/tasks/{task['id']}/export.csv")
        self.assertEqual(exported.status_code, 200)
        self.assertTrue(exported.content.startswith(b'\xef\xbb\xbf'))
        self.assertIn("'=危险", exported.content.decode('utf-8-sig'))

    def test_rejects_invalid_upload_without_creating_task(self):
        response = self.client.post(
            '/api/v1/tasks/import',
            files={'file': ('comments.csv', '用户名,评论内容\n小王,测试'.encode('utf-8'), 'text/csv')},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'INVALID_CSV')
        self.assertEqual(self.client.get('/api/v1/tasks').json()['total'], 0)

    def test_not_found_uses_unified_error(self):
        response = self.client.get('/api/v1/tasks/not-found')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {'code': 'TASK_NOT_FOUND', 'message': '任务不存在'})

    def test_scrape_cancel_retry_and_browser_status(self):
        invalid = self.client.post('/api/v1/tasks/scrape', json={'noteUrl': 'https://example.com/explore/1', 'maxComments': 10})
        self.assertEqual(invalid.status_code, 400)
        response = self.client.post(
            '/api/v1/tasks/scrape',
            json={'noteUrl': 'https://www.xiaohongshu.com/explore/abc123', 'maxComments': 10},
        )
        self.assertEqual(response.status_code, 201)
        task_id = response.json()['id']
        detail = self.client.get(f'/api/v1/tasks/{task_id}').json()
        self.assertEqual(detail['sourceUrl'], 'https://www.xiaohongshu.com/explore/abc123')
        self.assertEqual(detail['requestedCommentCount'], 10)
        cancelled = self.client.post(f'/api/v1/tasks/{task_id}/cancel')
        self.assertEqual(cancelled.json()['status'], 'cancelled')
        retried = self.client.post(f'/api/v1/tasks/{task_id}/retry')
        self.assertEqual(retried.json()['status'], 'pending')
        browser = self.client.get('/api/v1/browser/status')
        self.assertEqual(browser.status_code, 200)
        self.assertIn('available', browser.json())

    def test_report_generation_and_download_escape_special_text(self):
        response = self.import_csv()
        task_id = response.json()['id']
        with self.engine.begin() as connection:
            connection.exec_driver_sql("UPDATE comments SET username = '<用户&>', content = '含有 <tag> & 特殊字符' WHERE task_id = ?", (task_id,))
            stored = connection.exec_driver_sql('SELECT result_json FROM analysis_results WHERE task_id = ?', (task_id,)).fetchone()
            result = json.loads(stored[0])
            result['热门评论'][0]['用户名'] = '<用户&>'
            result['热门评论'][0]['评论内容'] = '含有 <tag> & 特殊字符'
            connection.exec_driver_sql('UPDATE analysis_results SET result_json = ? WHERE task_id = ?', (json.dumps(result, ensure_ascii=False), task_id))
        generated = self.client.post(f'/api/v1/tasks/{task_id}/report')
        self.assertEqual(generated.status_code, 200)
        downloaded = self.client.get(f'/api/v1/tasks/{task_id}/report.pdf')
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.headers['content-type'], 'application/pdf')
        self.assertTrue(downloaded.content.startswith(b'%PDF'))


class FakeScraper:
    closed = False

    def scrape_comments(self, note_url, max_comments):
        return [
            {'序号': 1, '用户名': '用户A', '评论内容': '很好用推荐', '发布时间': '刚刚', '点赞数': '12', '爬取时间': '2026-01-01'},
            {'序号': 2, '用户名': '用户B', '评论内容': '太差了', '发布时间': '昨天', '点赞数': '3', '爬取时间': '2026-01-01'},
        ]

    def close(self):
        self.closed = True


class WorkerTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.app = create_app(f"sqlite:///{(root / 'test.db').as_posix()}", root / 'storage')
        self.client = TestClient(self.app)
        response = self.client.post(
            '/api/v1/tasks/scrape',
            json={'noteUrl': 'https://www.xiaohongshu.com/explore/worker123', 'maxComments': 2},
        )
        self.task_id = response.json()['id']
        self.fake_scraper = FakeScraper()

    def tearDown(self):
        self.client.close()
        self.app.state.engine.dispose()
        self.temp_dir.cleanup()

    def test_worker_claims_database_task_and_persists_results(self):
        worker = DatabaseWorker(self.app.state.session_factory, self.app.state.storage_root, lambda: self.fake_scraper)
        self.assertTrue(worker.run_once())
        with self.app.state.session_factory() as session:
            task = session.get(Task, self.task_id)
            self.assertEqual(task.status, 'completed')
            self.assertEqual(task.actual_comment_count, 2)
            artifact_types = set(session.scalars(select(Artifact.artifact_type).where(Artifact.task_id == self.task_id)).all())
            self.assertEqual(artifact_types, {'source_csv', 'report_pdf'})
        self.assertTrue(self.fake_scraper.closed)
        self.assertEqual(self.client.get(f'/api/v1/tasks/{self.task_id}/analysis').status_code, 200)

    def test_worker_recovers_interrupted_task(self):
        with self.app.state.session_factory() as session:
            task = session.get(Task, self.task_id)
            task.status = 'analyzing'
            task.progress = 65
            session.commit()
        worker = DatabaseWorker(self.app.state.session_factory, self.app.state.storage_root, lambda: self.fake_scraper)
        self.assertEqual(worker.recover_interrupted_tasks(), 1)
        with self.app.state.session_factory() as session:
            task = session.get(Task, self.task_id)
            self.assertEqual(task.status, 'pending')
            self.assertEqual(task.progress, 0)
        self.assertTrue(worker.run_once())
        with self.app.state.session_factory() as session:
            task = session.get(Task, self.task_id)
            self.assertEqual(task.status, 'completed')


class PdfTestCase(unittest.TestCase):
    def test_uses_portable_font_fallback(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / 'report.pdf'
            result = {
                '基础统计': {'总评论数': 1, '用户数': 1, '总点赞数': 0, '平均点赞数': 0, '最高点赞数': 0, '平均评论长度': 8},
                '情感分析': {'正面评论数': 0, '负面评论数': 0, '中性评论数': 1, '正面占比': '0%', '负面占比': '0%', '中性占比': '100%'},
                '关键词': [],
                '热门评论': [{'用户名': '<用户&>', '评论内容': '<script>& 测试', '点赞数': 0, '发布时间': '刚刚'}],
                '活跃用户': [],
            }
            with patch('report_generator.os.path.exists', return_value=False):
                generator = ReportGenerator(result, str(output))
                self.assertEqual(generator.font_name, 'STSong-Light')
                self.assertTrue(generator.generate())
            self.assertTrue(output.read_bytes().startswith(b'%PDF'))


class AnalyzerBoundaryTestCase(unittest.TestCase):
    def test_like_count_units_and_empty_content(self):
        analyzer = SentimentAnalyzer()
        self.assertEqual(analyzer._parse_likes('1.5万'), 15000)
        self.assertEqual(analyzer._parse_likes('2.5k'), 2500)
        self.assertEqual(analyzer._parse_likes('3千'), 3000)
        self.assertEqual(analyzer._parse_likes('赞'), 0)


if __name__ == '__main__':
    unittest.main()
