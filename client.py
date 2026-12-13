"""校园选课系统命令行客户端。客户端只通过 HTTP 调用服务端。"""

from urllib.parse import quote

import requests

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 5


def course_path(course_id: str, suffix: str = "") -> str:
    """把课程编号编码后拼进路径，避免 #、? 之类的字符截断 URL。"""
    return f"/courses/{quote(course_id, safe='')}{suffix}"


class ApiClient:
    def __init__(self):
        self.token = None

    def request(self, method, path, **kwargs):
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            response = requests.request(method, BASE_URL + path, headers=headers, timeout=TIMEOUT, **kwargs)
        except requests.RequestException as exc:
            print(f"连接服务端失败：{exc}。请确认服务端已启动。")
            return None
        try:
            result = response.json()
        except ValueError:
            result = {"detail": response.text or "服务端返回了无法识别的数据"}
        if not response.ok:
            detail = result.get("detail", "请求失败") if isinstance(result, dict) else result
            if isinstance(detail, list):
                detail = "；".join(
                    str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail
                )
            print(f"操作失败（HTTP {response.status_code}）：{detail}")
            if response.status_code == 401 and self.token:
                self.token = None
                print("登录已失效，请重新登录。")
            return None
        return result


def ask(prompt):
    return input(prompt).strip()


def ask_secret(prompt):
    """密码原样返回：不去空格，避免和服务端保存的密码对不上。"""
    return input(prompt)


def show_courses(courses):
    if not courses:
        print("没有找到课程。")
        return
    print("\n课程编号 | 课程名称 | 教师 | 学分 | 已选/容量 | 剩余 | 状态")
    print("-" * 78)
    for c in courses:
        row = (
            f"{c['course_id']} | {c['name']} | {c['teacher']} | {c['credits']} | "
            f"{c['selected']}/{c['capacity']} | {c['remaining']} | {c['status']}"
        )
        print(row)


def show_course_detail(api):
    course_id = ask("请输入课程编号：")
    course = api.request("GET", course_path(course_id))
    if course:
        print("课程详情：")
        for key, label in [
            ("course_id", "课程编号"),
            ("name", "课程名称"),
            ("teacher", "任课教师"),
            ("credits", "学分"),
            ("capacity", "课程容量"),
            ("selected", "已选人数"),
            ("remaining", "剩余名额"),
            ("status", "课程状态"),
        ]:
            print(f"{label}：{course.get(key, '-')}")


def student_menu(api):
    while True:
        print("\n===== 学生菜单 =====")
        print("1. 查看全部课程")
        print("2. 搜索课程")
        print("3. 查看课程详情")
        print("4. 选择课程")
        print("5. 退选课程")
        print("6. 查看我的课程")
        print("7. 退出登录")
        choice = ask("请选择：")
        if choice == "1":
            show_courses(api.request("GET", "/courses") or [])
        elif choice == "2":
            keyword = ask("输入课程名称、编号或教师姓名：")
            show_courses(api.request("GET", "/courses", params={"keyword": keyword}) or [])
        elif choice == "3":
            show_course_detail(api)
        elif choice == "4":
            course_id = ask("请输入要选择的课程编号：")
            result = api.request("POST", course_path(course_id, "/enroll"))
            if result:
                print(result["message"])
        elif choice == "5":
            course_id = ask("请输入要退选的课程编号：")
            result = api.request("DELETE", course_path(course_id, "/enroll"))
            if result:
                print(result["message"])
        elif choice == "6":
            show_courses(api.request("GET", "/me/courses") or [])
        elif choice == "7":
            api.request("POST", "/auth/logout")
            api.token = None
            print("已退出登录。")
            return
        else:
            print("请输入有效菜单编号。")


def admin_menu(api):
    while True:
        print("\n===== 管理员菜单 =====")
        print("1. 创建学生")
        print("2. 查看学生")
        print("3. 启用或停用学生")
        print("4. 创建课程")
        print("5. 修改课程")
        print("6. 删除课程")
        print("7. 查看课程选课名单")
        print("8. 查看课程列表")
        print("9. 退出登录")
        choice = ask("请选择：")
        if choice == "1":
            data = {"username": ask("学号/用户名："), "password": ask_secret("初始密码（至少4位）：")}
            result = api.request("POST", "/admin/students", json=data)
            if result:
                print(f"已创建学生：{result['username']}")
        elif choice == "2":
            students = api.request("GET", "/admin/students") or []
            if not students:
                print("暂无学生。")
            for s in students:
                print(f"{s['id']} | {'启用' if s['active'] else '停用'}")
        elif choice == "3":
            student_id = ask("输入学号：")
            active = ask("输入 1 启用，0 停用：")
            if active in ("0", "1"):
                result = api.request("PATCH", f"/admin/students/{student_id}/active", params={"active": active == "1"})
                if result:
                    print(result["message"])
            else:
                print("请输入 1 或 0。")
        elif choice == "4":
            data = course_form()
            result = api.request("POST", "/admin/courses", json=data)
            if result:
                print("课程创建成功。")
        elif choice == "5":
            course_id = ask("请输入要修改的课程编号：")
            data = course_form(include_id=False)
            result = api.request("PUT", f"/admin/courses/{quote(course_id, safe='')}", json=data)
            if result:
                print("课程修改成功。")
        elif choice == "6":
            course_id = ask("请输入要删除的课程编号：")
            result = api.request("DELETE", f"/admin/courses/{quote(course_id, safe='')}")
            if result:
                print(result["message"])
        elif choice == "7":
            course_id = ask("请输入课程编号：")
            students = api.request("GET", f"/admin/courses/{quote(course_id, safe='')}/students")
            if students is not None:
                if students:
                    for s in students:
                        print(f"{s['student_id']} | {s['username']}")
                else:
                    print("该课程目前没有学生选课。")
        elif choice == "8":
            show_courses(api.request("GET", "/courses") or [])
        elif choice == "9":
            api.request("POST", "/auth/logout")
            api.token = None
            print("已退出登录。")
            return
        else:
            print("请输入有效菜单编号。")


def ask_number(prompt, cast, hint="请输入数字。"):
    """数字输入错了就重问，而不是让整个程序退出。"""
    while True:
        raw = ask(prompt)
        try:
            return cast(raw)
        except ValueError:
            print(hint)


def choose_status():
    print("1. 开放选课")
    print("2. 关闭选课")
    while True:
        choice = ask("请选择课程状态：")
        if choice == "1":
            return "开放选课"
        if choice == "2":
            return "关闭选课"
        print("请输入 1 或 2。")


def course_form(include_id=True) -> dict:
    course_id = ask("课程编号：") if include_id else ""
    form = {
        "name": ask("课程名称："),
        "teacher": ask("任课教师："),
        "credits": ask_number("学分：", float, "学分要填数字，例如 3 或 2.5。"),
        "capacity": ask_number("课程容量：", int, "容量要填整数，例如 40。"),
        "status": choose_status(),
    }
    # 编号只出现在创建课程时，修改课程不能带 course_id（服务端 extra="forbid"）
    return {"course_id": course_id, **form} if include_id else form


def main():
    api = ApiClient()
    while True:
        print("\n===== 校园选课系统 =====\n1. 登录\n0. 退出")
        choice = ask("请选择：")
        if choice == "0":
            print("再见。")
            return
        if choice != "1":
            print("请输入有效菜单编号。")
            continue
        username = ask("用户名/学号：")
        password = ask_secret("密码：")
        result = api.request("POST", "/auth/login", json={"username": username, "password": password})
        if not result:
            continue
        api.token = result["token"]
        print(f"登录成功，欢迎 {result['username']}！")
        if result["role"] == "admin":
            admin_menu(api)
        else:
            student_menu(api)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyboardInterrupt):
        print("\n输入已取消或格式不正确，程序结束。")
