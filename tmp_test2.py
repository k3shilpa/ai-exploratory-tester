import traceback
import sys
from pathlib import Path

sys.path.append('D:\\ai-exploratory-tester')
from backend.converter.spec_to_impl import generate_step_impl

try:
    generate_step_impl([Path('test.spec')], 'http://test.com')
    print('ok')
except Exception as e:
    print(traceback.format_exc())
