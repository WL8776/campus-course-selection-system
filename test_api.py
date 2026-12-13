"""端到端测试：通过真实 HTTP 请求验证服务端的业务规则。

用法（先在一个终端启动服务端，再运行本脚本）：
    python test_api.py

建议使用独立的数据目录运行服务端，避免影响正式数据：
    set DATA_DIR=data/test
    python -m uvicorn server:app --port 8000

脚本结束时会自动删除自己创建的测试学生和测试课程。
"""

import os
import sys
import threading
from urllib.parse import quote

import requests

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")
STUDENTS = ["stu_test_01", "stu_test_02"]
COURSES = ["CS101", "CS102", "BAD1", "BLANK1", "CONC1"]
passed = 0
failed: list[str] = []


def check(label, condition, extra=""):
    global passed
    if condition:
        passed += 1
        print(f"[通过] {label}")
    else:
        failed.append(label)
        print(f"[失败] {label} {extra}")


def login(username, password):
    r = requests.post(f"{BASE}/auth/login", json={"username": username, "password": password}, timeout=5)
    return r, ({"Authorization": "Bearer " + r.json()["token"]} if r.status_code == 200 else None)


def cleanup(admin_headers):
    """删除测试数据，保证脚本可以重复运行。"""
    for name in STUDENTS:
        # 上一次可能停在“停用学生”那一步，先启用再清理
        requests.patch(
            f"{BASE}/admin/students/{name}/active",
            headers=admin_headers,
            params={"active": "true"},
            timeout=5,
        )
        _, headers = login(name, "1234")
        if headers:
            for course in requests.get(f"{BASE}/me/courses", headers=headers, timeout=5).json():
                requests.delete(f"{BASE}/courses/{course['course_id']}/enroll", headers=headers, timeout=5)
        requests.delete(f"{BASE}/admin/students/{name}", headers=admin_headers, timeout=5)
    for course_id in COURSES:
        requests.delete(f"{BASE}/admin/courses/{course_id}", headers=admin_headers, timeout=5)


def main():
    admin_r, ah = login("admin", "admin123")
    if admin_r.status_code != 200:
        print("无法用 admin/admin123 登录，请确认服务端已启动并已初始化数据。")
        return
    check("管理员登录", admin_r.status_code == 200)
    check("错误密码返回 401", login("admin", "wrong")[0].status_code == 401)
    check("无 Token 不能建课程", requests.post(f"{BASE}/admin/courses", json={}, timeout=5).status_code == 401)

    cleanup(ah)  # 上一次运行若中断，这里先清场

    stu = STUDENTS[0]
    r = requests.post(f"{BASE}/admin/students", headers=ah, json={"username": stu, "password": "1234"}, timeout=5)
    check("创建学生", r.status_code == 201, r.text)
    check(
        "学号不能重复",
        requests.post(
            f"{BASE}/admin/students", headers=ah, json={"username": stu, "password": "1234"}, timeout=5
        ).status_code
        == 409,
    )
    check(
        "学生列表包含新学生",
        any(s["id"] == stu for s in requests.get(f"{BASE}/admin/students", headers=ah, timeout=5).json()),
    )

    c1 = {
        "course_id": "CS101",
        "name": "Python 程序设计",
        "teacher": "张老师",
        "credits": 3,
        "capacity": 2,
        "status": "开放选课",
    }
    c2 = {
        "course_id": "CS102",
        "name": "高等数学",
        "teacher": "李老师",
        "credits": 4,
        "capacity": 1,
        "status": "关闭选课",
    }
    check("创建课程", requests.post(f"{BASE}/admin/courses", headers=ah, json=c1, timeout=5).status_code == 201)
    check("创建关闭状态课程", requests.post(f"{BASE}/admin/courses", headers=ah, json=c2, timeout=5).status_code == 201)
    check("课程编号不能重复", requests.post(f"{BASE}/admin/courses", headers=ah, json=c1, timeout=5).status_code == 409)
    check(
        "非法课程状态被拒绝",
        requests.post(
            f"{BASE}/admin/courses", headers=ah, json={**c1, "course_id": "BAD1", "status": "随便写"}, timeout=5
        ).status_code
        == 422,
    )
    check(
        "缺少必填字段返回 422",
        requests.post(f"{BASE}/admin/courses", headers=ah, json={"course_id": "BAD1"}, timeout=5).status_code == 422,
    )
    check(
        "课程编号含斜杠被拒绝",
        requests.post(f"{BASE}/admin/courses", headers=ah, json={**c1, "course_id": "A/B"}, timeout=5).status_code
        == 422,
    )
    check(
        "课程编号含井号被拒绝",
        requests.post(f"{BASE}/admin/courses", headers=ah, json={**c1, "course_id": "C#1"}, timeout=5).status_code
        == 422,
    )
    check(
        "课程名全空白被拒绝",
        requests.post(
            f"{BASE}/admin/courses", headers=ah, json={**c1, "course_id": "BLANK1", "name": "   "}, timeout=5
        ).status_code
        == 422,
    )
    check(
        "学号含空格被拒绝",
        requests.post(
            f"{BASE}/admin/students", headers=ah, json={"username": "s 1", "password": "1234"}, timeout=5
        ).status_code
        == 422,
    )
    check(
        "空白密码被拒绝",
        requests.post(
            f"{BASE}/admin/students", headers=ah, json={"username": "stu_blank", "password": "    "}, timeout=5
        ).status_code
        == 422,
    )
    r = requests.post(f"{BASE}/admin/courses", headers=ah, json={**c1, "course_id": "数据结构"}, timeout=5)
    check("中文课程编号可以使用", r.status_code == 201, r.text)
    if r.status_code == 201:
        requests.delete(f"{BASE}/admin/courses/{quote('数据结构', safe='')}", headers=ah, timeout=5)

    sr, sh = login(stu, "1234")
    check("学生登录", sr.status_code == 200 and sr.json()["role"] == "student")
    check("学生不能创建课程", requests.post(f"{BASE}/admin/courses", headers=sh, json=c1, timeout=5).status_code == 403)
    check(
        "管理员不能冒充学生选课",
        requests.post(f"{BASE}/courses/CS101/enroll", headers=ah, timeout=5).status_code == 403,
    )

    check("学生选课成功", requests.post(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5).status_code == 201)
    check("不能重复选同一门课", requests.post(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5).status_code == 409)
    r = requests.post(f"{BASE}/courses/CS102/enroll", headers=sh, timeout=5)
    check("关闭的课程不能选", r.status_code == 409 and "关闭" in r.json()["detail"], r.text)
    check(
        "选不存在的课程返回 404", requests.post(f"{BASE}/courses/NOPE/enroll", headers=sh, timeout=5).status_code == 404
    )
    check("课程详情含剩余名额", requests.get(f"{BASE}/courses/CS101", timeout=5).json()["remaining"] == 1)
    check(
        "按教师搜索",
        any(
            c["course_id"] == "CS101"
            for c in requests.get(f"{BASE}/courses", params={"keyword": "张老师"}, timeout=5).json()
        ),
    )
    check(
        "按名称搜索",
        any(
            c["course_id"] == "CS102"
            for c in requests.get(f"{BASE}/courses", params={"keyword": "高等数学"}, timeout=5).json()
        ),
    )
    check(
        "个人已选课程",
        [c["course_id"] for c in requests.get(f"{BASE}/me/courses", headers=sh, timeout=5).json()] == ["CS101"],
    )
    check(
        "有选课记录时不能删课程",
        requests.delete(f"{BASE}/admin/courses/CS101", headers=ah, timeout=5).status_code == 409,
    )
    check(
        "有选课记录时不能删学生",
        requests.delete(f"{BASE}/admin/students/{stu}", headers=ah, timeout=5).status_code == 409,
    )
    check("课程名单可查", len(requests.get(f"{BASE}/admin/courses/CS101/students", headers=ah, timeout=5).json()) == 1)
    check("退选成功", requests.delete(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5).status_code == 200)
    check("重复退选返回 404", requests.delete(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5).status_code == 404)
    check("退选后名额恢复", requests.get(f"{BASE}/courses/CS101", timeout=5).json()["remaining"] == 2)

    requests.post(f"{BASE}/admin/students", headers=ah, json={"username": STUDENTS[1], "password": "1234"}, timeout=5)
    requests.put(
        f"{BASE}/admin/courses/CS102",
        headers=ah,
        json={"name": "高等数学", "teacher": "李老师", "credits": 4, "capacity": 1, "status": "开放选课"},
        timeout=5,
    )
    s2h = login(STUDENTS[1], "1234")[1]
    check(
        "第一个学生占满名额", requests.post(f"{BASE}/courses/CS102/enroll", headers=s2h, timeout=5).status_code == 201
    )
    r = requests.post(f"{BASE}/courses/CS102/enroll", headers=sh, timeout=5)
    check("满员后选课失败", r.status_code == 409 and "满员" in r.json()["detail"], r.text)
    requests.post(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5)
    requests.post(f"{BASE}/courses/CS101/enroll", headers=s2h, timeout=5)
    r = requests.put(
        f"{BASE}/admin/courses/CS101",
        headers=ah,
        json={"name": "Python 程序设计", "teacher": "张老师", "credits": 3, "capacity": 1, "status": "开放选课"},
        timeout=5,
    )
    check("容量不能改得小于已选人数", r.status_code == 409, r.text)
    check(
        "修改课程信息成功",
        requests.put(
            f"{BASE}/admin/courses/CS101",
            headers=ah,
            json={"name": "Python 进阶", "teacher": "王老师", "credits": 3, "capacity": 3, "status": "开放选课"},
            timeout=5,
        ).status_code
        == 200,
    )
    check(
        "课程状态可以关闭",
        requests.put(
            f"{BASE}/admin/courses/CS101",
            headers=ah,
            json={"name": "Python 进阶", "teacher": "王老师", "credits": 3, "capacity": 3, "status": "关闭选课"},
            timeout=5,
        ).json()["status"]
        == "关闭选课",
    )

    check(
        "管理员停用学生",
        requests.patch(
            f"{BASE}/admin/students/{stu}/active", headers=ah, params={"active": "false"}, timeout=5
        ).status_code
        == 200,
    )
    check("停用后无法登录", login(stu, "1234")[0].status_code == 403)
    check("停用后旧 Token 失效", requests.get(f"{BASE}/me/courses", headers=sh, timeout=5).status_code == 401)
    check("停用后不能选课", requests.post(f"{BASE}/courses/CS101/enroll", headers=sh, timeout=5).status_code == 401)
    check(
        "重新启用学生",
        requests.patch(
            f"{BASE}/admin/students/{stu}/active", headers=ah, params={"active": "true"}, timeout=5
        ).status_code
        == 200,
    )
    check(
        "启停不存在的学生返回 404",
        requests.patch(
            f"{BASE}/admin/students/nobody/active", headers=ah, params={"active": "true"}, timeout=5
        ).status_code
        == 404,
    )

    logout_headers = login(stu, "1234")[1]
    check("退出登录", requests.post(f"{BASE}/auth/logout", headers=logout_headers, timeout=5).status_code == 200)
    check("退出后 Token 失效", requests.get(f"{BASE}/me/courses", headers=logout_headers, timeout=5).status_code == 401)

    # 并发抢同一个名额，只允许一个成功
    requests.post(
        f"{BASE}/admin/courses",
        headers=ah,
        json={
            "course_id": "CONC1",
            "name": "并发测试",
            "teacher": "张老师",
            "credits": 1,
            "capacity": 1,
            "status": "开放选课",
        },
        timeout=5,
    )
    h1 = login(STUDENTS[0], "1234")[1]
    h2 = login(STUDENTS[1], "1234")[1]
    codes = []

    def grab(headers):
        codes.append(requests.post(f"{BASE}/courses/CONC1/enroll", headers=headers, timeout=5).status_code)

    threads = [threading.Thread(target=grab, args=(h,)) for h in (h1, h2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check("并发抢名额只允许一个成功", sorted(codes) == [201, 409], str(codes))
    roster = requests.get(f"{BASE}/admin/courses/CONC1/students", headers=ah, timeout=5).json()
    check("并发后名单只有一人", len(roster) == 1, str(roster))

    cleanup(ah)
    check(
        "测试数据已清理",
        not any(s["id"] in STUDENTS for s in requests.get(f"{BASE}/admin/students", headers=ah, timeout=5).json()),
    )

    if failed:
        print(f"\n通过 {passed} 项，失败 {len(failed)} 项：")
        for name in failed:
            print(f"  - {name}")
        sys.exit(1)
    print(f"\n共 {passed} 项检查通过")


if __name__ == "__main__":
    main()
