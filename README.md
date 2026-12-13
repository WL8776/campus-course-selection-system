# 校园选课管理系统

基于 **FastAPI** 与 **命令行** 的校园选课系统。客户端只通过 HTTP 调用服务端，服务端把用户、课程和选课记录保存为本地 JSON 文件，重启后数据不丢失。

## 功能

- 登录、退出登录，Token 鉴权，管理员与学生权限隔离
- 管理员：创建学生、查看学生、启用/停用学生、创建课程、修改课程、删除课程、查看课程选课名单
- 学生：查看全部课程、按编号/名称/教师搜索、查看课程详情与剩余名额、选课、退选、查看已选课程
- 业务规则全部在服务端校验：重复选课、课程已关闭、名额已满、账号被停用、越权操作、编号重复等
- 输入有白名单：课程编号与学号只允许中文、字母、数字、下划线和短横线，避免 `/`、`#` 破坏 URL
- 并发保护：选课、退选、建课等读改写操作加了进程内写锁；数据文件损坏时返回 503 并自动备份
- 接口文档：<http://127.0.0.1:8000/docs>

## 目录结构

```
server.py         FastAPI 服务端：路由、校验、鉴权、业务规则
client.py         命令行客户端：菜单、HTTP 调用、结果打印
storage.py        JSON 存储：初始化、读取、原子写入
test_api.py       50 项端到端测试（真实 HTTP 请求）
requirements.txt  依赖
data/             运行时生成的数据文件（仓库里只有 .gitkeep）
启动服务端.bat      Windows 双击启动（有 .venv 就用 .venv，否则用系统 python）
启动客户端.bat      Windows 双击启动
运行测试.bat        Windows 双击运行测试
```

`.venv/`、`data/*.json`、`__pycache__/`、`.idea/` 都在 `.gitignore` 里，不会提交。

---

## 一、准备工作

要求 **Python 3.9 及以上**。先确认版本：

```powershell
python -V
```

- 输出 `Python 3.9.x` ~ `Python 3.13.x` 都可以；
- 如果提示“不是内部或外部命令”，把 Python 装上，并在安装时勾选 **Add Python to PATH**；
- 如果 `python` 指向 Microsoft Store 的占位程序（一敲就弹商店），改用 `py -3 -V` 确认，或在 PATH 里调整顺序。

确认 `pip` 可用：

```powershell
python -m pip -V
```

---

## 二、获取代码

```powershell
git clone https://github.com/WL8776/campus-course-selection-system.git
cd campus-course-selection-system
```

没有 Git 的话，在 GitHub 页面点 **Code → Download ZIP**，解压后进入**直接含有 `server.py` 的那一层目录**（有的解压工具会多套一层同名文件夹，要进到最里面能看到 `server.py` 的那层）。

> 之后所有命令都必须在**这个项目目录**里执行。提示 `Could not open requirements file` 基本都是因为没 `cd` 进来。

---

## 三、安装依赖（推荐用虚拟环境）

### Windows（PowerShell）

在项目目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 为什么不用 `activate`

激活脚本在部分 Windows 环境会被执行策略拦住（`无法加载文件 ... 禁止运行脚本`）。上面直接用 `.venv\Scripts\python.exe` 的全路径，**不激活也能用**，而且不会影响其它终端。

### 装完必须验证

```powershell
.\.venv\Scripts\python.exe -c "import fastapi, uvicorn, requests; print('依赖 OK')"
```

看到 `依赖 OK` 才继续。报 `ModuleNotFoundError` 说明装错了环境，先看第八节。

### 不想建虚拟环境

系统 Python 里已经有依赖时，可以直接：

```powershell
python -m pip install -r requirements.txt
python server.py
```

---

## 四、启动服务端

**新开一个终端**，进入项目目录（就是存放 `server.py`、`.venv` 的那一层，第三节创建虚拟环境时所在的目录）：

```powershell
cd <你的项目目录>
.\.venv\Scripts\python.exe server.py
```

> 不要再 `cd` 进下一层同名文件夹。`.venv` 只建在第三节执行命令的那个目录里，进错目录会提示找不到 `.\.venv\Scripts\python.exe`。

（系统 Python 方案则用 `python server.py`。）

看到下面这几行才算启动成功：

```
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

重点看最后一行 `Uvicorn running on ...`。**这个窗口不能关**，关掉服务就停了。

首次启动会自动创建 `data/` 下的四个 JSON 文件，并写入初始管理员 `admin / admin123`。

验证服务：

```powershell
Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing
```

或直接用浏览器打开 <http://127.0.0.1:8000/docs>，能看到“登录 / 管理员 / 课程查询 / 选课 / 我的”五个分组就正常。

### 想改代码自动重启

```powershell
.\.venv\Scripts\python.exe -m uvicorn server:app --reload
```

必须是 `server:app` 这种“模块:变量”的写法，`--reload` 才能重新导入。演示时用普通的 `python server.py` 就够。

---

## 五、启动客户端

**再开一个终端**，同样进入项目目录（与服务端是同一个目录）：

```powershell
cd <你的项目目录>
.\.venv\Scripts\python.exe client.py
```

出现下面的菜单就对了：

```
===== 校园选课系统 =====
1. 登录
0. 退出
请选择：
```

### 最小演示流程

1. 输入 `1` 登录：`admin` / `admin123`
2. 管理员菜单选 `1` 创建学生：学号 `2024001`，密码 `1234`
3. 选 `4` 创建课程：编号 `CS101`、名称 `Python`、教师 `张老师`、学分 `3`、容量 `2`，状态选 `1`（开放选课）
4. 选 `8` 查看课程，确认剩余名额是 2
5. 选 `9` 退出登录
6. 主菜单选 `1`，用 `2024001 / 1234` 登录学生
7. 学生菜单选 `4` 选课，输入 `CS101`
8. 选 `6` 查看我的课程，能看到 CS101
9. 选 `5` 退选，再选 `7` 退出登录
10. 主菜单选 `0` 结束

---

## 六、停止与重启

- 服务端窗口按 **Ctrl+C** 停止；
- 重新执行启动命令即可；
- 重启后之前创建的课程、学生、选课记录都还在（持久化验收就是看这个）。

---

## 七、运行测试（可选）

服务端保持运行，**第三个终端**：

```powershell
.\.venv\Scripts\python.exe test_api.py
```

预期最后一行：

```
共 50 项检查通过
```

测试会创建 `stu_test_01` 等临时数据并在结束时删除，可以重复运行。不要和手动演示同时进行，它可能会删除同名的测试课程。

---

## 八、在 PyCharm 里运行

1. `File → Open` 选择项目目录；
2. `File → Settings → Project → Python Interpreter`；
3. 选择 `Add Interpreter → Add Local Interpreter → Existing`，指向：

   ```
   <项目目录>\.venv\Scripts\python.exe
   ```

4. 等右下角索引完成；
5. 右键 `server.py → Run 'server'`，再新建一个运行配置跑 `client.py`。

### 提示“Python 解释器无效” / `CreateProcess error=2`

意思是 PyCharm 记住的 `python.exe` 路径不存在了。常见原因：

- 重新下载了项目，`.venv` 不在压缩包里；
- 把项目文件夹移动或改名了；
- 手动删过 `.venv`。

处理：删掉解释器列表里那一项，按上面的步骤重新指向 `.venv\Scripts\python.exe`；然后 `File → Invalidate Caches… → Invalidate and Restart`。

**不要在解释器无效时点 PyCharm 的“安装依赖”提示**，它调用的是坏路径，点多少次都是同一个错。先在终端把环境装好。

---

## 九、数据存储

```
data/users.json         用户（含初始管理员）
data/courses.json       课程
data/enrollments.json   选课记录
data/tokens.json        登录 Token
```

- 删掉这些文件再启动服务端，会恢复成只有 `admin / admin123` 的初始状态；
- 数据文件损坏时服务端会把它备份成 `*.bad-时间戳` 并返回 503，不会静默覆盖；
- 可用环境变量换目录：

  ```powershell
  $env:DATA_DIR = "D:\course-data"
  .\.venv\Scripts\python.exe server.py
  ```

---

## 十、常见报错对照

| 报错 | 原因 | 处理 |
|---|---|---|
| `Could not open requirements file` | 不在项目目录 | 先 `cd` 到项目目录 |
| `ModuleNotFoundError: No module named 'fastapi'` | 用了没装依赖的解释器 | 换 `.venv` 里的 python，或重新 `pip install` |
| `Cannot run program ... python.exe ... CreateProcess error=2` | PyCharm 记的解释器路径不存在 | 重选解释器，见第八节 |
| `无法将 .\.venv\Scripts\python.exe 项识别为 ...` / 找不到该路径 | 当前终端不在项目根目录（常见是多套了一层同名文件夹，或 .venv 建在别处） | `cd` 到直接含 `server.py` 与 `.venv` 的那一层再执行 |
| `[Errno 10048] address already in use` | 8000 已被占用（常见是上一个窗口没关） | 先停掉旧服务；确实要换端口时，`client.py` 里的 `BASE_URL` 也要一起改 |
| `Can't open file ... server.p` | 文件名打错 | 写全 `server.py` |
| `UnicodeDecodeError: 'gbk' codec can't decode` | 旧版 `requirements.txt` 带中文注释 | `git pull` 或重新下载，最新版是纯 ASCII |
| 客户端提示“连接服务端失败” | 服务端没启动 | 先启动服务端并保持窗口 |
| `401` / “登录已失效” | 没带 token 或 token 失效 | 重新登录；`/docs` 里点 Authorize |
| `403` | 身份不对（学生调管理接口、管理员选课） | 用对应角色的账号 |
| 启动时提示 `xxx 不是合法 JSON` | 数据文件损坏 | 已自动备份重建，查看 `data/*.bad-*` |

---

## 十一、快速自检清单

按顺序执行，全部通过就说明环境没问题：

1. `python -V` → 3.9 以上
2. `.\.venv\Scripts\python.exe -c "import fastapi, uvicorn, requests"` → 无报错
3. `.\.venv\Scripts\python.exe server.py` → 出现 `Uvicorn running`
4. 浏览器打开 `/docs` → 五个分组可见
5. 客户端用 `admin / admin123` 登录 → 进入管理员菜单
6. `.\.venv\Scripts\python.exe test_api.py` → 50 项通过

---

## 说明与局限

本项目是课程设计：JSON 文件存储、Token 无有效期、密码明文保存，适合本地演示和学习，不适合直接用于生产环境。并发只在单进程内做了保护，开多个 worker 前需要换成数据库。

## License

[MIT](LICENSE)
