import asyncio
from backend.extractor.web_extractor import extract_elements

async def main():
    print("Testing extractor...")
    elements = await extract_elements('https://www.calculator.net/')
    print(f"Extracted {len(elements.get('all_elements', []))} elements!")

if __name__ == '__main__':
    asyncio.run(main())
