import asyncio
import sys
from crawl import crawl_site_async
from json_report import write_json_report

async def main():
    print("Hello from web-crawler!")

    arg_count = len(sys.argv)

    if arg_count == 1: 
        print("no website provided")
        sys.exit(1)
    elif arg_count != 4:
        print("provide 4 arguments please")
        print("usage: main.py URL max_concurrency max_pages")
        sys.exit(1)
    else:
        print("Script name:", sys.argv[0]) 
        print("Argument:", sys.argv[1]) 
        print("Max concurrency:", sys.argv[2])
        print("Max pages:", sys.argv[3])
        BASE_URL = sys.argv[1]
        print(f"starting crawl of: {BASE_URL}...")
        page_data = await crawl_site_async(BASE_URL) #this is a dict
        for page in page_data.values():
            print(f"Found {len(page['outgoing_links'])} outgoing links on {page['url']}")
        write_json_report(page_data)
        sys.exit(0)
        
if __name__ == "__main__":
    asyncio.run(main())