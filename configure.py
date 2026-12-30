from pathlib import Path
from secrets import token_urlsafe
from getpass import getpass
import sys
from dotenv import dotenv_values,set_key
from agentguard.model_id import normalize,DEFAULT

p=Path(__file__).resolve().parent/'.env'
p.touch(exist_ok=True)
env=dotenv_values(p)
def put(k,v):
    set_key(str(p),k,v,quote_mode='never')
    env[k]=v
if '--gemini' in sys.argv:
    key=getpass('Paste a fresh Gemini API key (hidden), then press Enter: ').strip()
    if not key or any(c.isspace() for c in key) or '=' in key:
        raise SystemExit('Enter only the key, without GEMINI_API_KEY= or spaces.')
    put('GEMINI_API_KEY',key)
    put('AGENT_MODE','gemini')
    put('GEMINI_MODEL',DEFAULT)
else:
    put('GEMINI_MODEL',normalize(env.get('GEMINI_MODEL')))
    if not env.get('AGENT_MODE'):put('AGENT_MODE','demo')
for name in ['MCP_INTERNAL_TOKEN']+['PASSWORD_'+u for u in ['E001','E002','E003','E004','manager','audit','admin']]:
    if '--rotate' in sys.argv or not env.get(name):put(name,token_urlsafe(20))
print('Saved settings. Open .env locally for login passwords.')
