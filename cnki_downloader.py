# -*- coding: utf-8 -*-
"""
知网(CNKI)文献PDF下载脚本
功能：连接已登录的Edge浏览器，搜索关键词并下载前三篇文章的PDF
使用前提：Edge浏览器已登录知网账号

使用步骤：
1. 关闭所有Edge浏览器窗口
2. 运行本脚本（会自动以调试模式启动Edge）
3. 在弹出的浏览器中确认已登录知网
4. 输入搜索关键词，等待自动下载

依赖安装：
    pip install selenium
"""

import os
import sys
import time
import random
import subprocess
import urllib.parse
from pathlib import Path

try:
    from selenium import webdriver
    from selenium.webdriver.edge.options import Options as EdgeOptions
    from selenium.webdriver.edge.service import Service as EdgeService
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.common.exceptions import (
        TimeoutException, NoSuchElementException,
        ElementClickInterceptedException, StaleElementReferenceException
    )
except ImportError:
    print("请先安装selenium: pip install selenium")
    sys.exit(1)


# ============ 配置区域 ============
DESKTOP_PATH = os.path.join(os.path.expanduser("~"), "Desktop")
DOWNLOAD_DIR = os.path.join(DESKTOP_PATH, "知网下载")
DEBUG_PORT = 9222
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
EDGE_PATH_ALT = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
# ============ 配置结束 ============


def get_edge_path():
    """获取Edge浏览器路径"""
    if os.path.exists(EDGE_PATH):
        return EDGE_PATH
    elif os.path.exists(EDGE_PATH_ALT):
        return EDGE_PATH_ALT
    else:
        print("[!] 未找到Edge浏览器，请修改脚本中的EDGE_PATH变量")
        sys.exit(1)


def random_sleep(min_sec=1.0, max_sec=3.0):
    """随机等待，模拟人类操作节奏"""
    time.sleep(random.uniform(min_sec, max_sec))


def human_like_scroll(driver):
    """模拟人类滚动页面"""
    scroll_amount = random.randint(200, 500)
    driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
    random_sleep(0.5, 1.5)


def move_mouse_randomly(driver):
    """模拟鼠标随机移动"""
    try:
        action = ActionChains(driver)
        body = driver.find_element(By.TAG_NAME, "body")
        action.move_to_element_with_offset(
            body, random.randint(100, 800), random.randint(100, 500)
        ).perform()
    except Exception:
        pass


def start_edge_debug_mode():
    """以调试模式启动Edge浏览器（保留用户数据/登录状态）"""
    edge_path = get_edge_path()
    user_data_dir = os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data"
    )

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print(f"[*] 正在以调试模式启动Edge浏览器 (端口: {DEBUG_PORT})...")
    print(f"[*] 下载目录: {DOWNLOAD_DIR}")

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
        print("[*] Edge浏览器已启动，等待初始化...")
        time.sleep(4)
    except Exception as e:
        print(f"[!] 启动Edge失败: {e}")
        print("[!] 请手动关闭所有Edge窗口后重试")
        sys.exit(1)


def connect_to_edge():
    """通过debugger_address连接到已启动的Edge浏览器"""
    options = EdgeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"

    # 反自动化检测
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    try:
        driver = webdriver.Edge(options=options)

        # 注入反检测脚本
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.navigator.chrome = {runtime: {}, loadTimes: function(){}, csi: function(){}};
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['zh-CN', 'zh', 'en-US', 'en']
                });
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (parameters) => (
                    parameters.name === 'notifications' ?
                    Promise.resolve({state: Notification.permission}) :
                    originalQuery(parameters)
                );
            """
        })

        # 设置下载行为 - 直接下载到指定目录
        driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": DOWNLOAD_DIR
        })

        print("[+] 成功连接到Edge浏览器")
        return driver
    except Exception as e:
        print(f"[!] 连接Edge失败: {e}")
        print("[!] 请确保：")
        print("    1. 已关闭所有Edge窗口后重新运行脚本")
        print("    2. 端口9222未被其他程序占用")
        sys.exit(1)


def select_thesis_category(driver):
    """在搜索结果页切换到学位论文分类"""
    print("[*] 正在切换到学位论文分类...")

    # 尝试多种方式点击"学位论文"分类标签
    thesis_selectors = [
        # 知网搜索结果页左侧或顶部的文献分类
        "//a[contains(text(),'学位论文')]",
        "//li[contains(text(),'学位论文')]",
        "//a[contains(text(),'硕士')]",
        "//a[contains(text(),'博士')]",
        "//span[contains(text(),'学位论文')]/parent::a",
        "//div[@class='sort-list']//a[contains(text(),'学位论文')]",
        "//ul[@class='doctype-menus']//a[contains(text(),'学位论文')]",
        "//div[contains(@class,'filter')]//a[contains(text(),'学位论文')]",
        "//div[contains(@class,'type')]//a[contains(text(),'学位论文')]",
    ]

    for xpath in thesis_selectors:
        try:
            btn = driver.find_element(By.XPATH, xpath)
            if btn and btn.is_displayed():
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});",
                    btn
                )
                random_sleep(0.5, 1)
                try:
                    btn.click()
                except ElementClickInterceptedException:
                    driver.execute_script("arguments[0].click();", btn)
                print("[+] 已切换到学位论文分类")
                random_sleep(3, 5)
                return True
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    # 备用：尝试CSS选择器
    css_selectors = [
        "a[data-val='CDMD']",  # CDMD是知网学位论文的数据库代码
        "a[data-value='CDMD']",
        ".doctype-menus a[href*='CDMD']",
        "li[data-id='CDMD'] a",
        ".sort-list a[href*='CDMD']",
    ]

    for selector in css_selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, selector)
            if btn and btn.is_displayed():
                driver.execute_script("arguments[0].click();", btn)
                print("[+] 已切换到学位论文分类 (CSS)")
                random_sleep(3, 5)
                return True
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    print("[!] 未能自动切换到学位论文分类")
    return False


def search_cnki(driver, keyword, search_type="thesis"):
    """在知网搜索关键词
    search_type: 'thesis' 搜索学位论文, 'journal' 搜索期刊
    """
    print(f"[*] 正在搜索关键词: {keyword}")
    if search_type == "thesis":
        print("[*] 搜索类型: 学位论文（硕博论文）")

    # 方案1: 直接通过学位论文数据库URL搜索（最可靠）
    if search_type == "thesis":
        encoded_kw = urllib.parse.quote(keyword)
        # CDMD = 中国优秀硕士/博士学位论文全文数据库
        thesis_url = (
            f"https://kns.cnki.net/kns8s/search"
            f"?classid=YSTT4HG0&kw={encoded_kw}"
            f"&korder=SU&scope=CDMD"
        )
        print(f"[*] 直接访问学位论文数据库搜索...")
        driver.get(thesis_url)
        random_sleep(4, 6)

        # 检查是否成功加载结果
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR,
                     "table.result-table-list, .result-table-list, #gridTable")
                )
            )
            print("[+] 学位论文搜索结果已加载")
            return
        except TimeoutException:
            print("[!] 直接URL方式未成功，尝试首页搜索...")

    # 方案2: 从首页搜索再筛选
    driver.get("https://www.cnki.net/")
    random_sleep(3, 5)
    move_mouse_randomly(driver)

    try:
        # 尝试在首页先选择"学位论文"数据库
        if search_type == "thesis":
            try:
                # 知网首页有数据库选择下拉框
                db_selectors = [
                    "//a[contains(text(),'学位论文')]",
                    "//li[@data-val='CDMD']",
                    "//option[contains(text(),'学位论文')]",
                    ".sort-default a[data-val='CDMD']",
                ]
                for sel in db_selectors:
                    try:
                        if sel.startswith("//"):
                            el = driver.find_element(By.XPATH, sel)
                        else:
                            el = driver.find_element(By.CSS_SELECTOR, sel)
                        if el and el.is_displayed():
                            el.click()
                            random_sleep(1, 2)
                            print("[+] 已在首页选择学位论文数据库")
                            break
                    except (NoSuchElementException, StaleElementReferenceException):
                        continue
            except Exception:
                pass

        # 等待搜索框出现
        search_input = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "txt_SearchText"))
        )

        # 模拟点击搜索框
        search_input.click()
        random_sleep(0.5, 1.0)

        # 清空输入框
        search_input.clear()
        random_sleep(0.3, 0.6)

        # 逐字符输入（模拟真人打字）
        for char in keyword:
            search_input.send_keys(char)
            time.sleep(random.uniform(0.08, 0.25))

        random_sleep(1.5, 2.5)
        move_mouse_randomly(driver)

        # 点击搜索按钮
        search_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, "input.search-btn, .search-btn, button.search-btn")
            )
        )
        search_btn.click()
        print("[+] 搜索请求已发送")
        random_sleep(4, 6)

    except TimeoutException:
        print("[!] 首页搜索框加载超时，使用URL直接搜索...")
        encoded_kw = urllib.parse.quote(keyword)
        url = (
            f"https://kns.cnki.net/kns8s/search"
            f"?classid=YSTT4HG0&kw={encoded_kw}&korder=SU"
        )
        driver.get(url)
        random_sleep(4, 6)

    # 等待搜索结果
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR,
                 "table.result-table-list, .result-table-list, #gridTable")
            )
        )
        print("[+] 搜索结果已加载")
    except TimeoutException:
        print("[!] 搜索结果加载较慢，继续尝试...")
        random_sleep(3, 5)

    # 如果是论文搜索，尝试在结果页筛选学位论文
    if search_type == "thesis":
        select_thesis_category(driver)


def get_article_links(driver, count=3):
    """获取前N篇文章的链接信息"""
    articles = []
    random_sleep(2, 3)

    # 多种选择器尝试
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
        # XPath备用
        links = driver.find_elements(
            By.XPATH, "//td[contains(@class,'name')]/a"
        )

    for i, link in enumerate(links[:count]):
        try:
            title = link.text.strip()
            href = link.get_attribute("href")
            if title and href:
                articles.append({"title": title, "url": href})
                print(f"  [{i+1}] {title}")
        except StaleElementReferenceException:
            continue

    if not articles:
        print("[!] 未能获取文章列表，可能页面结构有变化")
        print("[!] 请检查浏览器中是否正常显示搜索结果")

    return articles


def download_pdf_from_detail(driver, article_info, index):
    """进入文章详情页并下载PDF"""
    title = article_info["title"]
    url = article_info["url"]

    print(f"\n{'─'*50}")
    print(f"[*] 第{index}篇: {title[:50]}...")

    # 在新标签页打开
    original_window = driver.current_window_handle
    driver.execute_script("window.open('');")
    random_sleep(1, 2)

    new_window = [w for w in driver.window_handles if w != original_window][-1]
    driver.switch_to.window(new_window)

    try:
        driver.get(url)
        random_sleep(3, 6)

        # 模拟人类浏览
        move_mouse_randomly(driver)
        human_like_scroll(driver)
        random_sleep(1, 2)

        pdf_downloaded = False

        # ===== 方法1: CSS选择器查找PDF按钮 =====
        pdf_selectors = [
            "a#pdfDown",
            "a.btn-dlpdf",
            "li.btn-dlpdf a",
            "a[id*='pdfDown']",
            "#btn-pdf",
            "a.pdf-download",
            ".btn-tool a[href*='PDF']",
            ".btn-tool a[href*='pdf']",
            "a[data-type='pdf']",
        ]

        for selector in pdf_selectors:
            try:
                pdf_btn = driver.find_element(By.CSS_SELECTOR, selector)
                if pdf_btn and pdf_btn.is_displayed():
                    driver.execute_script(
                        "arguments[0].scrollIntoView("
                        "{behavior:'smooth',block:'center'});",
                        pdf_btn
                    )
                    random_sleep(1, 2)
                    move_mouse_randomly(driver)
                    random_sleep(0.5, 1)

                    try:
                        pdf_btn.click()
                    except ElementClickInterceptedException:
                        driver.execute_script("arguments[0].click();", pdf_btn)

                    pdf_downloaded = True
                    print(f"  [+] PDF下载已触发")
                    random_sleep(3, 5)
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        # ===== 方法2: XPath查找 =====
        if not pdf_downloaded:
            pdf_xpaths = [
                "//a[contains(text(),'PDF')]",
                "//a[contains(text(),'pdf')]",
                "//a[contains(@id,'pdf') or contains(@id,'PDF')]",
                "//span[contains(text(),'PDF')]/parent::a",
                "//a[contains(@class,'pdf')]",
                "//a[contains(@href,'pdf') or contains(@href,'PDF')]",
            ]

            for xpath in pdf_xpaths:
                try:
                    pdf_btn = driver.find_element(By.XPATH, xpath)
                    if pdf_btn and pdf_btn.is_displayed():
                        driver.execute_script(
                            "arguments[0].scrollIntoView("
                            "{behavior:'smooth',block:'center'});",
                            pdf_btn
                        )
                        random_sleep(1, 2)
                        try:
                            pdf_btn.click()
                        except ElementClickInterceptedException:
                            driver.execute_script(
                                "arguments[0].click();", pdf_btn
                            )
                        pdf_downloaded = True
                        print(f"  [+] PDF下载已触发 (XPath)")
                        random_sleep(3, 5)
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        # ===== 方法3: 处理PDF预览新窗口 =====
        if pdf_downloaded:
            random_sleep(2, 3)
            all_windows = driver.window_handles
            if len(all_windows) > 2:
                pdf_window = all_windows[-1]
                driver.switch_to.window(pdf_window)
                random_sleep(2, 3)

                # 在PDF预览页查找下载按钮
                try:
                    dl_btn = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable(
                            (By.CSS_SELECTOR,
                             "a#savepdf, a.savepdf, #pdfDown, a[id*='save']")
                        )
                    )
                    dl_btn.click()
                    print(f"  [+] 从PDF预览页触发下载")
                    random_sleep(3, 5)
                except TimeoutException:
                    # 可能已经直接下载了
                    pass

                driver.close()
                driver.switch_to.window(new_window)

        # ===== 方法4: 尝试CAJ格式 =====
        if not pdf_downloaded:
            print(f"  [!] 未找到PDF按钮，尝试CAJ格式...")
            caj_selectors = [
                "a#cajDown",
                "a.btn-dlcaj",
                "li.btn-dlcaj a",
                "a[href*='caj']",
                "a[href*='CAJ']",
            ]
            for selector in caj_selectors:
                try:
                    caj_btn = driver.find_element(By.CSS_SELECTOR, selector)
                    if caj_btn and caj_btn.is_displayed():
                        driver.execute_script(
                            "arguments[0].scrollIntoView("
                            "{behavior:'smooth',block:'center'});",
                            caj_btn
                        )
                        random_sleep(1, 2)
                        try:
                            caj_btn.click()
                        except ElementClickInterceptedException:
                            driver.execute_script(
                                "arguments[0].click();", caj_btn
                            )
                        print(f"  [!] 该文章仅提供CAJ格式，已触发下载")
                        pdf_downloaded = True
                        random_sleep(3, 5)
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        if not pdf_downloaded:
            print(f"  [✗] 未能下载（可能需要额外权限或不提供下载）")
        else:
            wait_for_download(DOWNLOAD_DIR, timeout=30)

    except Exception as e:
        print(f"  [!] 处理出错: {e}")

    finally:
        # 关闭详情页标签，回到搜索结果
        random_sleep(1, 2)
        try:
            driver.close()
        except Exception:
            pass
        driver.switch_to.window(original_window)
        random_sleep(1, 2)


def wait_for_download(download_dir, timeout=30):
    """等待文件下载完成"""
    end_time = time.time() + timeout
    initial_files = (
        set(os.listdir(download_dir)) if os.path.exists(download_dir) else set()
    )

    while time.time() < end_time:
        if os.path.exists(download_dir):
            current_files = set(os.listdir(download_dir))
            downloading = any(
                f.endswith(('.crdownload', '.tmp', '.partial'))
                for f in current_files
            )
            new_files = current_files - initial_files
            if new_files and not downloading:
                for f in new_files:
                    if not f.endswith(('.crdownload', '.tmp', '.partial')):
                        print(f"  [+] 下载完成: {f}")
                return True
        time.sleep(1)

    print("  [!] 下载等待超时（文件可能仍在下载中）")
    return False


def main():
    """主函数"""
    print("=" * 60)
    print("         知网(CNKI) 文献PDF自动下载工具")
    print("=" * 60)
    print()
    print("注意事项：")
    print("  1. 运行前请关闭所有Edge浏览器窗口")
    print("  2. 脚本会以调试模式重新启动Edge（保留登录状态）")
    print("  3. 请确保知网账号已登录且有下载权限")
    print(f"  4. 文件将保存到: {DOWNLOAD_DIR}")
    print()

    # 获取搜索关键词（可通过命令行参数传入）
    if len(sys.argv) > 1:
        keyword = " ".join(sys.argv[1:])
    else:
        keyword = input("请输入搜索关键词: ").strip()
    if not keyword:
        print("[!] 关键词不能为空")
        sys.exit(1)

    # 创建下载目录
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    # 步骤1: 启动Edge
    print(f"\n{'='*60}")
    print("[步骤1] 启动Edge浏览器（调试模式）")
    print(f"{'='*60}")
    print("\n请确保已关闭所有Edge浏览器窗口！")
    input("按回车键继续...")

    start_edge_debug_mode()

    # 步骤2: 连接浏览器
    print(f"\n{'='*60}")
    print("[步骤2] 连接到Edge浏览器")
    print(f"{'='*60}")

    driver = connect_to_edge()
    driver.implicitly_wait(10)

    # 步骤3: 确认登录
    print(f"\n{'='*60}")
    print("[步骤3] 确认知网登录状态")
    print(f"{'='*60}")
    print("\n请在浏览器中确认已登录知网（如未登录请先手动登录）")
    input("确认已登录后按回车键继续...")

    # 步骤4: 搜索
    print(f"\n{'='*60}")
    print(f"[步骤4] 搜索: {keyword}")
    print(f"{'='*60}")

    search_cnki(driver, keyword, search_type="thesis")

    # 步骤5: 获取文章
    print(f"\n{'='*60}")
    print("[步骤5] 获取前3篇文章")
    print(f"{'='*60}")

    articles = get_article_links(driver, count=3)

    if not articles:
        print("\n[!] 未找到文章，程序退出")
        print("[!] 请检查浏览器中搜索结果是否正常显示")
        input("按回车键退出...")
        sys.exit(1)

    print(f"\n[+] 共找到 {len(articles)} 篇文章待下载")

    # 步骤6: 下载
    print(f"\n{'='*60}")
    print("[步骤6] 开始下载PDF")
    print(f"{'='*60}")

    for i, article in enumerate(articles, 1):
        download_pdf_from_detail(driver, article, i)
        # 文章间随机等待（反爬）
        if i < len(articles):
            wait_sec = random.uniform(5, 12)
            print(f"\n[*] 反爬等待 {wait_sec:.1f} 秒...")
            time.sleep(wait_sec)

    # 完成
    print(f"\n{'='*60}")
    print("下载任务完成！")
    print(f"{'='*60}")
    print(f"\n文件保存位置: {DOWNLOAD_DIR}")

    # 列出已下载文件
    if os.path.exists(DOWNLOAD_DIR):
        files = [
            f for f in os.listdir(DOWNLOAD_DIR)
            if not f.endswith(('.crdownload', '.tmp', '.partial'))
        ]
        if files:
            print(f"\n已下载 {len(files)} 个文件:")
            for f in files:
                fpath = os.path.join(DOWNLOAD_DIR, f)
                size_kb = os.path.getsize(fpath) / 1024
                print(f"  - {f} ({size_kb:.1f} KB)")
        else:
            print("\n[!] 下载目录为空，下载可能未成功")
            print("    可能原因: 账号无下载权限 / 文章不提供PDF / 反爬拦截")

    input("\n按回车键退出...")


if __name__ == "__main__":
    main()
