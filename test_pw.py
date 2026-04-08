from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto('https://t1ump51mul2.feishu.cn/wiki/Q4QDwyTP0iuSyFk0hVfcxzv6neh#mindmap')
    page.wait_for_timeout(3000)
    print('Title:', page.title())
    browser.close()
