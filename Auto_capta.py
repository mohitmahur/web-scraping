import os
import time
import requests
import pandas as pd
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urljoin

# OCR
import cv2
import pytesseract
from PIL import Image
import base64


pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

BASE_URL = "https://hcraj.nic.in/cishcraj-jdp/JudgementFilters/"
DOWNLOAD_DIR = "downloads"
PDF_DIR = os.path.join(DOWNLOAD_DIR, "pdfs")
CSV_FILE = os.path.join(DOWNLOAD_DIR, "judgments.csv")

os.makedirs(PDF_DIR, exist_ok=True)

to_date = datetime.today()
from_date = to_date - timedelta(days=10)
FROM_DATE = from_date.strftime("%d/%m/%Y")
TO_DATE = to_date.strftime("%d/%m/%Y")

print(f"Searching judgments from {FROM_DATE} to {TO_DATE}")

if os.path.exists(CSV_FILE):
    existing_df = pd.read_csv(CSV_FILE)
else:
    existing_df = pd.DataFrame()

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--log-level=3")
options.add_experimental_option("excludeSwitches", ["enable-logging"])
driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()), options=options
)
driver.get(BASE_URL)

try:

    driver.find_element(By.ID, "partyFromDate").clear()
    driver.find_element(By.ID, "partyFromDate").send_keys(FROM_DATE)

    driver.find_element(By.ID, "partyToDate").clear()
    driver.find_element(By.ID, "partyToDate").send_keys(TO_DATE)

    driver.find_element(By.ID, "rpjudgeY").click()

    captcha_elem = driver.find_element(By.ID, "captcha")
    captcha_src = captcha_elem.get_attribute("src")

    captcha_path = os.path.join(DOWNLOAD_DIR, "captcha.png")

    if captcha_src.startswith("data:image"):
        captcha_data = captcha_src.split(",")[1]
        with open(captcha_path, "wb") as f:
            f.write(base64.b64decode(captcha_data))
    else:

        captcha_elem.screenshot(captcha_path)

    img = cv2.imread(captcha_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    processed_path = os.path.join(DOWNLOAD_DIR, "captcha_processed.png")
    cv2.imwrite(processed_path, gray)

    captcha_text = pytesseract.image_to_string(
        Image.open(processed_path), config="--psm 6"
    )
    captcha_text = "".join(filter(str.isalnum, captcha_text))  # clean text
    print("Predicted captcha:", captcha_text)

    driver.find_element(By.ID, "txtCaptcha").clear()
    driver.find_element(By.ID, "txtCaptcha").send_keys(captcha_text)

    driver.find_element(By.ID, "btnSubmit").click()

    results_table = WebDriverWait(driver, 60).until(
        EC.presence_of_element_located((By.XPATH, "//table"))
    )
    print(" Results table found.")

    cookies = {c["name"]: c["value"] for c in driver.get_cookies()}

    rows = results_table.find_elements(By.TAG_NAME, "tr")
    new_data = []
    for row in rows[1:]:
        cols = [col.text.strip() for col in row.find_elements(By.TAG_NAME, "td")]
        link_elem = row.find_elements(By.TAG_NAME, "a")
        pdf_link = link_elem[0].get_attribute("href") if link_elem else ""

        pdf_name = ""
        if pdf_link:
            pdf_link = urljoin(BASE_URL, pdf_link)
            pdf_name = pdf_link.split("/")[-1]
            pdf_path = os.path.join(PDF_DIR, pdf_name)

            if not os.path.exists(pdf_path):
                try:
                    r = requests.get(pdf_link, cookies=cookies, timeout=30)
                    if r.status_code == 200 and r.headers.get(
                        "content-type", ""
                    ).lower().startswith("application/pdf"):
                        with open(pdf_path, "wb") as f:
                            f.write(r.content)
                        print(f"Downloaded {pdf_name}")
                    else:
                        print(f"Failed to download {pdf_link} (status {r.status_code})")
                except Exception as e:
                    print(f"Error downloading {pdf_link}: {e}")

        cols.append(pdf_link)
        cols.append(pdf_name)
        new_data.append(cols)

    df_new = pd.DataFrame(new_data)

    if not existing_df.empty:
        combined_df = pd.concat([existing_df, df_new], ignore_index=True)
        combined_df.drop_duplicates(inplace=True)
    else:
        combined_df = df_new

    combined_df.to_csv(CSV_FILE, index=False, encoding="utf-8-sig")
    print(f"Saved {len(combined_df)} total judgments to {CSV_FILE}")

except Exception as e:
    print(f"Error: {e}")
    driver.save_screenshot(os.path.join(DOWNLOAD_DIR, "error.png"))

finally:
    driver.quit()
