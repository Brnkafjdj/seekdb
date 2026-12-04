/* 知课 · SeekDB 课程知识库 — 前端逻辑（纯静态，数据来自 data.js） */
(function () {
  "use strict";

  var DATA = window.DEMO_DATA;
  if (!DATA) { console.error("缺少 window.DEMO_DATA"); return; }

  var $ = function (sel) { return document.querySelector(sel); };
  var $$ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };

  var state = {
    actor: null,          // 当前登录用户（username），null = 未登录
    currentUser: null,    // 登录返回的 actor 对象
    route: "login",
    scope: "all",
    qid: "q1",
  };

  var scopeLabel = { course: "课程资料", personal: "个人资料" };
  var kindLabel = { lecture: "讲义", syllabus: "大纲", note: "笔记", other: "资料" };

  function perspective() {
    if (!state.actor) return null;
    if (!DATA.perspectives[state.actor]) {
      DATA.perspectives[state.actor] = { actor: state.currentUser, courses: [], materials: [], kpis: {}, scopeCourse: 0, scopePersonal: 0 };
    }
    return DATA.perspectives[state.actor];
  }
  function actor() { return state.currentUser || (perspective() && perspective().actor); }

  /* ---------- 实时刷新（写操作后从后端拉最新视角） ---------- */
  function refreshActor(cb) {
    if (!state.actor) { render(); if (cb) cb(); return; }
    fetch("/api/perspective?actor=" + encodeURIComponent(state.actor))
      .then(function (r) { return r.json(); })
      .then(function (p) {
        DATA.perspectives[state.actor] = p;
        render();
        if (cb) cb();
      })
      .catch(function () { render(); if (cb) cb(); });
    // 统计随写操作变化，一并刷新
    fetch("/api/meta")
      .then(function (r) { return r.json(); })
      .then(function (m) {
        DATA.stats = m.stats;
        DATA.courses = m.courses;
        renderStats();
        if (state.actor) renderAllCourses();
      })
      .catch(function () {});
  }

  function postJSON(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(function (r) { return r.json(); });
  }

  /* ---------- 登录 / 登出 ---------- */
  function initLogin() {
    $("#login-btn").addEventListener("click", doLogin);
    $("#login-pass").addEventListener("keydown", function (e) {
      if (e.key === "Enter") doLogin();
    });
    $("#logout-btn").addEventListener("click", doLogout);
  }

  function doLogin() {
    var username = $("#login-user").value.trim();
    var password = $("#login-pass").value;
    var fb = $("#login-feedback");
    if (!username || !password) {
      fb.textContent = "请输入用户名和密码";
      fb.className = "up-feedback err";
      return;
    }
    postJSON("/api/login", { username: username, password: password })
      .then(function (res) {
        if (res && res.ok) {
          state.actor = res.actor.username;
          state.currentUser = res.actor;
          fb.textContent = "";
          fb.className = "up-feedback";
          $("#login-pass").value = "";
          try {
            localStorage.setItem("zhike_session", JSON.stringify({
              actor: res.actor.username,
              currentUser: res.actor,
            }));
          } catch (e) { /* 隐私模式下忽略 */ }
          setRoute("home");
          refreshActor(function () { showAnswer(state.qid); });
        } else {
          fb.textContent = "登录失败：" + (res && res.error || "用户名或密码错误");
          fb.className = "up-feedback err";
        }
      });
  }

  function doLogout() {
    state.actor = null;
    state.currentUser = null;
    state.route = "login";
    $("#login-user").value = "";
    $("#login-pass").value = "";
    try { localStorage.removeItem("zhike_session"); } catch (e) {}
    setRoute("login");
  }

  function restoreSession() {
    try {
      var raw = localStorage.getItem("zhike_session");
      if (!raw) return false;
      var s = JSON.parse(raw);
      if (s && s.actor && s.currentUser) {
        state.actor = s.actor;
        state.currentUser = s.currentUser;
        return true;
      }
    } catch (e) { /* 损坏的会话忽略 */ }
    return false;
  }

  /* ---------- 导航 ---------- */
  function initNav() {
    $$(".nav-link").forEach(function (link) {
      link.addEventListener("click", function (e) {
        e.preventDefault();
        setRoute(link.getAttribute("data-route"));
      });
    });
    $("#topbar").classList.add("is-scrolled");
  }

  function setRoute(route) {
    state.route = route;
    $$(".nav-link").forEach(function (l) {
      l.classList.toggle("is-active", l.getAttribute("data-route") === route);
    });
    $$(".view").forEach(function (v) {
      v.hidden = v.getAttribute("data-view") !== route;
    });
    // 未登录时隐藏主导航，避免点到需要登录的页面
    var nav = document.querySelector(".nav");
    if (nav) nav.style.visibility = (route === "login") ? "hidden" : "visible";
    window.scrollTo(0, 0);
  }

  /* ---------- 通用渲染 ---------- */
  function render() {
    var p = perspective();
    var a = actor();

    if (!a) {
      $("#whoami-name").textContent = "未登录";
      $("#whoami-role").textContent = "";
      $("#logout-btn").hidden = true;
      $("#profile-btn").hidden = true;
      return;
    }
    $("#whoami-name").textContent = a.name;
    $("#whoami-role").textContent = a.roleLabel;
    $("#logout-btn").hidden = false;
    $("#profile-btn").hidden = false;

    // 总览
    $("#home-sub").textContent =
      a.roleLabel + " · " + a.name + " · 可见资料 " + p.materials.length + " 份";
    renderKpis(p);
    renderScopeBar(p);
    renderMaterialPanels(p);
    renderCourseList(p);

    // 资料
    $("#materials-sub").textContent =
      "当前身份可见的资料 " + p.materials.length + " 份";
    renderTable(p);
    renderUploadForm();

    // 课程
    $("#courses-sub").textContent =
      "全部课程 · 可在此选课 / 退课";
    renderAllCourses();
    renderStats();

    // 问答
    $("#ask-sub").textContent =
      "基于 SeekDB 检索，仅在你的权限范围内作答";
    renderAsk(p);
  }

  function renderKpis(p) {
    var k = p.kpis;
    var items = [
      { label: "我的课程", value: k.courseCount, unit: "门", cap: "已选/负责" },
      { label: "可见资料", value: k.materialCount, unit: "份", cap: "课程 " + p.scopeCourse + " · 个人 " + p.scopePersonal },
      { label: "资料分块", value: k.chunkCount, unit: "段", cap: "已建立向量索引" },
      { label: "个人资料", value: k.personalCount, unit: "份", cap: "仅本人可见", personal: true },
    ];
    var el = $("#kpi-strip");
    el.innerHTML = "";
    items.forEach(function (it) {
      var d = document.createElement("div");
      d.className = "kpi";
      var val = '<span class="kpi-value' + (it.personal ? ' num' : ' num') + '"';
      if (it.personal) val += ' style="color:var(--hue)"';
      val += ">" + it.value + '<span class="unit">' + it.unit + "</span></span>";
      d.innerHTML =
        '<div class="kpi-label">' + it.label + "</div>" +
        val +
        '<div class="kpi-cap">' + it.cap + "</div>";
      el.appendChild(d);
    });
  }

  function renderScopeBar(p) {
    var c = p.scopeCourse;
    var s = p.scopePersonal;
    var total = c + s;
    var bar = $("#scope-bar");
    var legend = $("#scope-legend");
    var chip = $("#scope-chip");

    chip.textContent = "共 " + total + " 份可见";

    if (total === 0) {
      bar.innerHTML = '<div class="seg-empty" style="flex:1"></div>';
      legend.textContent = "当前身份没有可见资料。";
      return;
    }
    var pc = Math.round(c / total * 100);
    var ps = 100 - pc;
    bar.innerHTML =
      '<div class="seg-course" style="flex:' + pc + '"></div>' +
      '<div class="seg-personal" style="flex:' + ps + '"></div>';
    legend.innerHTML =
      '<span><span class="swatch course"></span>课程资料 ' + c + ' 份</span>' +
      '<span><span class="swatch personal"></span>个人资料 ' + s + ' 份</span>';
  }

  function materialRowCard(m) {
    var side = m.scope === "course"
      ? '<span class="rowcard-num">' + m.chunkCount + '</span><span class="rowcard-unit"> 分块</span>'
      : "";
    return (
      '<div class="rowcard">' +
        '<div><div class="rowcard-title">' + m.title + "</div>" +
        '<div class="rowcard-meta">' + m.courseCode + " · " + kindLabel[m.kind] + " · " + m.ownerName + "</div></div>" +
        '<div class="rowcard-side">' + side + "</div>" +
      "</div>"
    );
  }

  function renderMaterialPanels(p) {
    var course = p.materials.filter(function (m) { return m.scope === "course"; });
    var personal = p.materials.filter(function (m) { return m.scope === "personal"; });

    $("#course-count-chip").textContent = course.length + " 份";
    $("#personal-count-chip").textContent = personal.length + " 份";

    $("#course-materials").innerHTML = course.length
      ? course.map(materialRowCard).join("")
      : '<div class="rowcard"><div class="rowcard-title" style="color:var(--muted)">没有可访问的课程资料</div></div>';

    $("#personal-materials").innerHTML = personal.length
      ? personal.map(materialRowCard).join("")
      : '<div class="rowcard"><div class="rowcard-title" style="color:var(--muted)">没有个人资料</div></div>';
  }

  function renderCourseList(p) {
    $("#course-list").innerHTML = p.courses.map(function (c) {
      var enrolled = c.enrolled != null ? c.enrolled : "-";
      var cap = c.capacity != null ? c.capacity : "-";
      var capText = (c.enrolled != null)
        ? '<span class="course-card-cap">' + enrolled + ' <span class="dim">/ ' + cap + ' 已选</span></span>'
        : '<span class="course-card-cap">' + (c.material_count != null ? c.material_count + ' <span class="dim">份资料</span>' : "") + "</span>";
      return (
        '<div class="course-card">' +
          '<span class="course-code">' + c.code + "</span>" +
          '<div><div class="course-card-title">' + c.title + "</div>" +
          '<div class="course-card-meta">' + (c.teacher_name || "") + (c.description ? " · " + c.description : "") + "</div></div>" +
          '<div class="course-card-side">' + capText + "</div>" +
        "</div>"
      );
    }).join("");
  }

  /* ---------- 资料表 ---------- */
  function renderTable(p) {
    var rows = p.materials.filter(function (m) {
      return state.scope === "all" || m.scope === state.scope;
    });
    var tb = $("#materials-tbody");
    if (!rows.length) {
      tb.innerHTML = '<tr><td class="mat-empty" colspan="6">当前筛选下没有可见资料。</td></tr>';
      return;
    }
    tb.innerHTML = rows.map(function (m) {
      var pill = '<span class="scope-pill ' + m.scope + '">' + scopeLabel[m.scope] + "</span>";
      var size = m.sizeBytes < 1024 ? m.sizeBytes + " B" : (m.sizeBytes / 1024).toFixed(1) + " KB";
      var role = p.actor.role;
      var canManage = (role === "teacher" && m.scope === "course") ||
                      (role === "student" && m.scope === "personal");
      var actBtns = canManage
        ? '<button class="row-action" data-edit-mat="' + m.id + '">编辑</button> ' +
          '<button class="row-action danger" data-del="' + m.id + '">删除</button>'
        : "";
      return (
        "<tr>" +
          '<td class="col-title"><span class="mat-title">' + m.title +
            '<span class="sub">' + kindLabel[m.kind] + " · 已索引 " + m.chunkCount + " 段</span></span></td>" +
          '<td class="col-scope">' + pill + "</td>" +
          '<td class="col-course">' + m.courseCode + " " + m.courseTitle + "</td>" +
          '<td class="col-owner">' + m.ownerName + "</td>" +
          '<td class="col-chunks num">' + m.chunkCount + "</td>" +
          '<td class="col-size num">' + size + "</td>" +
          '<td class="col-act">' + actBtns + "</td>" +
        "</tr>"
      );
    }).join("");
  }

  /* ---------- 课程视图（选课/退课） ---------- */
  function renderAllCourses() {
    var p = perspective();
    var myActive = {};
    (p.courses || []).forEach(function (c) {
      if (c.status !== "dropped") myActive[c.id] = true;
    });
    var isTeacher = p.actor.role === "teacher";
    var owned = {};
    (p.courses || []).forEach(function (c) { owned[c.id] = true; });

    // 教师显示建课表单，学生隐藏
    $("#create-course-panel").hidden = !isTeacher;

    $("#all-course-list").innerHTML = DATA.courses.map(function (c) {
      var enrolled = c.enrolled;
      var cap = c.capacity;
      var enrolledText = enrolled + " <span class=\"dim\">/ " + cap + " 已选</span>";
      var btn = "";
      if (isTeacher) {
        btn = owned[c.id]
          ? '<button class="row-action" data-edit-course="' + c.id + '">编辑</button> ' +
            '<button class="row-action danger" data-del-course="' + c.id + '">删除</button>'
          : '<span class="dim" style="font-size:12px">他人课程</span>';
      } else if (myActive[c.id]) {
        btn = '<button class="row-action danger" data-drop="' + c.id + '">退课</button>';
      } else if (enrolled >= cap) {
        btn = '<button class="row-action" disabled>已满</button>';
      } else {
        btn = '<button class="row-action" data-enroll="' + c.id + '">选课</button>';
      }
      return (
        '<div class="course-card">' +
          '<span class="course-code">' + c.code + "</span>" +
          '<div><div class="course-card-title">' + c.title + "</div>" +
          '<div class="course-card-meta">' + c.teacher_name + (c.description ? " · " + c.description : "") + "</div></div>" +
          '<div class="course-card-side">' + '<span class="course-card-cap">' + enrolledText + "</span></div>" +
          '<div class="course-card-actions">' + btn + "</div>" +
        "</div>"
      );
    }).join("");
  }

  function initCourseActions() {
    $("#all-course-list").addEventListener("click", function (e) {
      var btn = e.target.closest("button");
      if (!btn) return;
      if (btn.hasAttribute("data-enroll")) {
        postJSON("/api/enroll", { actor: state.actor, course_id: parseInt(btn.getAttribute("data-enroll"), 10) })
          .then(function (res) {
            if (res && res.ok) { refreshActor(); }
            else { alert("选课失败：" + (res && res.error || "未知错误")); }
          });
      } else if (btn.hasAttribute("data-drop")) {
        postJSON("/api/drop", { actor: state.actor, course_id: parseInt(btn.getAttribute("data-drop"), 10) })
          .then(function (res) {
            if (res && res.ok) { refreshActor(); }
            else { alert("退课失败：" + (res && res.error || "未知错误")); }
          });
      } else if (btn.hasAttribute("data-edit-course")) {
        openCourseEdit(parseInt(btn.getAttribute("data-edit-course"), 10));
      } else if (btn.hasAttribute("data-del-course")) {
        var cid = parseInt(btn.getAttribute("data-del-course"), 10);
        var course = (DATA.courses || []).filter(function (c) { return c.id === cid; })[0];
        askConfirm("删除整门课程？",
          "将删除《" + (course ? course.title : cid) + "》及其所有资料、分块、向量索引、选课与问答记录，且无法撤销。",
          function () {
            postJSON("/api/delete-course", { actor: state.actor, course_id: cid })
              .then(function (res) {
                if (res && res.ok) { refreshActor(); }
                else { alert("删除课程失败：" + (res && res.error || "未知错误")); }
              });
          });
      }
    });

    $("#create-course-btn").addEventListener("click", function () {
      var code = $("#cc-code").value.trim();
      var title = $("#cc-title").value.trim();
      var cap = parseInt($("#cc-cap").value, 10);
      var desc = $("#cc-desc").value.trim();
      var fb = $("#cc-feedback");
      if (!code || !title || !cap) {
        fb.textContent = "编号、名称、容量不能为空";
        fb.className = "up-feedback err";
        return;
      }
      postJSON("/api/create-course", {
        actor: state.actor,
        code: code,
        title: title,
        capacity: cap,
        description: desc,
      }).then(function (res) {
        if (res && res.ok) {
          fb.textContent = "已创建（course_id=" + res.course_id + "）";
          fb.className = "up-feedback";
          $("#cc-code").value = "";
          $("#cc-title").value = "";
          $("#cc-desc").value = "";
          // 刷新课程列表（meta 里的 courses 也要更新）
          fetch("/api/meta").then(function (r) { return r.json(); }).then(function (m) {
            DATA.courses = m.courses;
            renderAllCourses();
          });
        } else {
          fb.textContent = "创建失败：" + (res && res.error || "未知错误");
          fb.className = "up-feedback err";
        }
      });
    });
  }

  /* 数据统计：多表关联 + 聚合统计（courses ⋈ enrollments ⋈ materials） */
  function renderStats() {
    var tb = $("#stats-tbody");
    if (!tb) return;
    var rows = (DATA.stats && DATA.stats.per_course) || [];
    if (!rows.length) {
      tb.innerHTML = '<tr><td class="mat-empty" colspan="5">暂无统计数据。</td></tr>';
      return;
    }
    tb.innerHTML = rows.map(function (r) {
      return (
        "<tr>" +
          '<td class="col-title"><span class="mat-title">' + r.code +
            '<span class="sub">' + escapeHtml(r.title) + "</span></span></td>" +
          '<td class="col-scope">' + r.capacity + "</td>" +
          '<td class="col-course num">' + r.enrolled + "</td>" +
          '<td class="col-owner num">' + r.course_materials + "</td>" +
          '<td class="col-chunks num">' + r.personal_materials + "</td>" +
        "</tr>"
      );
    }).join("");
  }

  /* ---------- 上传 / 删除 ---------- */
  function currentUploadScope() {
    return actor().role === "teacher" ? "course" : "personal";
  }

  function renderUploadForm() {
    var courseSel = $("#up-course");
    var btn = $("#upload-btn");
    var isTeacher = actor().role === "teacher";
    var myActive = {};
    (perspective().courses || []).forEach(function (c) {
      if (c.status !== "dropped") myActive[c.id] = true;
    });
    var options = DATA.courses.filter(function (c) {
      if (isTeacher) return c.teacher_id === perspective().actor.user_id;
      return myActive[c.id];
    });

    btn.textContent = isTeacher ? "上传为课程资料" : "上传为个人资料";
    courseSel.innerHTML = "";
    options.forEach(function (c) {
      var o = document.createElement("option");
      o.value = c.id;
      o.textContent = c.code + " " + c.title;
      courseSel.appendChild(o);
    });
    if (courseSel.options.length === 0) {
      var o = document.createElement("option");
      o.value = "";
      o.textContent = isTeacher ? "（没有你负责的课程）" : "（没有已选课程）";
      courseSel.appendChild(o);
    }
  }

  function initUpload() {
    $("#upload-btn").addEventListener("click", function () {
      var title = $("#up-title").value.trim();
      var content = $("#up-content").value.trim();
      var fb = $("#up-feedback");
      var isTeacher = actor().role === "teacher";
      if (!title || !content) {
        fb.textContent = "标题和内容不能为空";
        fb.className = "up-feedback err";
        return;
      }
      var courseId = parseInt($("#up-course").value, 10);
      if (!courseId) {
        fb.textContent = isTeacher
          ? "没有你负责的课程，无法上传"
          : "没有已选课程，无法上传";
        fb.className = "up-feedback err";
        return;
      }
      postJSON("/api/upload", {
        actor: state.actor,
        course_id: courseId,
        scope: currentUploadScope(),
        kind: isTeacher ? "lecture" : "note",
        title: title,
        filename: title + ".txt",
        content: content,
      }).then(function (res) {
        if (res && res.ok) {
          fb.textContent = "已上传（material_id=" + res.material_id + "）";
          fb.className = "up-feedback";
          $("#up-title").value = "";
          $("#up-content").value = "";
          refreshActor();
        } else {
          fb.textContent = "上传失败：" + (res && res.error || "未知错误");
          fb.className = "up-feedback err";
        }
      });
    });
  }

  var pendingConfirm = null;

  function askConfirm(title, desc, onOk) {
    $("#confirm-title").textContent = title;
    $("#confirm-desc").textContent = desc;
    pendingConfirm = onOk;
    $("#confirm-dialog").hidden = false;
  }

  function initDelete() {
    $("#materials-tbody").addEventListener("click", function (e) {
      var del = e.target.closest("button[data-del]");
      if (del) {
        var mid = parseInt(del.getAttribute("data-del"), 10);
        askConfirm("删除这份资料？",
          "删除后其向量分块也会一并移除，且无法撤销。",
          function () {
            postJSON("/api/delete-material", { actor: state.actor, material_id: mid })
              .then(function (res) {
                if (res && res.ok) { refreshActor(); }
                else { alert("删除失败：" + (res && res.error || "未知错误")); }
              });
          });
        return;
      }
      var edit = e.target.closest("button[data-edit-mat]");
      if (edit) {
        openMaterialEdit(parseInt(edit.getAttribute("data-edit-mat"), 10));
      }
    });

    $("#confirm-cancel").addEventListener("click", function () {
      pendingConfirm = null;
      $("#confirm-dialog").hidden = true;
    });
    $("#confirm-ok").addEventListener("click", function () {
      var fn = pendingConfirm;
      pendingConfirm = null;
      $("#confirm-dialog").hidden = true;
      if (fn) fn();
    });

    $("#em-cancel").addEventListener("click", function () {
      $("#material-edit-dialog").hidden = true;
    });
    $("#em-save").addEventListener("click", saveMaterialEdit);

    $("#ec-cancel").addEventListener("click", function () {
      $("#course-edit-dialog").hidden = true;
    });
    $("#ec-save").addEventListener("click", saveCourseEdit);

    $("#profile-btn").addEventListener("click", openProfile);
    $("#pf-cancel").addEventListener("click", function () {
      $("#profile-dialog").hidden = true;
    });
    $("#pf-save").addEventListener("click", saveProfile);
  }

  /* ---------- 课程编辑 ---------- */
  var editingCourseId = null;
  function openCourseEdit(cid) {
    var course = (DATA.courses || []).filter(function (c) { return c.id === cid; })[0];
    if (!course) { alert("课程不存在"); return; }
    editingCourseId = cid;
    $("#ec-code").value = course.code;
    $("#ec-title").value = course.title;
    $("#ec-cap").value = course.capacity;
    $("#ec-desc").value = course.description || "";
    $("#ec-feedback").textContent = "";
    $("#ec-feedback").className = "up-feedback";
    $("#course-edit-dialog").hidden = false;
  }
  function saveCourseEdit() {
    if (!editingCourseId) return;
    var title = $("#ec-title").value.trim();
    var cap = parseInt($("#ec-cap").value, 10);
    var desc = $("#ec-desc").value.trim();
    var fb = $("#ec-feedback");
    if (!title || !cap) {
      fb.textContent = "名称和容量不能为空";
      fb.className = "up-feedback err";
      return;
    }
    postJSON("/api/update-course", {
      actor: state.actor, course_id: editingCourseId,
      title: title, capacity: cap, description: desc,
    }).then(function (res) {
      if (res && res.ok) {
        $("#course-edit-dialog").hidden = true;
        editingCourseId = null;
        refreshActor();
      } else {
        fb.textContent = "保存失败：" + (res && res.error || "未知错误");
        fb.className = "up-feedback err";
      }
    });
  }

  /* ---------- 资料编辑 ---------- */
  var editingMaterialId = null;
  function openMaterialEdit(mid) {
    editingMaterialId = mid;
    var m = (perspective().materials || []).filter(function (x) { return x.id === mid; })[0];
    $("#em-title").value = m ? m.title : "";
    $("#em-content").value = "";
    $("#em-feedback").textContent = "正在载入正文…";
    $("#em-feedback").className = "up-feedback";
    $("#material-edit-dialog").hidden = false;
    fetch("/api/material-content?actor=" + encodeURIComponent(state.actor) +
          "&material_id=" + mid)
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.ok) {
          $("#em-content").value = res.text;
          $("#em-feedback").textContent = "";
        } else {
          $("#em-feedback").textContent = "载入正文失败：" + (res && res.error || "未知错误");
          $("#em-feedback").className = "up-feedback err";
        }
      })
      .catch(function () {
        $("#em-feedback").textContent = "载入正文失败（网络错误）";
        $("#em-feedback").className = "up-feedback err";
      });
  }
  function saveMaterialEdit() {
    if (!editingMaterialId) return;
    var title = $("#em-title").value.trim();
    var content = $("#em-content").value;
    var fb = $("#em-feedback");
    if (!title) {
      fb.textContent = "标题不能为空";
      fb.className = "up-feedback err";
      return;
    }
    postJSON("/api/update-material", {
      actor: state.actor, material_id: editingMaterialId,
      title: title, content: content,
    }).then(function (res) {
      if (res && res.ok) {
        $("#material-edit-dialog").hidden = true;
        editingMaterialId = null;
        refreshActor();
      } else {
        fb.textContent = "保存失败：" + (res && res.error || "未知错误");
        fb.className = "up-feedback err";
      }
    });
  }

  /* ---------- 个人资料 ---------- */
  function openProfile() {
    var a = actor();
    $("#pf-account").textContent = "账号 " + a.username + " · " + a.roleLabel;
    $("#pf-name").value = a.name;
    $("#pf-current").value = "";
    $("#pf-new").value = "";
    $("#pf-feedback").textContent = "";
    $("#pf-feedback").className = "up-feedback";
    $("#profile-dialog").hidden = false;
  }
  function saveProfile() {
    var name = $("#pf-name").value.trim();
    var cur = $("#pf-current").value;
    var np = $("#pf-new").value;
    var fb = $("#pf-feedback");
    if (!cur) {
      fb.textContent = "请输入当前密码以确认修改";
      fb.className = "up-feedback err";
      return;
    }
    postJSON("/api/profile", {
      actor: state.actor, display_name: name,
      current_password: cur, new_password: np,
    }).then(function (res) {
      if (res && res.ok) {
        state.currentUser.name = res.profile.name;
        try {
          localStorage.setItem("zhike_session", JSON.stringify({
            actor: state.actor, currentUser: state.currentUser,
          }));
        } catch (e) {}
        $("#profile-dialog").hidden = true;
        refreshActor();
      } else {
        fb.textContent = "保存失败：" + (res && res.error || "未知错误");
        fb.className = "up-feedback err";
      }
    });
  }

  function initScopeTabs() {
    $$(".scope-tab").forEach(function (t) {
      t.addEventListener("click", function () {
        $$(".scope-tab").forEach(function (x) {
          x.classList.toggle("is-active", x === t);
          x.setAttribute("aria-selected", x === t ? "true" : "false");
        });
        state.scope = t.getAttribute("data-scope");
        renderTable(perspective());
      });
    });
  }

  /* ---------- 问答 ---------- */
  function renderAsk(p) {
    $("#ask-sub").textContent =
      "基于 SeekDB 检索，仅在你的权限范围内作答";
  }

  function initAsk() {
    var sel = $("#q-select");
    sel.innerHTML = "";
    DATA.demoQuestions.forEach(function (q) {
      var o = document.createElement("option");
      o.value = q[0];
      o.textContent = q[1];
      sel.appendChild(o);
    });
    sel.value = state.qid;
    sel.addEventListener("change", function () {
      state.qid = sel.value;
      $("#q-input").value = "";
      showAnswer(state.qid);
    });

    $("#ask-btn").addEventListener("click", function () {
      var q = $("#q-input").value.trim();
      if (q) { askCustom(q); }
      else { showAnswer(state.qid); }
    });
    $("#q-input").addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        var q = $("#q-input").value.trim();
        if (q) { askCustom(q); } else { showAnswer(state.qid); }
      }
    });
  }

  function askCustom(q) {
    // 优先走实时后端；后端不可用时退回预生成问题
    fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        actor: state.actor,
        question: q,
        top_k: 4,
      }),
    })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.answer != null) {
          renderLiveAnswer(res);
        } else {
          fallbackMatch(q);
        }
      })
      .catch(function () { fallbackMatch(q); });
  }

  function fallbackMatch(q) {
    // 无后端时：复用最接近的预生成问题
    var best = DATA.demoQuestions[0][0];
    DATA.demoQuestions.forEach(function (dq) {
      if (q.indexOf(dq[1].slice(0, 4)) >= 0 || dq[1].indexOf(q.slice(0, 4)) >= 0) best = dq[0];
    });
    state.qid = best;
    $("#q-select").value = best;
    showAnswer(best);
  }

  /* 引用列表渲染：展示结构化业务信息（课程 / 上传者 / 类型 / 权限范围） */
  function renderCitations(cites) {
    var citePanel = $("#cite-panel");
    if (!cites || !cites.length) {
      citePanel.hidden = true;
      return;
    }
    citePanel.hidden = false;
    $("#cites-count").textContent = cites.length + " 条";
    $("#cites-list").innerHTML = cites.map(function (c, i) {
      var scopeText = c.scopeLabel || scopeLabel[c.scope] || c.scope;
      var pill = '<span class="scope-pill ' + c.scope + '">' + scopeText + "</span>";
      var course = (c.courseCode || c.courseTitle)
        ? escapeHtml(((c.courseCode || "") + " " + (c.courseTitle || "")).trim())
        : "";
      var bizBits = [];
      if (course) bizBits.push("课程：" + course);
      if (c.ownerName) bizBits.push("上传者：" + escapeHtml(c.ownerName));
      if (c.kindLabel || c.kind) bizBits.push("类型：" + escapeHtml(c.kindLabel || c.kind));
      var bizLine = bizBits.length
        ? '<div class="cite-biz">' + bizBits.join(" · ") + "</div>"
        : "";
      return (
        '<li class="cite">' +
          '<span class="cite-rank">' + (i + 1) + ".</span>" +
          '<div class="cite-body">' +
            '<div class="cite-title">' + escapeHtml(c.title) + " " + pill + "</div>" +
            bizLine +
            '<div class="cite-preview">' + escapeHtml(c.preview) + "</div>" +
            '<div class="cite-meta">' + escapeHtml(c.chunkId || "") + "</div>" +
          "</div>" +
          '<div class="cite-side"><div class="cite-dist"><span class="lbl">距离 </span>' + Number(c.distance).toFixed(4) + "</div></div>" +
        "</li>"
      );
    }).join("");
  }

  function renderLiveAnswer(res) {
    var perm = $("#q-perm");
    var answerPanel = $("#answer-panel");
    var citePanel = $("#cite-panel");

    perm.textContent = "检索范围由当前身份实时计算：课程公共资料 ∪ 本人上传的个人资料。";

    answerPanel.hidden = false;
    $("#answer-hit-count").textContent = "命中 " + res.hitCount + " 条资料";

    var html = escapeHtml(res.answer || "（无回答）").replace(
      /\[资料\s*(\d+)\]/g,
      '<span class="cite-mark">[资料 $1]</span>'
    );
    $("#answer-text").innerHTML = html;

    renderCitations(res.citations || []);
  }

  function showAnswer(qid) {
    // 优先走实时 API：保证引用带结构化业务信息（课程/上传者/类型）
    var qText = null;
    DATA.demoQuestions.forEach(function (dq) { if (dq[0] === qid) qText = dq[1]; });

    var perm = $("#q-perm");
    perm.textContent = "检索范围由当前身份实时计算：课程公共资料 ∪ 本人上传的个人资料。";

    if (qText) {
      fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ actor: state.actor, question: qText, top_k: 4 }),
      })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (res && res.answer != null && !res.error) {
            renderLiveAnswer(res);
          } else {
            showAnswerFallback(qid);
          }
        })
        .catch(function () { showAnswerFallback(qid); });
      return;
    }
    showAnswerFallback(qid);
  }

  function showAnswerFallback(qid) {
    var list = DATA.qa[state.actor] || [];
    var item = null;
    list.forEach(function (x) { if (x.qid === qid) item = x; });

    var answerPanel = $("#answer-panel");
    var citePanel = $("#cite-panel");

    if (!item) {
      answerPanel.hidden = true;
      citePanel.hidden = true;
      return;
    }

    answerPanel.hidden = false;
    $("#answer-hit-count").textContent = "命中 " + item.hitCount + " 条资料";

    var html = escapeHtml(item.answer).replace(
      /\[资料\s*(\d+)\]/g,
      '<span class="cite-mark">[资料 $1]</span>'
    );
    $("#answer-text").innerHTML = html;

    renderCitations(item.citations || []);
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  /* ---------- 启动 ---------- */
  function init() {
    initLogin();
    initNav();
    initScopeTabs();
    initAsk();
    initCourseActions();
    initUpload();
    initDelete();
    // 恢复会话：有则直接进总览，无则停留登录
    if (restoreSession()) {
      setRoute("home");
      refreshActor(function () { showAnswer(state.qid); });
    } else {
      setRoute("login");
    }
    render();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
