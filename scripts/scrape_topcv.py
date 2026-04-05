import time
import re
import random
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
import pandas as pd
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

BASE = "https://www.topcv.vn"

# Rotate User-Agents để avoid 403
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
]

def get_random_headers() -> Dict:
    """Tạo headers với random User-Agent"""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.topcv.vn/",
        "Connection": "keep-alive",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }

def build_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(get_random_headers())

    # Retry cho lỗi tạm thời và 429
    retry = Retry(
        total=6,
        connect=3,
        read=3,
        status=6,
        backoff_factor=1.5,  # ↑ Tăng từ 1.2 lên 1.5
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET", "HEAD"]),
        raise_on_status=False,
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)  # ↓ Giảm connection
    s.mount("https://", adapter)
    s.mount("http://", adapter)

    # Pre-warm cookie
    try:
        s.get(BASE, timeout=20)
        time.sleep(random.uniform(1.0, 2.0))
    except requests.RequestException:
        pass
    return s

def text(el) -> Optional[str]:
    if not el:
        return None
    t = el.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", t) if t else None

def smart_sleep(min_s=2.0, max_s=4.5):  # ↑ Tăng delay từ (1.2-2.8) lên (2.0-4.5)
    """Nghỉ ngẫu nhiên để giống người dùng thực"""
    sleep_time = random.uniform(min_s, max_s)
    time.sleep(sleep_time)

def get_soup(session: requests.Session, url: str) -> BeautifulSoup:
    """Fetch trang với handling 429 và 403"""
    for attempt in range(1, 7):  # ↑ Tăng từ 5 lên 6 attempts
        # Rotate headers mỗi request
        session.headers.update(get_random_headers())
        
        try:
            r = session.get(url, timeout=30)
            
            # Handle 429 (Too Many Requests)
            if r.status_code == 429:
                retry_after = r.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = int(retry_after)
                    except ValueError:
                        wait = 10 * attempt  # ↑ Tăng từ 6 lên 10
                else:
                    wait = 10 * attempt
                
                wait = wait + random.uniform(1.0, 3.0)  # ↑ Thêm jitter lớn hơn
                print(f"[WARN] 429 tại {url} → ngủ {wait:.1f}s (attempt {attempt})")
                time.sleep(wait)
                continue
            
            # Handle 403 (Forbidden)
            if r.status_code == 403:
                wait = 8 * attempt + random.uniform(2.0, 5.0)
                print(f"[WARN] 403 tại {url} → ngủ {wait:.1f}s (attempt {attempt})")
                time.sleep(wait)
                continue
            
            r.raise_for_status()
            return BeautifulSoup(r.text, "lxml")
            
        except requests.RequestException as e:
            print(f"[ERROR] Lỗi request attempt {attempt}: {e}")
            if attempt < 6:
                wait = 5 * attempt + random.uniform(1.0, 3.0)
                time.sleep(wait)
                continue
            raise
    
    # Lần cuối: raise error
    r.raise_for_status()
    return BeautifulSoup("", "lxml")

# ------------ Search page ------------
def parse_search_page(session: requests.Session, url: str) -> List[Dict]:
    soup = get_soup(session, url)
    jobs = []
    for job in soup.select("div.job-item-search-result"):
        a_title = job.select_one("h3.title a[href]")
        if not a_title:
            continue
        title = text(a_title)
        job_url = urljoin(BASE, a_title.get("href"))

        comp_a = job.select_one("a.company[href]")
        company = text(job.select_one("a.company .company-name"))
        company_url = urljoin(BASE, comp_a.get("href")) if comp_a else None

        salary = text(job.select_one("label.title-salary"))
        address = text(job.select_one("label.address .city-text"))
        exp = text(job.select_one("label.exp span"))

        jobs.append({
            "title": title,
            "job_url": job_url,
            "company": company,
            "company_url": company_url,
            "salary_list": salary,
            "address_list": address,
            "exp_list": exp,
        })
    return jobs

# ------------ Job detail page ------------
def pick_info_value(soup: BeautifulSoup, title: str) -> Optional[str]:
    for sec in soup.select(".job-detail__info--section"):
        t = text(sec.select_one(".job-detail__info--section-content-title")) or ""
        if t.lower() == title.lower():
            v = sec.select_one(".job-detail__info--section-content-value")
            return text(v) if v else text(sec)
    return None

def extract_deadline(soup: BeautifulSoup) -> Optional[str]:
    for el in soup.select(".job-detail__info--deadline, .job-detail__information-detail--actions-label"):
        t = text(el)
        if t and "Hạn nộp" in t:
            m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", t)
            return m.group(1) if m else t
    return None

def extract_tags(soup: BeautifulSoup):
    return [text(a) for a in soup.select(".job-tags a.item") if text(a)]

def extract_desc_blocks(soup: BeautifulSoup):
    data = {}
    for item in soup.select(".job-description .job-description__item"):
        h3 = text(item.select_one("h3")) or ""
        content = item.select_one(".job-description__item--content")
        if content:
            data[h3] = text(content)
    return data

def extract_working_addresses(soup: BeautifulSoup):
    out = []
    for item in soup.select(".job-description__item h3"):
        if "Địa điểm làm việc" in (text(item) or ""):
            wrap = item.find_parent(class_="job-description__item")
            if wrap:
                for d in wrap.select(".job-description__item--content div, .job-description__item--content li"):
                    val = text(d)
                    if val:
                        out.append(val)
    return out

def extract_working_times(soup: BeautifulSoup):
    out = []
    for item in soup.select(".job-description__item h3"):
        if "Thời gian làm việc" in (text(item) or ""):
            wrap = item.find_parent(class_="job-description__item")
            if wrap:
                for d in wrap.select(".job-description__item--content div, .job-description__item--content li"):
                    val = text(d)
                    if val:
                        out.append(val)
    return out

def extract_company_link_from_job(soup: BeautifulSoup) -> Optional[str]:
    cand = soup.select_one("a.company[href]") or soup.select_one("a[href*='/cong-ty/']")
    return urljoin(BASE, cand["href"]) if cand and cand.has_attr("href") else None

def scrape_job_detail(session: requests.Session, job_url: str) -> Dict:
    soup = get_soup(session, job_url)
    smart_sleep()  # ↑ Delay dài hơn

    title = text(soup.select_one(".job-detail__info--title, h1"))
    salary = pick_info_value(soup, "Mức lương")
    location = pick_info_value(soup, "Địa điểm")
    experience = pick_info_value(soup, "Kinh nghiệm")
    deadline = extract_deadline(soup)
    tags = extract_tags(soup)
    desc_blocks = extract_desc_blocks(soup)
    addrs = extract_working_addresses(soup)
    times = extract_working_times(soup)
    company_url_detail = extract_company_link_from_job(soup)

    return {
        "detail_title": title,
        "detail_salary": salary,
        "detail_location": location,
        "detail_experience": experience,
        "deadline": deadline,
        "tags": "; ".join(tags) if tags else None,
        "desc_mota": desc_blocks.get("Mô tả công việc"),
        "desc_yeucau": desc_blocks.get("Yêu cầu ứng viên"),
        "desc_quyenloi": desc_blocks.get("Quyền lợi"),
        "working_addresses": "; ".join(addrs) if addrs else None,
        "working_times": "; ".join(times) if times else None,
        "company_url_from_job": company_url_detail,
    }

# ------------ Company page ------------
def scrape_company(session: requests.Session, company_url: Optional[str]) -> Dict:
    if not company_url:
        return {
            "company_name_full": None,
            "company_website": None,
            "company_size": None,
            "company_industry": None,
            "company_address": None,
            "company_description": None,
        }
    soup = get_soup(session, company_url)
    smart_sleep()  # ↑ Delay dài hơn

    # name
    company_name = None
    for css in ["h1.company-name", "h1.title", "div.company-header h1", "div.company-info h1",
                "meta[property='og:title']", "meta[property='og:site_name']", "title"]:
        el = soup.select_one(css)
        if el:
            company_name = el.get("content") if el.name == "meta" else text(el)
            if company_name:
                company_name = re.sub(r"\s*\|\s*TopCV.*$", "", company_name, flags=re.I)
                break

    website = size = industry = address = None
    containers = [
        "div.company-overview", "div.company-detail", "div.company-profile",
        "section#company", "section.company-info", "div.box-intro-company",
        "div.company-info-container"
    ]
    container = None
    for css in containers:
        c = soup.select_one(css)
        if c:
            container = c
            break
    if container is None:
        container = soup

    rows = container.select("li, .row, .item, .info-item, .company-info-item, .dl, .d-flex")
    for row in rows:
        row_text = text(row) or ""
        label = None
        value = None
        strong = row.find(["strong", "b"])
        if strong:
            label = text(strong)
            value = row_text
            if label:
                value = re.sub(re.escape(label), "", value, flags=re.I).strip(" :-–—")
        else:
            m = re.match(r"^([^:：]+)[:：]\s*(.+)$", row_text)
            if m:
                label, value = m.group(1).strip(), m.group(2).strip()

        if not label or not value:
            continue

        ln = re.sub(r"\s+", " ", label.lower())
        if "website" in ln or "trang web" in ln:
            website = value
        elif "quy mô" in ln or "size" in ln or "nhân sự" in ln:
            size = value
        elif "lĩnh vực" in ln or "industry" in ln or "ngành" in ln:
            industry = value
        elif "địa chỉ" in ln or "address" in ln:
            address = value

    description = None
    for css in [
        "div.company-description", "div#company-description", "div.box-intro-company",
        "div.company-introduction", "div.description", "section.company-description",
        "div#readmore-company", "div#readmore-content"
    ]:
        el = soup.select_one(css)
        if el:
            description = text(el)
            if description:
                break

    return {
        "company_name_full": company_name,
        "company_website": website,
        "company_size": size,
        "company_industry": industry,
        "company_address": address,
        "company_description": description,
    }

# ------------ Pipeline ------------
def crawl_to_dataframe(query_url_template: str, start_page: int = 1, end_page: int = 1,
                       delay_between_pages=(1.5, 3.0)) -> pd.DataFrame:  # ↑ Tăng delay từ (0.5-1) lên (1.5-3.0)
    rows: List[Dict] = []
    seen_jobs = set()

    s = build_session()

    for page in range(start_page, end_page + 1):
        url = query_url_template.format(page=page)
        print(f"\n[INFO] ========== Crawling page {page} ==========")
        print(f"[INFO] URL: {url}")
        
        try:
            jobs = parse_search_page(s, url)
        except Exception as e:
            print(f"[ERROR] Lỗi parse search page {page}: {e}")
            break

        if not jobs:
            print(f"[INFO] Trang {page} không còn job — dừng sớm.")
            break

        print(f"[INFO] Tìm thấy {len(jobs)} jobs trên trang {page}")

        for idx, j in enumerate(jobs, 1):
            job_url = j["job_url"]
            job_id = urlparse(job_url).path
            if job_id in seen_jobs:
                continue
            seen_jobs.add(job_id)

            print(f"  [{idx}/{len(jobs)}] {j['title'][:50]}...", end=" → ")

            # chi tiết job
            try:
                detail = scrape_job_detail(s, job_url)
                print("✓ detail", end="")
            except Exception as e:
                print(f"✗ detail ({type(e).__name__})", end="")
                detail = {k: None for k in [
                    "detail_title", "detail_salary", "detail_location",
                    "detail_experience", "deadline", "tags", "desc_mota",
                    "desc_yeucau", "desc_quyenloi", "working_addresses",
                    "working_times", "company_url_from_job"
                ]}

            company_url = detail.get("company_url_from_job") or j.get("company_url")

            # chi tiết công ty
            try:
                comp = scrape_company(s, company_url)
                print(" ✓ company")
            except Exception as e:
                print(f" ✗ company ({type(e).__name__})")
                comp = {k: None for k in [
                    "company_name_full", "company_website", "company_size",
                    "company_industry", "company_address", "company_description"
                ]}

            row = {**j, **detail, **comp}
            rows.append(row)

        # Nghỉ giữa các trang
        if page < end_page:
            sleep_time = random.uniform(*delay_between_pages)
            print(f"[INFO] Chờ {sleep_time:.1f}s trước trang tiếp theo...")
            time.sleep(sleep_time)

    print(f"\n[INFO] ========== Hoàn thành ==========")
    print(f"[INFO] Tổng jobs crawled: {len(rows)}")
    
    df = pd.DataFrame(rows)
    # Sắp xếp cột
    cols = [
        "title", "detail_title",
        "job_url",
        "company", "company_name_full",
        "company_url", "company_url_from_job",
        "salary_list", "detail_salary",
        "address_list", "detail_location",
        "exp_list", "detail_experience",
        "deadline", "tags",
        "working_addresses", "working_times",
        "desc_mota", "desc_yeucau", "desc_quyenloi",
        "company_website", "company_size", "company_industry",
        "company_address", "company_description",
    ]
    cols = [c for c in cols if c in df.columns]
    return df.loc[:, cols] if cols else df

if __name__ == "__main__":
    qtpl = "https://www.topcv.vn/tim-viec-lam-data-analyst?type_keyword=1&page={page}&sba=1"
    df = crawl_to_dataframe(qtpl, start_page=1, end_page=1, delay_between_pages=(1.5, 3.0))
    
    print("\n[RESULTS]")
    print(df.head())
    print(f"\nShape: {df.shape}")
    
    # Save CSV
    csv_path = "../data-files/topcv_data_analyst_jobs.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"✓ Saved CSV: {csv_path}")
    
    # Save Excel
    xlsx_path = "../data-files/topcv_data_analyst_jobs.xlsx"
    df.to_excel(xlsx_path, index=False)
    print(f"✓ Saved Excel: {xlsx_path}")