# 校园选课管理系统

一个基于 **FastAPI** 与 **命令行** 的校园选课系统。命令行客户端通过 HTTP 调用服务端接口，服务端把用户、课程和选课记录保存为本地 JSON 文件，重启后数据不丢失。

## 功能

- 登录、退出登录，Token 鉴权，管理员与学生权限隔离
- 管理员：创建学生、查看学生、启用/停用学生、创建课程、修改课程、删除课程、查看课程选课名单
- 学生：查看全部课程、按编号/名称/教师搜索、查看课程详情与剩余名额、选课、退选、查看已选课程
- 业务规则全部在服务端校验：重复选课、课程已关闭、名额已满、账号被停用、越权操作、编号重复等
- 输入有白名单：课程编号与学号只允许中文、字母、数字、下划线和短横线，避免 `/`、`#` 之类的字符破坏 URL
- 并发保护：选课、退选、建课等读改写操作加了进程内写锁；数据文件损坏时返回 503 并自动备份，不会静默覆盖
- 接口文档：<http://127.0.0.1:8000/docs>，登录后点右上角 **Authorize** 填入 token 即可调试受保护接口

## 目录结构

```
server.py        FastAPI 服务端：路由、校验、鉴权、业务规则
client.py        命令行客户端：菜单、HTTP 调用、结果打印
storage.py       JSON 存储：初始化、读取、原子写入
test_api.py      50 项端到端测试（真实 HTTP 请求）
data/            运行时生成的数据文件
requirements.txt 依赖
启动服务端.bat     Windows 下双击启动
启动客户端.bat     Windows 下双击启动
运行测试.bat       Windows 下双击运行测试
```

## 快速开始

需要 Python 3.9 及以上版本。

```bash
git clone https://github.com/WL8776/campus-course-selection-system.git
cd campus-course-selection-system
python -m pip install -r requirements.txt
```

打开两个终端，先启动服务端：

```bash
python server.py
```

再启动客户端：

```bash
python client.py
```

Windows 也可以直接双击 `启动服务端.bat` 和 `启动客户端.bat`。

初始管理员账号：`admin` / `admin123`。学生账号由管理员在菜单里创建。

## 接口

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/auth/login` | 公开 | 登录，返回 Token |
| POST | `/auth/logout` | 已登录 | 注销当前 Token |
| POST | `/admin/students` | 管理员 | 创建学生 |
| GET | `/admin/students` | 管理员 | 学生列表 |
| PATCH | `/admin/students/{id}/active` | 管理员 | 启用/停用学生 |
| DELETE | `/admin/students/{id}` | 管理员 | 删除无选课记录的学生 |
| POST | `/admin/courses` | 管理员 | 创建课程 |
| PUT | `/admin/courses/{id}` | 管理员 | 修改课程 |
| DELETE | `/admin/courses/{id}` | 管理员 | 删除无选课记录的课程 |
| GET | `/admin/courses/{id}/students` | 管理员 | 课程选课名单 |
| GET | `/courses?keyword=` | 公开 | 课程列表与搜索 |
| GET | `/courses/{id}` | 公开 | 课程详情与剩余名额 |
| POST | `/courses/{id}/enroll` | 学生 | 选课 |
| DELETE | `/courses/{id}/enroll` | 学生 | 退选 |
| GET | `/me/courses` | 学生 | 我的已选课程 |

完整定义见 `/docs`。

## 测试

先启动服务端，再运行：

```bash
python test_api.py
```

50 项检查覆盖登录、权限、重复选课、满员、退选恢复名额、停用账号、删除保护、搜索，以及编号格式、空白输入等边界情况。脚本会自动清理测试数据，可以重复运行。

## 数据存储

首次启动时自动生成：

```
data/users.json         用户（含初始管理员）
data/courses.json       课程
data/enrollments.json   选课记录
data/tokens.json        登录 Token
```

删除这些文件后重新启动服务端即可恢复初始状态。也可以通过环境变量 `DATA_DIR` 指定其他目录：

```powershell
$env:DATA_DIR = "D:\course-data"
python server.py
```

## 说明

这是一个课程设计项目：JSON 文件存储、Token 无有效期、密码明文保存，适合本地演示和学习，不适合直接用于生产环境。

## 常见问题

**提示 `Could not open requirements file`**
当前目录不对，先 `cd` 到项目目录再执行 `pip install`。

**提示 `AttributeError: 'FieldInfo' object has no attribute 'in_'`**
`fastapi` 版本太旧（0.100 与新版 `pydantic` 不兼容），执行 `python -m pip install -U -r requirements.txt` 升级。

**客户端提示“连接服务端失败”**
先启动服务端并保持窗口运行；端口被占用时先关掉旧的服务端进程。

**PyCharm 里 import 有波浪线**
解释器没选对。`File → Settings → Project → Python Interpreter` 选择项目里的 `.venv`，然后等待重建索引。

**PyCharm 提示“Python 解释器无效”**
项目被移动、或者 `.venv` 被删除重建后，PyCharm 记录的旧路径就失效了。在
`File → Settings → Project → Python Interpreter` 里把解释器重新指向
`<项目目录>\.venv\Scripts\python.exe`；如果列表里那项是红的，先删掉再加回来，
最后执行一次 `File → Invalidate Caches… → Invalidate and Restart`。`.venv` 不要提交到仓库，
它只在本机存在。

**`pip install -r requirements.txt` 报 `UnicodeDecodeError: 'gbk' codec can't decode`**
这是旧版本的依赖文件带了中文注释、在中文 Windows 下被按 GBK 解码导致的，最新仓库已经改成纯 ASCII 注释。
如果本地还是旧文件，执行 `git pull` 或重新下载即可。

## License

[MIT](LICENSE)

