import asyncio
from agentguard import config
from agentguard.mcp_client import discover
from agentguard.agent import gemini_plan

async def check():
    print('Configured mode:',config.MODE,'Model:',config.GEMINI_MODEL)
    if config.MODE!='gemini':raise SystemExit('Run SETUP.bat first.')
    try: tools=await discover()
    except Exception:raise SystemExit('Start AgentGuard first. MCP discovery failed.')
    try:
        plans,usage=await gemini_plan('Show the software catalog','E001',tools)
    except RuntimeError as e:raise SystemExit(str(e))
    except Exception as e:raise SystemExit('Provider connection or response error: '+type(e).__name__)
    print('Tools selected:',[x[0] for x in plans],'Tokens:',usage.get('totalTokenCount','unreported'))
    if plans!=[('list_catalog',{},None)]:raise SystemExit('Unexpected tool selection.')
    print('PASS: Gemini selected list_catalog. No business action executed.')
if __name__=='__main__':asyncio.run(check())
