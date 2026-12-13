"""Real Chromium smoke tests, screenshots and responsive layout checks."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'_verification'
OUT.mkdir(exist_ok=True)
BASE=os.environ.get('TRAVEL_TEST_URL','http://127.0.0.1:8765')


def run():
    errors=[];checks=[]
    with sync_playwright() as p:
        chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
        browser=p.chromium.launch(executable_path=str(chrome) if chrome.exists() else None,headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(BASE);page.locator('#auth-submit').wait_for();page.add_style_tag(content='#toast {display:none !important}')
        page.screenshot(path=str(OUT/'01_login.png'),full_page=True)
        page.locator('#auth-submit').click();page.locator('.dest-card').first.wait_for()
        assert page.locator('.dest-card').count()==10;checks.append('登录与Top-10推荐')
        page.screenshot(path=str(OUT/'02_discover.png'),full_page=False)
        page.locator('#dest-q').fill('北京');page.locator('#dest-search button').click()
        page.wait_for_function("document.querySelector('#dest-count').textContent.includes('11 处')")
        assert page.locator('.dest-card h3').all_text_contents() and all('北京' in t for t in page.locator('.dest-card h3').all_text_contents())
        checks.append('索引关键词查询')
        page.locator('[data-go]').first.click();page.locator('#plan').wait_for();page.locator('#plan').click()
        page.locator('#route-result strong').first.wait_for()
        assert page.locator('#map-svg line[marker-end="url(#route-arrow)"]').count()>0
        checks.append('单点最短路线与地图绘制')
        page.screenshot(path=str(OUT/'03_map.png'),full_page=True)
        page.locator('#targets input[value="1"]').check();page.locator('#targets input[value="2"]').check();page.locator('#strategy').select_option('time');page.locator('#mode').select_option('mixed');page.locator('#plan').click()
        page.wait_for_function("document.querySelector('#route-result').textContent.includes('Held')")
        checks.append('多点混合交通闭环精确路线')
        page.locator('[data-tab="near"]').click();page.locator('#radius').fill('2000');page.locator('#near-category').select_option('卫生间');page.locator('#find-near').click();page.locator('.near-item').first.wait_for();assert page.locator('.near-item').count()==5
        checks.append('道路距离周边设施检索')
        page.locator('nav [data-page="diaries"]').click();page.locator('.diary-card').first.wait_for();page.screenshot(path=str(OUT/'04_diaries.png'),full_page=True)
        page.locator('#new-diary').click();page.locator('#edit-title').fill('浏览器自动验收游记');page.locator('#edit-content').fill('自动验收独特关键词：晨光与湖畔。\n地图规划顺利，咖啡很好喝。');page.locator('#edit-upload').set_input_files([str(ROOT/'source_code/tests/fixtures/photo.jpg'),str(ROOT/'source_code/tests/fixtures/video.mp4')]);page.wait_for_function("document.querySelectorAll('#edit-media .media-wrap').length===2 && !document.querySelector('#save-diary').disabled");page.locator('#save-diary').click();page.wait_for_function("!document.querySelector('#modal').open")
        page.locator('#diary-title').fill('浏览器自动验收游记');page.locator('#diary-search button').click();page.wait_for_function("document.querySelectorAll('.diary-card').length===1")
        page.locator('.diary-card').click();page.locator('#rate-diary').wait_for();assert page.locator('#modal .media-grid img').count()==1;assert page.locator('#modal .media-grid video').count()==1;page.wait_for_function("document.querySelector('#modal video').readyState>=1");assert '晨光与湖畔' in page.locator('.diary-content').inner_text();page.screenshot(path=str(OUT/'05_diary_detail.png'),full_page=True)
        page.locator('#rate-score').select_option('4');page.locator('#rate-diary').click();page.wait_for_function("!document.querySelector('#modal').open");page.locator('.diary-card').click();page.locator('#delete-diary').click();page.locator('#confirm-delete').click();page.wait_for_function("!document.querySelector('#modal').open")
        checks.append('日记新增、照片视频上传、视频元数据加载、精确检索、浏览、评分、删除')
        page.locator('nav [data-page="lab"]').click();page.locator('#anim-text').fill('沿着校园道路漫步，记录清晨的光影。');page.locator('#anim-upload').set_input_files(str(ROOT/'source_code/tests/fixtures/photo.jpg'));page.wait_for_function("document.querySelectorAll('#anim-media img').length===1 && !document.querySelector('#generate-animation').disabled");page.locator('#generate-animation').click();page.locator('#anim-preview img').wait_for(timeout=30000);assert page.locator('#anim-scenes a').get_attribute('download')=='旅行记忆.gif'
        checks.append('离线GIF动画生成与下载入口')
        page.screenshot(path=str(OUT/'06_animation.png'),full_page=True)
        page.locator('nav [data-page="about"]').click();page.locator('.data-table').wait_for();page.screenshot(path=str(OUT/'07_algorithms.png'),full_page=True)
        page.locator('#profile').click();page.locator('#interest-chips button').first.click();page.locator('#save-profile').click();page.wait_for_function("!document.querySelector('#modal').open");checks.append('兴趣配置保存')
        page.set_viewport_size({'width':390,'height':844});page.locator('nav [data-page="discover"]').click();page.locator('.dest-card').first.wait_for();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(OUT/'08_mobile.png'),full_page=True);checks.append('390px移动布局无横向溢出')
        browser.close()
    result={'checks':checks,'page_errors':errors,'passed':not errors}
    (OUT/'e2e_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    assert not errors,errors


if __name__=='__main__':run()
