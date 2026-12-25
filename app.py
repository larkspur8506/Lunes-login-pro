#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import time
import subprocess
import requests
from seleniumbase import SB

# 从环境变量获取账号密码和 TG 配置（保留用作兼容单账号）
EMAIL        = os.environ.get("LUNES_EMAIL") or ""     # 登录邮箱
PASSWORD     = os.environ.get("LUNES_PASSWORD") or ""  # 登录密码
TG_CHAT_ID   = os.environ.get("TG_CHAT_ID") or ""      # chat id,可选
TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN") or ""    # bot token,可选

LOGIN_URL = "https://betadash.lunes.host/login?next=/"
SERVER_URL = "https://betadash.lunes.host/servers/95184"

#  Telegram 推送
def send_tg_message(status_icon, status_text, extra_text=""):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("ℹ️ 未配置 TG_BOT_TOKEN 或 TG_CHAT_ID，跳过 Telegram 推送。")
        return

    local_time = time.gmtime(time.time() + 8 * 3600)
    current_time_str = time.strftime("%Y-%m-%d %H:%M:%S", local_time)

    if '@' in EMAIL:
        name, domain = EMAIL.split('@', 1)
        if len(name) > 4:
            masked_email = f"{name[:2]}****{name[-2:]}@{domain}"
        else:
            masked_email = f"{name}@{domain}"
    else:
        masked_email = EMAIL[:2] + '****'

    text = (f"🇺🇸 Lunes 保活通知\n\n"
            f"{status_icon} {status_text}\n"
            f"👤 登录账户: {masked_email}\n"
            f"⏱️ 登录时间: {current_time_str}"
            )
    if extra_text:
        text += f"\n\n{extra_text}"

    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TG_CHAT_ID, "text": text}
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            print("📩 Telegram 通知发送成功！")
        else:
            print(f"  ⚠️ Telegram 通知发送失败: {r.text}")
    except Exception as e:
        print(f"  ⚠️ Telegram 通知发送异常: {e}")


#  js注入脚本
_EXPAND_JS = """
(function() {
    var ts = document.querySelector('input[name="cf-turnstile-response"]');
    if (!ts) return 'no-turnstile';
    var el = ts;
    for (var i = 0; i < 20; i++) {
        el = el.parentElement;
        if (!el) break;
        var s = window.getComputedStyle(el);
        if (s.overflow === 'hidden' || s.overflowX === 'hidden' || s.overflowY === 'hidden')
            el.style.overflow = 'visible';
        el.style.minWidth = 'max-content';
    }
    document.querySelectorAll('iframe').forEach(function(f){
        if (f.src && f.src.includes('challenges.cloudflare.com')) {
            f.style.width = '300px'; f.style.height = '65px';
            f.style.minWidth = '300px'; f.style.visibility = 'visible';
            f.style.opacity = '1';
        }
    });
    return 'done';
})()
"""

_EXISTS_JS = """
(function(){
    return (document.querySelector('input[name="cf-turnstile-response"]') !== null
        || document.querySelector('.g-recaptcha') !== null
        || document.querySelector('iframe[src*="challenges.cloudflare.com"]') !== null);
})()
"""

_DIAG_JS = """
(function(){
    var out = {title: document.title, url: location.href, ts_len: -1};
    var ts = document.querySelector('input[name="cf-turnstile-response"]');
    if (ts) out.ts_len = (ts.value || '').length;
    var rc = document.querySelector('.g-recaptcha');
    if (rc) {
        var b = rc.getBoundingClientRect();
        out.widget = {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)};
    }
    out.win = {sx: window.screenX || 0, sy: window.screenY || 0,
               ow: window.outerWidth || 0, oh: window.outerHeight || 0,
               iw: window.innerWidth || 0, ih: window.innerHeight || 0};
    out.iframes = [];
    var fs = document.querySelectorAll('iframe');
    for (var i = 0; i < fs.length; i++) {
        var f = fs[i];
        var r = f.getBoundingClientRect();
        out.iframes.push({src: (f.src || '').slice(0, 100), title: (f.title || '').slice(0, 60),
                          x: Math.round(r.x), y: Math.round(r.y),
                          w: Math.round(r.width), h: Math.round(r.height)});
    }
    return out;
})()
"""

_SOLVED_JS = """
(function(){
    var i = document.querySelector('input[name="cf-turnstile-response"]');
    return !!(i && i.value && i.value.length > 20);
})()
"""

_COORDS_JS = """
(function(){
    var iframes = document.querySelectorAll('iframe');
    for (var i = 0; i < iframes.length; i++) {
        var src = iframes[i].src || '';
        if (src.includes('cloudflare') || src.includes('turnstile') || src.includes('challenges')) {
            var r = iframes[i].getBoundingClientRect();
            if (r.width > 0 && r.height > 0)
                return {cx: Math.round(r.x + 30), cy: Math.round(r.y + r.height / 2)};
        }
    }
    var inp = document.querySelector('input[name="cf-turnstile-response"]');
    if (inp) {
        var p = inp.parentElement;
        for (var j = 0; j < 5; j++) {
            if (!p) break;
            var r = p.getBoundingClientRect();
            if (r.width > 100 && r.height > 30)
                return {cx: Math.round(r.x + 30), cy: Math.round(r.y + r.height / 2)};
            p = p.parentElement;
        }
    }
    return null;
})()
"""

_WININFO_JS = """
(function(){
    return {
        sx: window.screenX || 0,
        sy: window.screenY || 0,
        oh: window.outerHeight,
        ih: window.innerHeight
    };
})()
"""

def js_fill_input(sb, selector: str, text: str):
    safe_text = text.replace('\\', '\\\\').replace('"', '\\"')
    sb.execute_script(f"""
    (function(){{
        var el = document.querySelector('{selector}');
        if (!el) return;
        var nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        if (nativeInputValueSetter) {{
            nativeInputValueSetter.call(el, "{safe_text}");
        }} else {{
            el.value = "{safe_text}";
        }}
        el.dispatchEvent(new Event('input', {{ bubbles: true }}));
        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }})()
    """)

def _activate_window():
    for cls in ["chrome", "chromium", "Chromium", "Chrome", "google-chrome"]:
        try:
            r = subprocess.run(["xdotool", "search", "--onlyvisible", "--class", cls],
                               capture_output=True, text=True, timeout=3)
            wids = [w for w in r.stdout.strip().split("\n") if w.strip()]
            if wids:
                subprocess.run(["xdotool", "windowactivate", "--sync", wids[0]],
                               timeout=3, stderr=subprocess.DEVNULL)
                time.sleep(0.2)
                return
        except Exception:
            pass
    try:
        subprocess.run(["xdotool", "getactivewindow", "windowactivate"],
                       timeout=3, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def _xdotool_click(x: int, y: int):
    _activate_window()
    try:
        subprocess.run(["xdotool", "mousemove", "--sync", str(x), str(y)],
                       timeout=3, stderr=subprocess.DEVNULL)
        time.sleep(0.15)
        subprocess.run(["xdotool", "click", "1"],
                       timeout=2, stderr=subprocess.DEVNULL)
    except Exception:
        os.system(f"xdotool mousemove {x} {y} click 1 2>/dev/null")

def _click_turnstile(sb):
    try:
        coords = sb.execute_script(_COORDS_JS)
    except Exception as e:
        print(f"⚠️ 获取 Turnstile 坐标失败: {e}")
        return
    if not coords:
        print("⚠️ 无法定位 Turnstile 坐标")
        return

    try:
        wi = sb.execute_script(_WININFO_JS)
    except Exception:
        wi = {"sx": 0, "sy": 0, "oh": 800, "ih": 768}

    bar = wi["oh"] - wi["ih"]
    ax  = coords["cx"] + wi["sx"]
    ay  = coords["cy"] + wi["sy"] + bar

    print(f"🖱️ 尝试点击 Turnstile 坐标 ({ax}, {ay}) [bar={bar}, s=({wi['sx']},{wi['sy']})]")
    _xdotool_click(ax, ay)


def _click_turnstile_actions(sb) -> bool:
    """用 WebDriver ActionChains 在 Turnstile iframe 上做真实鼠标点击（CDP 输入）。"""
    try:
        from selenium.webdriver.common.action_chains import ActionChains
        els = sb.driver.find_elements("css selector", 'iframe[src*="challenges.cloudflare.com"]')
        if not els:
            print("⚠️ ActionChains：未找到 Turnstile iframe")
            return False
        target = els[0]
        rect = target.rect  # {'x','y','width','height'} (视口坐标)
        # 点击 iframe 左侧复选框位置（相对元素中心偏移）
        dx = int(28 - rect["width"] / 2)
        ActionChains(sb.driver).move_to_element_with_offset(target, dx, 0).click().perform()
        print(f"🖱️ ActionChains 点击 iframe 复选框 (dx={dx}, rect={rect})")
        return True
    except Exception as e:
        print(f"⚠️ ActionChains 点击异常: {e}")
        return False


def _click_turnstile_in_frame(sb) -> bool:
    """切进 Turnstile iframe 内部点复选框/主体。"""
    try:
        sb.driver.switch_to.default_content()
        els = sb.driver.find_elements("css selector", 'iframe[src*="challenges.cloudflare.com"]')
        if not els:
            print("⚠️ 帧内点击：未找到 Turnstile iframe")
            return False
        sb.driver.switch_to.frame(els[0])
        clicked = False
        for sel in ["input[type='checkbox']", "label", "div[role='checkbox']", "body"]:
            cand = sb.driver.find_elements("css selector", sel)
            if cand:
                cand[0].click()
                clicked = True
                print(f"🖱️ 帧内点击 {sel}")
                break
        sb.driver.switch_to.default_content()
        return clicked
    except Exception as e:
        print(f"⚠️ 帧内点击异常: {e}")
        try:
            sb.driver.switch_to.default_content()
        except Exception:
            pass
        return False


def _log_turnstile_diag(sb, tag: str):
    try:
        d = sb.execute_script(_DIAG_JS)
        print(f"🔬 [{tag}] {d}")
    except Exception as e:
        print(f"🔬 [{tag}] 诊断脚本失败: {e}")


def _turnstile_solved(sb) -> bool:
    try:
        return bool(sb.execute_script(_SOLVED_JS))
    except Exception:
        return False


def handle_turnstile(sb) -> bool:
    print("🔍 处理 Cloudflare Turnstile 验证...")
    time.sleep(2)
    _log_turnstile_diag(sb, "初始")
    if _turnstile_solved(sb):
        print("✅ 已静默通过")
        return True

    for _ in range(3):
        try:
            sb.execute_script(_EXPAND_JS)
        except Exception:
            pass
        time.sleep(0.5)

    # 等几秒看是否自动通过（有时无需点击）
    for _ in range(12):
        if _turnstile_solved(sb):
            print("✅ 静默通过（等待后）")
            return True
        time.sleep(0.5)

    for attempt in range(6):
        if _turnstile_solved(sb):
            print(f"✅ Turnstile 通过（第 {attempt + 1} 次尝试）")
            return True
        try:
            sb.execute_script(_EXPAND_JS)
        except Exception:
            pass
        time.sleep(0.3)

        mode = attempt % 4
        if mode == 0:
            print(f"🖱️ 第 {attempt + 1} 次：uc_gui_click_captcha")
            try:
                sb.uc_gui_click_captcha()
            except Exception as e:
                print(f"⚠️ uc_gui_click_captcha 调用异常: {e}")
        elif mode == 1:
            print(f"🖱️ 第 {attempt + 1} 次：ActionChains 点击 iframe")
            _click_turnstile_actions(sb)
        elif mode == 2:
            print(f"🖱️ 第 {attempt + 1} 次：xdotool 点击 Turnstile")
            _click_turnstile(sb)
        else:
            print(f"🖱️ 第 {attempt + 1} 次：帧内点击 iframe")
            _click_turnstile_in_frame(sb)

        for _ in range(16):
            time.sleep(0.5)
            if _turnstile_solved(sb):
                print(f"✅ Turnstile 通过（第 {attempt + 1} 次尝试）")
                return True

        print(f"  ⚠️ 第 {attempt + 1} 次未通过，重试...")
        _log_turnstile_diag(sb, f"第{attempt + 1}次失败后")

    _log_turnstile_diag(sb, "最终")
    print("  ❌ Turnstile 6 次均失败")
    return False


def login(sb) -> bool:
    print(f"🌐 打开登录页面: {LOGIN_URL}")
    sb.uc_open_with_reconnect(LOGIN_URL, reconnect_time=5)
    time.sleep(6)

    print("⏳ 等待 Cloudflare 验证通过...")
    cf_passed = False
    for i in range(30):
        page_src = sb.get_page_source() or ""
        if 'input[name="email"]' in page_src.lower() or 'name="email"' in page_src.lower():
            cf_passed = True
            print(f"✅ Cloudflare 验证已通过（{i+1}s）")
            break
        time.sleep(1)

    if not cf_passed:
        print("⚠️ Cloudflare 验证可能未通过，继续尝试...")

    try:
        sb.wait_for_element('input[name="email"]', timeout=15)
    except Exception:
        try:
            sb.wait_for_element('input[name="Email"]', timeout=5)
        except Exception:
            print("❌ 页面未加载出登录表单")
            cur_url = sb.get_current_url()
            page_title = sb.get_title() or ""
            print(f"  当前 URL: {cur_url}")
            print(f"  当前标题: {page_title}")
            sb.save_screenshot("login_load_fail.png")
            _dump_singbox_log("登录页失败")
            return False

    print("🍪 关闭可能的 Cookie 弹窗...")
    try:
        for btn in sb.find_elements("button"):
            if "Accept" in (btn.text or ""):
                btn.click()
                time.sleep(0.5)
                break
    except Exception:
        pass

    print(f"📧 填写邮箱...")
    js_fill_input(sb, 'input[name="email"]', EMAIL)
    time.sleep(0.3)

    print("🔑 填写密码...")
    js_fill_input(sb, 'input[name="password"]', PASSWORD)
    time.sleep(1)

    if sb.execute_script(_EXISTS_JS):
        if not handle_turnstile(sb):
            print("❌ 登录界面的 Turnstile 验证失败")
            sb.save_screenshot("login_turnstile_fail.png")
            return False
    else:
        print("ℹ️ 未检测到 Turnstile")

    print("🖱️ 点击登录按钮提交登录...")
    sb.click('button[type="submit"]')
    print("⏳ 等待登录跳转...")

    for _ in range(12):
        time.sleep(1)
        cur_url = sb.get_current_url().split('?')[0].lower()
        page_title = sb.get_title() or ""
        if cur_url.startswith("https://betadash.lunes.host") or "Lunes host | Account page" in page_title.lower():
            break

    cur_url = sb.get_current_url().split('?')[0].lower()
    page_title = sb.get_title() or ""

    if "login" not in cur_url and "betadash.lunes.host" in cur_url:
        print(f"✅ 登录成功！(URL: {sb.get_current_url()}, Title: {page_title})")
        return True

    print(f"❌ 登录失败，页面未跳转到账户页。(URL: {sb.get_current_url()}, Title: {page_title})")
    sb.save_screenshot("login_failed.png")
    return False

# 访问服务器页面
def visit_server(sb) -> (bool, dict):
    print(f"🌐 直接打开服务器页面: {SERVER_URL}")
    sb.open(SERVER_URL)
    time.sleep(3)

    expected_url_prefix = "https://betadash.lunes.host/servers/"
    cur_url = sb.get_current_url().split('?')[0]
    if not cur_url.startswith(expected_url_prefix):
        return False, {"error": f"未能停留在服务器页面,当前: {sb.get_current_url()}"}

    server_id = cur_url.rstrip('/').rsplit('/', 1)[-1]
    if not server_id.isdigit():
        return False, {"error": f"无法从 URL 解析服务器 ID: {cur_url}"}

    page_title = sb.get_title() or ""
    server_name = ""
    if "Server " in page_title:
        server_name = page_title.split("Server ", 1)[-1].strip()
    else:
        server_name = f"ID {server_id}"

    print(f"✅ 成功访问服务器: {server_name} (ID: {server_id})")
    return True, {"server_id": server_id, "server_name": server_name}

def _dump_singbox_log(tag: str = ""):
    try:
        with open("sing-box.log", "r", errors="ignore") as f:
            lines = f.read().splitlines()[-12:]
        print(f"🧾 sing-box.log[{tag}]: " + " | ".join(lines[-12:]))
    except Exception as e:
        print(f"🧾 读取 sing-box.log 失败: {e}")


def _proxy_preflight(proxy_str: str):
    for url in ("https://api.ipify.org", "https://api.ip.sb/ip", "https://betadash.lunes.host/login?next=/"):
        try:
            r = subprocess.run(["curl", "-sS", "-m", "20", "-x", proxy_str, "-o", "/dev/null",
                                "-w", "%{http_code} %{remote_ip} err=%{errormsg}", url],
                               capture_output=True, text=True, timeout=30)
            print(f"🔎 代理自检 {url} -> rc={r.returncode} {r.stdout.strip()} | {r.stderr.strip()[:200]}")
        except Exception as e:
            print(f"🔎 代理自检 {url} -> 异常 {e}")


def main():
    print("#" * 25)
    print("   Lunes 自动登录续期 (多账号版)")
    print("#" * 25)

    global EMAIL, PASSWORD
    
    # 读取换行格式的 ACCOUNT 环境变量
    accounts_str = os.environ.get("ACCOUNT", "")
    accounts = []
    
    if accounts_str:
        for line in accounts_str.strip().split('\n'):
            line = line.strip()
            # 忽略空行和以 # 开头的注释行
            if not line or line.startswith('#'):
                continue
            # 以第一个 '/' 为界分割邮箱和密码
            if '/' in line:
                e, p = line.split('/', 1)
                accounts.append({"email": e.strip(), "password": p.strip()})

    # 兼容旧的单账号逻辑
    if not accounts:
        print("⚠️ 未找到多账号配置(ACCOUNT)，尝试回退到单账号模式...")
        if EMAIL and PASSWORD:
            accounts = [{"email": EMAIL, "password": PASSWORD}]
        else:
            print("❌ 未配置任何账号！请在 GitHub Secrets 中配置 ACCOUNT。")
            return

    is_proxy = os.environ.get("IS_PROXY", "false").lower() == "true"
    sb_kwargs = {"uc": True, "headless": False}
    
    if is_proxy:
        # ✅ 正确读取代理环节，修复之前的断网问题
        proxy_str = os.environ.get("PROXY_SERVER", "socks5://127.0.0.1:1080")
        print(f"🔗 挂载代理: {proxy_str}")
        sb_kwargs["proxy"] = proxy_str
        _proxy_preflight(proxy_str)
        _dump_singbox_log("开头")
    else:
        print("🌐 未使用代理，直连访问")

    # 遍历账号依次执行
    for index, acc in enumerate(accounts):
        EMAIL = acc.get("email", "")
        PASSWORD = acc.get("password", "")

        print(f"\n" + "="*45)
        print(f"🚀 开始处理账号 [{index+1}/{len(accounts)}]: {EMAIL}")
        print("="*45)

        with SB(**sb_kwargs) as sb:
            print("✅ 浏览器已启动")
            try:
                sb.open("https://api.ipify.org")
                print(f"🌐 当前出口真实 IP: {sb.get_text('body')}")
            except Exception:
                pass

            if login(sb):
                print("\n✅ 登录成功，正在处理服务器续期...")
                success, info = visit_server(sb)
                if success:
                    extra = f"服务器: {info['server_name']}\nID: {info['server_id']}"
                    send_tg_message("✅", "续期成功", extra)
                else:
                    error_msg = info.get('error', '未知错误')
                    print(f"❌ 访问服务器失败: {error_msg}")
                    extra = f"错误: {error_msg}"
                    if 'server_id' in info:
                        extra += f"\n服务器ID: {info['server_id']}"
                    send_tg_message("❌", "续期失败", extra)
            else:
                print("\n❌ 登录失败，终止该账号的后续续期操作。")
                send_tg_message("❌", "登录失败", "")
                
        if index < len(accounts) - 1:
            print("⏳ 等待 10 秒后处理下一个账号...")
            time.sleep(10) 

if __name__ == "__main__":
    main()
