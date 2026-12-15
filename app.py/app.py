import os, re, sys, time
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
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("未配置 Telegram，跳过通知"); return
    try:
        requests.post(f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage", data={"chat_id": TG_CHAT_ID, "text": message}, timeout=20)
    except Exception as e:
        print(f"Telegram 通知失败: {e}")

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
                ok = sb.execute_script("""const w=arguments[0]; const els=[...document.querySelectorAll('button,a,input,[role=button],div,span')]; const el=els.find(e=>{const t=(e.innerText||e.value||'').trim(); return t && t.length<80 && t.includes(w) && e.offsetParent!==null;}); if(el){el.scrollIntoView({block:'center'}); el.click(); return true;} return false;""", w)
                if ok:
                    print(f"已点击: {w}"); return w
            except Exception as e:
                print(f"点击 {w} 异常: {e}")
        sb.sleep(1)
    print("页面文本片段:", (sb.get_text("body") or "")[:2000])
    return None

def handle_captcha(sb):
    for _ in range(3):
        try:
            if sb.is_element_visible("iframe[src*='turnstile'], iframe[src*='hcaptcha'], .cf-turnstile, .h-captcha"):
                print("检测到验证码，尝试处理")
                try:
                    sb.uc_gui_click_captcha()
                except Exception:
                    sb.uc_gui_handle_captcha()
                sb.sleep(5); return
        except Exception:
            pass
        sb.sleep(2)
    try:
        sb.uc_gui_handle_captcha(); sb.sleep(3)
    except Exception:
        pass

def login(sb):
    for attempt in range(1, 4):
        print(f"登录尝试 {attempt}/3")
        sb.uc_open_with_reconnect(LOGIN_URL, reconnect_time=4); sb.sleep(3)
        if "/auth/login" not in sb.get_current_url():
            return True
        sb.wait_for_element_visible("input[type='email'], input[name='email']", timeout=30)
        sb.type("input[type='email'], input[name='email']", EMAIL)
        sb.type("input[type='password'], input[name='password']", PASSWORD)
        sb.sleep(2); handle_captcha(sb)
        if not click_text(sb, ["登录", "Login", "Log in", "Se connecter", "Connexion"], timeout=10):
            sb.click("button[type='submit']")
        sb.sleep(6); print(f"登录后 URL: {sb.get_current_url()}")
        if "/auth/login" not in sb.get_current_url():
            return True
        handle_captcha(sb)
    return False

def main():
    if not EMAIL or not PASSWORD:
        print("❌ 未配置 EMAIL / PASSWORD Secrets"); sys.exit(1)
    with SB(uc=True, headless=False, locale_code="zh") as sb:
        if not login(sb):
            msg = "❌ KataBump 登录失败（验证码或密码问题）"
            print(msg); send_telegram(msg); sys.exit(1)
        sb.open(SERVER_URL); sb.sleep(5)
        before = expiry_of(sb.get_text("body"))
        print(f"服务器 {SERVER_ID} 续期前到期日: {before}")
        if not click_text(sb, ["续期", "Renew", "Renouveler", "Extend", "Prolonger"], timeout=25):
            msg = f"❌ KataBump 未找到续期按钮，到期日 {before}"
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
            msg = f"✅ KataBump 法国续期成功，到期日 {before} -> {after}"
        elif before != "未知":
            msg = f"✅ KataBump 登录成功，未到可续期时间或已续期，到期日 {after}"
        else:
            msg = "❌ KataBump 续期结果未知"
            print(msg); send_telegram(msg); sys.exit(1)
        print(msg); send_telegram(msg)

if __name__ == "__main__":
    main()
