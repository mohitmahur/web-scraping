from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))
driver.get("https://hcraj.nic.in/cishcraj-jdp/JudgementFilters/")

inputs = driver.find_elements(By.TAG_NAME, "input")
print("Found", len(inputs), "input fields")
for i, inp in enumerate(inputs, 1):
    print(i, inp.get_attribute("outerHTML"))

driver.quit()
