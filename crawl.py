import os
import time

import pyperclip
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver

from logger import logger


def clean_text(text: str) -> str:
    """
    본문에서 불필요한 템플릿 문구들을 제거합니다.
    """
    patterns_to_remove = [
        "} SE-TEXT",
        "\n\n",
        "SE-TEXT {",
        "SE_DOC_HEADER_START",
        "@CONTENTS_HEADER",
        "SE_DOC_HEADER_END",
        "모든 파견 교환학생은 의무적으로 귀국보고서를 제출하여야 하며 미제출시 학점인정처리가 되지 않습니다. 귀국보고서는 교환학생 지망생들의 중요한 참고자료로 쓰이므로 1학기 혹은 1년간의 긴 파견 생활을 차분히 되돌아보며 최대한 상세하게 작성하여 주시기 바랍니다.",
        "오픈된 공간인 교환학생 카페 각 언어권 폴더에 작성해야 하기 때문에 '개인 인적사항과 얼굴 사진 등의 개인정보를 최대한 배제하여 작성해주시기 바랍니다. 귀국보고서 상의 모든 정보는 '정보 공개에 동의하는 것'으로 간주합니다.",
        "아래의 항목들을 참고하여 본인의 교환학생 파견생활에 대하여 자유롭게 기술하여 주세요. 참고할 만한 사진을 함께 업로드 해주시면 감사하겠습니다.",
        "모든 파견 교환학생은 의무적으로 귀국보고서를 제출해야 하며, 미제출 시 학점인정이 처리되지 않습니다.",
        "귀국보고서는 교환학생을 지원하는 학생들의 중요한 참고자료로 사용됩니다. 한 학기 혹은 1년 간의 파견생활을 되돌아보며 상세히 작성하여 주시기 바랍니다. ",
        "불특정 다수에게 공개되는 글이므로 인적사항 및 사진 등 개인을 특정할 수 있는 정보를 최대한 배제하고 작성해주시기 바랍니다. 카페에 본인의 글이 게시된 시점부터 귀국보고서에 기재한 모든 내용에 대하여 '정보 공개에 동의하는 것'으로 간주합니다. ",
        "아래의 항목들을 참고하되 자유롭게 작성해주세요. 양식에 제한은 없으나 가급적 별도 첨부파일(PDF, Word 등)보다 게시글 본문에 작성해주시기 바라며, 참고할 만한 사진을 함께 업로드해주셔도 됩니다. ",
    ]

    for pattern in patterns_to_remove:
        text = text.replace(pattern, "")

    return text


def get_file_extension(content_disposition: str) -> str:
    """
    Content-Disposition 헤더에서 파일 확장자를 추출합니다.
    """
    if content_disposition:
        return content_disposition.split(".")[-1]
    return ""


def setup_webdriver() -> WebDriver:
    """
    WebDriver를 설정합니다.
    macOS가 아닌 경우 Chrome이나 Firefox 등 다른 WebDriver로 변경이 필요합니다.
    """
    driver = webdriver.Safari()
    driver.set_window_size(1500, 728)
    return driver


def naver_login(driver: WebDriver, naver_id: str, naver_pw: str) -> None:
    """
    네이버 로그인을 진행합니다. pyperclip을 이용해 복사·붙여넣기로 우회합니다.
    """
    driver.get("https://nid.naver.com/nidlogin.login")

    # 아이디 입력
    id_input = driver.find_element(By.XPATH, '//*[@id="id"]')
    id_input.click()
    pyperclip.copy(naver_id)
    ActionChains(driver).key_down(Keys.COMMAND).send_keys("v").key_up(
        Keys.COMMAND
    ).perform()
    time.sleep(3)

    # 비밀번호 입력
    pw_input = driver.find_element(By.XPATH, '//*[@id="pw"]')
    pw_input.click()
    pyperclip.copy(naver_pw)
    ActionChains(driver).key_down(Keys.COMMAND).send_keys("v").key_up(
        Keys.COMMAND
    ).perform()
    time.sleep(3)

    # 로그인 버튼 클릭
    driver.find_element(By.XPATH, '//*[@id="log.login"]').click()
    time.sleep(5)


def save_text_article(driver: WebDriver, article_id: str) -> None:
    """
    본문을 파싱하여 텍스트 파일로 저장합니다. (형식: data/{게시글ID}.txt)
    """
    title_el = driver.find_element(
        By.XPATH, '//*[@id="app"]/div/div/div[2]/div[1]/div[1]/div/div/h3'
    )
    body_el = driver.find_element(
        By.XPATH, '//*[@id="app"]/div/div/div[2]/div[2]/div[1]/div/div[2]/div[1]'
    )

    html = body_el.get_attribute("outerHTML")
    soup = BeautifulSoup(html, "html.parser")
    texts = soup.find_all(string=True)
    plain = "\n".join(t.strip() for t in texts if t.strip())
    cleaned = clean_text(plain)

    os.makedirs("data", exist_ok=True)
    path = os.path.join("data", f"{article_id}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(title_el.text + "\n\n")
        f.write(cleaned)

    logger.info(f"Saved text article: {article_id}")


def save_attachment(driver: WebDriver, article_id: str) -> None:
    """
    첨부파일을 다운로드하여 저장합니다. (형식: data/{게시글ID}__{제목}.{ext})
    """
    title_el = driver.find_element(
        By.XPATH, '//*[@id="app"]/div/div/div[2]/div[1]/div[1]/div/div/h3'
    )
    attach_list = driver.find_element(
        By.XPATH, '//*[@id="app"]/div/div/div[2]/div[2]/div[1]'
    )

    if attach_list.get_attribute("class") == "AttachFileList":
        file_link_el = driver.find_element(
            By.XPATH,
            '//*[@id="app"]/div/div/div[2]/div[2]/div[1]/div[1]/div/ul/li/div[2]/a[1]',
        )
        download_url = file_link_el.get_attribute("href")
        res = requests.get(download_url)
        if res.status_code == 200:
            ext = get_file_extension(res.headers.get("Content-Disposition", ""))
            os.makedirs("data", exist_ok=True)
            filename = f"{article_id}__{title_el.text}.{ext}"
            path = os.path.join("data", filename)
            with open(path, "wb") as f:
                f.write(res.content)
            logger.info(f"Saved attachment file: {article_id}")


def save_article(driver: WebDriver, article_list: list[str]) -> None:
    """
    article_list의 각 ID에 대해 텍스트 또는 첨부파일을 data 폴더에 저장합니다.
    """
    for aid in article_list:
        try:
            logger.info(f"Processing article: {aid}")
            driver.get(f"https://cafe.naver.com/dankookexchange/{aid}")
            time.sleep(2)
            driver.switch_to.frame("cafe_main")

            try:
                save_text_article(driver, aid)
            except NoSuchElementException:
                save_attachment(driver, aid)
        except Exception as e:
            logger.error(f"Failed to save article {aid}: {e}")
            continue


def main() -> None:
    # 1. 환경변수 로드
    load_dotenv()
    naver_id = os.getenv("NAVER_ID")
    naver_pw = os.getenv("NAVER_PW")
    if not naver_id or not naver_pw:
        logger.warning(
            "환경 변수 NAVER_ID 또는 NAVER_PW가 설정되지 않았습니다.\n크롤링이 중단될 수 있습니다."
        )

    # 2. 저장할 게시글 ID 리스트 (추가 필요)
    article_list: list[str] = []

    # 3. WebDriver 설정 및 크롤링
    driver = setup_webdriver()
    try:
        naver_login(driver, naver_id, naver_pw)
        save_article(driver, article_list)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
