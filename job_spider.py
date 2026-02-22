import scrapy
import pandas as pd
from datetime import datetime
from urllib.parse import urljoin
import re
from w3lib.html import remove_tags

class JobSpider(scrapy.Spider):
    name = 'job_spider'

    def __init__(self, search_term="", *args, **kwargs):
        super(JobSpider, self).__init__(*args, **kwargs)
        formatted_search_term = search_term.replace(' ', '-').lower()
        self.start_urls = [f"https://www.cv-library.co.uk/{formatted_search_term}-jobs?us=1"]
        self.search_term = search_term
        # self.start_urls = ["https://www.cv-library.co.uk/machine-learning-engineer-jobs?"]
        # self.search_term = "Machine Learning Engineer"
        self.job_data = []
        self.company_data = []
        self.company_urls = set()


    def parse(self, response):

        self.log(f'Search term: {self.search_term}')
        self.log(f'URL: {response.url}')
        img_url=[]

        #Fetch the job cards per page
        job_cards = response.xpath('//li[@class="results__item"]/article[@class="job search-card"]')
        for card in job_cards:
            link = card.xpath('.//h2[@class="job__title"]/a/@href').get()
            job_link = urljoin('https://www.cv-library.co.uk', link)
            print(job_link)
            logo_image = card.css('div.job__logo-container img::attr(data-src)').get()
            if logo_image:
                img_url.append(logo_image)

            yield scrapy.Request(job_link, callback=self.parse_job)

        # Extract pagination links and follow them
        next_page = response.xpath('//a[@class="pagination__next"]/@href').get()
        if next_page:
            next_page_url = urljoin('https://www.cv-library.co.uk', next_page)
            print(next_page_url)
            yield scrapy.Request(next_page_url, callback=self.parse)
        # print(img_url)
        yield {
            'image_urls': img_url
        }

    # Get job details
    def parse_job(self, response):
        company_name = response.xpath('//span[@data-jd-company]/a/text()').get()
        company_url = response.xpath('//span[@data-jd-company]/a/@href').get()
        print(company_url)
        job_title = response.xpath('//h1/span/text()').get()
        location = response.xpath('//dd[@data-jd-location]/text()').get()
        job_type = response.xpath('//div[dt/text()="Type: "]/dd/text()').get()
        salary = response.xpath('//dd[@data-jd-salary]/text()').get()
        posted_date = (response.xpath('//p[@class="job__header-posted"]/span[@data-jd-posted]/text()').get()).strip()
        # job_description_text = response.css('div.job__description p::text').extract()
        # job_description = response.xpath('//div[@class="job__description"]').extract()
        job_description = response.css('div.job__description').get()
        job_description_text = remove_tags(job_description).strip()
        skills = self.extract_skills(job_description)
        company_logo = response.css('div.job__header-logo img::attr(src)').get()
        job_id = response.xpath('//div[dt/text()="Job ID: "]/dd/text()').get()
        job_ref = response.xpath('//div[@class="job__detail job__detail--ref"]/dd/text()').get()
        start_date = response.css('div.job__detail:contains("Start Date") dd.job__details-value::text').get()
        job = {
            'Job Title': job_title,
            'Company Name': company_name,
            'Location': location,
            'Job type': job_type,
            'Salary': salary,
            'Posted date': posted_date,
            'Job Description': job_description_text,
            'Company logo': company_logo,
            'Search Phrase': self.search_term,
            'Job Card Page': response.url,
            'Job ID': job_id,
            'Job Reference': job_ref,
            'Scrapping Date': datetime.now().strftime('%d-%m-%Y'),
            'Start date': start_date,
            'Skills': skills,
        }
        self.job_data.append(job)
        print(company_url)

        if company_url and company_url not in self.company_urls:
            self.company_urls.add(company_url)
            yield scrapy.Request(company_url, callback=self.parse_company,meta={'company_name': company_name})

    # Get company details
    def parse_company(self, response):

        live_jobs_count = response.xpath('//a[@data-scroll-jobs="profile-list-jobs"]/text()').get()
        address = response.xpath('//li[h2[text()="Address"]]/text()').extract()
        address_clean = [item.strip() for item in address]
        address_final = "".join(address_clean)
        website = response.xpath('//li[h2/text()="Website"]/a/@href').get()
        phone = response.xpath('//li[h2[text()="Phone"]]/button[@class="cvl-btn--link"]/@data-contact-details').get()
        company_description = response.xpath('//div[@class="company-profile__section"][@id="profile-about"]//p/text()').getall()
        # company_page_link = response.url
        company_page_id = response.url.split('/')[-2]

        company = {
            'Company Name': response.meta['company_name'],
            'Live job count': live_jobs_count,
            'Address': address_final,
            'Website': website,
            'Contact number': phone,
            'Company Description': company_description,
            'Company page link': response.url,
            'Company page id': company_page_id,
        }
        self.company_data.append(company)

    def extract_skills(self, description_html):
        # Parse the HTML to find the skills listed in the job description
        skills = re.findall(r'<li>(.*?)</li>', description_html)
        # Clean up the extracted skills
        skills = [re.sub('<.*?>', '', skill).strip() for skill in skills]
        print(skills)
        return skills

    def closed(self, reason):
        print(reason)
        job_df = pd.DataFrame(self.job_data)
        company_df = pd.DataFrame(self.company_data)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        job_file = f'job_data_{self.search_term}_{timestamp}.csv'
        company_file = f'company_data_{self.search_term}_{timestamp}.csv'

        job_df.to_csv(job_file, index=False)
        company_df.to_csv(company_file, index=False)

        # Save to instance variables for access after the crawl
        self.job_df = job_df
        self.company_df = company_df
        self.job_file = job_file
        self.company_file = company_file
