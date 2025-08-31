import os
import time
import traceback

from selenium import webdriver
import dotenv
from selenium.common import TimeoutException
from selenium.webdriver import Keys
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from undetected_chromedriver import WebElement
import selenium.webdriver.support.expected_conditions as EC
from bs4 import BeautifulSoup
from ..WebDriver import WebDriver
from ..WebDriver.WebDriver import Configure


def parse_sigaa_portal(html_content):
    """
    Parses the HTML content of the SIGAA student portal to extract academic information.
    """
    soup = BeautifulSoup(html_content, 'html.parser')

    # Student information
    student_info = {
        "name": soup.select_one("#info-usuario .usuario span").get_text(strip=True),
        "registration": soup.find("td", string=lambda t: t and "Matrícula:" in t).find_next_sibling("td").get_text(
            strip=True),
        "course": soup.find("td", string=lambda t: t and "Curso:" in t).find_next_sibling("td").get_text(
            strip=True).replace('\n', '').replace('\t', '').strip(),
        "status": soup.find("td", string=lambda t: t and "Status:" in t).find_next_sibling("td").get_text(strip=True),
        "email": soup.find("td", string=lambda t: t and "E-Mail:" in t).find_next_sibling("td").get_text(strip=True),
        "semester": soup.select_one(".periodo-atual strong").get_text(strip=True),
        "campus": soup.select_one(".unidade").get_text(strip=True).split('(')[0].strip()
    }

    academic_indexes = {}
    indexes_table = soup.find("td", string="Índices Acadêmicos")
    if indexes_table:
        for acronym in indexes_table.find_all_next('acronym', limit=8):  # Limit to avoid going too far
            key = acronym.get_text(strip=True).replace(':', '')
            # The value is in the next sibling TD
            value = acronym.find_parent('td').find_next_sibling('td').get_text(strip=True)
            academic_indexes[key] = value

    course_progress = {}
    progress_header = soup.find('i', string=lambda t: t and 'Integralizações' in t)
    if progress_header:
        # Helper to find and extract progress data
        def get_progress_value(label):
            tag = soup.find('td', string=lambda t: t and label in t)
            return tag.find_next_sibling('td').get_text(strip=True) if tag else None

        course_progress['pending_mandatory_hours'] = get_progress_value('CH. Obrigatória Pendente')
        course_progress['pending_optional_hours'] = get_progress_value('CH. Optativa Pendente')
        course_progress['total_curriculum_hours'] = get_progress_value('CH. Total Currículo')
        course_progress['pending_complementary_hours'] = get_progress_value('CH. Complementar Pendente')

        percentage_tag = soup.find('td', string=lambda t: t and '% Integralizado' in t)
        if percentage_tag:
            course_progress['percentage_completed'] = percentage_tag.get_text(strip=True).split('%')[0].strip()

    # Current Disciplines
    disciplines = []
    disciplines_table = soup.select_one("#turmas-portal > table:not(.subFormulario)")
    if disciplines_table:
        for row in disciplines_table.select("tr"):
            # Skip the header row and semester title rows
            if row.find('th') or 'background' in row.get('style', ''):
                continue

            cols = row.find_all('td')
            if len(cols) >= 3:
                disciplines.append({
                    "name": cols[0].get_text(strip=True),
                    "location": cols[1].get_text(strip=True),
                    "schedule": " ".join(cols[2].get_text(strip=True).split())
                })

    # Upcoming assignments
    assignments = []
    assignments_table = soup.select_one("#avaliacao-portal table")
    if assignments_table:
        for row in assignments_table.select("tbody tr"):
            # Skip semester title rows
            if 'background' in row.get('style', ''):
                continue

            cols = row.find_all('td')
            if len(cols) >= 3:
                # Clean up date and time text
                date_text = " ".join(cols[1].get_text(strip=True).split())

                # Split the description text more robustly
                small_tag = cols[2].find('small')
                if small_tag:
                    course_name = small_tag.contents[0].strip()
                    activity_type = small_tag.find('strong').get_text(strip=True).replace(':', '')
                    description = small_tag.find('a').get_text(strip=True)

                    assignments.append({
                        "date": date_text,
                        "course": course_name,
                        "type": activity_type,
                        "description": description
                    })

    return {
        "student_info": student_info,
        "academic_indexes": academic_indexes,  # Added
        "course_progress": course_progress,  # Added
        "current_disciplines": disciplines,
        "upcoming_assignments": assignments
    }


def _find_element(driver: WebDriver, wait: WebDriverWait, by: By, locator: str, error_message: str) -> WebElement:
    """Encontra um único elemento, garantindo que ele seja clicável."""
    try:
        element = wait.until(EC.visibility_of_element_located((by, locator)))
        driver.execute_script("arguments[0].scrollIntoView(true);", element)
        return element
    except TimeoutException:
        print(error_message)
        raise TimeoutException(error_message)


def _fill_text(driver: WebDriver, wait: WebDriverWait, id_input: str, text_to_send: str,
               element_description: str):
    """ Preenche inputs de seleção com digitação com simulação (pausas)."""
    error_msg = f"[ ERRO ] O input de select '{element_description}' não foi encontrado ou não carregou."
    element = _find_element(driver, wait, By.NAME, id_input, error_msg)
    element.click()
    element.send_keys(text_to_send)


def _submit(driver: WebDriver, wait: WebDriverWait, value_input, element_description: str):
    """ Preenche inputs de seleção com digitação com simulação (pausas)."""
    error_msg = f"[ ERRO ] O input de select '{element_description}' não foi encontrado ou não carregou."
    element = _find_element(driver, wait, By.XPATH, value_input, error_msg)
    element.click()

# Sigaa scraping class
class Sigaa:
    def  __init__(self, console = None):
        self.console = console

    def getCurriculum(self):
        try:
            driver = Configure.create_driver(headless=True)
            url: str = "https://sigaa.uffs.edu.br"
            driver.get(url)
            time.sleep(3)

            # Login process
            wait = WebDriverWait(driver, 10)
            _find_element(driver, wait, By.XPATH, "//button[contains(text(), 'Ciente')]", "[Error dismissing consent button. ]").click()

            _fill_text(driver, wait, "user.login", os.getenv("SIGAA_USER"), "[ Error filling Sigaa user information. ]")
            _fill_text(driver, wait, "user.senha", os.getenv("SIGAA_PASS"), "[ Error filling Sigaa password information. ]")
            _submit(driver, wait, "//input[@type='submit' and contains(@value, 'Entrar')]", "[ Error submitting login form. ]")
            time.sleep(3)
            semester_information = parse_sigaa_portal(driver.page_source)
            print(semester_information)
            driver.quit()
            return semester_information

            while True:
                time.sleep(2)
        except Exception as err:
            traceback.print_exc()
            try:
                if driver is not None:
                    driver.quit()
                    return None
            except Exception:
                pass
        return None