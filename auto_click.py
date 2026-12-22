import datetime
import logging
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# ================= 設定區（請依需求修改） =================
TARGET_URL = "https://pro.104.com.tw/psc2/m4/f0400"  # 104 企業大師打卡網址
CHROME_DEBUG_URL = "http://localhost:9222"           # 本機 Chrome 除錯埠

# 手動排除的個人請假日（例如特休、事病假），格式為 "YYYY-MM-DD"
PERSONAL_DAYS_OFF = {
    # "2026-12-28",
}

# 放假或請假的關鍵字（包含這些才跳過；看到「未比對」或打卡時間會照常執行）
OFF_DAY_KEYWORDS = [
    "例假日", "休息日", "放假", "彈性放假",
    "請假", "休假", "特休", "補休",
    "事假", "病假", "生理假", "婚假", "喪假", "公假", "產假", "陪產", "家庭照顧",
]

# Log 紀錄檔與截圖資料夾
LOG_FILE = r"C:\docker\shell\run.log"
SCREENSHOT_DIR = r"C:\docker\shell"
# ========================================================

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8",
)


def is_off_day_on_calendar(page, day_num: int) -> tuple[bool, str]:
    """精準檢查 104 月曆上今天那一格是否為國定假日(.festival)或含有放假關鍵字"""
    try:
        result = page.evaluate(
            """({ dayStr, keywords }) => {
                // 找出月曆裡所有的 date-content 區塊
                const contents = Array.from(document.querySelectorAll('.date-content'));
                for (const content of contents) {
                    // 往上找一層就是包含「日期數字」與「事件內容」的整格日期容器
                    const cell = content.parentElement;
                    if (!cell) continue;

                    const cellText = (cell.innerText || '').trim();
                    const firstLine = cellText.split('\\n')[0].trim();

                    // 比對第一行是否剛好是今天的日期數字，且排除灰色非當月日期
                    if (firstLine === dayStr && !cell.className.includes('other') && !cell.className.includes('disabled')) {
                        // 1. 直接檢查有沒有 104 官方標記的 .festival（國定假日）
                        const festivalEl = content.querySelector('.festival');
                        if (festivalEl) {
                            return { isOff: true, reason: `國定假日(.festival)：${festivalEl.innerText.trim()}` };
                        }

                        // 2. 檢查有沒有包含放假/請假關鍵字（不會誤判「未比對」或打卡時間）
                        const contentText = (content.innerText || '').trim();
                        for (const kw of keywords) {
                            if (contentText.includes(kw)) {
                                return { isOff: true, reason: `關鍵字：${kw}` };
                            }
                        }
                        return { isOff: false, reason: '' };
                    }
                }
                return { isOff: false, reason: '' };
            }""",
            {"dayStr": str(day_num), "keywords": OFF_DAY_KEYWORDS},
        )
        return result["isOff"], result["reason"]
    except Exception as e:
        logging.warning(f"檢查月曆假日狀態失敗，改為照常執行：{e}")
        return False, ""


def main():
    now = datetime.datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    time_tag = now.strftime("%H%M")

    # 1. 排除週六 (5) 與週日 (6)
    if now.weekday() >= 5:
        msg = f"今日 ({today_str}) 為週末，跳過執行。"
        print(msg)
        logging.info(msg)
        return

    # 2. 排除手動設定的個人請假日
    if today_str in PERSONAL_DAYS_OFF:
        msg = f"今日 ({today_str}) 為個人請假日，跳過執行。"
        print(msg)
        logging.info(msg)
        return

    print(f"[{today_str} {time_tag}] 開始執行自動化打卡任務...")
    logging.info(f"開始執行自動化任務 ({today_str} {time_tag})...")

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(CHROME_DEBUG_URL)
        except Exception as e:
            msg = f"無法連上 Chrome ({CHROME_DEBUG_URL})，請確認 Chrome 是否已用除錯模式開啟：{e}"
            print(f"[錯誤] {msg}")
            logging.error(msg)
            return

        context = browser.contexts[0]
        page = context.new_page()

        try:
            print("1. 正在前往目標網頁...")
            page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")

            # 等待打卡按鈕出現（同時代表頁面已載入完成）
            print("2. 正在尋找打卡按鈕...")
            button = page.locator(".PSC-ClockIn .btn").first
            button.wait_for(state="visible", timeout=15000)

            # 3. 檢查 104 月曆上今天是否為國定假日或放假/請假
            is_off, reason = is_off_day_on_calendar(page, now.day)
            if is_off:
                msg = f"偵測到今日 ({today_str}) 為放假/請假（{reason}），跳過打卡。"
                print(msg)
                logging.info(msg)
                return

            # 4. 正式執行點擊並截圖存證
            print("3. 確認為工作日，準備點擊打卡按鈕...")
            button.click()
            page.wait_for_timeout(3000)

            after_path = rf"{SCREENSHOT_DIR}\after_click_{today_str}_{time_tag}.png"
            page.screenshot(path=after_path)
            print(f"[成功] 已點擊打卡按鈕，截圖存至：{after_path}")
            logging.info(f"正式執行成功！已點擊打卡按鈕，截圖存至：{after_path}")

        except PlaywrightTimeoutError as e:
            screenshot_path = rf"{SCREENSHOT_DIR}\error_{today_str}_{time_tag}.png"
            page.screenshot(path=screenshot_path)
            print(f"[逾時失敗] 詳細原因：{e}")
            logging.error(f"逾時失敗：{e}")
        except Exception as e:
            print(f"[其他錯誤] {e}")
            logging.error(f"執行發生錯誤：{e}")
        finally:
            page.close()


if __name__ == "__main__":
    main()