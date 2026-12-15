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
        print("未配置 Telegram，跳过通知")
        return
    try:
        requests.post(f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage", data={"chat_id": TG_CHAT_ID, "text": message}, timeout=20)
    except Exception as e:
        print(f"Telegram 通知失败: {e}")

def expiry_of(text):
    m = re.search(r"20\d{2}-\d{2}-\d{2}", text or "")
    return m.group(0) if m else "未知"

def click_text(sb, words, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        for w in words:
            xp = f"//button[contains(normalize-space(.), '{w}')] | //a[contains(normalize-space(.), '{w}')]"
            try:
                if sb.is_element_visible(xp):
                    sb.click(xp)
                    return w
            except Exception:
                pass
        sb.sleep(1)
    return None

def main():
    if not EMAIL or not PASSWORD:
        print("❌ 未配置 EMAIL / PASSWORD Secrets")
        sys.exit(1)
    with SB(uc=True, headless=False, locale_code="zh") as sb:
        print("打开 KataBump 登录页")
        sb.uc_open_with_reconnect(LOGIN_URL, reconnect_time=4)
        sb.sleep(3)
        # 已登录时登录页可能直接跳到 dashboard
        if "/auth/login" in sb.get_current_url():
            sb.wait_for_element_visible("input[type='email'], input[name='email']", timeout=30)
            sb.type("input[type='email'], input[name='email']", EMAIL)
            sb.type("input[type='password'], input[name='password']", PASSWORD)
            sb.sleep(1)
            clicked = click_text(sb, ["登录", "Login", "Log in", "Se connecter", "Connexion"], timeout=10)
            if not clicked:
                sb.click("button[type='submit']")
            sb.sleep(6)
        print(f"登录后 URL: {sb.get_current_url()}")
        if "/auth/login" in sb.get_current_url():
            msg = "❌ KataBump 登录失败，仍停留在登录页"
            print(msg); send_telegram(msg); sys.exit(1)
        sb.open(SERVER_URL)
        sb.sleep(5)
        before = expiry_of(sb.get_text("body"))
        print(f"服务器 {SERVER_ID} 续期前到期日: {before}")
        clicked = click_text(sb, ["续期", "Renew", "Renouveler"], timeout=20)
        if not clicked:
            msg = f"❌ KataBump 未找到续期按钮，到期日 {before}"
            print(msg); send_telegram(msg); sys.exit(1)
        sb.sleep(2)
        # 确认弹窗里的续期/确认按钮
        click_text(sb, ["续期", "Renew", "Renouveler", "确认", "Confirm", "Confirmer"], timeout=10)
        # 等待“验证中”进度结束或 URL 带结果参数
        for _ in range(60):
            url = sb.get_current_url()
            body = sb.get_text("body")
            if "renew-error=" in url or "renew-success" in url or "暂时还不能续期" in body or "续期成功" in body:
                break
            sb.sleep(2)
        sb.open(SERVER_URL)
        sb.sleep(4)
        after = expiry_of(sb.get_text("body"))
        body = sb.get_text("body")
        print(f"续期后到期日: {after}")
        if after != before and after != "未知":
            msg = f"✅ KataBump 法国续期成功，到期日 {before} -> {after}"
        elif "暂时还不能续期" in body or before != "未知":
            msg = f"✅ KataBump 登录成功，未到可续期时间或已续期，到期日 {after}"
        else:
            msg = "❌ KataBump 续期结果未知"
            print(msg); send_telegram(msg); sys.exit(1)
        print(msg)
        send_telegram(msg)

if __name__ == "__main__":
    main()
