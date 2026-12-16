# 校园选课管理系统

基于 **FastAPI** + **命令行客户端** 的校园选课系统。客户端只通过 HTTP 调用服务端，数据保存为本地 JSON 文件，重启后不丢失。

## 功能

- 登录 / 退出，Token 鉴权，管理员与学生权限隔离
- 管理员：创建学生、查看学生、启用/停用学生、创建课程、修改课程、删除课程、查看课程选课名单
- 学生：查看全部课程、按编号/名称/教师搜索、查看课程详情与剩余名额、选课、退选、查看已选课程
- 业务规则全部在服务端校验：重复选课、课程已关闭、名额已满、账号被停用、越权操作、编号重复
- 编号白名单：课程编号与学号只允许中文、字母、数字、下划线、短横线（避免 `/`、`#` 破坏 URL）
- 并发保护：选课/退选/建课等读改写操作加进程内写锁；数据文件损坏时返回 503 并自动备份
- 接口文档：<http://127.0.0.1:8000/docs>

## 目录结构

```text
server.py         FastAPI 服务端：路由、校验、鉴权、业务规则
client.py         命令行客户端：菜单、HTTP 调用、结果打印
storage.py        JSON 存储：初始化、读取、原子写入
test_api.py       50 项端到端测试（真实 HTTP 请求）
requirements.txt  依赖
pyproject.toml    静态检查配置：ruff（风格+真问题）、mypy（类型）
.github/          CI：每次提交自动跑静态检查与 50 项测试
data/             运行时生成的数据文件（仓库里只有 .gitkeep）
启动服务端.bat      Windows 双击启动（有 .venv 就用 .venv，否则用系统 python）
启动客户端.bat      Windows 双击启动
运行测试.bat        Windows 双击运行测试
```

`.venv/`、`data/*.json`、`__pycache__/`、`.idea/` 都在 `.gitignore` 里，不会提交。

## 快速开始（9 步，约 5 分钟）

**前置条件**：已安装 Python 3.9+ 与 Git。先确认：

```powershell
python -V        # 本教程实测 Python 3.10.11
git --version
```

下面每一步都有「预期结果」。预期不对就停下排查，不要硬往下走。

### 第 1 步：克隆仓库

```powershell
mkdir D:\demo
cd D:\demo
git clone https://github.com/WL8776/campus-course-selection-system.git
cd campus-course-selection-system
dir
```

预期：`dir` 里**直接看到 `server.py`**，以及 `client.py`、`storage.py`、`test_api.py`、`requirements.txt`、`data`、三个 `.bat`。

> ⚠️ 判断标准只有一条：`dir` 里能直接看到 `server.py`。
> 如果你看到的是一个叫 `campus-course-selection-system` 的**文件夹**，说明解压/克隆多套了一层，继续 `cd` 进去，直到能看到 `server.py` 为止。后面所有命令都必须在「能看到 `server.py` 的这一层」执行。

### 第 2 步：进入项目目录，创建虚拟环境并安装依赖

```powershell
cd D:\demo\campus-course-selection-system
dir server.py
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import fastapi, uvicorn, requests; print('依赖 OK')"
```

预期：`dir server.py` 能列出一个 `server.py` 文件（如果提示找不到，先回到第 1 步确认自己站在哪一层）；最后一行输出 `依赖 OK`。

> 所有命令都依赖当前目录。如果你把项目放在别的位置，把这里的 `cd` 路径换成你自己的项目目录；
> 不要在没看到 `server.py` 的目录里执行后面的命令，否则 `pip` 会报
> `Could not open requirements file: 'requirements.txt'`。

- 第一条无输出即成功；第二条会下载依赖，约 1 分钟。
- `WARNING: There was an error checking the latest version of pip.` 可忽略。
- 报 `-r option requires 1 argument`：命令被终端换行截断了，重新粘贴完整一行。
- 不想用虚拟环境：`python -m pip install -r requirements.txt`，之后把下面所有 `.\.venv\Scripts\python.exe` 换成 `python`。

### 第 3 步：启动服务端（窗口 1）

新开一个 PowerShell 窗口，保持它一直开着：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe server.py
```

预期（最后一行是关键）：

```text
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

然后浏览器打开 <http://127.0.0.1:8000/docs>，应看到 Swagger 文档和 **5 个分组**：登录 / 管理员 / 课程查询 / 选课 / 我的。

> 这个窗口**不能关**。按 `Ctrl+C` 才是正常停止。

### 第 4 步：启动客户端并登录管理员（窗口 2）

再新开一个 PowerShell 窗口：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe client.py
```

按提示依次输入：`1`（登录）→ `admin` → `admin123`

预期：`登录成功，欢迎 admin！`，进入 9 项的管理员菜单。

### 第 5 步：建一个学生、一门课，再看课程列表

在客户端里按 `请选择：` 后面的顺序输入：

| 你要输入  | 提示语         | 说明                               |
| --------- | -------------- | ---------------------------------- |
| `1`       | 请选择         | 进入「创建学生」                   |
| `2024001` | 学号/用户名    | 学号                               |
| `1234`    | 初始密码       | 至少 4 位                          |
| `4`       | 请选择         | 进入「创建课程」                   |
| `cs101`   | 课程编号       | **记住大小写，后面要用同一个写法** |
| `python`  | 课程名称       |                                    |
| `张老师`  | 任课教师       | 支持中文                           |
| `3`       | 学分           |                                    |
| `2`       | 课程容量       | 小容量便于演示满员                 |
| `1`       | 请选择课程状态 | 1=开放选课                         |
| `8`       | 请选择         | 查看课程列表                       |

预期：出现 `已创建学生：2024001`、`课程创建成功。`，课程表里有一行：

```text
cs101 | python | 张老师 | 3.0 | 0/2 | 2 | 开放选课
```

看 `0/2` 和剩余 `2` —— 初始名额正确。

### 第 6 步：退出管理员，学生登录并选课

继续在客户端里输入：

| 你要输入  | 提示语                 |
| --------- | ---------------------- |
| `9`       | 请选择（退出登录）     |
| `1`       | 请选择（主菜单登录）   |
| `2024001` | 用户名/学号            |
| `1234`    | 密码                   |
| `4`       | 请选择（选择课程）     |
| `cs101`   | 请输入要选择的课程编号 |
| `6`       | 请选择（查看我的课程） |

预期：`已退出登录。` → `登录成功，欢迎 2024001！` → `选课成功` → 表格显示

```text
cs101 | python | 张老师 | 3.0 | 1/2 | 1 | 开放选课
```

`1/2`、剩余 `1` —— 名额被扣掉了。

> 课程编号必须和创建时完全一致（`cs101`）。输成 `CS101` 或 `cs001` 会返回 `404 课程不存在`，这是正常的错误提示，不是程序坏了。

### 第 7 步：退选并结束客户端

| 你要输入 | 提示语                     |
| -------- | -------------------------- |
| `5`      | 请选择（退选课程）         |
| `cs101`  | 请输入要退选的课程编号     |
| `6`      | 请选择（确认我的课程已空） |
| `1`      | 请选择（确认名额已恢复）   |
| `7`      | 请选择（退出登录）         |
| `0`      | 请选择（结束程序）         |

预期：`退选成功，课程剩余名额已恢复` → `没有找到课程。` → 课程表回到 `0/2`、剩余 `2` → `已退出登录。` → `再见。`

### 第 8 步：重启服务端，验证数据没丢

1. 到**窗口 1**（服务端）按 `Ctrl+C`，看到 `Application shutdown complete.`
2. 重新执行 `.\.venv\Scripts\python.exe server.py`，看到 `Uvicorn running` 再次出现
3. 在**窗口 2** 重新 `client.py`，用 `admin / admin123` 登录，选 `2` 查看学生、`8` 查看课程

预期：学生 `2024001` 还在，课程 `cs101` 还在（`0/2`、剩余 `2`）。**数据在 = 持久化验收通过。**

### 第 9 步：运行自动测试

用第三个空闲窗口（服务端保持运行）：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe test_api.py
```

预期最后一行：

```text
共 50 项检查通过
```

测试会创建 `stu_test_*` 等临时数据并在结束时自动清理，可重复运行。不要和手动演示同时进行。

## 以后每次使用

### 方式一：双击（最省事）

| 双击             | 作用                           |
| ---------------- | ------------------------------ |
| `启动服务端.bat` | 启动 API，保持窗口不关         |
| `启动客户端.bat` | 登录并操作                     |
| `运行测试.bat`   | 跑 50 项测试（需服务端先启动） |

三个脚本会自动优先使用 `.venv`，没有 `.venv` 时回退系统 `python`。

### 方式二：命令行（两个窗口）

窗口 1（服务端，别关）：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe server.py
```

窗口 2（客户端）：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe client.py
```

### 改代码自动重启

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe -m uvicorn server:app --reload
```

必须是 `server:app` 这种「模块:变量」写法，`--reload` 才能重新导入。

## 常见报错对照

| 现象                                                          | 原因                                                        | 处理                                                      |
| ------------------------------------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------- |
| `-r option requires 1 argument`                               | 命令被换行截断                                              | 重新粘贴完整的一行                                        |
| `无法将 .\.venv\Scripts\python.exe 项识别为 ...` / 找不到路径 | 不在项目根目录（多套了一层同名文件夹，或 `.venv` 建在别处） | `cd` 到直接含 `server.py` 与 `.venv` 的那一层             |
| `ModuleNotFoundError: No module named 'fastapi'`              | 用了没装依赖的 Python                                       | 改用 `.\.venv\Scripts\python.exe`，或重新 `pip install`   |
| `[Errno 10048] address already in use`                        | 8000 端口被占用（常见是旧服务窗口没关）                     | 先停掉旧服务；要换端口则 `client.py` 的 `BASE_URL` 一起改 |
| `Could not open requirements file`                            | 不在项目目录                                                | 先 `cd` 到项目目录                                        |
| `404 课程不存在`                                              | 课程编号拼错 / 大小写不一致                                 | 用 `8 查看课程列表` 里显示的编号原样输入                  |
| 客户端提示「连接服务端失败」                                  | 服务端没启动或被关掉                                        | 先启动服务端并保持窗口                                    |
| `401` /「登录已失效」                                         | 没带 token 或 token 失效（如账号被停用、已退出）            | 重新登录；`/docs` 里点 Authorize                          |
| `403`                                                         | 角色不对（学生调管理接口、管理员选课）                      | 用对应角色的账号                                          |
| `409` 相关提示                                                | 业务规则拦截（编号重复、满员、重复选课、有选课记录不能删）  | 按提示调整，属于正常校验                                  |
| 启动提示 `xxx 不是合法 JSON`                                  | 数据文件损坏                                                | 已自动备份为 `data/*.bad-*` 并重建                        |

## 数据存储

```text
data/users.json         用户（含初始管理员 admin / admin123）
data/courses.json       课程
data/enrollments.json   选课记录
data/tokens.json        登录 Token
```

- 删掉这些文件再启动，恢复成只有 `admin / admin123` 的初始状态
- 文件损坏时自动备份为 `*.bad-时间戳`，不会静默覆盖
- 换数据目录：`$env:DATA_DIR = "D:\course-data"` 后再启动服务端

## 代码质量检查

项目内置 `ruff`（风格 + 真问题）与 `mypy`（类型）配置，提交后由 GitHub Actions 自动执行（`.github/workflows/ci.yml`）。

本地执行：

```powershell
cd D:\demo\campus-course-selection-system
.\.venv\Scripts\python.exe -m pip install ruff mypy
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe -m mypy .
```

当前基线：`ruff` 0 项、`mypy` 0 项、端到端测试 50 项通过。

两条配置是有意为之，不是遗漏：

| 配置                      | 原因                                                                                                                                                                 |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `target-version = "py39"` | 项目声明支持 Python 3.9，所以**不采纳**「`Optional[str]` → `str \| None`」这类现代化建议：`X \| None` 需要 3.10，而 FastAPI 会在运行时求值注解，3.9 下会 `TypeError` |
| `line-length = 120`       | 现有代码最长行 119 列；按默认 88 列会产生 92 处纯格式告警，120 是贴合本项目的约定                                                                                    |

## 在 PyCharm 里运行

1. `File → Open` 选择项目目录
2. `Settings → Project → Python Interpreter → Add Interpreter → Existing`，指向 `<项目目录>\.venv\Scripts\python.exe`
3. 右键 `server.py → Run`，再新建一个配置跑 `client.py`

若提示「Python 解释器无效 / `CreateProcess error=2`」，说明记录的 `python.exe` 路径已不存在：删掉该解释器条目，按上面重新指定，再 `File → Invalidate Caches… → Invalidate and Restart`。**不要**在解释器无效时点 PyCharm 的「安装依赖」提示。

## 主要接口

| 方法   | 路径                                      | 说明                     |
| ------ | ----------------------------------------- | ------------------------ |
| POST   | `/auth/login`                             | 登录，返回 token         |
| POST   | `/auth/logout`                            | 退出登录                 |
| POST   | `/admin/students`                         | 创建学生                 |
| GET    | `/admin/students`                         | 学生列表                 |
| PATCH  | `/admin/students/{id}/active?active=true` | 启用/停用学生            |
| DELETE | `/admin/students/{id}`                    | 删除学生（需无选课记录） |
| POST   | `/admin/courses`                          | 创建课程                 |
| PUT    | `/admin/courses/{id}`                     | 修改课程                 |
| DELETE | `/admin/courses/{id}`                     | 删除课程（需无选课记录） |
| GET    | `/admin/courses/{id}/students`            | 课程选课名单             |
| GET    | `/courses?keyword=`                       | 课程列表 / 搜索          |
| GET    | `/courses/{id}`                           | 课程详情（含剩余名额）   |
| POST   | `/courses/{id}/enroll`                    | 选课                     |
| DELETE | `/courses/{id}/enroll`                    | 退选                     |
| GET    | `/me/courses`                             | 我的已选课程             |

公开接口：`GET /`、`POST /auth/login`、`GET /courses`、`GET /courses/{id}`；其余接口都需要请求头 `Authorization: Bearer <token>`，其中选课、退选和「我的课程」还要求是学生身份。

## 说明与局限

本项目是课程设计：JSON 文件存储、密码明文、Token 无有效期，适合本地演示和学习，不适合直接用于生产环境。并发只在单进程内做了保护，开多个 worker 前需要换成数据库。

## License

[MIT](LICENSE)
