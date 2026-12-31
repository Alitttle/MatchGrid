"""公开构建文件复用，招聘资料、接口与动态入口逐次鉴权。"""
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from api.app.main import app
from .test_flow import flow, settings


def test_cache_only_fingerprinted_build_assets(flow, tmp_path, monkeypatch):
    root = tmp_path/'dist'
    assets = root/'assets'
    assets.mkdir(parents=True)
    monkeypatch.setattr(settings, 'static_dir', root)
    mount = next(r for r in app.routes if getattr(r, 'path', None) == '/assets')
    monkeypatch.setattr(mount.app, 'app', StaticFiles(directory=assets))
    (root/'index.html').write_text('<title>MatchGrid</title>', encoding='utf-8')
    for name in ('App-ABCd-_01.js','project.svg','users-AbcD_319.csv','font-12aB34Cd.woff2'):
        (assets/name).write_bytes(b'example'*300)
    http = TestClient(app)
    for name in ('App-ABCd-_01.js','font-12aB34Cd.woff2'):
        path = '/assets/'+name
        res = http.get(path)
        assert res.status_code == 200 and 'immutable' in res.headers['cache-control']
        if name.endswith('.js'):
            assert res.headers['content-encoding']=='gzip' and res.content==b'example'*300
            assert 'Accept-Encoding' in res.headers['vary']
        retry = http.get(path, headers={'If-None-Match':res.headers['etag']})
        assert retry.status_code == 304 and 'immutable' in retry.headers['cache-control']
    for path, status in (('/',200),('/workbench',200),('/assets/project.svg',200),
                         ('/assets/users-AbcD_319.csv',200),('/assets/unknown-aa009922.js',404),
                         ('/api/v1/session',401),('/api/v1/workbench',401)):
        res = http.get(path)
        assert res.status_code == status and 'no-store' in res.headers['cache-control'], path
    forbidden = http.post('/api/v1/login',json={})
    assert forbidden.status_code == 403 and 'no-store' in forbidden.headers['cache-control']
    board = flow.client('chen').get('/api/v1/workbench')
    assert board.status_code == 200 and 'no-store' in board.headers['cache-control']
