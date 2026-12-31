"""同源站点与事务边界。"""
import sqlite3
import re
import asyncio
import logging
from contextlib import asynccontextmanager, closing
from fastapi import FastAPI, Request, Response, UploadFile, File, Form, APIRouter
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from fastapi.exceptions import RequestValidationError
from . import security as auth, storage, worker, jobs, reviews, errors, admin as admin_mod
from .config import settings
from .privacy import redact
from .platform_api import router as platform_router
from .domain import *
from .common import idempotent
from .db import connect, init_db, tx


@asynccontextmanager
async def lifespan(app):
    settings.ensure_dirs()
    init_db(settings.db_path)
    admin_mod.apply_runtime_config()
    from .recovery import inspect_store
    from .resume_retention import cleanup
    def sweep():
        if cleanup()['stage_failures']:
            logging.warning('部分失效的简历暂存未清理，将重试')
    async def periodic():
        while True:
            await asyncio.sleep(3600)
            try:
                await asyncio.to_thread(sweep)
            except Exception:
                logging.exception('简历清理失败，将重试')
    sweep()
    report=inspect_store()
    if report['missing'] or report['orphans']:
        print('原件缺失或损坏数量',len(report['missing']),'待核对的未关联文件',len(report['orphans']))
    worker.recover()
    task=asyncio.create_task(periodic())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)


app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
api=APIRouter(prefix='/api/v1')
api.include_router(platform_router)


def failure(e):
    return JSONResponse(errors.error_body(e),status_code=e.status,headers={'Cache-Control':'private, no-store'})


# 只有内容指纹命名的前端构建文件可以跨会话复用。
# HTML、接口、原件下载和错误响应必须重新向服务端请求。
_FINGERPRINTED = re.compile(r'/assets/[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{8}\.(?:css|js|png|svg|webp|woff2)')


@app.middleware('http')
async def guard(request: Request, call_next):
    if request.method not in ('HEAD','GET','OPTIONS'):
        origin=request.headers.get('origin')
        if (origin and origin!=str(request.base_url).rstrip('/')) or request.headers.get('x-xh-request')!='1':
            return failure(forbidden('请从本站页面提交'))
    try:
        resp=await call_next(request)
    except errors.AppError as e:
        resp=failure(e)
    except (OSError,sqlite3.Error):
        resp=failure(errors.unavailable('读写存储失败，请检查服务后重试'))
    static = request.method in ('GET','HEAD') and resp.status_code in (200,304) and _FINGERPRINTED.fullmatch(request.url.path)
    cache = 'public, max-age=31536000, immutable' if static else 'private, no-store'
    resp.headers.update({'Cache-Control':cache,'X-Content-Type-Options':'nosniff','X-Frame-Options':'SAMEORIGIN',
                         'Referrer-Policy':'same-origin'})
    return resp


@app.exception_handler(RequestValidationError)
async def validation(request,exc):
    return failure(bad_request('请检查输入内容和文件格式'))


def db():
    return closing(connect(settings.db_path))


def user(c,req):
    return auth.current_user(c,req.cookies.get(auth.COOKIE))


@api.post('/login')
def login(d:dict, response:Response):
    with db() as c:
        a=one(c,'SELECT * FROM account WHERE username=? AND enabled=1',(field(d,'username','账号'),))
        if not a or not auth.verify_password(field(d,'password','密码'),a['password_hash']):
            raise errors.unauthorized('账号或密码错误')
        with tx(c):
            grant=one(c,"SELECT role FROM grant_role WHERE account_id=? AND org_id=? AND (valid_to IS NULL OR valid_to>?) ORDER BY rowid LIMIT 1",(a['id'],a['org_id'],ts()))
            if not grant:
                raise forbidden('尚未授权')
            if a['password_hash'].count('$') == 1:
                c.execute('UPDATE account SET password_hash=? WHERE id=? AND password_hash=?',
                          (auth.hash_password(field(d,'password','密码')),a['id'],a['password_hash']))
            sid,_=auth.create_session(c,a['id'],settings.session_hours)
            update(c,'session',sid,active_role=grant['role'])
            response.set_cookie(auth.COOKIE,sid,httponly=True,samesite='strict',secure=settings.secure_cookie)
            return auth.current_user(c,sid)


@api.get('/session')
def session(request:Request):
    with db() as c:
        return user(c,request)


@api.delete('/session')
def logout(request:Request,response:Response):
    with db() as c:
        auth.revoke_session(c,request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE)
    return {}


@api.post('/session/active-role')
def switch(request:Request,d:dict):
    with db() as c,tx(c):
        u=user(c,request)
        if d.get('role') not in u['grants']:
            raise forbidden()
        update(c,'session',request.cookies[auth.COOKIE],active_role=d['role'])
        return user(c,request)


def execute(req,area,uid,action,d,file=None):
    with db() as c,tx(c):
        u=user(c,req)
        need(not set(d).intersection(('role','actor_id','org_id','status')),'请勿指定身份或状态')
        if area=='jobs':
            j=access(c,u,uid) if uid else None
            if file:
                produce=lambda:storage.intake(c,u,j,d,file)
            else:
                if action not in ('save','submit','assign','send_back','change','reply','ask','request_confirm','confirm','return','close'):
                    raise not_found()
                produce=lambda:jobs.job_command(c,u,j,action,d)
        elif area=='resume-intakes':
            t=get(c,'upload',uid)
            if t['uploader_id']!=u['id'] or action not in ('confirm','cancel'):
                raise not_found()
            j=access(c,u,t['job_id'])
            require_role(u,'specialist')
            produce=lambda:storage.publish(c,u,j,t,d) if action=='confirm' else storage.cancel(c,u,j,t)
        elif area=='applications':
            if action not in ('reevaluate','assist','hold','arrange','outcome','manual','correct','analyze','supplement','resolve','decide'):
                raise not_found()
            j,a,rr=candidate(c,u,uid)
            produce=lambda:reviews.command(c,u,j,a,rr[0],action,d)
        else:
            raise not_found()
        result,_=idempotent(c,u,f'{area}/{uid}/{action}',req.headers.get('idempotency-key'),d,produce)
        if file:
            result.update(storage.check_upload(c,u,j,result['id']))
    if area=='resume-intakes' and action=='cancel':
        storage.discard_stage(t['storage_key'])
    if result.get('attempt') and not result.get('replayed'):
        worker.dispatch(result['attempt'])
    return redact(result) if file else result


@api.post('/jobs')
def create(request:Request,d:dict):
    return execute(request,'jobs',None,'submit' if d.get('submit') is True else 'save',d)


@api.post('/jobs/{jid}/resume-intakes')
def upload(jid:str,request:Request,files:list[UploadFile]=File(),name:str=Form(),source:str=Form(),
           rev:int=Form(),standard_id:str=Form(),phone:str=Form(''),email:str=Form('')):
    with db() as c:
        u=user(c,request)
        access(c,u,jid)
        require_role(u,'specialist')
    need(len(files)==1,'每次仅接收一份 PDF')
    f=storage.stage(files[0])
    try:
        result=execute(request,'jobs',jid,'upload',dict(name=name,source=source,rev=rev,standard_id=standard_id,
                       phone=phone,email=email,sha256=f['sha256'],filename=f['file_name']),f)
        if result.get('replayed'):
            (settings.staging_dir/f['storage_key']).unlink(missing_ok=True)
        return result
    except Exception:
        (settings.staging_dir/f['storage_key']).unlink(missing_ok=True)
        raise


@api.get('/admin/overview')
def admin_overview(request:Request):
    with db() as c:
        u=user(c,request)
        return admin_mod.overview(c,u)


@api.get('/score-templates')
def score_templates(request:Request):
    with db() as c:
        u=user(c,request)
        require_role(u,'dept','manager')
        return admin_mod.templates_active(c)


@api.post('/admin/score-templates')
def admin_template_create(request:Request,d:dict):
    with db() as c,tx(c):
        u=user(c,request)
        return admin_mod.create_template(c,u,d)


@api.post('/admin/score-templates/{uid}')
def admin_template_update(uid:str,request:Request,d:dict):
    with db() as c,tx(c):
        u=user(c,request)
        return admin_mod.update_template(c,u,uid,d)


@api.post('/admin/score-templates/{uid}/status')
def admin_template_status(uid:str,request:Request,d:dict):
    with db() as c,tx(c):
        u=user(c,request)
        return admin_mod.set_template_status(c,u,uid,d.get('status'))


@api.post('/admin/config')
def admin_config(request:Request,d:dict):
    with db() as c,tx(c):
        u=user(c,request)
        return admin_mod.save_config(c,u,d)


@api.post('/admin/ai/test')
def admin_ai_test(request:Request):
    with db() as c:
        u=user(c,request)
        return admin_mod.test_ai(c,u)


@api.post('/{area}/{uid}/{action}')
def write(area:str,uid:str,action:str,d:dict,request:Request,response:Response):
    result=execute(request,area,uid,action,d)
    if result.get('attempt'):
        response.status_code=202
    return result


@api.get('/resume-versions/{uid}/content')
def pdf(uid:str,request:Request):
    with db() as c,tx(c):
        u=user(c,request)
        path=storage.original(c,u,uid)
        j,a,rr=candidate(c,u,get(c,'resume',uid)['application_id'])
        log(c,u,j['id'],'查看简历原件',None,None,next((r for r in rr if r['resume_id']==uid),rr[0]),uid)
    return FileResponse(path,media_type='application/pdf',headers={'Content-Disposition':'inline; filename="resume.pdf"'})


@api.get('/applications/{uid}/analyses')
def analyses(uid:str,request:Request):
    with db() as c:
        # 后台任务会同时提交分析结果并提升应聘版本。两者必须来自同一次快照。
        c.execute('BEGIN')
        u=user(c,request)
        j,a,rr=candidate(c,u,uid)
        require_role(u,'specialist')
        return redact(dict(**reviews.materials(c,rr[0]),rev=a['rev']))


from . import queries

@api.get('/jobs/{jid}/reason-summary')
@api.get('/jobs/{jid}/reason-records')
def reasons_view(jid:str,request:Request,version:int|None=None,action:str='',item:str='',page:int=1):
    from .reasons import report
    with db() as c:
        c.execute('BEGIN')
        u=user(c,request)
        need(page>=1,'页码无效')
        return redact(report(c,u,access(c,u,jid),request.url.path.endswith('/reason-records'),version,action,item,page))


@api.get('/workbench')
def workbench(request:Request,org_id:str|None=None,job_id:str|None=None):
    with db() as c:
        c.execute('BEGIN')
        return redact(queries.board(c,user(c,request),org_id,job_id))


@api.get('/{area}/{uid}')
@api.get('/{area}/{uid}/history')
def view(area:str,uid:str,request:Request):
    with db() as c:
        c.execute('BEGIN')
        u=user(c,request)
        if area=='jobs':
            result=queries.job_view(c,u,access(c,u,uid),True)
        elif area=='applications':
            result=queries.app_view(c,u,*candidate(c,u,uid),True)
        else:
            raise not_found()
        return redact(result['history'] if request.url.path.endswith('/history') else result)


app.include_router(api)
assets = StaticFiles(directory=settings.static_dir/'assets',check_dir=False)
app.mount('/assets',GZipMiddleware(assets,minimum_size=1024,compresslevel=5))


@app.get('/')
@app.get('/{route}')
@app.get('/{route}/{uid}')
def site(route:str='',uid:str=''):
    if route not in ('','admin','workbench','tasks','jobs','applications','results','history'):
        raise not_found()
    return FileResponse(settings.static_dir/'index.html')
