#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工科生自救 · 每日一条（全云端 GitHub Actions 版）

用法：
    python daily_push.py                 # 生成今天（北京时间）的页面 + 推送
    python daily_push.py --date 2026-12-09
    python daily_push.py --offline       # 不联网，纯选题池，本地预览用
    python daily_push.py --no-push       # 只生成页面
    python daily_push.py --out _preview  # 输出到别处
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

# Windows 本地预览时控制台默认 GBK，打印 ▶/emoji 会 UnicodeEncodeError；云端 Linux 不受影响。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent
TZ = datetime.timezone(datetime.timedelta(hours=8))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
TIMEOUT = 15

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 星期 → 选题池
CAT_POOL = {0: "bang", 1: "health", 2: "hack", 3: "safety",
            4: "friday", 5: "weekend", 6: "why"}

CAT_LABEL = {"bang": "安全防坑", "health": "健康调养", "hack": "生活黑客",
             "safety": "安全常识", "friday": "周末特辑", "weekend": "生活微调",
             "why": "今日现象"}

CAT_EMOJI = {"bang": "🛡️", "health": "🥗", "hack": "💡", "safety": "🚨",
             "friday": "🎒", "weekend": "🌿", "why": "🧠"}

CAT_EN = {"bang": "SCAM", "health": "HEALTH", "hack": "LIFEHACK", "safety": "SAFETY",
          "friday": "WEEKEND", "weekend": "RESET", "why": "WHY"}

CAT_SRC = {
    "bang": [("国家反诈中心（公安部反诈宣传）", "https://www.mps.gov.cn/"),
             ("全国学生资助管理中心", "https://www.xszz.edu.cn/")],
    "health": [("中国疾病预防控制中心·营养与健康", "https://www.chinacdc.cn/"),
               ("中国营养学会·膳食指南", "https://dg.cnsoc.org/")],
    "hack": [("科普中国", "https://www.kepuchina.cn/"),
             ("wikiHow 中文版（第三方交叉验证）", "https://zh.wikihow.com/")],
    "safety": [("中国红十字会·应急救护", "https://www.crcntc.org.cn/"),
               ("中国消防 / 应急管理部", "https://www.mem.gov.cn/")],
    "friday": [("文化和旅游部", "https://www.mct.gov.cn/"),
               ("中国天气网·灾害预警", "https://www.weather.com.cn/")],
    "weekend": [("中国居民膳食指南（2022）", "https://dg.cnsoc.org/"),
                ("中国睡眠研究会·睡眠科普", "https://www.psycn.org/")],
    "why": [("科普中国", "https://www.kepuchina.cn/"),
            ("国家心理健康和精神卫生防治中心", "http://www.ncmhc.org.cn/")],
}

# 事实闸门：正文里出现的数字必须登记在案，防止“编数字”。
FACTS = {
    "1": "1 分钟级微任务", "2": "2–3 分钟", "3": "3 分钟/小组/3C 认证",
    "4": "4 秒吸气（延长呼气的放松呼吸）", "5": "5 次/5 分钟/5 轮", "6": "6 米/6 秒呼气",
    "7": "7 小时/停药后 7 天", "8": "8 小时", "10": "10 分钟", "15": "15 分钟",
    "20": "20 分钟/20 次/20 秒", "25": "每天添加糖最好不超过 25 克", "30": "30 分钟/30 秒",
    "45": "45 分钟", "50": "每天添加糖不超过 50 克", "60": "60 分钟/音量 60%",
    "84": "84 消毒液（不可与洁厕灵混用）", "90": "90 度", "110": "110 报警",
    "119": "119 火警/救援", "120": "120 急救/中风“120”口诀", "150": "150 分钟/周",
    "300": "300ml 奶", "500": "500ml 水", "799": "国务院令第 799 号",
    "9600": "9600 步", "96110": "反诈专线 96110",
}

DISCLAIMER = "<em>仅作日常参考，紧急情况请直接拨打 120/110</em>"


# ---------------------------------------------------------------- 网络
def http_get(url, headers=None, timeout=TIMEOUT):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
                      **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<script[\s\S]*?</script>", " ", s, flags=re.I)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = (s.replace("&nbsp;", " ").replace("&amp;", "&")
          .replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'))
    return re.sub(r"\s+", " ", s).strip()


def scrub_digits(s, limit=42):
    """抓来的资讯只当“信号”，数字一律模糊掉，避免事实闸门造假。"""
    s = re.sub(r"\d+(?:\.\d+)?", "若干", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


# wikiHow 已实测存在的同题教程（2026-12-09 验证均为 200）；只做“第三方印证”，不搬运正文。
WIKI_MAP = {
    "hack-oil": "去除油渍",
    "hack-scale": "去除水垢",
    "hack-shoes": "去除鞋臭",
    "hack-fridge": "去除冰箱异味",
}


def first_titles(url, pattern=None, n=3):
    """从列表页粗提标题，失败返回 []。"""
    try:
        html = http_get(url)
    except Exception as e:  # noqa: BLE001
        log(f"  抓取失败 {url[:60]} → {type(e).__name__}")
        return []
    if pattern:
        hits = re.findall(pattern, html)
    else:
        hits = re.findall(r'<a[^>]+href="[^"]+"[^>]*>([^<>]{8,60})</a>', html)
    out = []
    for h in hits:
        t = strip_tags(h)
        if 8 <= len(t) <= 60 and t not in out:
            out.append(t)
        if len(out) >= n:
            break
    return out


def fetch_weekly_signal():
    """周一：学生资助中心 / 反诈警示，取 1 条信号。"""
    for url in ("https://www.xszz.edu.cn/", "https://www.moe.gov.cn/"):
        ts = first_titles(url, r'>([^<>]{10,60}(?:诈骗|警示|预警|提醒|贷)[^<>]{0,20})<', 2)
        if ts:
            return scrub_digits(ts[0])
    return ""


def fetch_weather_alarm():
    """周五：天气预警信号。"""
    try:
        html = http_get("http://www.nmc.cn/publish/alarm.html", timeout=10)
        ts = re.findall(r'<a[^>]*>([^<>]{6,30}(?:预警|警报)[^<>]{0,10})</a>', html)
        return scrub_digits(ts[0]) if ts else ""
    except Exception as e:  # noqa: BLE001
        log(f"  预警抓取失败 → {type(e).__name__}")
        return ""


# ---------------------------------------------------------------- 选题
def load_topics():
    with open(ROOT / "topics.json", encoding="utf-8") as f:
        return json.load(f)


def load_state(out_dir):
    p = out_dir / "data" / "state.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {}


def pick(pool_name, topics, state, keep=None):
    # 按 topics.json 的顺序整个池子轮一遍再从头开始（keep 传 None 时记住全部已抽过的）。
    # 注意：keep 必须 >= 池子长度，否则被挤掉的旧 id 会永远排在 fresh 最前面，
    # 后面的新选题就永远轮不到。
    pool = topics[pool_name]
    used = state.get(pool_name, [])
    fresh = [t for t in pool if t["id"] not in used]
    if not fresh:
        used = []
        fresh = pool
    choice = fresh[0]
    used = used + [choice["id"]]
    if keep is not None:
        used = used[-keep:]
    state[pool_name] = used
    return choice


def check_facts(entry):
    text = " ".join(str(entry.get(k, "")) for k in ("title", "body", "task", "humor"))
    bad = sorted({n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in FACTS})
    if bad:
        raise SystemExit(
            f"选题 [{entry['id']}] 里出现了未登记的数字 {bad}。"
            f"要么改文案，要么先在 FACTS 里登记说明。")


# ---------------------------------------------------------------- 组装
def compose(day_idx, topics, state, offline, log):
    cat = CAT_POOL[day_idx]
    theme = pick(cat, topics, state)
    check_facts(theme)
    self_theme = pick("self", topics, state)
    check_facts(self_theme)

    signal = ""
    if not offline:
        if cat == "bang":
            s = fetch_weekly_signal()
            if s:
                signal = f"近期信号：{s}。"
        elif cat == "hack":
            s = WIKI_MAP.get(theme["id"])
            if s:
                signal = (f"第三方印证：wikiHow 有同名教程《{s}》，"
                          f"步骤可作交叉参考。")
        elif cat == "friday":
            s = fetch_weather_alarm()
            if s:
                signal = f"周末天气信号：{s}。"
        if signal:
            log(f"  {cat} 抓到信号：{signal[:50]}")

    task = f"① {self_theme['task']} ② {theme['task']}"
    return {"cat": cat, "theme": theme, "self": self_theme,
            "signal": signal, "task": task}


# ---------------------------------------------------------------- 渲染
TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{{TITLE}} · {{WEEKDAY}}</title>
<style>
:root{--ink:#22304a;--sub:#5c6f8c;--blue:#3c5f95;--blue2:#2b4470;--glass:rgba(255,255,255,.46);--glassline:rgba(255,255,255,.7)}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;color:var(--ink);font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","STSong",SimSun,Georgia,serif;line-height:1.85;font-size:16.5px;-webkit-font-smoothing:antialiased;background:linear-gradient(150deg,#d9e5f7 0%,#eef3fb 42%,#e3ecf9 68%,#cfe0f6 100%);background-attachment:fixed;min-height:100vh}
body::before,body::after{content:"";position:fixed;border-radius:50%;filter:blur(70px);z-index:0;pointer-events:none}
body::before{width:340px;height:340px;left:-110px;top:-90px;background:radial-gradient(circle at 35% 35%,rgba(120,170,235,.75),rgba(120,170,235,0) 70%)}
body::after{width:420px;height:420px;right:-150px;bottom:-140px;background:radial-gradient(circle at 60% 40%,rgba(150,140,230,.55),rgba(150,140,230,0) 70%)}
.wrap{position:relative;z-index:1;max-width:620px;margin:0 auto;padding:32px 22px 66px}
a{color:var(--blue);text-decoration:none;border-bottom:1px solid rgba(60,95,149,.3)}
.mast{text-align:center;padding:22px 0 4px}
.mast .kicker{font-family:Georgia,serif;font-size:9.5px;letter-spacing:.5em;color:var(--sub);text-transform:uppercase}
.mast h1{font-size:clamp(24px,6.4vw,31px);line-height:1.4;letter-spacing:.06em;margin:14px 0 10px;font-weight:800}
.mast .meta{font-size:12px;color:var(--sub);letter-spacing:.16em}
.mast .meta b{color:var(--blue);font-weight:700}
.glass{position:relative;border-radius:30px;padding:26px 24px 22px;background:var(--glass);border:1px solid var(--glassline);-webkit-backdrop-filter:blur(20px) saturate(160%);backdrop-filter:blur(20px) saturate(160%);box-shadow:0 20px 44px rgba(46,80,132,.18),inset 0 1px 0 rgba(255,255,255,.85),inset 0 -10px 24px rgba(255,255,255,.28)}
.glass::after{content:"";position:absolute;left:14%;top:7px;width:72%;height:26px;border-radius:50%;background:radial-gradient(ellipse at center,rgba(255,255,255,.75),rgba(255,255,255,0) 70%);filter:blur(4px);pointer-events:none}
.sec{margin-top:28px}
.sec .head{display:flex;align-items:center;gap:10px;margin-bottom:13px;padding:0 8px}
.sec .head .emoji{font-size:20px}
.sec .head h2{margin:0;font-size:17px;letter-spacing:.08em;font-weight:800;color:var(--blue2)}
.sec .head .en{margin-left:auto;font-family:Georgia,serif;font-size:9px;letter-spacing:.3em;color:var(--sub);text-transform:uppercase}
.pheno p{margin:0;font-size:17px;line-height:2;letter-spacing:.02em;text-align:justify}
.pheno em{font-style:normal;color:var(--blue);font-weight:700;border-bottom:2px solid rgba(60,95,149,.25)}
.pheno .cnt{margin-top:10px;font-size:10px;letter-spacing:.2em;color:#8394ad;text-align:right}
.body p{margin:0;font-size:16.5px;line-height:1.95;text-align:justify}
.body em{font-style:normal;background:linear-gradient(transparent 62%,rgba(150,185,235,.55) 62%);padding:0 2px}
.sig{margin:12px 0 0;font-size:13px;color:var(--sub);line-height:1.8;border-top:1px dashed rgba(120,150,195,.4);padding-top:10px}
.humor{margin:16px 0 0;font-size:13.5px;color:var(--sub);font-style:italic;border-left:2px solid rgba(120,150,195,.55);padding-left:12px;line-height:1.75}
.task{margin-top:46px;background:linear-gradient(135deg,rgba(74,114,171,.92),rgba(43,68,112,.92));border-radius:30px;padding:26px 27px 23px;color:#f4f8ff;border:1px solid rgba(255,255,255,.28);box-shadow:0 22px 44px rgba(40,70,120,.32),inset 0 1px 0 rgba(255,255,255,.35)}
.task .k{font-family:Georgia,serif;font-size:9.5px;letter-spacing:.36em;color:#c9dcf4;text-transform:uppercase}
.task h3{margin:8px 0 10px;font-size:18.5px;letter-spacing:.08em;font-weight:800}
.task p{margin:0;font-size:15px;line-height:1.9;color:#e4eefb}
.srcs{margin-top:26px}
.srcs .k{font-family:Georgia,serif;font-size:9.5px;letter-spacing:.32em;color:var(--sub);text-transform:uppercase;margin:0 0 6px 4px}
.srcs ol{margin:0;padding:0 0 0 18px;font-size:12px;color:#55688a;line-height:1.85}
.srcs ol li{margin-bottom:3px}
.dis{margin:16px 0 0;font-size:11px;color:#7d8ea6;line-height:1.75;letter-spacing:.02em}
.dis em{font-style:normal;color:#a9513c;font-weight:600}
.foot{margin-top:28px;text-align:center;font-family:Georgia,serif;font-size:9px;letter-spacing:.34em;color:#98a8bf;text-transform:uppercase}
</style>
</head>
<body>
<div class="wrap">
<header class="mast">
<div class="kicker">GONGKE · {{WEEKDAY_EN}}</div>
<h1>{{TITLE}}</h1>
<div class="meta">{{DATE}} · <b>{{WEEKDAY}}</b></div>
</header>
<section class="sec">
<div class="head"><span class="emoji">{{CAT_EMOJI}}</span><h2>{{CAT_LABEL}}</h2><span class="en">{{CAT_EN}}</span></div>
<div class="glass {{CAT_CLASS}}">
<p>{{CAT_BODY}}</p>
{{SIGNAL}}
</div>
</section>
<section class="sec">
<div class="head"><span class="emoji">🩺</span><h2>工科生自救</h2><span class="en">RESET</span></div>
<div class="glass">
<p class="body">{{SELF_BODY}}</p>
<p class="humor">{{HUMOR}}</p>
</div>
</section>
<section class="task">
<div class="k">TODAY'S MICRO TASK · 1 MIN</div>
<h3>✅ 今日微任务</h3>
<p>{{TASK}}</p>
</section>
<section class="srcs">
<div class="k">SOURCES</div>
<ol>{{SOURCES}}</ol>
<p class="dis">*仅作日常参考，紧急情况请直接拨打 120/110*<br>{{EXTRA_DIS}}</p>
</section>
<div class="foot">GONGKE DAILY · {{WEEKDAY_EN}}</div>
</div>
</body>
</html>
"""


def render(day_idx, date, data, log):
    cat = data["cat"]
    theme, self_theme = data["theme"], data["self"]
    pheno = cat == "why"
    cat_class = "pheno" if pheno else "body"
    cat_body = theme["body"]
    if pheno:
        cat_body = cat_body  # 正文本身已含 em 强调样式不依赖标记
    sources = "".join(
        f'<li>{t}：<a href="{u}" target="_blank" rel="noreferrer">{u}</a></li>'
        for t, u in CAT_SRC[cat])

    extra = ""
    if cat in ("health", "safety"):
        extra = "医疗急救类信息以中国红十字会、国家卫健委公开发布内容为准。"
    elif cat in ("bang", "friday"):
        extra = "法律与政策信息以国务院、公安部等官方发布为准。"

    html = TEMPLATE
    repl = {
        "{{TITLE}}": theme["title"],
        "{{WEEKDAY}}": WEEKDAYS[day_idx],
        "{{WEEKDAY_EN}}": ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY",
                           "FRIDAY", "SATURDAY", "SUNDAY"][day_idx],
        "{{DATE}}": date.strftime("%Y.%m.%d"),
        "{{CAT_EMOJI}}": CAT_EMOJI[cat],
        "{{CAT_LABEL}}": CAT_LABEL[cat],
        "{{CAT_EN}}": CAT_EN[cat],
        "{{CAT_CLASS}}": cat_class,
        "{{CAT_BODY}}": cat_body,
        "{{SIGNAL}}": (f'<p class="sig">{data["signal"]}</p>' if data["signal"] else ""),
        "{{SELF_BODY}}": self_theme["body"],
        "{{HUMOR}}": self_theme["humor"],
        "{{TASK}}": data["task"],
        "{{SOURCES}}": sources,
        "{{EXTRA_DIS}}": extra,
    }
    for k, v in repl.items():
        html = html.replace(k, v)
    if "{{" in html or "}}" in html:
        log("  ⚠ 模板里还有未替换的占位符")
    return html


INDEX_TPL = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>工科生自救 · 每日一条</title>
<style>body{margin:0;font-family:"Noto Serif SC","Songti SC",SimSun,serif;background:linear-gradient(160deg,#e3ebf7,#f2f6fc);color:#22304a;line-height:1.8}
.wrap{max-width:680px;margin:0 auto;padding:48px 22px 70px}h1{font-size:26px;letter-spacing:.08em;text-align:center}
p.sub{text-align:center;color:#5c6f8c;font-size:13px;letter-spacing:.12em;margin:6px 0 30px}
.cards{display:grid;gap:16px}.card{display:block;background:rgba(255,255,255,.55);border:1px solid rgba(255,255,255,.7);
border-radius:22px;padding:20px 22px;text-decoration:none;color:inherit;backdrop-filter:blur(14px);
box-shadow:0 12px 28px rgba(46,80,132,.14)}.card .d{font-size:11px;letter-spacing:.18em;color:#5c6f8c}
.card .t{font-size:18px;font-weight:700;margin:6px 0 4px;letter-spacing:.04em}.card .m{font-size:12px;color:#3c5f95}
a{text-decoration:none}footer{text-align:center;color:#8fa0b8;font-size:11px;margin-top:34px;letter-spacing:.1em}
.miss{color:#8a6b3f;background:#fff8e6;border:1px dashed #e0c690;border-radius:14px;padding:14px 18px;font-size:14px;margin:0 0 18px}</style></head>
<body><div class="wrap"><h1>工科生自救 · 每日一条</h1><p class="sub">每天一小步，别等身体报警</p>
<div class="cards" id="cards"><!-- daily-cards --></div><footer>内容仅供参考，不构成医疗或法律意见</footer></div>
<script>
/* 链接形式：?d=202612090730（前 8 位是日期，后面是推送时间，可省略） */
(function(){
  var q=(new URLSearchParams(location.search)).get('d');
  var m=q&&q.match(/^(\\d{4})(\\d{2})(\\d{2})/);
  if(!m)return;
  var iso=m[1]+'-'+m[2]+'-'+m[3];
  fetch('daily/'+iso+'.html',{cache:'no-store'}).then(function(r){
    if(!r.ok)throw 0;return r.text();
  }).then(function(t){
    var doc=new DOMParser().parseFromString(t,'text/html');
    var st=doc.head.querySelectorAll('style');
    for(var i=0;i<st.length;i++){var s=document.createElement('style');s.textContent=st[i].textContent;document.head.appendChild(s);}
    document.title=doc.title;
    document.body.innerHTML=doc.body.innerHTML;
    document.body.className=doc.body.className;
    window.scrollTo(0,0);
  }).catch(function(){
    var n=document.createElement('p');n.className='miss';
    n.textContent='这一天还没有内容（或链接里的日期不对），下面是最近几天的推送。';
    var w=document.querySelector('.wrap');if(w)w.prepend(n);
  });
})();
</script></body></html>"""


def update_index(out_dir, date, day_idx, title, theme_id, log):
    p = out_dir / "index.html"
    q = date.strftime("%Y%m%d")
    card = (f'<a class="card" href="?d={q}">'
            f'<div class="d">{date.strftime("%m.%d")} {WEEKDAYS[day_idx]}</div>'
            f'<div class="t">{title}</div><div class="m">阅读全文 →</div></a>')
    if not p.exists():
        p.write_text(INDEX_TPL, encoding="utf-8")
    html = p.read_text(encoding="utf-8")
    if "location.search" not in html:  # 老版本 index 补上 ?d= 路由器
        js = INDEX_TPL.split("<script>", 1)[1].split("</script>", 1)[0]
        html = html.replace("</body>", "<script>" + js + "</script></body>")
    if card in html:
        log("  索引里已有今日卡片，跳过")
        return
    html = html.replace("<!-- daily-cards -->", "<!-- daily-cards -->\n" + card, 1)
    # 全量去重：同一日期只保留最上面（最新）的一张，历史重复卡片一起清掉
    seen = set()

    def keep(mm):
        k = mm.group(1).replace("-", "")
        if k in seen:
            return ""
        seen.add(k)
        return mm.group(0)

    html = re.sub(r'<a class="card" href="(?:\?d=|daily/)(\d{4}-\d{2}-\d{2}|\d{8})(?:\.html)?">.*?</a>\s*',
                  keep, html, flags=re.S)
    # 历史卡片统一改成 ?d= 形式，避免点击后跳到 daily/ 路径
    html = re.sub(r'href="daily/(\d{4})-(\d{2})-(\d{2})\.html"',
                  lambda m: f'href="?d={m.group(1)}{m.group(2)}{m.group(3)}"', html)
    p.write_text(html, encoding="utf-8")


def update_dashboard(out_dir, log):
    d = out_dir / "data"
    rows = []
    for f in sorted(d.glob("20*.json"), reverse=True)[:7]:
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        rows.append(f"<tr><td>{j['date']}</td><td>{j['weekday']}</td>"
                    f"<td>{j['title']}</td><td>{j['category']}</td>"
                    f'<td><a href="daily/{j["date"]}.html">查看</a></td></tr>')
    html = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>推送状态</title>
<style>body{margin:0;font-family:"Noto Serif SC","Songti SC",SimSun,serif;background:#eef3fa;color:#22304a}
.wrap{max-width:720px;margin:0 auto;padding:40px 20px}h1{font-size:22px;letter-spacing:.06em}
table{width:100%;border-collapse:collapse;background:rgba(255,255,255,.6);border-radius:16px;overflow:hidden;font-size:14px}
th,td{padding:10px 12px;border-bottom:1px solid rgba(120,150,195,.2);text-align:left}
th{font-size:11px;letter-spacing:.12em;color:#5c6f8c}a{color:#3c5f95}</style></head>
<body><div class="wrap"><h1>近 7 天推送状态</h1>
<table><tr><th>日期</th><th>星期</th><th>标题</th><th>栏目</th><th>链接</th></tr>
__ROWS__</table></div></body></html>"""
    (out_dir / "dashboard.html").write_text(
        html.replace("__ROWS__", "".join(rows)), encoding="utf-8")


# ---------------------------------------------------------------- 推送
def push(title, md, log):
    token = os.environ.get("PUSH_API", "").strip()
    if not token:
        log("  未配置 PUSH_API，跳过推送")
        return False
    body = json.dumps({
        "token": token, "title": title, "content": md, "template": "markdown",
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://www.pushplus.plus/send", data=body, method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            j = json.loads(r.read().decode("utf-8"))
        ok = j.get("code") == 200
        log(f"  PushPlus → {'成功' if ok else j}")
        return ok
    except Exception as e:  # noqa: BLE001
        log(f"  推送失败 → {type(e).__name__}: {e}")
        return False


def build_push_text(date, day_idx, data):
    theme, self_theme = data["theme"], data["self"]
    title = f"工科生自救 · {date.month}月{date.day}日 {WEEKDAYS[day_idx]}"
    lines = [f"**{theme['title']}**", ""]
    if data["cat"] == "why" or True:
        lines += [f"{CAT_EMOJI[data['cat']]} {CAT_LABEL[data['cat']]}：{theme['body']}"]
    if data["signal"]:
        lines += [data["signal"]]
    lines += ["", f"🩺 自救：{self_theme['body']}", f"*{self_theme['humor']}*", "",
              f"✅ 微任务：{data['task']}"]
    lines += ["", "*仅作日常参考，紧急情况请直接拨打 120/110*"]
    return title, "\n".join(lines)


# ---------------------------------------------------------------- 主流程
def log(msg):
    print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD，默认北京时间今天")
    ap.add_argument("--offline", action="store_true", help="不联网，仅用选题池")
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--out", default="docs", help="输出目录，默认 docs")
    args = ap.parse_args()

    today = datetime.datetime.now(TZ)
    date = (datetime.datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=TZ)
            if args.date else today)
    day_idx = date.weekday()  # 0=周一
    out_dir = (ROOT / args.out).resolve()
    (out_dir / "daily").mkdir(parents=True, exist_ok=True)
    (out_dir / "data").mkdir(parents=True, exist_ok=True)

    log(f"▶ {date.date()} {WEEKDAYS[day_idx]}  "
        f"{'离线模式' if args.offline else '联网模式'}")

    topics = load_topics()
    state = load_state(out_dir)
    data = compose(day_idx, topics, state, args.offline, log)

    html = render(day_idx, date.date(), data, log)
    page = out_dir / "daily" / f"{date.date().isoformat()}.html"
    page.write_text(html, encoding="utf-8")
    try:
        shown = page.relative_to(ROOT)
    except ValueError:
        shown = page
    log(f"  写入 {shown}  ({len(html)/1024:.1f} KB)")

    record = {
        "date": date.date().isoformat(), "weekday": WEEKDAYS[day_idx],
        "category": CAT_LABEL[data["cat"]], "title": data["theme"]["title"],
        "theme": data["theme"]["id"], "self": data["self"]["id"],
        "signal": data["signal"], "generated_at": today.isoformat(),
    }
    (out_dir / "data" / f"{date.date().isoformat()}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "data" / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    update_index(out_dir, date.date(), day_idx, data["theme"]["title"],
                 data["theme"]["id"], log)
    update_dashboard(out_dir, log)

    if not args.no_push:
        title, md = build_push_text(date, day_idx, data)
        base = os.environ.get("GHPAGES_BASE", "").strip().rstrip("/")
        if base:
            md += f"\n\n📄 点开今天的推送：{base}/?d={date.strftime('%Y%m%d')}0730"
        push(title, md, log)

    log("✔ 完成")


if __name__ == "__main__":
    main()
