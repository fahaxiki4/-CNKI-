# -*- coding: utf-8 -*-
"""
知网(CNKI)学位论文PDF下载 - 最终版
特性：
  - 检测到登录页面时暂停等待手动登录
  - 下载前3篇学位论文PDF
  - 反爬策略（随机延迟、反检测注入）
"""

import os
import sys
import time
import random
import subprocess
import urllib.parse

from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException, StaleElementReferenceException
)

# ============ 配置 ============
KEYWORD = "校园二手系统"
DESKTOP_PATH = os.path.join(os.path.expanduser("~"), "Desktop")
DOWNLOAD_DIR = os.path.join(DESKTOP_PATH, "知网下载")
DEBUG_PORT = 9222
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
EDGE_PATH_ALT = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
# ==============================

# 登录页面URL特征
LOGIN_INDICATORS = [
    "fsso.cnki.net",
    "login.cnki.net",
    "my.cnki.net/login",
    "login",
    "sso",
    "authorize",
]


def get_edge_path():
    if os.path.exists(EDGE_PATH):
        return EDGE_PATH
    elif os.path.exists(EDGE_PATH_ALT):
        return EDGE_PATH_ALT
    else:
        print("[!] 未找到Edge")
        sys.exit(1)


def random_sleep(a=1.0, b=3.0):
    time.sleep(random.uniform(a, b))


def human_like_scroll(driver):
    driver.execute_script(f"window.scrollBy(0, {random.randint(200,500)});")
    random_sleep(0.5, 1.5)


def move_mouse_randomly(driver):
    try:
        action = ActionChains(driver)
        body = driver.find_element(By.TAG_NAME, "body")
        action.move_to_element_with_offset(
            body, random.randint(100, 800), random.randint(100, 500)
        ).perform()
    except Exception:
        pass


def is_login_page(driver):
    """检测当前页面是否为登录页面"""
    try:
        current_url = driver.current_url.lower()
        for indicator in LOGIN_INDICATORS:
            if indicator in current_url:
                return True

        # 检查页面内容是否包含登录相关元素
        page_source = driver.page_source.lower()
        login_keywords = ["请登录", "用户登录", "统一认证", "账号密码", "login"]
        for kw in login_keywords:
            if kw in page_source:
                return True
    except Exception:
        pass
    return False


def wait_for_login(driver):
    """检测到登录页面时，自动等待直到用户完成登录（最多等5分钟）"""
    print("\n" + "!" * 55)
    print("  ★ 检测到需要登录！")
    print("  ★ 请在浏览器中完成登录操作")
    print("  ★ 脚本将自动检测登录状态...")
    print("!" * 55)

    # 自动轮询等待登录完成（最多5分钟）
    timeout = 300
    end_time = time.time() + timeout
    check_interval = 3

    while time.time() < end_time:
        time.sleep(check_interval)
        try:
            if not is_login_page(driver):
                print("[+] 检测到登录成功，继续执行!")
                random_sleep(2, 3)
                return True
        except Exception:
            pass

    print("[!] 等待登录超时(5分钟)，继续尝试...")
    return False


def check_and_handle_login(driver):
    """检查所有窗口是否有登录页面"""
    current_handle = driver.current_window_handle

    # 检查当前窗口
    if is_login_page(driver):
        wait_for_login(driver)
        return True

    # 检查所有窗口
    for handle in driver.window_handles:
        try:
            driver.switch_to.window(handle)
            if is_login_page(driver):
                wait_for_login(driver)
                driver.switch_to.window(current_handle)
                return True
        except Exception:
            pass

    # 切回原窗口
    try:
        driver.switch_to.window(current_handle)
    except Exception:
        pass
    return False


def start_edge():
    """启动Edge调试模式"""
    edge_path = get_edge_path()
    user_data_dir = os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data"
    )
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print(f"[*] 启动Edge (端口:{DEBUG_PORT})...")
    cmd = [
        edge_path,
        f"--remote-debugging-port={DEBUG_PORT}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--disable-blink-features=AutomationControlled",
        "--disable-popup-blocking",
    ]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
        print("[+] Edge已启动")
    except Exception as e:
        print(f"[!] 启动失败: {e}")
        sys.exit(1)


def connect():
    """连接Edge"""
    options = EdgeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"

    try:
        driver = webdriver.Edge(options=options)
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.navigator.chrome = {runtime: {}};
            """
        })
        try:
            driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
                "behavior": "allow",
                "downloadPath": DOWNLOAD_DIR
            })
        except Exception:
            driver.execute_cdp_cmd("Page.setDownloadBehavior", {
                "behavior": "allow",
                "downloadPath": DOWNLOAD_DIR
            })
        print("[+] 已连接Edge")
        return driver
    except Exception as e:
        print(f"[!] 连接失败: {e}")
        sys.exit(1)


def search_thesis(driver, keyword):
    """搜索学位论文"""
    print(f"[*] 搜索学位论文: {keyword}")
    encoded_kw = urllib.parse.quote(keyword)
    url = f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU&scope=CDMD"

    driver.get(url)
    random_sleep(4, 6)

    # 检查是否跳转到登录页
    if is_login_page(driver):
        wait_for_login(driver)
        # 登录后重新搜索
        driver.get(url)
        random_sleep(4, 6)

    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list, #gridTable")
            )
        )
        print("[+] 搜索结果已加载")
    except TimeoutException:
        print("[!] 搜索结果加载超时")
        if is_login_page(driver):
            wait_for_login(driver)
            driver.get(url)
            random_sleep(4, 6)


def get_articles(driver, count=3):
    """获取文章列表"""
    random_sleep(2, 3)
    selectors = [
        "table.result-table-list tbody tr td.name a.fz14",
        "table.result-table-list tbody tr td.name a",
        ".result-table-list .name a",
        "a.fz14",
    ]
    links = []
    for sel in selectors:
        links = driver.find_elements(By.CSS_SELECTOR, sel)
        if links:
            break
    if not links:
        links = driver.find_elements(By.XPATH, "//td[contains(@class,'name')]/a")

    articles = []
    for i, link in enumerate(links[:count]):
        try:
            title = link.text.strip()
            href = link.get_attribute("href")
            if title and href:
                articles.append({"title": title, "url": href})
                print(f"  [{i+1}] {title}")
        except StaleElementReferenceException:
            continue
    return articles


def download_article_pdf(driver, article, index):
    """下载单篇文章PDF，遇到登录页暂停等待"""
    title = article["title"]
    url = article["url"]
    print(f"\n{'─'*50}")
    print(f"[{index}] {title}")

    # 记录已有文件
    existing_files = set(os.listdir(DOWNLOAD_DIR)) if os.path.exists(DOWNLOAD_DIR) else set()

    # 记录当前窗口
    original_handle = driver.current_window_handle
    before_handles = set(driver.window_handles)

    # 打开文章详情页
    driver.get(url)
    random_sleep(3, 6)

    # 检查登录
    if is_login_page(driver):
        wait_for_login(driver)
        driver.get(url)
        random_sleep(3, 6)

    move_mouse_randomly(driver)
    human_like_scroll(driver)
    random_sleep(1, 2)

    # 记录点击PDF前的窗口
    before_pdf_handles = set(driver.window_handles)

    # 找PDF按钮
    pdf_clicked = False
    pdf_selectors = [
        "a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a",
        "a[id*='pdfDown']", "#btn-pdf",
        ".btn-tool a[href*='PDF']", ".btn-tool a[href*='pdf']",
    ]
    for sel in pdf_selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn and btn.is_displayed():
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});", btn
                )
                random_sleep(1, 2)
                try:
                    btn.click()
                except ElementClickInterceptedException:
                    driver.execute_script("arguments[0].click();", btn)
                pdf_clicked = True
                print(f"  [+] PDF按钮已点击")
                break
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    # XPath备用
    if not pdf_clicked:
        xpaths = [
            "//a[contains(text(),'PDF')]",
            "//a[contains(@id,'pdf') or contains(@id,'PDF')]",
            "//a[contains(@href,'pdf') or contains(@href,'PDF')]",
        ]
        for xp in xpaths:
            try:
                btn = driver.find_element(By.XPATH, xp)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print(f"  [+] PDF按钮已点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    # CAJ备用
    if not pdf_clicked:
        print(f"  [!] 无PDF按钮，尝试CAJ...")
        for sel in ["a#cajDown", "a.btn-dlcaj", "li.btn-dlcaj a"]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print(f"  [+] CAJ按钮已点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if not pdf_clicked:
        print(f"  [x] 未找到下载按钮")
        return False

    # 等待新窗口或下载
    random_sleep(4, 6)

    # 检查是否打开了新窗口
    after_pdf_handles = set(driver.window_handles)
    new_handles = after_pdf_handles - before_pdf_handles

    if new_handles:
        new_handle = list(new_handles)[0]
        driver.switch_to.window(new_handle)
        random_sleep(2, 3)

        # ★ 关键：检查新窗口是否是登录页面
        if is_login_page(driver):
            wait_for_login(driver)
            # 登录后等待页面跳转到PDF
            random_sleep(3, 5)

        current_url = driver.current_url
        print(f"  [*] 新窗口URL: {current_url[:80]}...")

        # 如果是PDF预览页，找保存按钮
        save_selectors = [
            "a#savepdf", "#pdfDown", "a[id*='save']",
            "a[id*='down']", "#btnSavePdf", "a.btn-save",
        ]
        save_clicked = False
        for sel in save_selectors:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    save_clicked = True
                    print(f"  [+] 保存按钮已点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        if not save_clicked:
            # XPath
            for xp in ["//a[contains(text(),'下载')]", "//a[contains(text(),'保存')]"]:
                try:
                    btn = driver.find_element(By.XPATH, xp)
                    if btn and btn.is_displayed():
                        driver.execute_script("arguments[0].click();", btn)
                        save_clicked = True
                        print(f"  [+] 保存按钮已点击")
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        if not save_clicked and ("pdf" in current_url.lower()):
            # 直接是PDF链接，尝试JS下载
            try:
                driver.execute_script("""
                    var a = document.createElement('a');
                    a.href = window.location.href;
                    a.download = 'download.pdf';
                    document.body.appendChild(a);
                    a.click();
                """)
                print(f"  [+] JS触发下载")
            except Exception:
                pass

        # 关闭新窗口回到原页面
        random_sleep(2, 3)
        try:
            driver.execute_script("window.close();")
        except Exception:
            pass
        random_sleep(1, 2)

        # 切回原窗口
        try:
            if original_handle in driver.window_handles:
                driver.switch_to.window(original_handle)
            else:
                driver.switch_to.window(driver.window_handles[0])
        except Exception:
            pass

    # 等待文件下载完成
    print(f"  [*] 等待下载...")
    downloaded = wait_for_download(existing_files, timeout=45)
    return downloaded


def wait_for_download(existing_files, timeout=45):
    """等待新文件出现在下载目录"""
    end_time = time.time() + timeout
    while time.time() < end_time:
        if os.path.exists(DOWNLOAD_DIR):
            current = set(os.listdir(DOWNLOAD_DIR))
            new_files = current - existing_files
            done = [f for f in new_files if not f.endswith(('.crdownload', '.tmp', '.partial'))]
            if done:
                for f in done:
                    size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                    print(f"  [+] 下载完成: {f} ({size:.0f}KB)")
                return True
        time.sleep(2)
    print(f"  [!] 等待超时")
    return False


def main():
    print("=" * 55)
    print(f"  知网学位论文下载")
    print(f"  关键词: {KEYWORD}")
    print(f"  保存到: {DOWNLOAD_DIR}")
    print("=" * 55)
    print()
    print("注意: 如果遇到登录页面，脚本会暂停等待你手动登录")
    print()

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    # 1. 启动Edge
    print("[步骤1] 启动Edge...")
    start_edge()

    # 2. 连接
    print("\n[步骤2] 连接浏览器")
    driver = connect()
    driver.implicitly_wait(10)

    # 3. 搜索
    print("\n[步骤3] 搜索学位论文")
    search_thesis(driver, KEYWORD)

    # 4. 获取文章
    print("\n[步骤4] 获取文章列表")
    articles = get_articles(driver, count=3)
    if not articles:
        print("[!] 未找到文章")
        sys.exit(1)
    print(f"\n共 {len(articles)} 篇待下载")

    # 5. 逐篇下载
    print("\n[步骤5] 开始下载")
    success_count = 0
    for i, article in enumerate(articles, 1):
        result = download_article_pdf(driver, article, i)
        if result:
            success_count += 1
        if i < len(articles):
            wait_sec = random.uniform(6, 12)
            print(f"\n  反爬等待 {wait_sec:.0f}s...")
            time.sleep(wait_sec)

    # 结果
    print(f"\n{'='*55}")
    print(f"完成! 成功下载 {success_count}/{len(articles)} 篇")
    print(f"文件位置: {DOWNLOAD_DIR}")
    if os.path.exists(DOWNLOAD_DIR):
        files = [f for f in os.listdir(DOWNLOAD_DIR) if not f.endswith(('.crdownload', '.tmp', '.partial'))]
        if files:
            print(f"\n文件列表:")
            for f in files:
                size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                print(f"  - {f} ({size:.0f}KB)")
    print("=" * 55)
    # 不需要最后的input，直接退出


if __name__ == "__main__":
    main()
