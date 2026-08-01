import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy import select

from api.main import create_app
from api.models import Artifact, Task
from api.worker import DatabaseWorker
from report_generator import ReportGenerator
from safety import safe_csv_cell, validate_xhs_note_url, validate_xhs_page_url
from sentiment_analyzer import SentimentAnalyzer
from xhs_scraper import XHSCommentScraper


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
        with self.engine.begin() as connection:
            source_path = connection.exec_driver_sql(
                "SELECT file_path FROM artifacts WHERE task_id = ? AND artifact_type = 'source_csv'",
                (task['id'],),
            ).scalar_one()
        self.assertIn("'=危险", Path(source_path).read_text(encoding='utf-8-sig'))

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
        self.assertNotIn('browserPath', browser.json())

    def test_rejects_unsafe_scrape_urls_and_throttles_creation(self):
        invalid_urls = [
            'http://www.xiaohongshu.com/explore/abc',
            'https://evil.xiaohongshu.com/explore/abc',
            'https://www.xiaohongshu.com.evil.example/explore/abc',
            'https://user@www.xiaohongshu.com/explore/abc',
            'https://www.xiaohongshu.com:444/explore/abc',
            'https://www.xiaohongshu.com/explore/abc/extra',
        ]
        for url in invalid_urls:
            response = self.client.post('/api/v1/tasks/scrape', json={'noteUrl': url, 'maxComments': 10})
            self.assertEqual(response.status_code, 400, url)
        first = self.client.post(
            '/api/v1/tasks/scrape',
            json={'noteUrl': 'https://www.xiaohongshu.com/explore/first', 'maxComments': 10},
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            '/api/v1/tasks/scrape',
            json={'noteUrl': 'https://www.xiaohongshu.com/explore/second', 'maxComments': 10},
        )
        self.assertEqual(second.status_code, 429)
        self.assertEqual(second.json()['code'], 'TASK_CREATION_THROTTLED')
        over_limit = self.client.post(
            '/api/v1/tasks/scrape',
            json={'noteUrl': 'https://www.xiaohongshu.com/explore/large', 'maxComments': 1001},
        )
        self.assertEqual(over_limit.status_code, 422)

    def test_rejects_new_scrape_when_active_task_limit_is_reached(self):
        with patch('api.service.MAX_ACTIVE_SCRAPE_TASKS', 0):
            response = self.client.post(
                '/api/v1/tasks/scrape',
                json={'noteUrl': 'https://www.xiaohongshu.com/explore/limited', 'maxComments': 10},
            )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()['code'], 'TOO_MANY_ACTIVE_TASKS')

    def test_upload_limits_rows_fields_and_size(self):
        oversized = b'x' * (10 * 1024 * 1024 + 1)
        response = self.client.post('/api/v1/tasks/import', files={'file': ('large.csv', oversized, 'text/csv')})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()['code'], 'FILE_TOO_LARGE')
        long_cell = ('用户名,评论内容,发布时间,点赞数\n用户,' + '字' * 10001 + ',刚刚,1').encode('utf-8')
        response = self.client.post('/api/v1/tasks/import', files={'file': ('long.csv', long_cell, 'text/csv')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'FIELD_TOO_LONG')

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


class FailingScraper(FakeScraper):
    def scrape_comments(self, note_url, max_comments):
        raise RuntimeError('C:\\secret\\driver.exe token=private')

    def close(self):
        self.closed = True
        raise RuntimeError('close failed')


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

    def test_worker_redacts_internal_errors_and_tolerates_close_failure(self):
        failing = FailingScraper()
        worker = DatabaseWorker(self.app.state.session_factory, self.app.state.storage_root, lambda: failing)
        self.assertTrue(worker.run_once())
        with self.app.state.session_factory() as session:
            task = session.get(Task, self.task_id)
            self.assertEqual(task.status, 'failed')
            self.assertEqual(task.error_message, '采集任务执行失败，请检查链接、登录状态或稍后重试')
            self.assertNotIn('secret', task.error_message)
        self.assertTrue(failing.closed)


class SafetyTestCase(unittest.TestCase):
    def test_url_validation_and_formula_sanitizing(self):
        valid_urls = [
            'https://www.xiaohongshu.com/explore/abc123',
            'https://xiaohongshu.com/discovery/item/abc123?xsec_token=test',
        ]
        for url in valid_urls:
            self.assertEqual(validate_xhs_note_url(url), url)
        self.assertEqual(validate_xhs_page_url('https://www.xiaohongshu.com/login'), 'https://www.xiaohongshu.com/login')
        self.assertEqual(safe_csv_cell('=1+1'), "'=1+1")
        self.assertEqual(safe_csv_cell('普通文本'), '普通文本')

    def test_scraper_disables_debug_dump_by_default_and_releases_driver(self):
        scraper = XHSCommentScraper()
        scraper.driver = Mock()
        scraper.driver.find_elements.return_value = []
        with tempfile.TemporaryDirectory() as temp_dir:
            debug_path = Path(temp_dir) / 'debug.html'
            with patch.object(scraper, 'debug_page_path', None):
                scraper._parse_comments()
            self.assertFalse(debug_path.exists())
        driver = scraper.driver
        scraper.close()
        driver.quit.assert_called_once_with()
        self.assertIsNone(scraper.driver)

    def test_scraper_csv_export_sanitizes_formulas_and_caps_rows(self):
        scraper = XHSCommentScraper()
        scraper.comments = [
            {'序号': index, '用户名': '=危险', '评论内容': '+执行', '发布时间': '-1', '点赞数': '@cmd', '爬取时间': '现在'}
            for index in range(1, scraper.MAX_COMMENTS + 2)
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / 'comments.csv'
            scraper.save_to_csv(output)
            lines = output.read_text(encoding='utf-8-sig').splitlines()
        self.assertEqual(len(lines), scraper.MAX_COMMENTS + 1)
        self.assertIn("'=危险", lines[1])

    def test_scraper_clicks_dynamic_reply_buttons_inside_container(self):
        scraper = XHSCommentScraper()
        driver = Mock()
        container = Mock()
        scroll_target = Mock()
        button = Mock()
        button.is_displayed.return_value = True
        button.is_enabled.return_value = True
        driver.current_url = 'https://www.xiaohongshu.com/explore/abc'
        driver.execute_script.side_effect = lambda script, *args: 'complete' if 'document.readyState' in script else scroll_target if 'getComputedStyle' in script else None
        driver.find_element.return_value = container
        driver.find_elements.return_value = []
        button.text = '查看全部 12 条回复'
        button.get_attribute.side_effect = lambda name: None
        container.find_elements.side_effect = [[button], []]
        scraper.driver = driver
        with patch('xhs_scraper.time.sleep'), patch.object(scraper, '_parse_comments'):
            scraper.scrape_comments('https://www.xiaohongshu.com/explore/abc', max_comments=1, wait_for_login=0)
        container.find_elements.assert_called()
        xpath = container.find_elements.call_args_list[0].args[1]
        self.assertIn("contains(@class, 'show-more')", xpath)
        driver.execute_script.assert_any_call('arguments[0].click();', button)

    def test_scraper_reply_button_matching_supports_text_variants(self):
        scraper = XHSCommentScraper()
        scraper.driver = Mock()
        container = Mock()
        buttons = []
        for text in ['展开 3 条回复', '查看全部 12 条回复', '还有 5 条回复', '展开更多评论']:
            button = Mock()
            button.text = text
            button.is_displayed.return_value = True
            button.is_enabled.return_value = True
            button.get_attribute.side_effect = lambda name: None
            button.find_element.side_effect = Exception('no owner')
            buttons.append(button)
        ignored = Mock()
        ignored.text = '回复作者'
        ignored.is_displayed.return_value = True
        ignored.is_enabled.return_value = True
        ignored.get_attribute.side_effect = lambda name: None
        ignored.find_element.side_effect = Exception('no owner')
        container.find_elements.return_value = buttons + [ignored]
        matches = scraper._find_reply_buttons(container, {})
        self.assertEqual(len(matches), 4)

    def test_scraper_expands_more_than_five_reply_buttons(self):
        scraper = XHSCommentScraper()
        scraper.driver = Mock()
        container = Mock()
        buttons = []
        for index in range(8):
            button = Mock()
            button.text = f'展开 {index + 1} 条回复'
            button.is_displayed.return_value = True
            button.is_enabled.return_value = True
            button.get_attribute.side_effect = lambda name: None
            button.find_element.side_effect = Exception('no owner')
            button.find_element.side_effect = Exception('no owner')
            buttons.append(button)
        container.find_elements.side_effect = [buttons, []]
        with patch('xhs_scraper.time.sleep'):
            expanded = scraper._expand_replies(container, {})
        self.assertEqual(expanded, 8)
        click_calls = [call for call in scraper.driver.execute_script.call_args_list if call.args[0] == 'arguments[0].click();']
        self.assertEqual(len(click_calls), 8)

    def test_scraper_finds_scrollable_ancestor_and_scrolls_last_comment(self):
        scraper = XHSCommentScraper()
        driver = Mock()
        container = Mock()
        scroll_target = Mock()
        last_comment = Mock()
        driver.execute_script.return_value = scroll_target
        scraper.driver = driver
        self.assertIs(scraper._find_scroll_target(container), scroll_target)
        scraper._scroll_to_bottom(scroll_target, [Mock(), last_comment])
        driver.execute_script.assert_any_call("arguments[0].scrollIntoView({block: 'end'});", last_comment)
        driver.execute_script.assert_any_call(
            "arguments[0].scrollTop = arguments[0].scrollHeight; arguments[0].dispatchEvent(new Event('scroll', {bubbles:true}));",
            scroll_target,
        )

    def test_scraper_uses_persistent_profile_and_skips_login_wait_when_authenticated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            scraper = XHSCommentScraper(profile_dir=Path(temp_dir) / 'profile')
            driver = Mock()
            driver.current_url = 'https://www.xiaohongshu.com/explore/abc'
            driver.execute_script.return_value = 'complete'
            driver.find_elements.return_value = []
            driver.find_element.side_effect = Exception('没有评论容器')
            scraper.driver = driver
            with patch('xhs_scraper.time.sleep'), patch.object(scraper, '_parse_comments'):
                scraper.scrape_comments('https://www.xiaohongshu.com/explore/abc', max_comments=1, wait_for_login=1)
            self.assertFalse(scraper._login_required())

    def test_driver_configures_project_profile(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile = Path(temp_dir) / 'profile'
            scraper = XHSCommentScraper(profile_dir=profile)
            with patch('xhs_scraper.ChromeDriverManager.install', return_value='driver.exe'), patch('xhs_scraper.webdriver.Chrome') as chrome:
                driver = chrome.return_value
                scraper.setup_driver()
            options = chrome.call_args.kwargs['options']
            self.assertIn(f'--user-data-dir={profile.resolve()}', options.arguments)
            self.assertTrue(profile.is_dir())
            driver.set_page_load_timeout.assert_called_once_with(60)


class PdfTestCase(unittest.TestCase):
    def report_result(self):
        return {
            '基础统计': {
                '总评论数': 12,
                '用户数': 7,
                '总点赞数': 256,
                '平均点赞数': 21.3,
                '最高点赞数': 128,
                '平均评论长度': 18.5,
            },
            '情感分析': {
                '正面评论数': 7,
                '负面评论数': 3,
                '中性评论数': 2,
                '正面占比': '58.3%',
                '负面占比': '25%',
                '中性占比': '16.7%',
            },
            '关键词': [
                {'关键词': '<新品&推荐>', '权重': 0.82},
                {'关键词': '体验', '权重': 0.53},
            ],
            '热门评论': [
                {
                    '用户名': '<用户&>',
                    '评论内容': '<script>alert(1)</script>\n第二行 & 更多内容',
                    '点赞数': 128,
                    '发布时间': '<刚刚>',
                },
            ],
            '活跃用户': [
                {'用户名': '<活跃&用户>', '评论数': 4},
                {'用户名': '用户B', '评论数': 2},
            ],
            '时间分布': {'小时内': 5, '天内': 4, '其他': 3},
        }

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

    def test_generates_full_report_with_visual_sections_and_escaped_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / 'full-report.pdf'
            generator = ReportGenerator(self.report_result(), str(output))
            self.assertTrue(generator.generate())
            content = output.read_bytes()
            self.assertTrue(content.startswith(b'%PDF'))
            self.assertGreater(len(content), 8000)
            self.assertGreaterEqual(content.count(b'/Type /Page'), 2)

    def test_generates_report_with_missing_and_invalid_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / 'empty-report.pdf'
            result = {
                '基础统计': {'总评论数': 'invalid', '平均点赞数': None},
                '情感分析': {'正面占比': 'invalid%', '负面占比': float('nan')},
                '关键词': [{'关键词': '<b>未闭合', '权重': 'invalid'}],
                '热门评论': [{'用户名': None, '评论内容': 'A & B < C', '点赞数': '-10'}],
                '活跃用户': [{'用户名': '<用户>', '评论数': None}],
            }
            generator = ReportGenerator(result, str(output))
            self.assertTrue(generator.generate())
            self.assertTrue(output.read_bytes().startswith(b'%PDF'))

    def test_generate_can_be_called_twice_without_duplicating_story(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / 'repeat-report.pdf'
            generator = ReportGenerator(self.report_result(), str(output))
            self.assertTrue(generator.generate())
            first_size = output.stat().st_size
            self.assertTrue(generator.generate())
            second_size = output.stat().st_size
            self.assertLess(abs(second_size - first_size), 500)


class AnalyzerBoundaryTestCase(unittest.TestCase):
    def test_like_count_units_and_empty_content(self):
        analyzer = SentimentAnalyzer()
        self.assertEqual(analyzer._parse_likes('1.5万'), 15000)
        self.assertEqual(analyzer._parse_likes('2.5k'), 2500)
        self.assertEqual(analyzer._parse_likes('3千'), 3000)
        self.assertEqual(analyzer._parse_likes('赞'), 0)


if __name__ == '__main__':
    unittest.main()
