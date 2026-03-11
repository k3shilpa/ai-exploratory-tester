import asyncio
import os
from backend.reporter.pdf_generator import generate_pdf_report
import time

async def main():
    print("Testing pdf generation...")
    results = {
        'total': 10,
        'passed': 5,
        'failed': 5,
        'pass_rate': 50,
        'deployment_status': 'needs_improvement',
        'failed_scenarios': ['Scenario 1', 'Scenario 2']
    }
    url = "https://example.com"
    tc = []
    
    start = time.time()
    try:
        await generate_pdf_report(results, url, tc)
        print("Success! Time:", time.time() - start)
    except Exception as e:
        print("Failed:", e)

if __name__ == '__main__':
    asyncio.run(main())
