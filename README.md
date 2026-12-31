# MatchGrid

面向制造企业的招聘协作系统。用人部门提出需求，招聘经理审核岗位和分配专员，专员核验简历，部门选人者安排面试并反馈结果。系统保留人工复核、评分依据、候选人跟进和实际到岗记录。

## 本地体验

准备 Python 3.11、Node.js 22 和 npm。以下命令在仓库根目录的 Windows PowerShell 中执行。

```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\python.exe -m pip install -r api\requirements.txt
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\一键体验新版.cmd
```

启动器打开本地体验页。选择身份即可体验不同工作台。单独预览官网可运行 `一键预览官网.cmd`。关闭对应命令窗口即可停止服务。修改前端后请重新构建。

| 入口 | 常用操作 |
| --- | --- |
| 需求提出人 | 续填草稿、修订标准、查看到岗缺口 |
| 招聘经理 | 审核分配、推荐复核、改分处理、催办 |
| 招聘专员 | 上传简历、核验、约面协助、录用跟进 |
| 部门选人者 | 对照同岗人选、查看核验依据、反馈面试结果 |
| 平台管理 | 企业配置、预约跟进、用量和分析记录 |

体验服务仅监听本机，使用虚构数据、独立数据库和本地分析。临时数据位于 `.taste-skill/mg-next/sandbox/`。请勿在体验环境填写真实简历或生产凭据。

## 开发与验证

- [后端](api/app)使用 FastAPI 和 SQLite，依赖列在 [requirements.txt](api/requirements.txt)。
- [前端](web/src)使用 Vue 3、TypeScript 和 Vite。官网在 [site](web/src/site)，工作台由 [Board.vue](web/src/Board.vue) 按角色组织。
- [自动化测试](api/tests)包含后端场景和浏览器走查。运行浏览器走查需要预先完成前端构建，并安装对应的 Chrome 或 Edge。

```powershell
.\.venv311\Scripts\python.exe -B -m pytest -q -p no:cacheprovider api/tests --ignore=api/tests/test_samples.py
.\.venv311\Scripts\python.exe -B -m api.tests.experience --browser chrome
```

`test_samples.py` 单独依赖未入库的教学资料包 `测试数据-岗位和简历.zip`。持有该文件时，可将其放在项目根目录并去掉上面的 `--ignore` 参数。

## 部署边界

仓库仅包含源码、资源、测试和 [备份模板](deploy)。前端构建输出为 `web/dist/`。正式服务需另行配置数据库目录、企业账号、模型授权、HTTPS 和备份。部署前核对模板路径与服务用户，勿将项目根目录、测试入口或企业数据目录作为公开静态目录。

根目录采用允许清单管理提交范围。新增源码目录时请同步检查 [.gitignore](.gitignore)。第三方组件声明见 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)。
