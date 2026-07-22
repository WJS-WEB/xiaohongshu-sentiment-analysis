from urllib.parse import urlparse


ALLOWED_XHS_HOSTS = {'xiaohongshu.com', 'www.xiaohongshu.com'}
CSV_FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


def validate_xhs_note_url(value):
    normalized = str(value or '').strip()
    if len(normalized) > 2048:
        raise ValueError('小红书笔记链接过长')
    parsed = urlparse(normalized)
    hostname = (parsed.hostname or '').rstrip('.').lower()
    if parsed.scheme != 'https' or hostname not in ALLOWED_XHS_HOSTS:
        raise ValueError('仅支持小红书官方 HTTPS 笔记链接')
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError('小红书笔记链接端口无效') from exc
    if parsed.username or parsed.password or port not in {None, 443}:
        raise ValueError('小红书笔记链接包含不允许的认证信息或端口')
    path_parts = [part for part in parsed.path.split('/') if part]
    is_explore = len(path_parts) == 2 and path_parts[0] == 'explore' and path_parts[1]
    is_discovery = len(path_parts) == 3 and path_parts[:2] == ['discovery', 'item'] and path_parts[2]
    if not is_explore and not is_discovery:
        raise ValueError('小红书笔记链接格式无效')
    return normalized


def validate_xhs_page_url(value):
    normalized = str(value or '').strip()
    parsed = urlparse(normalized)
    hostname = (parsed.hostname or '').rstrip('.').lower()
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError('页面跳转地址端口无效') from exc
    if parsed.scheme != 'https' or hostname not in ALLOWED_XHS_HOSTS or parsed.username or parsed.password or port not in {None, 443}:
        raise ValueError('页面跳转到了非小红书官方地址')
    return normalized


def safe_csv_cell(value):
    text = str(value or '')
    return "'" + text if text.startswith(CSV_FORMULA_PREFIXES) else text
