"""校园选课系统 FastAPI 服务端。运行：python server.py"""

import logging
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import RLock
from typing import Annotated, Literal, NoReturn, Optional

import uvicorn
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator

import storage

logger = logging.getLogger(__name__)

# 选课/退选/建课这类“读-改-写”操作放在同一把锁里，
# 只对单进程有效；多 worker 必须换成数据库事务。
WRITE_LOCK = RLock()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """服务启动时准备数据文件（新写法，替代已弃用的 on_event）。"""
    storage.initialize()
    yield


app = FastAPI(
    title="校园选课管理系统",
    description="使用 JSON 本地文件保存数据的入门项目 API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(storage.DataCorruptedError)
async def data_corrupted_handler(request: Request, exc: storage.DataCorruptedError) -> JSONResponse:
    """数据文件损坏时返回 503，绝不把坏文件当成空数据写回。"""
    logger.warning("%s %s 数据文件损坏：%s", request.method, request.url.path, exc)
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": f"数据文件异常：{exc}"})


# 用 Literal 限定取值范围，非法状态会由 Pydantic 自动返回 422
CourseStatus = Literal["开放选课", "关闭选课"]

# 编号会出现在 URL 路径里，必须排除 / ? # 空格等字符
ID_PATTERN = r"^[A-Za-z0-9_\-\u4e00-\u9fff]{1,30}$"


def check_id(value: str) -> str:
    """编号校验，错误信息用中文，方便命令行客户端直接显示。"""
    if isinstance(value, str) and not re.fullmatch(ID_PATTERN, value):
        raise ValueError("编号只能包含中文、字母、数字、下划线或短横线，且不能有空格、/ ? #")
    return value


class LoginInput(BaseModel):
    """登录请求体。"""
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=100)


class StudentInput(BaseModel):
    """创建学生的请求体。"""
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=40, pattern=ID_PATTERN)
    password: str = Field(min_length=4, max_length=100)

    # noinspection PyDecorator
    # Pydantic v2 规定 @classmethod 必须写在 @field_validator 之下，
    # 于是 field_validator 接收到的是 classmethod 对象，PyCharm 的 PyDecorator 检查会误报；
    # 运行时行为正确，由 test_api.py 的 422 用例覆盖。
    @field_validator("username", mode="before")
    @classmethod
    def username_pattern(cls, value: str) -> str:
        """校验学号格式。"""
        return check_id(value)

    # noinspection PyDecorator
    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        """拒绝全空白密码。"""
        if not value.strip():
            raise ValueError("密码不能全是空白字符")
        return value


class CourseInput(BaseModel):
    """创建课程的请求体。"""
    model_config = ConfigDict(extra="forbid")

    course_id: str = Field(min_length=1, max_length=30, pattern=ID_PATTERN)
    name: str = Field(min_length=1, max_length=100)
    teacher: str = Field(min_length=1, max_length=60)
    credits: float = Field(gt=0, le=30)
    capacity: int = Field(gt=0, le=10000)
    status: CourseStatus = "开放选课"

    # noinspection PyDecorator
    @field_validator("course_id", mode="before")
    @classmethod
    def course_id_pattern(cls, value: str) -> str:
        """校验课程编号格式。"""
        return check_id(value)

    # noinspection PyDecorator
    @field_validator("name", "teacher")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        """去掉首尾空白并拒绝空值。"""
        if not value.strip():
            raise ValueError("不能全是空白字符")
        return value.strip()


class CourseUpdate(BaseModel):
    """修改课程的请求体。"""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    teacher: str = Field(min_length=1, max_length=60)
    credits: float = Field(gt=0, le=30)
    capacity: int = Field(gt=0, le=10000)
    status: CourseStatus

    # noinspection PyDecorator
    @field_validator("name", "teacher")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        """去掉首尾空白并拒绝空值。"""
        if not value.strip():
            raise ValueError("不能全是空白字符")
        return value.strip()


def fail(code: int, message: str) -> NoReturn:
    """抛出带中文提示的 HTTP 错误。"""
    raise HTTPException(status_code=code, detail=message)


# HTTPBearer 会让 /docs 出现 Authorize 按钮，调试时不用手写请求头
bearer_scheme = HTTPBearer(auto_error=False)


def auth_token(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> str:
    """从请求头中取出 Bearer 凭证。"""
    if credentials is None or credentials.scheme.lower() != "bearer":
        fail(401, "请先登录并在请求头中提供 Bearer Token")
    return credentials.credentials


def current_user(token: Annotated[str, Depends(auth_token)]) -> dict:
    """根据 token 找到当前用户。"""
    token_row = next((t for t in storage.load("tokens") if t["token"] == token), None)
    if not token_row:
        fail(401, "登录凭证无效或已失效")
    user = next((u for u in storage.load("users") if u["id"] == token_row["user_id"]), None)
    if not user or (user["role"] == "student" and not user.get("active", True)):
        fail(401, "账号不存在或已停用，请重新登录")
    return user


def admin_only(user: Annotated[dict, Depends(current_user)]) -> dict:
    """只允许管理员继续。"""
    if user["role"] != "admin":
        fail(403, "只有管理员可以执行此操作")
    return user


def student_only(user: Annotated[dict, Depends(current_user)]) -> dict:
    """只允许学生继续。"""
    if user["role"] != "student":
        fail(403, "该功能仅限学生账号使用，管理员不能代替学生选课")
    return user


StudentDep = Annotated[dict, Depends(student_only)]

# 不同功能使用不同路由：登录、管理员、课程查询、选课、个人课程
auth_router = APIRouter(prefix="/auth", tags=["登录"])
admin_router = APIRouter(prefix="/admin", tags=["管理员"], dependencies=[Depends(admin_only)])
course_router = APIRouter(prefix="/courses", tags=["课程查询"])
enroll_router = APIRouter(prefix="/courses", tags=["选课"])
me_router = APIRouter(prefix="/me", tags=["我的"])


def course_view(course: dict, enrollments: list) -> dict:
    """给课程补上已选人数和剩余名额。"""
    selected = sum(1 for e in enrollments if e["course_id"] == course["course_id"])
    return {**course, "selected": selected, "remaining": max(0, course["capacity"] - selected)}


@app.get("/", tags=["首页"])
def home() -> dict:
    """服务说明与文档入口。"""
    return {"message": "校园选课管理系统 API", "docs": "/docs"}


@auth_router.post("/login")
def login(data: LoginInput) -> dict:
    """登录并签发 token。"""
    users = storage.load("users")
    user = next((u for u in users if u["username"] == data.username and u["password"] == data.password), None)
    if not user:
        fail(401, "用户名或密码错误")
    if user["role"] == "student" and not user.get("active", True):
        fail(403, "该学生账号已停用")
    token = secrets.token_urlsafe(24)
    with WRITE_LOCK:
        tokens = [t for t in storage.load("tokens") if t["user_id"] != user["id"]]
        tokens.append({"token": token, "user_id": user["id"]})
        storage.save("tokens", tokens)
    return {"token": token, "role": user["role"], "username": user["username"]}


@auth_router.post("/logout", dependencies=[Depends(current_user)])
def logout(token: Annotated[str, Depends(auth_token)]) -> dict:
    """注销当前 token。"""
    with WRITE_LOCK:
        storage.save("tokens", [t for t in storage.load("tokens") if t["token"] != token])
    return {"message": "已退出登录"}


# ---------------- 管理员：学生管理 ----------------
@admin_router.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(data: StudentInput) -> dict:
    """管理员创建学生账号。"""
    with WRITE_LOCK:
        users = storage.load("users")
        if any(u["username"] == data.username for u in users):
            fail(409, "学号/用户名已存在")
        user = {
            "id": data.username,
            "username": data.username,
            "password": data.password,
            "role": "student",
            "active": True,
        }
        users.append(user)
        storage.save("users", users)
        return {"id": user["id"], "username": user["username"], "active": True}


@admin_router.get("/students")
def list_students() -> list:
    """查看学生列表。"""
    students = (u for u in storage.load("users") if u["role"] == "student")
    return [{"id": u["id"], "username": u["username"], "active": u.get("active", True)} for u in students]


@admin_router.patch("/students/{student_id}/active")
def set_student_active(student_id: str, active: Annotated[bool, Query()]) -> dict:
    """启用或停用学生。"""
    with WRITE_LOCK:
        users = storage.load("users")
        student = next((u for u in users if u["id"] == student_id and u["role"] == "student"), None)
        if not student:
            fail(404, "学生不存在")
        student["active"] = active
        storage.save("users", users)
        if not active:
            storage.save("tokens", [t for t in storage.load("tokens") if t["user_id"] != student_id])
        return {"message": "已启用" if active else "已停用", "student_id": student_id, "active": active}


@admin_router.delete("/students/{student_id}")
def delete_student(student_id: str) -> dict:
    """删除没有选课记录的学生。"""
    with WRITE_LOCK:
        users = storage.load("users")
        if not any(u["id"] == student_id and u["role"] == "student" for u in users):
            fail(404, "学生不存在")
        count = sum(1 for e in storage.load("enrollments") if e["student_id"] == student_id)
        if count:
            fail(409, f"该学生还有{count}条选课记录，不能直接删除，请先停用账号")
        storage.save("users", [u for u in users if u["id"] != student_id])
        storage.save("tokens", [t for t in storage.load("tokens") if t["user_id"] != student_id])
        return {"message": "学生已删除"}


# ---------------- 管理员 + 公开：课程 ----------------
@admin_router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(data: CourseInput) -> dict:
    """管理员创建课程。"""
    with WRITE_LOCK:
        courses = storage.load("courses")
        if any(c["course_id"] == data.course_id for c in courses):
            fail(409, "课程编号不能重复")
        course = data.model_dump()
        courses.append(course)
        storage.save("courses", courses)
        return course_view(course, [])


@admin_router.put("/courses/{course_id}")
def update_course(course_id: str, data: CourseUpdate) -> dict:
    """修改课程信息。"""
    with WRITE_LOCK:
        courses = storage.load("courses")
        course = next((c for c in courses if c["course_id"] == course_id), None)
        if not course:
            fail(404, "课程不存在")
        enrollments = storage.load("enrollments")
        selected = sum(1 for e in enrollments if e["course_id"] == course_id)
        if data.capacity < selected:
            fail(409, f"课程容量不能小于已选人数（{selected}人）")
        course.update(data.model_dump())
        storage.save("courses", courses)
        return course_view(course, enrollments)


@admin_router.delete("/courses/{course_id}")
def delete_course(course_id: str) -> dict:
    """删除没有选课记录的课程。"""
    with WRITE_LOCK:
        courses = storage.load("courses")
        if not any(c["course_id"] == course_id for c in courses):
            fail(404, "课程不存在")
        count = sum(1 for e in storage.load("enrollments") if e["course_id"] == course_id)
        if count:
            fail(409, f"该课程还有{count}条选课记录，请先通知学生退选后再删除")
        storage.save("courses", [c for c in courses if c["course_id"] != course_id])
        return {"message": "课程已删除"}


@admin_router.get("/courses/{course_id}/students")
def course_students(course_id: str) -> list:
    """查看某门课的选课名单。"""
    if not any(c["course_id"] == course_id for c in storage.load("courses")):
        fail(404, "课程不存在")
    users = {u["id"]: u["username"] for u in storage.load("users")}
    return [
        {"student_id": e["student_id"], "username": users.get(e["student_id"], e["student_id"])}
        for e in storage.load("enrollments")
        if e["course_id"] == course_id
    ]


@course_router.get("")
def list_courses(keyword: Annotated[Optional[str], Query()] = None) -> list:
    """课程列表，可按编号、名称或教师搜索。"""
    courses = storage.load("courses")
    if keyword:
        key = keyword.casefold()
        courses = [
            c
            for c in courses
            if key in c["course_id"].casefold() or key in c["name"].casefold() or key in c["teacher"].casefold()
        ]
    enrollments = storage.load("enrollments")
    return [course_view(c, enrollments) for c in courses]


@course_router.get("/{course_id}")
def get_course(course_id: str) -> dict:
    """查看课程详情。"""
    course = next((c for c in storage.load("courses") if c["course_id"] == course_id), None)
    if not course:
        fail(404, "课程不存在")
    return course_view(course, storage.load("enrollments"))


# ---------------- 学生：选课、退课、我的课程 ----------------
@enroll_router.post("/{course_id}/enroll", status_code=status.HTTP_201_CREATED)
def enroll(course_id: str, student: StudentDep) -> dict:
    """学生选课。"""
    with WRITE_LOCK:
        courses = storage.load("courses")
        course = next((c for c in courses if c["course_id"] == course_id), None)
        if not course:
            fail(404, "课程不存在")
        enrollments = storage.load("enrollments")
        if any(e["student_id"] == student["id"] and e["course_id"] == course_id for e in enrollments):
            fail(409, "你已经选择过这门课程，不能重复选择")
        if course["status"] != "开放选课":
            fail(409, "课程已关闭，不能继续选课")
        if sum(1 for e in enrollments if e["course_id"] == course_id) >= course["capacity"]:
            fail(409, "选课失败：该课程已经满员。")
        enrollments.append({"student_id": student["id"], "course_id": course_id})
        storage.save("enrollments", enrollments)
        return {"message": "选课成功", "course": course_view(course, enrollments)}


@enroll_router.delete("/{course_id}/enroll")
def drop_course(course_id: str, student: StudentDep) -> dict:
    """学生退选。"""
    with WRITE_LOCK:
        if not any(c["course_id"] == course_id for c in storage.load("courses")):
            fail(404, "课程不存在")
        enrollments = storage.load("enrollments")
        if not any(e["student_id"] == student["id"] and e["course_id"] == course_id for e in enrollments):
            fail(404, "你没有选择这门课程，无法退选")
        keep = [e for e in enrollments if not (e["student_id"] == student["id"] and e["course_id"] == course_id)]
        storage.save("enrollments", keep)
        return {"message": "退选成功，课程剩余名额已恢复"}


@me_router.get("/courses")
def my_courses(student: StudentDep) -> list:
    """查看当前学生的已选课程。"""
    selected_ids = {e["course_id"] for e in storage.load("enrollments") if e["student_id"] == student["id"]}
    enrollments = storage.load("enrollments")
    return [course_view(c, enrollments) for c in storage.load("courses") if c["course_id"] in selected_ids]


for router in (auth_router, admin_router, course_router, enroll_router, me_router):
    app.include_router(router)


if __name__ == "__main__":
    # 直接传入 app 对象，这样从任何目录执行本文件都能启动
    uvicorn.run(app, host="127.0.0.1", port=8000)
