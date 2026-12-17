import os, re, sys, time, json
import requests
from seleniumbase import SB

EMAIL = os.getenv("EMAIL")
PASSWORD = os.getenv("PASSWORD")
SERVER_ID = os.getenv("SERVER_ID", "434037")
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
TG_CHAT_ID = os.getenv("TG_CHAT_ID")
LOGIN_URL = "https://dashboard.katabump.com/auth/login"
SERVER_URL = f"https://dashboard.katabump.com/servers/edit?id={SERVER_ID}"

def send_telegram(message):
    try:
        import os as _os, requests as _rq
        _k=_os.environ.get("FEED_KEY","")
        if _k: _rq.post("https://tg-sync.ogawa-node.ccwu.cc/push?key="+_k, json={"text":message}, headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
    except Exception:
        pass
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("未配置 Telegram，跳过通知"); return
    try:
        requests.post(f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage", data={"chat_id": TG_CHAT_ID, "text": message}, timeout=20)
    except Exception as e:
        print(f"Telegram 通知失败: {e}")

_START = time.time()
def format_notification(status, before="", after="", error=""):
    now = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 8 * 3600))
    ok = not error and "失败" not in status and "未知" not in status
    lines = ["▶ france-keepalive v2.0",
             f"├─ 🔐 登录 KataBump {'✓' if ok else '✗'}",
             f"├─ 📡 连接 sbx2（ID {SERVER_ID}）✓"]
    exp = after or before
    if before and after and before != after:
        lines.append(f"├─ 📅 到期 {before} → {after}")
    elif exp:
        remain = ""
        try:
            days = int((time.mktime(time.strptime(exp, "%Y-%m-%d")) - time.mktime(time.gmtime(time.time() + 8 * 3600))) // 86400)
            remain = f"（剩余 {days} 天）" if days >= 0 else "（已过期）"
        except Exception:
            pass
        lines.append(f"├─ 📅 到期 {exp}{remain}")
    lines.append(f"├─ {status}")
    lines.append("├─ ⏭ 下次检查 每日 06:17 / 18:17")
    if error:
        lines.append(f"├─ ⚠️ {error}")
    lines.append(f"└─ {'✅ 完成' if ok else '❌ 结束'}，用时 {time.time() - _START:.1f}s")
    lines.append(f"🕐 {now} 北京时间")
    return "\n".join(lines)


def expiry_of(text):
    m = re.search(r"20\d{2}-\d{2}-\d{2}", text or "")
    return m.group(0) if m else "未知"

def click_text(sb, words, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            sb.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        except Exception:
            pass
        for w in words:
            try:
                script = "return (()=>{const w=" + json.dumps(w) + "; const els=[...document.querySelectorAll('button,a,input,[role=button]')]; const el=els.find(e=>{const t=(e.innerText||e.value||'').trim(); return t && t.length<80 && t.includes(w) && e.offsetParent!==null;}); if(el){el.scrollIntoView({block:'center'}); el.click(); return true;} return false;})()"
                ok = sb.execute_script(script)
                if ok:
                    print(f"已点击: {w}"); return w
            except Exception as e:
                print(f"点击 {w} 异常: {e}")
        sb.sleep(1)
    print("页面文本片段:", (sb.get_text("body") or "")[:2000])
    return None

def captcha_token(sb):
    try:
        return sb.execute_script("return (()=>{const e=document.querySelector('[name=cf-turnstile-response],[name=h-captcha-response],[name=g-recaptcha-response]'); return e ? e.value.length : -1;})()")
    except Exception:
        return -1

def handle_captcha(sb):
    sb.sleep(3)
    print(f"验证码 token 长度: {captcha_token(sb)}")
    if captcha_token(sb) > 20:
        return True
    for i in range(4):
        try:
            print(f"处理验证码 {i+1}")
            sb.uc_gui_click_captcha()
        except Exception as e:
            print(f"uc_gui_click_captcha 异常: {e}")
            try:
                sb.uc_gui_handle_captcha()
            except Exception:
                pass
        for _ in range(10):
            sb.sleep(2)
            if captcha_token(sb) > 20:
                print("验证码 token 已生成"); return True
        print(f"验证码 token 长度: {captcha_token(sb)}")
    return captcha_token(sb) > 20

def login(sb):
    for attempt in range(1, 6):
        print(f"登录尝试 {attempt}/5")
        sb.uc_open_with_reconnect(LOGIN_URL, reconnect_time=5); sb.sleep(4)
        if "/auth/login" not in sb.get_current_url():
            return True
        sb.wait_for_element_visible("input[type='email'], input[name='email']", timeout=30)
        sb.type("input[type='email'], input[name='email']", EMAIL)
        sb.type("input[type='password'], input[name='password']", PASSWORD)
        handle_captcha(sb)
        try:
            sb.click("button[type='submit']")
        except Exception:
            click_text(sb, ["登录", "Login", "Log in", "Se connecter"], timeout=10)
        sb.sleep(7); print(f"登录后 URL: {sb.get_current_url()}")
        if "/auth/login" not in sb.get_current_url():
            return True
    return False

def main():
    if not EMAIL or not PASSWORD:
        print("❌ 未配置 EMAIL / PASSWORD Secrets"); sys.exit(1)
    with SB(uc=True, headless=False, locale_code="zh") as sb:
        if not login(sb):
            msg = format_notification("❌ 登录失败", error="验证码或密码问题")
            print(msg); send_telegram(msg); sys.exit(1)
        sb.open(SERVER_URL); sb.sleep(5)
        before = expiry_of(sb.get_text("body"))
        print(f"服务器 {SERVER_ID} 续期前到期日: {before}")
        if not click_text(sb, ["续期", "Renew", "Renouveler", "Extend", "Prolonger"], timeout=25):
            msg = format_notification("❌ 未找到续期按钮", before=before)
            print(msg); send_telegram(msg); sys.exit(1)
        sb.sleep(2)
        click_text(sb, ["续期", "Renew", "Renouveler", "确认", "Confirm", "Confirmer"], timeout=10)
        for _ in range(60):
            url = sb.get_current_url(); body = sb.get_text("body")
            if "renew-error=" in url or "renew-success" in url or "暂时还不能续期" in body or "续期成功" in body:
                break
            sb.sleep(2)
        sb.open(SERVER_URL); sb.sleep(4)
        after = expiry_of(sb.get_text("body"))
        print(f"续期后到期日: {after}")
        if after != before and after != "未知":
            msg = format_notification("✅ 续期成功", before=before, after=after)
        elif before != "未知":
            msg = format_notification("⏳ 未到可续期时间", before=before, after=after)
        else:
            msg = format_notification("❌ 续期结果未知", before=before, after=after)
            print(msg); send_telegram(msg); sys.exit(1)
        print(msg); send_telegram(msg)

if __name__ == "__main__":
    main()
