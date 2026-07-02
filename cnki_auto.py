# -*- coding: utf-8 -*-
"""
知网(CNKI)文献PDF下载脚本 - 全自动模式
关键词: 校园二手系统
类型: 学位论文（非期刊）
"""

import os
import sys
import time
import random
import subprocess
import urllib.parse
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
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


def get_edge_path():
    if os.path.exists(EDGE_PATH):
        return EDGE_PATH
    elif os.path.exists(EDGE_PATH_ALT):
        return EDGE_PATH_ALT
    else:
        print("[!] 未找到Edge浏览器")
        sys.exit(1)


def random_sleep(min_sec=1.0, max_sec=3.0):
    time.sleep(random.uniform(min_sec, max_sec))


def human_like_scroll(driver):
    scroll_amount = random.randint(200, 500)
    driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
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


def start_edge_debug_mode():
    edge_path = get_edge_path()
    user_data_dir = os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data"
    )
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print(f"[*] 启动Edge调试模式 (端口:{DEBUG_PORT})...")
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


def connect_to_edge():
    options = EdgeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"
    # 注意：连接已有浏览器时不能使用 excludeSwitches 等选项

    try:
        driver = webdriver.Edge(options=options)
        # 注入反检测脚本
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.navigator.chrome = {runtime: {}, loadTimes: function(){}, csi: function(){}};
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en-US', 'en']});
            """
        })
        # 设置下载目录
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
    """直接搜索学位论文"""
    print(f"[*] 搜索学位论文: {keyword}")
    encoded_kw = urllib.parse.quote(keyword)

    # 直接用CDMD(学位论文数据库)的URL
    thesis_url = (
        f"https://kns.cnki.net/kns8s/search"
        f"?classid=YSTT4HG0&kw={encoded_kw}"
        f"&korder=SU&scope=CDMD"
    )
    driver.get(thesis_url)
    random_sleep(4, 6)

    # 等待结果加载
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR,
                 "table.result-table-list, .result-table-list, #gridTable")
            )
        )
        print("[+] 搜索结果已加载")
        return True
    except TimeoutException:
        print("[!] URL方式超时，尝试首页搜索...")

    # 备用：首页搜索
    driver.get("https://www.cnki.net/")
    random_sleep(3, 5)

    try:
        search_input = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "txt_SearchText"))
        )
        search_input.click()
        random_sleep(0.5, 1.0)
        search_input.clear()
        for char in keyword:
            search_input.send_keys(char)
            time.sleep(random.uniform(0.08, 0.2))
        random_sleep(1.5, 2.5)

        search_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, "input.search-btn, .search-btn, button.search-btn")
            )
        )
        search_btn.click()
        random_sleep(4, 6)
    except TimeoutException:
        encoded_kw = urllib.parse.quote(keyword)
        driver.get(f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU")
        random_sleep(4, 6)

    # 尝试切换到学位论文分类
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list, #gridTable")
            )
        )
    except TimeoutException:
        pass

    # 点击学位论文分类
    thesis_xpaths = [
        "//a[contains(text(),'学位论文')]",
        "//li[contains(text(),'学位论文')]",
        "//span[contains(text(),'学位论文')]/parent::a",
    ]
    for xpath in thesis_xpaths:
        try:
            btn = driver.find_element(By.XPATH, xpath)
            if btn and btn.is_displayed():
                driver.execute_script("arguments[0].click();", btn)
                print("[+] 已切换到学位论文")
                random_sleep(3, 5)
                return True
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    return True


def get_article_links(driver, count=3):
    """获取前N篇文章链接"""
    articles = []
    random_sleep(2, 3)

    selectors = [
        "table.result-table-list tbody tr td.name a.fz14",
        "table.result-table-list tbody tr td.name a",
        ".result-table-list .name a",
        "#gridTable .name a",
        "a.fz14",
    ]

    links = []
    for selector in selectors:
        links = driver.find_elements(By.CSS_SELECTOR, selector)
        if links:
            break

    if not links:
        links = driver.find_elements(By.XPATH, "//td[contains(@class,'name')]/a")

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


def download_pdf(driver, article_info, index):
    """下载单篇文章PDF"""
    title = article_info["title"]
    url = article_info["url"]
    print(f"\n[{index}] 下载: {title[:45]}...")

    original_window = driver.current_window_handle
    driver.execute_script("window.open('');")
    random_sleep(1, 2)

    new_window = [w for w in driver.window_handles if w != original_window][-1]
    driver.switch_to.window(new_window)

    try:
        driver.get(url)
        random_sleep(3, 6)
        move_mouse_randomly(driver)
        human_like_scroll(driver)
        random_sleep(1, 2)

        pdf_downloaded = False

        # CSS选择器找PDF按钮
        pdf_selectors = [
            "a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a",
            "a[id*='pdfDown']", "#btn-pdf", "a.pdf-download",
            ".btn-tool a[href*='PDF']", ".btn-tool a[href*='pdf']",
        ]
        for selector in pdf_selectors:
            try:
                pdf_btn = driver.find_element(By.CSS_SELECTOR, selector)
                if pdf_btn and pdf_btn.is_displayed():
                    driver.execute_script(
                        "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});",
                        pdf_btn
                    )
                    random_sleep(1, 2)
                    try:
                        pdf_btn.click()
                    except ElementClickInterceptedException:
                        driver.execute_script("arguments[0].click();", pdf_btn)
                    pdf_downloaded = True
                    print(f"  [+] PDF下载触发成功")
                    random_sleep(3, 5)
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        # XPath找PDF
        if not pdf_downloaded:
            pdf_xpaths = [
                "//a[contains(text(),'PDF')]",
                "//a[contains(text(),'pdf')]",
                "//a[contains(@id,'pdf') or contains(@id,'PDF')]",
                "//span[contains(text(),'PDF')]/parent::a",
                "//a[contains(@href,'pdf') or contains(@href,'PDF')]",
            ]
            for xpath in pdf_xpaths:
                try:
                    pdf_btn = driver.find_element(By.XPATH, xpath)
                    if pdf_btn and pdf_btn.is_displayed():
                        driver.execute_script(
                            "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});",
                            pdf_btn
                        )
                        random_sleep(1, 2)
                        try:
                            pdf_btn.click()
                        except ElementClickInterceptedException:
                            driver.execute_script("arguments[0].click();", pdf_btn)
                        pdf_downloaded = True
                        print(f"  [+] PDF下载触发成功 (XPath)")
                        random_sleep(3, 5)
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        # 处理可能弹出的PDF预览窗口
        if pdf_downloaded:
            random_sleep(3, 4)
            all_windows = driver.window_handles
            if len(all_windows) > 2:
                pdf_window = all_windows[-1]
                driver.switch_to.window(pdf_window)
                random_sleep(2, 3)
                try:
                    dl_btn = WebDriverWait(driver, 8).until(
                        EC.element_to_be_clickable(
                            (By.CSS_SELECTOR, "a#savepdf, a.savepdf, #pdfDown, a[id*='save']")
                        )
                    )
                    dl_btn.click()
                    print(f"  [+] 从预览页下载")
                    random_sleep(3, 5)
                except TimeoutException:
                    pass
                # 用JS关闭窗口避免driver.close()超时
                try:
                    driver.execute_script("window.close();")
                except Exception:
                    pass
                random_sleep(1, 2)
                # 切回文章详情页
                if new_window in driver.window_handles:
                    driver.switch_to.window(new_window)
                else:
                    driver.switch_to.window(original_window)

        # 尝试CAJ
        if not pdf_downloaded:
            print(f"  [!] 无PDF，尝试CAJ...")
            caj_selectors = ["a#cajDown", "a.btn-dlcaj", "li.btn-dlcaj a"]
            for selector in caj_selectors:
                try:
                    caj_btn = driver.find_element(By.CSS_SELECTOR, selector)
                    if caj_btn and caj_btn.is_displayed():
                        driver.execute_script("arguments[0].click();", caj_btn)
                        print(f"  [+] CAJ下载触发")
                        pdf_downloaded = True
                        random_sleep(3, 5)
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        if not pdf_downloaded:
            print(f"  [x] 下载失败")
        else:
            wait_for_download(timeout=30)

    except Exception as e:
        print(f"  [!] 出错: {e}")
    finally:
        # 安全关闭新开的窗口（用JS避免driver.close超时）
        random_sleep(1, 2)
        try:
            current_handles = driver.window_handles
            for w in current_handles:
                if w != original_window:
                    try:
                        driver.switch_to.window(w)
                        driver.execute_script("window.close();")
                        random_sleep(0.5, 1)
                    except Exception:
                        pass
        except Exception:
            pass
        # 切回原始窗口
        try:
            if original_window in driver.window_handles:
                driver.switch_to.window(original_window)
            else:
                driver.switch_to.window(driver.window_handles[0])
        except Exception:
            pass
        random_sleep(1, 2)


def wait_for_download(timeout=30):
    """等待下载完成"""
    end_time = time.time() + timeout
    initial_files = set(os.listdir(DOWNLOAD_DIR)) if os.path.exists(DOWNLOAD_DIR) else set()

    while time.time() < end_time:
        if os.path.exists(DOWNLOAD_DIR):
            current_files = set(os.listdir(DOWNLOAD_DIR))
            downloading = any(f.endswith(('.crdownload', '.tmp', '.partial')) for f in current_files)
            new_files = current_files - initial_files
            if new_files and not downloading:
                for f in new_files:
                    if not f.endswith(('.crdownload', '.tmp', '.partial')):
                        print(f"  [+] 完成: {f}")
                return True
        time.sleep(1)
    print("  [!] 等待超时")
    return False


def main():
    print("=" * 55)
    print(f"  知网学位论文下载 | 关键词: {KEYWORD}")
    print(f"  保存位置: {DOWNLOAD_DIR}")
    print("=" * 55)

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    # 1. 启动Edge
    print("\n[1/4] 启动Edge...")
    start_edge_debug_mode()

    # 2. 连接
    print("\n[2/4] 连接浏览器...")
    driver = connect_to_edge()
    driver.implicitly_wait(10)

    # 3. 搜索学位论文
    print("\n[3/4] 搜索学位论文...")
    search_thesis(driver, KEYWORD)

    # 4. 获取并下载
    print("\n[4/4] 获取文章列表...")
    articles = get_article_links(driver, count=3)

    if not articles:
        print("[!] 未找到文章！请检查浏览器")
        sys.exit(1)

    print(f"\n开始下载 {len(articles)} 篇论文...")
    for i, article in enumerate(articles, 1):
        download_pdf(driver, article, i)
        if i < len(articles):
            wait_sec = random.uniform(6, 12)
            print(f"\n  等待 {wait_sec:.0f}s...")
            time.sleep(wait_sec)

    # 结果
    print(f"\n{'='*55}")
    print(f"完成! 文件在: {DOWNLOAD_DIR}")
    if os.path.exists(DOWNLOAD_DIR):
        files = [f for f in os.listdir(DOWNLOAD_DIR) if not f.endswith(('.crdownload', '.tmp', '.partial'))]
        if files:
            for f in files:
                size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                print(f"  - {f} ({size:.0f}KB)")
    print("=" * 55)


if __name__ == "__main__":
    main()
